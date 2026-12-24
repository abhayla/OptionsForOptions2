"""GET /strategies/{id}/tracking, GET /tracking, POST /strategies/{id}/tracking/exit: paper tracking of a saved strategy
and one platform detection (W-122). Orders are placed through POST /paper/strategies/{id}/orders (GC-TP step 2: the
old start route is gone).

Spec basis: REQ-109 AC-1 (a paper entry per leg at the leg's live price, with time and price health; no account-wide
switch), AC-2 (paper P&L from the one engine, exact Decimal, never mixed with real P&L), AC-3 (tracking never reaches
Execute: this module imports nothing from the order path), AC-5 (stale or missing prices pause paper P&L); REQ-045 Q253
condition 1 and AC-1/AC-2 (ofo.adjustment.detection); REQ-046 AC-1 (each detection's Layer 1 numbers).

- View: the paper order book (public.paper_orders, GC-TP 1a part 4) shown as one leg per contract
  (ofo.tracking.book), current prices, paper P&L from the one engine on the orders
  (ofo.engine.orderbook.net_positions) or the paused state, and the detections. Exit writes
  paper orders (ofo_app.paper_store); the old tracking tables are read-only since migration 0028.
- Contract identity (round 3 redesign): every stored contract id reaches a feed key ONLY through
  ofo_app.tracked_contracts.resolve, which gives a key only for a live contract still holding its own exchange token.
  A retired, delisted, token-reassigned or missing contract refuses the start (tracking_contract_not_live) and pauses
  the view with that reason (pause_reason; no paper P&L, no detection) - never a price from another contract.
The user comes from the session (``current_user_ref``), never from the request.
"""
from __future__ import annotations  # noqa: I001 - the import-door test pins the exact line "from ofo_app import paper_store, tracked_contracts"

import dataclasses
import datetime
from types import SimpleNamespace
from collections.abc import Callable, Coroutine, Hashable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from ofo.adjustment.detection import PLATFORM_DETECTION, check_threshold
from ofo.adjustment.strategy_type import strike_gap_of, type_of
from ofo.charges import ChargeRates
from ofo.charges.paper_charges import PaperFill, paper_charges
from ofo.engine.extremes import ContractTerms
from ofo.engine.extremes_charges import after_split
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.orderbook import BookView, ClosedLeg
from ofo.errors.explanations import render_explanation
from ofo.instruments.models import FUTURE_TYPE
from ofo.limits import INTEGER_MAX
from ofo.money import PAISE, shown_price, to_paise
from ofo.outcome import read_snapshot
from ofo.outcome.price_text import price_text
from ofo.strategy import stored_form as sf
from ofo.strategy.definition import display_contract
from ofo.tracking import book, paper
from ofo.tracking.orderbook import PaperOrder
from pydantic import BaseModel, ConfigDict, Field

from ofo_app import may_act, paper_exit, paper_limit, paper_reasons, paper_session_checks, position_kind
from ofo_app import paper_store, tracked_contracts
from ofo_app import strategy_store as store
from ofo_app.api_models import ApiModel, CatalogueText, InstrumentId, Money
from ofo_app.db import get_db, release_connection
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.live_push import LiveFeed
from ofo_app.routes.adjustment import TrackedReader, get_tracked_reader
from ofo_app.routes.adjustment_preferences import UserPreferences
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.outcome import (
    AnswerClock,
    MarketContext,
    feed_scope,
    get_answer_clock,
    get_calc_settings,
    get_market_context,
    load_charge_rates,
)
from ofo_app.routes.paper import (
    AfterChargesReason,
    UnpricedFields,
    after_charges,
    after_charges_fields,
    closed_figures_row,
    exit_text,
    paid_charges,
    split_fields,
)
from ofo_app.routes.planned_entry import get_live_feed, hold_until_priced
from ofo_app.routes.strategies import StrategyRefused, refused_answer
from ofo_app.order_outcome import guard_paper_outcome  # B2: the unknown-outcome block
from ofo_app.scenario_guard import guard_paper_order  # dev/test scenario guard; reaches no Execute code
from ofo_app.strategy_money import strategy_money_view
from ofo_app.underlying import Underlying

router = APIRouter(route_class=ClosedRoute)

PriceStateCode = paper.PriceState


def get_near_level_threshold(prefs: UserPreferences) -> Decimal:
    """Q253 condition 1's threshold: the signed-in user's ``adjustments.near_level_percent`` preference in force now
    (REQ-168 AC-1, AC-4; else the admin default in force, AC-5), read once per request by ``get_user_preferences``."""
    return prefs.near_level_percent


class TrackingExitIn(BaseModel):
    """REQ-109 AC-4: the legs to exit by index; no price (the server reads it). "All open legs" = send them all."""
    model_config = ConfigDict(extra="forbid")
    legs: list[Annotated[int, Field(ge=0, le=INTEGER_MAX)]] = Field(min_length=1, max_length=64)


class TrackingLegOut(ApiModel):
    leg_index: int
    instrument_id: InstrumentId
    contract_id: int  # D-41: the book's key for this leg (the screen joins on it); instrument_id is the feed identity
    action: Literal["BUY", "SELL"]
    instrument: Literal["CE", "PE", "FUT"]
    strike: Money | None
    expiry: datetime.date
    quantity: int
    entry_price: Money
    entry_price_display: CatalogueText  # GC-UI D-PX (REQ-152 AC-2): two-decimal text of the price beside it
    entry_at: datetime.datetime
    current_price: Money | None
    current_price_display: CatalogueText | None = None
    price_state: paper.LegState
    price_at: datetime.datetime | None
    exit_price_display: CatalogueText | None = None
    exit_price: Money | None  # REQ-109 AC-4: set once the leg is paper-exited (then price_state is "exited")
    exited_at: datetime.datetime | None
    # GC-UI D-B48 (REQ-109 AC-2/AC-4, ADR-008): this leg's paper P&L from the one engine, exact to the paisa. Booked for
    # an exited leg (at its exit price, frozen), unbooked for an open live leg. All three are None - never 0 - when the
    # leg has no figure (price not live, view paused, contract not live, not connected). Legs with a figure and the
    # ``earlier_legs`` beside them add up to booked + unbooked = the strategy's total.
    pnl: Money | None
    pnl_text: CatalogueText | None  # REQ-152 text of pnl: to the paisa, signed ("+5,053.75")
    pnl_kind: Literal["booked", "unbooked"] | None
    no_price_text: CatalogueText | None = None  # ADR-311: "no price" on an open leg with no figure


class TrackingEarlierLegOut(ApiModel):
    """#780 (ADR-321 (6)): a lifecycle of a contract that closed before the contract was opened again. Its own entry,
    exit and booked, the legs table's own closed row; ``legs`` carries the contract since its last opening only."""
    contract_id: int
    contract_text: CatalogueText
    side: Literal["BUY", "SELL"]  # the side that opened it
    average_entry_text: CatalogueText
    average_exit_text: CatalogueText
    booked: Money
    booked_text: CatalogueText
    opened_at: datetime.datetime
    closed_at: datetime.datetime


class TrackingIndexOut(ApiModel):
    underlying: Underlying
    level: Money | None
    state: PriceStateCode
    at: datetime.datetime | None


class DetectionOut(ApiModel):
    kind: Literal["platform_detection"]  # REQ-045 AC-1: the screen labels it 'Adjustment opportunity detected'
    condition: Literal["near_short_strike", "near_breakeven"]
    level: Money
    index_level: Money
    distance_points: Money
    distance_percent: Money
    threshold_percent: Money
    line: CatalogueText  # REQ-168 AC-4: names the alert distance used
    at: datetime.datetime | None
    price_health: PriceStateCode


TrackingState = Literal["LIVE", "PAUSED", "NOT_CONNECTED", "EXITED"]


class AfterCharges(ApiModel):
    """GC-ICFIX (ADR-263): the total after charges = total - charges paid - estimated charges to close what is open,
    from ``book_after_charges``. None (never 0) with ``after_charges_reason`` when a part is unknown; the before-charges
    figures stay as they were."""
    total_after: Money | None = None
    total_after_text: CatalogueText | None = None
    charges_paid: Money | None = None
    charges_paid_text: CatalogueText | None = None
    charges_to_close: Money | None = None
    charges_to_close_text: CatalogueText | None = None
    after_charges_reason: AfterChargesReason | None = None
    after_charges_reason_text: CatalogueText | None = None
    booked_after: Money | None = None  # ADR-303: booked - ALL charges paid; with unbooked_after = total_after
    booked_after_text: CatalogueText | None = None
    booked_after_reason: AfterChargesReason | None = None  # ADR-311: why it is absent (charges paid unknown)
    booked_after_reason_text: CatalogueText | None = None
    unbooked_after: Money | None = None
    unbooked_after_text: CatalogueText | None = None


class TrackingOut(AfterCharges, UnpricedFields):
    strategy_id: int
    started_at: datetime.datetime
    prices_at: datetime.datetime
    state: TrackingState
    pause_reason: paper.PauseReason | None
    paper_pnl: Money | None  # the total = booked + unbooked; None when unbooked is unknown
    booked: Money  # REQ-109 AC-4 / ADR-201 (2): exited legs at their exit prices; "0.00" when nothing exited
    unbooked: Money | None  # open legs at live prices; None when paused or not connected
    # REQ-152 AC-4: the server's own signed text of each figure (the same template as the list rows and the legs)
    paper_pnl_text: CatalogueText | None = None
    booked_text: CatalogueText | None = None
    unbooked_text: CatalogueText | None = None
    as_of: datetime.datetime | None
    answered_at: datetime.datetime
    legs: list[TrackingLegOut]
    earlier_legs: list[TrackingEarlierLegOut] = Field(default_factory=list)  # #780: closes before a reopening, in order
    index: TrackingIndexOut | None
    breakevens: list[Money] | None
    detections: list[DetectionOut]
    circuit_note: CatalogueText | None = None  # ADR-330 (67): only the exit's answer, when the band was not checked


class TrackedStrategyOut(AfterCharges, UnpricedFields):
    """One row of GET /tracking (GC-BP step 4): the paper figures of one tracked strategy, no detections."""
    strategy_id: int
    name: CatalogueText  # REQ-134: quoted user text
    underlying: Underlying
    started_at: datetime.datetime
    state: TrackingState
    pause_reason: paper.PauseReason | None
    as_of: datetime.datetime | None
    total: Money | None
    booked: Money
    unbooked: Money | None
    # REQ-109 AC-2 / REQ-152 AC-4: the server's own text of each figure, to the paisa, signed; a true zero is "0.00"
    # with no sign. The browser prints these as sent and forms no money text (ADR-008).
    total_text: CatalogueText | None
    booked_text: CatalogueText | None
    unbooked_text: CatalogueText | None
    legs: list[TrackingLegOut]
    earlier_legs: list[TrackingEarlierLegOut] = Field(default_factory=list)  # #780: closes before a reopening, in order


class TrackingListOut(ApiModel):
    strategies: list[TrackedStrategyOut]
    answered_at: datetime.datetime


async def _snapshot(ctx: MarketContext, feed: LiveFeed | None, underlying: str, ids: list[str]):
    """One market read for the legs and the index. With a live feed, legs nobody holds are held until their first live
    quote or the planned-entry wait passes (the same rule and helper as the planned-entry route)."""
    snapshot = read_snapshot(ctx.provider, underlying, ids, ctx.clock(), ctx.rate, feed_scope(ctx),
                             quality=ctx.forward_quality)
    unpriced = [i for i in ids if paper.leg_price(snapshot, i).state != paper.LIVE]
    if unpriced and feed is not None:
        _, snapshot, _ = await hold_until_priced(feed, ctx, underlying, ids, unpriced)
    return snapshot


async def exit_snapshot(ctx: MarketContext, feed: LiveFeed | None, underlying: str, keys: list[str]):
    """The exit door's live read (``paper_exit.live_exit_prices``): ``_snapshot``, looked up at call time so a test's
    patch of ``_snapshot`` still applies."""
    return await _snapshot(ctx, feed, underlying, keys)


def _connected(ctx: MarketContext | None) -> bool:
    return ctx is not None and ctx.provider.status().connected


async def _load(db: Any, user_ref: str, strategy_id: int):
    try:
        return await store.load(db, user_ref, strategy_id)
    except store.StrategyStoreError as exc:
        raise refused_answer(exc, 409) from None


@dataclass(frozen=True)
class _Book:
    """One strategy's paper order book as the tracking reply reads it (GC-TP 1a part 4): its orders, one leg per
    contract (ofo.tracking.book) and that leg's stored contract id. started_at = the first order's time; prices_at =
    the oldest ``entry_at`` of the legs shown (the old entry's oldest quote time)."""

    strategy_id: int
    orders: tuple[PaperOrder, ...]
    legs: tuple[book.ContractLeg, ...]

    @property
    def contract_ids(self) -> list[int]:
        return [int(leg.instrument_id) for leg in self.legs]

    @property
    def started_at(self) -> datetime.datetime:
        return self.orders[0].placed_at

    @property
    def prices_at(self) -> datetime.datetime:
        return min(leg.entry_at for leg in self.legs)

    @property
    def exit_prices(self) -> dict[int, Decimal]:
        """As shown (to the paisa): an average over several exits can be finer than the engine's ``Leg`` accepts."""
        return {i: shown_price(leg.exit_price) for i, leg in enumerate(self.legs) if leg.exit_price is not None}


def _book(strategy_id: int, stored: Sequence[paper_store.StoredOrder]) -> _Book | None:
    """None when the strategy has no paper order (not tracked)."""
    if not stored:
        return None
    orders = tuple(o.order.as_paper() for o in stored)
    return _Book(strategy_id, orders, book.contract_legs(orders))


async def _load_book(db: Any, strategy_id: int) -> _Book | None:
    return _book(strategy_id, await paper_store.load(db, strategy_id))


def _money(value: Decimal | None) -> Decimal | None:
    return None if value is None else to_paise(value)


def _after(bk: _Book, legs: list[paper.TrackedLeg], figures: BookView,  # noqa: PLR0913
           live: dict[str, Decimal], underlying: str, rates: ChargeRates | None) -> dict:
    """GC-ICFIX (ADR-263): the total after charges from the one engine function (``book_after_charges``). Paid = the
    charges of every stored order (``ofo.charges.paper_charges``); the exit estimate prices each open leg at its live
    price (``live`` is empty for a paused or unconnected book: no estimate, no total, the reason says so)."""
    terms = {held.instrument_id: ContractTerms(leg.instrument, leg.strike, leg.expiry)
             for leg, held in zip(legs, bk.legs, strict=True)}
    option = {i: t.instrument is not Instrument.FUT for i, t in terms.items()}
    fills = [PaperFill(o.kind, o.side, o.quantity, o.price, option[o.instrument_id])  # type: ignore[arg-type]
             for o in bk.orders]
    paid, why = paid_charges(fills, underlying, rates)
    got = after_charges(figures, terms, live, paid, why, underlying, rates)
    exact = None if paid is None or rates is None else paper_charges(fills, underlying, rates).total
    return after_charges_fields(got) | split_fields(after_split(figures, terms, live, underlying, rates, got, exact))


def _book_figures(bk: _Book, view: paper.TrackingView | None
                  ) -> tuple[BookView, list[Decimal | None], list[ClosedLeg], dict[str, Decimal]]:
    """REQ-109 AC-4: every figure from the one engine on the orders (ofo.engine.orderbook), exact. The open legs are
    priced only when the view is live (not paused, connected): a paused or unconnected view gives no open leg a figure
    and no unbooked / total (AC-5); an exited leg keeps its booked figure."""
    prices = {} if view is None else {
        leg.instrument_id: view.legs[i] for i, leg in enumerate(bk.legs) if not leg.exited}
    money = strategy_money_view(bk.orders, prices, totals_priced=view is not None and not view.paused)
    # #725, #780 (ADR-328 (3), ADR-321 (6)): a leg's figure is the legs table's: the engine's total of the contract
    # since it was last opened (a partial exit's booked part is in it), at the legs that have a price (ADR-311); None
    # while the open contract is unpriced; an exited leg's total is its booked. What closed before a reopening is a row.
    split = money.lifecycle()
    by_id = {p.instrument_id: p for p in split.positions}
    last_close = {c.instrument_id: c for c in split.closed if by_id[c.instrument_id].net_quantity == 0}
    earlier = [c for c in split.closed if last_close.get(c.instrument_id) is not c]
    pnls: list[Decimal | None] = [by_id[leg.instrument_id].total for leg in bk.legs]
    return money.book, pnls, earlier, money.live  # every TOTAL (and the after-charges ones) stays paused, never a mix


def _earlier_rows(earlier: list[ClosedLeg], bk: _Book, legs: list[paper.TrackedLeg], underlying: str) -> list[dict]:
    by_id = {held.instrument_id: leg for held, leg in zip(bk.legs, legs, strict=True)}
    return [{key: row[key] for key in TrackingEarlierLegOut.model_fields} for row in (
        closed_figures_row(c, (underlying, leg.instrument, leg.strike, leg.expiry))
        for c in earlier for leg in [by_id[c.instrument_id]])]


def _figures(bk: _Book, legs: list[paper.TrackedLeg], view: paper.TrackingView | None,  # noqa: PLR0913
             reasons: list[paper.ContractReason | None], underlying: str, rates: ChargeRates | None) -> dict:
    """The per-leg rows and the paper figures shared by GET /strategies/{id}/tracking and GET /tracking. ``view`` None
    = not connected: booked is still known (the closing orders are stored), unbooked and total are not."""
    figures, pnls, earlier, live = _book_figures(bk, view)
    after = _after(bk, legs, figures, live, underlying, rates)
    exits = bk.exit_prices
    rows = []
    for i, (leg, held) in enumerate(zip(legs, bk.legs, strict=True)):
        price = None if view is None else view.legs[i]
        done = held.exited
        state = price.state if price is not None else paper.EXITED if done else (reasons[i] or "missing")
        rows.append({"leg_index": i, "instrument_id": leg.instrument_id, "contract_id": int(held.instrument_id),
                     "action": leg.action.value,
                     "instrument": leg.instrument.value, "strike": leg.strike, "expiry": leg.expiry,
                     "quantity": leg.quantity, "entry_price": leg.entry_price,
                     "entry_price_display": price_text(leg.entry_price), "entry_at": leg.price_at,
                     "current_price": None if price is None else price.price,
                     "current_price_display": None if price is None else price_text(price.price), "price_state": state,
                     "price_at": None if price is None else price.at,
                     "exit_price": exits.get(i),
                     "exit_price_display": exit_text(exits[i], held.exit_fills) if done else None,
                     "exited_at": held.exited_at,
                     "pnl": _money(pnls[i]),
                     "pnl_text": None if pnls[i] is None else
                     render_explanation("summary_paisa_signed", amount=pnls[i]),
                     "pnl_kind": None if pnls[i] is None else "booked" if done else "unbooked",
                     "no_price_text": paper_reasons.no_price_text() if pnls[i] is None and not done else None})
    held_rows = {"legs": rows, "earlier_legs": _earlier_rows(earlier, bk, legs, underlying)}
    if view is None:
        open_reasons = [r for i, r in enumerate(reasons) if not bk.legs[i].exited]
        return held_rows | {"state": "NOT_CONNECTED", "pause_reason": next((r for r in open_reasons if r), None),
                "as_of": None, "total": None, "unbooked": None, "booked": _money(figures.booked)} | after
    state = "EXITED" if view.exited else "PAUSED" if view.paused else "LIVE"
    named = [(display_contract((underlying, legs[u.index].instrument, legs[u.index].strike, legs[u.index].expiry)),
              u.expired) for u in view.unpriced]  # ADR-311: the legs that pause the totals, by contract
    unpriced = {"unpriced_legs": [{"leg_index": u.index, "contract_text": n, "expired": u.expired}
                                  for u, (n, _) in zip(view.unpriced, named, strict=True)],
                "unpriced_text": paper_reasons.unpriced_text(named)}
    return held_rows | {"state": state, "pause_reason": view.pause_reason, "as_of": view.as_of,
            "total": _money(figures.total), "booked": _money(figures.booked),
            "unbooked": _money(figures.unbooked)} | after | unpriced


def _texts(figures: dict) -> dict:
    return {f"{k}_text": None if figures[k] is None else render_explanation("summary_paisa_signed", amount=figures[k])
            for k in ("total", "booked", "unbooked")}


def _near_line(d: Any) -> Any:
    """REQ-168 AC-4: the alert line names the alert distance it used (the user's preference at this check)."""
    template = "adjust_near_short_strike_line" if d.condition == "near_short_strike" else "adjust_near_breakeven_line"
    return render_explanation(template, index=_plain(d.index_level), threshold=_plain(d.threshold_percent),
                              level=_plain(d.level), distance=_plain(d.distance_percent))


def _plain(value: Decimal) -> str:
    return format(value, "f")


def _view(bk: _Book, legs: list[paper.TrackedLeg], underlying: str,  # noqa: PLR0913
          view: paper.TrackingView | None, answered_at: datetime.datetime,
          reasons: list[paper.ContractReason | None], rates: ChargeRates | None = None,
          extra: dict | None = None) -> TrackingOut:
    figures = _figures(bk, legs, view, reasons, underlying, rates)
    texts = _texts(figures)
    texts["paper_pnl_text"] = texts.pop("total_text")
    body: dict = {"strategy_id": bk.strategy_id, "started_at": bk.started_at,
                  "prices_at": bk.prices_at, "answered_at": answered_at, "detections": [],
                  "paper_pnl": figures.pop("total")} | figures | texts | (extra or {})
    if view is None or view.index is None:
        return TrackingOut.model_validate(body | {"index": None, "breakevens": None})
    index = view.index
    body |= {"index": {"underlying": underlying, "level": index.price, "state": index.state, "at": index.at},
             "breakevens": None if view.breakevens is None else list(view.breakevens)}
    body["detections"] = [{"kind": PLATFORM_DETECTION, "condition": d.condition, "level": d.level,
                           "index_level": d.index_level, "distance_points": d.distance_points,
                           "distance_percent": d.distance_percent, "threshold_percent": d.threshold_percent,
                           "line": _near_line(d),
                           "at": index.at, "price_health": index.state} for d in view.detections]
    return TrackingOut.model_validate(body)


async def _entry_legs(db: Any, bk: _Book) -> tuple[list[paper.TrackedLeg], list[paper.ContractReason | None]]:
    """The one book's legs (``_legs_of``), its contracts resolved in one batch."""
    contracts = await tracked_contracts.resolve(db, bk.contract_ids)
    return _legs_of(bk, contracts)


def _legs_of(bk: _Book, contracts: Sequence[tracked_contracts.TrackedContract]) \
        -> tuple[list[paper.TrackedLeg], list[paper.ContractReason | None]]:
    """REQ-109 AC-2/AC-4: the tracked legs come ONLY from the paper orders - one per contract, its side, open quantity
    and average (shown to the paisa; the figures use the engine's exact values, _book_figures). The strategy as saved
    now is never read here, so an edit after the start changes nothing in the tracked figures. Each contract went
    through tracked_contracts.resolve: a leg whose contract is not live keeps its stored terms and its own (old)
    exchange identity for display, is left out of the market read, and carries its reason, so paper.tracking_view
    never prices it. A contract row that is missing (contract_missing; the foreign key and the never-delete catalogue
    forbid it) has no terms to show and fails closed: an error, never invented terms."""
    legs = []
    for held, found in zip(bk.legs, contracts, strict=True):
        if found.stored is None or found.identity is None:
            raise RuntimeError(f"tracked contract id {held.instrument_id} has no stored contract row ({found.state})")
        contract = found.stored.listed.contract
        future = contract.instrument_type == FUTURE_TYPE
        legs.append(paper.TrackedLeg(found.identity, Action(held.side), Instrument(contract.instrument_type),
                                     None if future else contract.strike, contract.expiry, held.quantity,
                                     shown_price(held.average) if held.exited else held.average.quantize(PAISE),
                                     held.entry_at))
    return legs, tracked_contracts.reasons(contracts)


async def _answer(db: Any, stored, bk: _Book, ctx: MarketContext | None,  # noqa: PLR0913
                  feed: LiveFeed | None, threshold: Decimal, answered_at: datetime.datetime,
                  rates: ChargeRates | None = None) -> TrackingOut:
    """D-64: the tracking answer, with the one after-close line (the paper book's rule) in place of the paused
    texts while an open leg expires today and the settlement time has not come."""
    entry = await _entry_legs(db, bk)
    legs = entry[0]
    open_today = [{"net_quantity": 1, "expiry": leg.expiry} for i, leg in enumerate(legs) if i not in bk.exit_prices]
    from ofo_app.routes.paper import settle_line_after_close  # noqa: PLC0415 - routes.paper imports routes.strategies
    extra = await settle_line_after_close(db, answered_at, {"positions": open_today}, _connected(ctx))
    return await _answer_core(db, stored, bk, ctx, feed, threshold, answered_at, rates, extra, entry)


async def _answer_core(db: Any, stored, bk: _Book, ctx: MarketContext | None,  # noqa: PLR0913
                       feed: LiveFeed | None, threshold: Decimal, answered_at: datetime.datetime,
                       rates: ChargeRates | None = None, extra: dict | None = None,
                       entry: tuple | None = None) -> TrackingOut:
    legs, reasons = entry if entry is not None else await _entry_legs(db, bk)
    underlying = stored.saved.definition.underlying  # fixed for the strategy's life (strategy_store UNDERLYING_FIXED)
    exits = bk.exit_prices
    if len(exits) == len(legs):  # every leg exited: frozen at its exit prices, no market read (EXITED)
        return _view(bk, legs, underlying, paper.tracking_view(None, legs, threshold, reasons, exits),
                     answered_at, reasons, rates, extra)
    if not _connected(ctx):
        return _view(bk, legs, underlying, None, answered_at, reasons, rates, extra)
    await release_connection(db)  # D-36 (c): the feed hold waits; only reads happened in this request so far
    snapshot = await _snapshot(ctx, feed, underlying, _open_keys(bk, legs, reasons))
    view = paper.tracking_view(snapshot, legs, check_threshold(threshold), reasons, exits)
    if view.detections and _playbook_type(ctx, underlying, legs, bk, view) is not None:
        # F-71 / GC-ADJ2 1C: a strategy whose shape is a playbook type is checked by its playbook
        # (GET /api/strategies/{id}/adjustment-check); the fixed 0.5% level rule fires at entry for an iron condor
        view = dataclasses.replace(view, detections=())
    return _view(bk, legs, underlying, view, answered_at, reasons, rates, extra)


def _playbook_type(ctx: MarketContext | None, underlying: str, legs: list[paper.TrackedLeg], bk: _Book,
                   view: paper.TrackingView) -> str | None:
    """The open legs' playbook type at the live index (``strategy_type.type_of``); None (generic, the platform
    detection stays) for a Custom or unmapped shape, no index, or a strike gap that cannot be derived."""
    open_legs = tuple(Leg(leg.action, leg.instrument, leg.strike, leg.expiry, leg.quantity, leg.entry_price)
                      for leg, held in zip(legs, bk.legs, strict=True) if not held.exited)
    if ctx is None or view.index is None or view.index.price is None or not open_legs:
        return None
    gap = strike_gap_of(ctx.provider.instrument_master(), underlying, {x.expiry for x in open_legs})
    return type_of(open_legs, view.index.price, gap)


def _open_keys(bk: _Book, legs: list[paper.TrackedLeg], reasons: list[paper.ContractReason | None]) -> list[str]:
    """The feed keys to read: open legs whose contract is live (an exited leg is never priced again)."""
    return [leg.instrument_id for leg, reason, held in zip(legs, reasons, bk.legs, strict=True)
            if reason is None and not held.exited]


async def _write(db: Any, strategy_id: int, writing: Coroutine[Any, Any, Sequence[paper_store.StoredOrder]],
                 refused_code: str, refused_as: str) -> _Book:
    """Awaits the paper store write and commits; the store's ``refused_code`` answers ``refused_as`` (409), any other
    store refusal its own answer; nothing is stored on any refusal or error (rolled back)."""
    try:
        written = await writing
        await db.commit()
    except store.StrategyStoreError as exc:
        await db.rollback()
        if exc.code == refused_code:
            raise StrategyRefused(refused_as, Failure.CONFLICT) from None
        raise refused_answer(exc, 409) from None
    except Exception:
        await db.rollback()
        raise
    bk = _book(strategy_id, written)
    if bk is None:
        raise RuntimeError(f"strategy {strategy_id}: the paper orders just written cannot be read back")
    return bk


@router.get("/strategies/{strategy_id}/tracking", response_model=TrackingOut)
async def get_tracking(strategy_id: int,  # noqa: PLR0913 - FastAPI dependencies
                       db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                       ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                       feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                       now: Annotated[AnswerClock, Depends(get_answer_clock)],
                       threshold: Annotated[Decimal, Depends(get_near_level_threshold)],
                       rates: Annotated[ChargeRates | None, Depends(load_charge_rates)]) -> TrackingOut:
    stored = await _load(db, user_ref, strategy_id)
    bk = await _load_book(db, strategy_id)
    if bk is None:
        raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
    return await _answer(db, stored, bk, ctx, feed, threshold, now(), rates)


def _locked_ids(ids: list[int]) -> Callable[[Mapping[Hashable, int]], list[int]]:
    """#729: the named contract ids as the door's ``only``, judged on the net re-read under the strategy lock
    (``closes="locked"``): a leg that grew since the route's read closes whole; a named contract already flat there is
    the existing already-exited refusal (a flat leg among open ones is never silently dropped)."""
    def chosen(net: Mapping[Hashable, int]) -> list[int]:
        if any(not net.get(c) for c in ids):
            raise StrategyRefused("tracking_leg_already_exited", Failure.CONFLICT)
        return ids
    return chosen


@router.post("/strategies/{strategy_id}/tracking/exit", response_model=TrackingOut,
             dependencies=[Depends(guard_paper_order),  # IC e2e 5: scenario mode = own scenario only
                           Depends(guard_paper_outcome, scope="function")])
async def exit_tracking(strategy_id: int, body: TrackingExitIn,  # noqa: PLR0913 - FastAPI dependencies
                        db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                        feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                        now: Annotated[AnswerClock, Depends(get_answer_clock)],
                        threshold: Annotated[Decimal, Depends(get_near_level_threshold)],
                        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
                        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
                        settings: Annotated[Mapping[str, Decimal], Depends(get_calc_settings)],
                        broker: Annotated[paper_session_checks.Connect | None,
                                          Depends(paper_session_checks.get_paper_broker)] = None) -> TrackingOut:
    """REQ-109 AC-4 / AC-5 (GC-BP step 5): paper-exit the named legs at their live price now, read by the server from
    the same market context as the start: one `exit` order per named leg for its whole open quantity. Any named leg
    not live refuses the whole exit (nothing stored): a contract no longer live answers
    tracking_exit_contract_not_live (it never comes back), a live contract whose price is stale or missing answers
    tracking_exit_prices_not_live (AC-5: try again when prices update). The store re-checks under the strategy's row
    lock (paper_exit, closes="locked"): each named leg closes its whole locked net, a leg already flat is refused, so a
    leg exits once even when two exits race and a leg that grew since the read closes whole."""
    stored = await _load(db, user_ref, strategy_id)
    # I-158 (64) / F5: a real or unknown position is refused FIRST, before any book read: a strategy with only execution
    # plans (a real position, no paper order) has no paper book and would otherwise answer the 404 of an empty book
    await paper_limit.refuse_real_exit(db, strategy_id, [SimpleNamespace(kind="exit")])
    # a HELD position exits through its row (POST /paper/strategies/{id}/orders), which stores the "Not sent to
    # Zerodha" record with the exit (ADR-330 (73)); this door writes no record, so it stays closed to it
    if await store.is_held(db, strategy_id):
        raise StrategyRefused(position_kind.EXIT_REFUSED, Failure.CONFLICT)
    bk = await _load_book(db, strategy_id)
    if bk is None:
        raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
    answered = now()
    may_act.refuse_unless_allowed(ctx, "exit", answered)  # ADR-212: no fill outside market hours, before any price read
    if len(set(body.legs)) != len(body.legs) or any(i >= len(bk.legs) for i in body.legs):
        raise StrategyRefused("tracking_exit_legs_invalid")
    if set(body.legs) & set(bk.exit_prices):
        raise StrategyRefused("tracking_leg_already_exited", Failure.CONFLICT)
    if not _connected(ctx):
        raise StrategyRefused("tracking_not_connected", Failure.CONFLICT)
    legs, reasons = await _entry_legs(db, bk)
    # a retired / delisted / token-reassigned contract never comes back (Review M2): the door's own contract-not-live
    # refusal, never "try again"; every other refusal of the one live exit read is its own (paper_exit.live_exit_prices)
    keys = [None if reasons[i] is not None else legs[i].instrument_id for i in body.legs]
    await release_connection(db)  # only reads so far: the exit read waits on the feed (the row lock comes after it)
    live = await paper_exit.live_exit_prices(ctx, feed, stored.saved.definition.underlying, keys)
    if isinstance(live, may_act.Refused):
        may_act.require(live)
    ids = [bk.contract_ids[i] for i in body.legs]
    by_leg = {bk.contract_ids[i]: live[legs[i].instrument_id] for i in body.legs}  # type: ignore[index] - live: dict
    # ADR-330 (67): the circuit band, read before the lock; an exit needs no margin (as Execute)
    contracts = {c.contract_id: c for c in await tracked_contracts.resolve(db, sorted(set(ids)))}
    await release_connection(db)
    answers = await paper_session_checks.read(broker, contracts, [SimpleNamespace(contract_id=c, kind="exit")
                                                                 for c in ids])

    async def exit_orders() -> Sequence[paper_store.StoredOrder]:
        await store.lock_strategy(db, user_ref, strategy_id)
        stamped = now()  # #776: read under the lock, so no add committed before it is stamped later than its exit
        done = await paper_exit.exit_strategy(
            db, user_ref=user_ref, strategy_id=strategy_id, kind="exit",
            prices={c: p.price for c, p in by_leg.items()},  # type: ignore[misc] - live: price set
            placed_at=stamped, only=_locked_ids(ids),  # #726: the server's clock, never the quote time
            write=lambda orders: paper_limit.place_checked(db, user_ref, strategy_id, orders, entry=None, ctx=ctx,
                                                          at=answered, reader=tracked_reader, rates=rates,
                                                          settings=settings, broker=answers))  # an exit
        if isinstance(done, paper_exit.Exited):
            return done.book
        if isinstance(done, may_act.Refused):
            may_act.require(done)
        raise StrategyRefused("tracking_exit_prices_not_live" if isinstance(done, paper_exit.NotYet)
                              else "tracking_leg_already_exited", Failure.CONFLICT)
    after = await _write(db, strategy_id, exit_orders(), paper_store.EXIT_EXCEEDS_OPEN, "tracking_leg_already_exited")
    return _noted(await _answer(db, stored, after, ctx, feed, threshold, answered, rates), answers)


def _noted(out: TrackingOut, answers: paper_session_checks.BrokerAnswers) -> TrackingOut:
    """ADR-330 (67): the exit's answer with the circuit line, when there is one."""
    kept = {name: value for name, value in out if name in out.model_fields_set}  # rebuilt by validation (frozen)
    return TrackingOut.model_validate({**kept, "circuit_note": answers.circuit_note})


@router.get("/tracking", response_model=TrackingListOut)
async def list_tracking(db: Annotated[Any, Depends(get_db)],  # noqa: PLR0913 - FastAPI dependencies
                        user_ref: Annotated[str, Depends(current_user_ref)],
                        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                        feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
                        now: Annotated[AnswerClock, Depends(get_answer_clock)],
                        threshold: Annotated[Decimal, Depends(get_near_level_threshold)],
                        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)]) -> TrackingListOut:
    """GC-BP step 4: every tracked strategy (one with paper orders) of the signed-in user (never another user's: the
    store filters by the strategies table's owner) with total / booked / unbooked and per-leg figures. Fixed cost
    whatever the count (finding F-3): one order query, one contract batch (two queries), and ONE market read per
    underlying for all open legs together. A fully exited strategy needs no read. A read failure raises (the house
    refusal), never a partial list."""
    rows = [(r, _book(r.strategy_id, r.orders)) for r in await paper_store.load_all(db, user_ref)]
    books = [(r, bk) for r, bk in rows if bk is not None]
    contracts = await tracked_contracts.resolve(db, [cid for _, bk in books for cid in bk.contract_ids])
    built = []
    start = 0
    for r, bk in books:
        count = len(bk.legs)
        legs, reasons = _legs_of(bk, contracts[start:start + count])
        start += count
        built.append((r, bk, legs, reasons))
    connected = _connected(ctx)
    keys: dict[str, list[str]] = {}
    for r, bk, legs, reasons in built:
        keys.setdefault(r.underlying, [])
        keys[r.underlying] += [k for k in _open_keys(bk, legs, reasons) if k not in keys[r.underlying]]
    snapshots = {}
    if connected and keys:
        await release_connection(db)  # D-36 (c): the feed holds below wait; the session re-checks out afterwards
        for underlying, ids in keys.items():
            if ids or any(len(bk.exit_prices) < len(lg) for r, bk, lg, _ in built if r.underlying == underlying):
                snapshots[underlying] = await _snapshot(ctx, feed, underlying, ids)  # type: ignore[arg-type]
    out = []
    checked = check_threshold(threshold)
    for r, bk, legs, reasons in built:
        exits = bk.exit_prices
        if len(exits) == len(legs):
            view = paper.tracking_view(None, legs, checked, reasons, exits)
        elif connected:
            view = paper.tracking_view(snapshots[r.underlying], legs, checked, reasons, exits)
        else:
            view = None
        figures = _figures(bk, legs, view, reasons, r.underlying, rates)
        out.append({"strategy_id": bk.strategy_id, "name": sf.shown_name(r.name), "underlying": r.underlying,
                    "started_at": bk.started_at} | figures | _texts(figures))
    return TrackingListOut.model_validate({"strategies": out, "answered_at": now()})
