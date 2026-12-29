"""POST /api/strategies/{id}/adjustment-approaches (REQ-155 AC-2..AC-8, ADR-214; goal contract GC-ADJ1 "API").

One request answers the Before (the current legs' whole-trade figures) and every approach of a tracked iron condor:
the exact trades, the After legs, the closed legs, the whole-trade After from the one engine
(``whole_trade.whole_trade_after``: booked P&L in; adjustment, paid and open-exit charges as their own lines),
POP under the held switch ``probability_of_profit`` (never a second switch), Zerodha's basket margin for the After legs
with its state, the spot with its source and time, and a refusal (naming the leg) per approach that cannot be built.
The browser computes nothing. Suggest-only (ADR-003): nothing here places, changes or cancels an order.

Answer states of every outside source (standing item d):
- spot: feed / REST index quote / last close / none (``resolve_spot``); none -> no After at all, each source's reason.
- margin: CHECKED -> value + time; any other state (failed, timed out, not signed in, busy, no basket) -> "Margin not
  available" with Zerodha's reason; empty (CHECKED without a figure) -> not available, never 0; a margin read that
  raises for one approach -> that approach alone says not available.
- booked P&L: stated -> in every figure; could not be read -> no whole-trade figure, the reason shown, never 0.
- charge rates: stated -> three lines; unreadable or not computable -> charges not available, the gross figures still
  shown, the after-charges figures withheld.
- chain row: per ``ofo.adjustment.approaches`` (refusal naming the leg, or a low-OI warning).

Seams (FastAPI dependencies; tests and scenario mode override them): the tracked-strategy reader, the market reader
(chain rows, POP inputs, feed and last-close spot readings), the REST index spot reader, the per-approach margin and the
held-switch environment (``held_switches``' own ``environ`` seam).
"""
from __future__ import annotations

import asyncio
import dataclasses
import datetime
import functools
import logging
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from ofo.adjustment import liquidity, what_changes
from ofo.adjustment.approaches import (
    APPROACH_IDS,
    NO_CHANGE,
    ROLL_ENTRY_DISTANCE,
    ROLL_MARKET_PERCENT,
    AlertLines,
    ApproachLegs,
    ChainRow,
    Config,
    ExitInputs,
    Position,
    PositionLeg,
    RollBasis,
    build_approach,
    is_no_change,
    kind_of_expiry,
    side_variants,
    split_variant,
)
from ofo.adjustment.compare import POP_TEXT, Column, Context, MarginRead, compare
from ofo.adjustment.compare_cost_rows import breakdown_lines, warn_threshold
from ofo.adjustment.offered import EXIT_REDUCE, limit_filter, limit_notice
from ofo.adjustment.preferences import Preferences
from ofo.charges import ChargeRates
from ofo.charges.calculator import ChargeOrder
from ofo.charges.round_trip import charge_segment
from ofo.engine import adjust_money
from ofo.engine.black_scholes import Greeks
from ofo.engine.extremes_charges import review_charge_lines
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.metrics import UNLIMITED, MultiExpiryError
from ofo.engine.pop import Why
from ofo.engine.strategy import Strategy
from ofo.engine.whole_trade import (
    FarLegNoIV,
    NearExpiryAfter,
    WholeTradeAfter,
    WholeTradeFigures,
    near_expiry_after,
    whole_trade_after,
)
from ofo.errors import UserFacingError, render
from ofo.errors.explanations import EXPLANATIONS, approach_about_id, approach_name_id, render_explanation
from ofo.marketdata.spot_source import SourceReading, SpotAnswer, feed_reading
from ofo.money import to_paise
from ofo.outcome.service import MARGIN_CHECKED, Margin
from ofo.timeutil import IST
from pydantic import BaseModel, ConfigDict, Field

from ofo_app import held_switches
from ofo_app.api_models import AdjustApproachesOut
from ofo_app.config import app_env
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.outcome_margin import OutcomeMargin, PlannedOrderIn, RequestFunds, margin_answer
from ofo_app.routes.adjustment_preferences import UserPreferences, UserValuesIn
from ofo_app.routes.outcome import (
    MarketContext,
    get_margin_source,
    get_market_context,
    index_spot_of,
    load_charge_rates,
)
from ofo_app.strategy_refused import StrategyRefused

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
_DEV_TIMING = frozenset({"development", "test"})


# ---- inputs the seams hand over ----------------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Tracked:
    """A tracked strategy as the builder needs it. ``booked`` None = the book could not be read (never 0);
    ``paid_charges`` None = the charges already paid could not be priced."""

    position: Position
    booked: Decimal | None
    paid_charges: Decimal | None
    adjustments_used: int | None = None  # None: the count could not be read (the compare shows "-" with the reason)
    #: ADR-258 / ADR-358: the baskets after the entry, part exits included whatever the owner counts: the rule
    #: memory's starting point. None: as ``adjustments_used``
    basket_count: int | None = None
    warn_again: bool = False  # ADR-358 adjustments.true_after_adjustment = "Warn again"
    #: GC-IC1 6a (S-12, ADR-240 (3)): when the strategy was entered (its first stored order); None = not known
    entered_at: datetime.datetime | None = None
    #: ADR-276: the strategy is a real (broker) book: the app reads no charges paid on it, so ``paid_charges`` is None
    real_book: bool = False
    #: the charges already paid, exact (``paper_charges(...).total``); ``paid_charges`` is it rounded up; None = unknown
    paid_exact: Decimal | None = None
    #: D-04 (ADR-318 (4)): the shape AT ENTRY = the first batch of paper orders (same ``placed_at`` as the first order),
    #: netted like ``position``; None = not readable / a real book, so the current shape stands. It picks the playbook.
    entry_position: Position | None = None
    #: ADR-330 (1): the stop base the two stop amounts are read from (``settings_in_force.StopBase``); None = not
    #: worked out (no entry orders, unreadable, a real book without kinds): both stop lines say "not checked"
    stop_base: Any = None
    #: the same figures worked out NOW from the entry orders only (source "entry"): what a plan save or edit stores
    entry_stop_base: Any = None
    #: #126 (ADR-058): an open leg's contract is no longer live (delisted, retired, its token reassigned), so a quote
    #: matched to it by type, strike and expiry is not its price: the worker and the check treat prices as absent
    contract_gone: bool = False
    #: ADR-362 (proposed): open legs that expired and wait for their settlement price. They are NOT in ``position`` (the
    #: legs still trading) and ``booked`` is then None: the whole trade's money is not known until they settle. Empty
    #: when none waits, and when every open leg has expired (``position`` then holds them, ``contract_gone`` is True)
    expired_waiting: tuple[PositionLeg, ...] = ()


@dataclasses.dataclass(frozen=True)
class MarketInputs:
    """The chain of the position's expiry, POP's inputs (None -> the named reason) and the spot readings."""

    chain: tuple[ChainRow, ...]
    instrument_ids: Mapping[str, str]  # tradingsymbol -> instrument id (the margin basket's key)
    forward: Decimal | None
    years: Decimal | None
    vol: Decimal | None
    feed: SourceReading | None
    last_close: SourceReading | None
    now: datetime.datetime
    expiry_kind: str | None = None  # weekly / monthly from the listed expiries (None: keep the tracked value)
    #: trading symbol -> per-unit UNROUNDED engine Greeks (``chain_values.chain_model``); a symbol absent -> "-" in
    #: the compare
    leg_greeks: Mapping[str, Greeks] = dataclasses.field(default_factory=dict)
    #: GC-IC1 1b carry check: the expiry's forward object (``parity_forward``; None = refused) and each own leg's
    #: engine IV by trading symbol (absent = no IV), so ``adjustment_check.carry_model`` builds the gated model
    forward_model: Any = None
    leg_ivs: Mapping[str, Decimal] = dataclasses.field(default_factory=dict)
    #: GC-IC1 5b (T-13): the index's day open (``ofo.marketdata.day_open.DayOpen``), read in the SAME read as the index
    #: quote on both paths; None = not read (``state_of`` treats it as no day open)
    day_open: Any = None
    #: GC-IC1 round 5: expiry -> ``adjustment_readers.ReachModel`` from the same frozen read (the position's expiry and
    #: the next); used ONLY to choose the strikes the one second pass holds, never a price. Empty = no model
    reach: Mapping[datetime.date, Any] = dataclasses.field(default_factory=dict)
    #: the ADMIN layer of ``other.carry_gap_percent`` (REQ-167 AC-4), read from the settings at run time; None = not
    #: read. Never the value in force: ``adjustment_check.state_of`` resolves the strategy's gap from it (ADR-245,
    #: plan, else the user's own, else this), so no caller can skip the resolution
    carry_gap_pct: Decimal | None = None
    #: ``other.situation_net_delta_per_lot`` / ``other.situation_big_win_percent`` in force (REQ-167 AC-4); None = not
    #: read: S-02 / S-12 answer not checked with a named reason (never a typed stand-in)
    s02_delta_per_lot: Decimal | None = None
    s12_percent: Decimal | None = None
    #: the index quote the feed reading was built from and whether the feed was live (``feed_is_live``): carried so the
    #: reading is re-derived at the instant the spot is judged (``feed_at``); None = ``feed`` was given as it stands
    feed_quote: Any = None
    feed_live: bool = False
    #: ADR-272: the oldest own-leg price time and whether the prices are stale (unknown = stale); the default is a
    #: stated (scenario) market, which is live
    prices_at: datetime.datetime | None = None
    prices_stale: bool = False
    #: ADR-280: the market-wide inputs (``regime_inputs.RegimeInputs``: margin, VIX, VIX percentile, ADX); None = not
    #: read, so the triggers that read them answer not checked
    regime: Any = None
    #: D-12 (ADR-320 (1)): on the position's expiry day, trading symbol -> the engine's per-unit Decay left today
    #: (``unit_decay_left_today``, the chain model's own figure); None on any other day
    leg_decay_left: Mapping[str, Decimal] | None = None
    #: ADR-349: the lot size of the index future the delta-neutral figure counts in (the first listed future expiring on
    #: or after the position's nearest expiry); None = none listed
    future_lot: int | None = None
    #: ADR-360: expiry -> weekly / monthly ("" = not known) of every expiry this read covers (each leg's and the next
    #: listed one), so a sold leg reads its OWN numbers; empty = only ``expiry_kind`` is stated, for every expiry
    expiry_kinds: Mapping[datetime.date, str] = dataclasses.field(default_factory=dict)

    def feed_at(self, judged: datetime.datetime) -> SourceReading | None:
        """The feed reading as of ``judged``: a LIVE quote is stamped at the judging instant (``feed_reading``'s one
        rule), not at the request start, so a slow request does not age a healthy feed past its stale window. A stale
        or disconnected feed keeps its own last change (judged by its age). No raw quote carried: ``feed`` as it is."""
        if self.feed_quote is None:
            return self.feed
        return feed_reading(self.feed_quote, judged, feed_live=self.feed_live)


TrackedReader = Callable[[int, ChargeRates | None], Awaitable[Tracked | None]]
MarketReader = Callable[[Tracked, MarketContext | None], Awaitable[MarketInputs]]
#: the ONE second pass (GC-IC1 round 3): the market again with the given instrument ids held too; None: nothing held
MoreMarketReader = Callable[[Tracked, MarketContext | None, list[str]], Awaitable[MarketInputs | None]]
RestSpotReader = Callable[[str], Awaitable[SourceReading]]
ApproachMargin = Callable[[list[PlannedOrderIn]], Awaitable[Margin]]
#: strategy id, position, spot -> the guards of the strategy's playbook (None: no playbook, so no limits)
#: ``GUARDS_UNREADABLE`` (adjustment_readers): the playbook could not be read, so the reply says no limit was applied
GuardsReader = Callable[[int, Tracked, Decimal | None, list | None], Awaitable[Any]]


def get_tracked_reader(db: Annotated[Any, Depends(get_db)] = None) -> TrackedReader:
    """The paper book reader (``adjustment_readers.read_tracked``) on the request's own session: a request uses ONE
    database connection (#682). Called outside a request (no session) it opens its own; tests override it."""
    from ofo_app.adjustment_readers import read_tracked  # noqa: PLC0415 - it imports this module's dataclasses
    return read_tracked if db is None else functools.partial(read_tracked, db=db)


#: ADR-243: strategy id -> (its plan's settings layer, its entry facts), each possibly ``layers.Unreadable``
RollInputsReader = Callable[[int], Awaitable[tuple[Any, Any]]]


def get_roll_inputs_reader(db: Annotated[Any, Depends(get_db)] = None) -> RollInputsReader:
    """The strategy's roll-basis inputs (``adjustment_readers.read_roll_inputs``) on the request's own session (#682),
    looked up at call time; tests override it."""
    from ofo_app import adjustment_readers  # noqa: PLC0415 - it imports this module's dataclasses
    reader = adjustment_readers.read_roll_inputs
    return reader if db is None else functools.partial(reader, db=db)


def get_guards_reader(db: Annotated[Any, Depends(get_db)] = None) -> GuardsReader:
    """The playbook guards of the strategy (``adjustment_readers.read_guards``) on the request's own session (#682);
    tests override it (ADR-230 (1))."""
    from ofo_app.adjustment_readers import read_guards  # noqa: PLC0415 - as above
    return read_guards if db is None else functools.partial(read_guards, db=db)


def _before_max_profit(before: Any) -> Decimal | None:
    """The engine's max profit of the current legs (ADR-008); None when unlimited or not priced."""
    top = getattr(getattr(before.after, "after_charges", None), "max_profit", None)
    return top if isinstance(top, Decimal) else None


def liquidity_inputs(guards: Mapping[str, Any] | None,
                     before: Any) -> tuple[liquidity.Limits | None, Decimal | None]:
    """The two liquidity inputs of ``priced_approach`` from the playbook guards and the Before (ADR-230 (1)): the
    Compare route and the playbook check's T-19 both call this. No guards (no playbook, or unreadable) -> no limits; max
    profit unlimited or not priced -> None."""
    limits = None if guards is None else liquidity.limits_from_guards(guards)
    return limits, _before_max_profit(before)


def strike_flags(built: ApproachLegs | None, position: Position, chain: Sequence[ChainRow],
                 limits: liquidity.Limits | None) -> list[Any]:
    """ADR-230 (1): the liquidity flags (catalogue texts) of the strikes ``built`` would open, from the same limits the
    Compare used (``liquidity.evaluate_rows``); the strikes stay visible. No limits or nothing new -> no flag."""
    if limits is None or built is None or built.refusal_message is not None:
        return []
    before = {(x.type, x.strike, x.expiry, x.side) for x in position.legs}
    by_key = {(r.expiry, r.type, r.strike): r for r in chain}
    rows = [by_key[k] for x in built.after if (x.type, x.strike, x.expiry, x.side) not in before
            if (k := (x.expiry, x.type, x.strike)) in by_key]
    found = {f for state in liquidity.evaluate_rows(limits, rows).values() for f in state.flags}
    return [render_explanation(f) for f in (liquidity.FLAG_BELOW, liquidity.FLAG_OI_UNKNOWN) if f in found]


def plan_max(guards: Mapping[str, Any] | None) -> int | None:
    """F-93: the plan's ``guards.max_adjustments`` for the Compare's "used of max" (the same reading as the history
    page's ``_plan_max``): a whole number >= 0, else None (no guards, no key, not a whole number: "no plan maximum")."""
    mx = None if guards is None else guards.get("max_adjustments")
    return mx if type(mx) is int and mx >= 0 else None


def get_market_reader() -> MarketReader:
    """The market reader over the outcome's market context (``adjustment_readers.read_market``)."""
    from ofo_app.adjustment_readers import read_market  # noqa: PLC0415 - as above
    return read_market


def get_more_market_reader() -> MoreMarketReader:
    """The second-pass reader (``adjustment_readers.read_market_more``): the landing strikes held once more."""
    from ofo_app.adjustment_readers import read_market_more  # noqa: PLC0415 - as above
    return read_market_more


def unpriced_ids(built: Sequence[ApproachLegs | None], market: MarketInputs) -> list[str]:
    """The instrument ids the approaches could not price (GC-IC1 round 3, review finding 3): every contract a build
    listed in ``unpriced`` (no price, or a roll strike with no delta) and every After leg of a built approach with no
    engine Greeks (the Compare's after-Greeks come only from ``leg_greeks``). A contract with no instrument id cannot
    be held and is left out (its row stays unpriced, named by the builder)."""
    symbol_of = {(r.expiry, r.type, r.strike): r.tradingsymbol for r in market.chain}
    out: list[str] = []
    for b in built:
        if b is None:
            continue
        symbols = [symbol_of.get(k) for k in b.unpriced]
        if b.refusal_message is None:
            symbols += [x.tradingsymbol for x in b.after if x.tradingsymbol not in market.leg_greeks]
        out += [i for sym in symbols if sym is not None and (i := market.instrument_ids.get(sym)) is not None]
    return list(dict.fromkeys(out))


def second_pass_ids(built: Sequence[ApproachLegs | None], market: MarketInputs, position: Position,
                    cfg: Config) -> list[str]:
    """The ids the ONE second pass holds (GC-IC1 round 5, second review): ``unpriced_ids`` UNION the delta reach of
    every short (``adjustment_readers.delta_reach_ids`` over the first read's models), so a roll whose landing (or its
    wing's) lies past the first hold is caught in that one pass, not one strike per pass. Nothing unpriced -> []
    (no second pass, as before); no model or no target for the expiry kind -> the unpriced ids only."""
    extra = unpriced_ids(built, market)
    if not extra:
        return extra
    from ofo_app.adjustment_readers import delta_reach_ids  # noqa: PLC0415 - as above
    reach: list[str] = []
    for expiry, model in market.reach.items():  # ADR-360 (6): each expiry by its own weekly / monthly delta
        kind = kind_of_expiry(position.expiry_kinds, position, expiry, position.expiry_kind)
        if (target := cfg.target_short_delta.get(kind)) is not None:
            reach += delta_reach_ids(market.chain, market.instrument_ids, position, {expiry: model}, target)
    return list(dict.fromkeys(extra + reach))


def get_rest_spot_reader() -> RestSpotReader:
    """The REST index quote (``adjustment_readers.read_rest_spot``; scenario mode answers through the same client)."""
    from ofo_app.adjustment_readers import read_rest_spot  # noqa: PLC0415 - as above
    return read_rest_spot


def get_approach_margin(ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                        source: Annotated[OutcomeMargin | None, Depends(get_margin_source)]) -> ApproachMargin:
    """Zerodha's basket margin for one approach's After legs, through the outcome's own margin path (ADR-099).
    Each call makes a NEW ``RequestFunds``: call it once per unit of work (FastAPI does, per request; the background
    worker, per margin read via ``background.worker_margin_of``), never once for a long-lived caller."""
    funds = RequestFunds()  # D-36 (a): this request's one available-funds read, shared by all its basket reads

    async def read(legs: list[PlannedOrderIn]) -> Margin:
        return await margin_answer(source, ctx, legs, funds)
    read.funds = funds
    return read


def get_held_environ() -> Mapping[str, str] | None:
    """``held_switches``' own seam: None reads the process environment."""
    return None


# ---- request / reply ----------------------------------------------------------------------------------------------

class ApproachesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approaches: list[str] | None = Field(default=None, max_length=32)
    view: str = Field(default="at_expiry", pattern=r"^(at_expiry|estimated_now)$")


def _money(value: Decimal | object) -> str:
    return "UNLIMITED" if value is UNLIMITED else value  # type: ignore[return-value]  # Money serializes as text


def _rupees(value: Decimal | object) -> Any:
    """A rupee figure at the reply boundary: rounded once, as the trade page does (UNLIMITED stays)."""
    return "UNLIMITED" if value is UNLIMITED else to_paise(value)  # type: ignore[arg-type]


def _figures(f: WholeTradeFigures) -> dict:
    return {"max_profit": _rupees(f.max_profit), "max_loss": _rupees(f.max_loss),
            "breakevens": [_money(b) for b in f.breakevens],
            "loss_regions": [[None if x is None else _money(x) for x in r[:2]] for r in f.loss_regions]}


_POP_TEXT = POP_TEXT


def pop_block(after: WholeTradeAfter, pop_on: bool, charges_known: bool) -> dict:
    """The held switch first: OFF -> "-" with the held reason, never a figure (ADR-156 / ADR-165). Unknown charges ->
    "-" with the charges-unknown reason: a POP computed with 0 charges is not an after-charges figure."""
    if not pop_on:
        return {"value": None, "not_available": True, "reason": render_explanation("adjust_pop_held")}
    if not charges_known:
        return {"value": None, "not_available": True, "reason": render_explanation("adjust_charges_unknown")}
    if after.pop is None:
        why = after.pop_unavailable or Why.NO_VOLATILITY
        return {"value": None, "not_available": True, "reason": render_explanation(_POP_TEXT[why])}
    return {"value": _money(after.pop), "not_available": False, "reason": None}


def margin_block(margin: Margin | None) -> dict:
    """CHECKED with a figure -> stated; Zerodha stating no figure (CHECKED without one, or an EMPTY reply) -> empty,
    worded as the outcome page words it (never 0); anything else, an ambiguous reply included -> not available."""
    empty = {"state": "empty", "value": None, "at": None,
             "reason": render_explanation("adjust_margin_not_available",
                                          reason=render_explanation("outcome_margin_empty"))}
    if margin is None:
        return {"state": "failed", "value": None, "at": None,
                "reason": render_explanation("adjust_margin_not_available",
                                             reason=render_explanation("outcome_margin_unreadable"))}
    if margin.state == MARGIN_CHECKED:
        if margin.broker_needed is None or margin.checked_at is None:
            return empty
        return {"state": "stated", "value": _money(margin.needed if margin.needed is not None
                                                     else margin.broker_needed),
                "at": margin.checked_at, "reason": None}
    if margin.empty:  # Zerodha answered in full and stated no figure: the outcome page's own words, never 0
        return {**empty, "reason": render_explanation("adjust_margin_not_available", reason=margin.reason)}
    return {"state": margin.state.lower(), "value": None, "at": None,
            "reason": render_explanation("adjust_margin_not_available", reason=margin.reason)}


def _spot_why(source: str, code: str) -> Any:
    """One source's reason code in plain words: the source-specific sentence when the catalogue has one."""
    specific = f"adjust_spot_why_{source}_{code}"
    general = f"adjust_spot_why_{code}"
    # A code the catalogue has no words for reads "reason not given", never the code itself.
    return render_explanation(specific if specific in EXPLANATIONS
                              else general if general in EXPLANATIONS else "adjust_spot_why_unknown")


def _spot_block(answer: SpotAnswer) -> dict:
    reasons = [{"source": s, "reason": r, "reason_text": _spot_why(s, r)} for s, r in answer.reasons]
    if not answer.available:
        why = {r["source"]: r["reason_text"] for r in reasons}
        absent = render_explanation("adjust_spot_why_absent")
        text = render_explanation("adjust_spot_not_available", feed=why.get("feed", absent),
                                  rest=why.get("rest_quote", absent), close=why.get("last_close", absent))
        return {"value": None, "source": None, "source_text": None, "at": None, "reasons": reasons, "text": text}
    return {"value": _money(answer.value), "source": answer.source,
            "source_text": render_explanation(f"adjust_spot_from_{answer.source}"), "at": answer.at,
            "reasons": reasons, "text": None}


# ---- pricing (engine time) ----------------------------------------------------------------------------------------

def strategy_of(legs: Sequence[PositionLeg]) -> Strategy:
    return Strategy(tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.units, x.entry,
                              exact_entry=True) for x in legs))


def _closed_booked(built: ApproachLegs) -> Decimal:
    """The booked P&L of the legs this approach closes, at the planned exit: the engine's figure (ADR-008)."""
    return adjust_money.closed_booked((c.side, c.entry, c.exit, c.quantity) for c in built.closed)


@dataclasses.dataclass(frozen=True)
class Priced:
    after: WholeTradeAfter | None
    charges_known: bool
    reason: Any = None  # an ExplanationText when no whole-trade figure is given
    #: the approach's own charges when the After spans two expiries (A-04, ADR-239 (2)): the Compare's cost needs
    #: only the trades; None otherwise or when charges are unknown
    adjustment_charges: Decimal | None = None
    #: C12 (REQ-148): the After valued at the nearer expiry when its legs span two expiries; None otherwise or when a
    #: later leg cannot be valued (``reason`` then says why)
    near: NearExpiryAfter | None = None


def price_after(legs: Sequence[PositionLeg], position: Position, booked: Decimal | None, paid: Decimal | None,  # noqa: PLR0913
                own_orders: Sequence[ChargeOrder], rates: ChargeRates | None, market: MarketInputs,
                paid_exact: Decimal | None = None) -> Priced:
    """The whole-trade After of ``legs`` (``booked`` already includes the legs this approach
    closes). With ``paid_exact`` the three charge lines add up to the exact total rounded UP ONCE (F-35), the figure
    the trade page shows: the exit line takes the rounding remainder, so Max profit / Max loss agree to the paisa
    (GC-ICFIX issue 3)."""
    if booked is None:
        return Priced(None, False, render_explanation("adjust_booked_unknown"))
    segment = charge_segment(position.underlying)
    known = rates is not None and paid is not None
    adjustment = exits = Decimal(0)
    if known:
        try:
            # D-14: the cost to close is priced at each leg's LIVE price (the chain's LTP), as the trade page's
            # max_after_charges and Total after price it; a leg the chain does not quote (a new leg of the approach)
            # closes at its entry, which is the quote it is entered at now
            now = {r.tradingsymbol: r.ltp for r in market.chain if r.ltp is not None}
            closing = [ChargeOrder(segment, "SELL" if x.side == "BUY" else "BUY", x.units,
                                   now.get(x.tradingsymbol, x.entry)) for x in legs]
            adjustment, exits = review_charge_lines(paid, paid_exact, own_orders, closing, rates)  # type: ignore[arg-type]
        except ValueError:
            known = False
    try:
        open_legs = strategy_of(legs) if legs else None  # None: every leg exited (A-31)
        after = whole_trade_after(open_legs, booked_pnl=booked,
                                  paid_charges=paid if known else Decimal(0),  # type: ignore[arg-type]
                                  adjustment_charges=adjustment if known else Decimal(0),
                                  open_exit_charges=exits if known else Decimal(0),
                                  forward=market.forward, years=market.years, vol=market.vol)
    except MultiExpiryError:
        near, why = _near_after(legs, position, booked, paid, adjustment, exits, known, market)
        return Priced(None, known, why, adjustment if known else None, near)
    return Priced(after, known)


def _near_after(legs: Sequence[PositionLeg], position: Position, booked: Decimal, paid: Decimal | None,  # noqa: PLR0913
                adjustment: Decimal, exits: Decimal, known: bool,
                market: MarketInputs) -> tuple[NearExpiryAfter | None, Any]:
    """C12 (REQ-148): the two-expiry After valued at the nearer expiry close (``whole_trade.near_expiry_after``) with
    the catalogue's at-expiry reason (no single maximum, ADR-143), or None with why: a later leg with no current price,
    no IV, or no rate to value it with."""
    near = min(x.expiry for x in legs)
    rows = {r.tradingsymbol: r for r in market.chain}
    for x in legs:
        if x.expiry > near and (rows.get(x.tradingsymbol) is None or rows[x.tradingsymbol].ltp is None):
            return None, render_explanation("adjust_cmp_no_price", leg=x.tradingsymbol)
    rate = getattr(market.forward_model, "rate", None)  # the read's one rate (ExpiryForward.rate); None: not read
    if rate is None:
        return None, render_explanation("adjust_cmp_near_no_rate")
    zero = Decimal(0)
    try:
        after = near_expiry_after(strategy_of(legs), booked_pnl=booked,
                                  paid_charges=paid if known else zero,  # type: ignore[arg-type]
                                  adjustment_charges=adjustment if known else zero,
                                  open_exit_charges=exits if known else zero, rate=rate,
                                  ivs=tuple(market.leg_ivs.get(x.tradingsymbol) for x in legs))
    except FarLegNoIV as e:
        return None, render_explanation("adjust_cmp_near_no_iv", leg=legs[e.index].tradingsymbol)
    return after, render_explanation("adjust_needs_one_expiry")


def as_of_market(tracked: Tracked, market: MarketInputs) -> Tracked:
    """The position as the approach builder reads it: the market day and the listed expiry kind (the approaches
    route and the playbook check's T-19 both build from this)."""
    return dataclasses.replace(tracked, position=dataclasses.replace(
        tracked.position, today=market.now.astimezone(IST).date(),
        expiry_kind=market.expiry_kind or tracked.position.expiry_kind, booked=tracked.booked,  # ADR-238 (6)
        expiry_kinds=market.expiry_kinds))  # ADR-360 (6): a leg placed on another expiry reads that expiry's kind


def with_basis(config: Config, roll_basis: RollBasis) -> Config:
    """The approach config with the strategy's roll basis in force (ADR-243). ``roll_basis`` is required: a None
    (not resolved) is refused here, so no production path can build a roll on an unresolved basis."""
    if not isinstance(roll_basis, RollBasis):
        raise TypeError("roll_basis must be the resolved RollBasis of the strategy (adjustment_check.roll_basis_of)")
    return dataclasses.replace(config, roll_basis=roll_basis)


def priced_approach(a: str, tracked: Tracked, market: MarketInputs, spot: Decimal,  # noqa: PLR0913 - the preferences value is a required parameter (GC-SET)
                    rates: ChargeRates | None, config: Config, *, roll_basis: RollBasis,
                    alerts: Mapping[datetime.date, AlertLines],
                    limits: liquidity.Limits | None = None, max_profit: Decimal | None = None,
                    exits: ExitInputs | None = None) -> tuple[ApproachLegs | None, Priced | None]:
    """One approach as the approaches route and the Compare build and price it (the ONE build path; the playbook
    check's T-19 reads it too, ADR-221): an unknown id -> (None, None); refused -> (built, None); else the built legs
    and the whole-trade After of its legs, with this approach's own charges. ``limits`` / ``max_profit``: the
    playbook's liquidity limits and the Before's max profit (ADR-230 (1)); None: not applied. ``exits``: A-27's and
    A-35's playbook inputs (``adjustment_check.exit_inputs_of``, ADR-238); None: both refused with the reason.
    ``roll_basis`` (ADR-243, REQUIRED, no default): the strategy's basis in force (``adjustment_check.roll_basis_of``),
    so the Compare and the adjustment check build every roll on the same basis; it replaces ``config.roll_basis``."""
    if split_variant(a)[0] not in APPROACH_IDS:
        return None, None
    position = tracked.position
    config = dataclasses.replace(with_basis(config, roll_basis), alerts=alerts)
    built = build_approach(position, market.chain, spot, a, config, None, limits, max_profit, exits)
    if built.refusal is not None:
        return built, None
    booked = None if tracked.booked is None else tracked.booked + _closed_booked(built)
    priced = price_after(built.after, position, booked, tracked.paid_charges,
                         _trade_orders(built, position.underlying), rates, market, tracked.paid_exact)
    refused = take_profit_after_charges_refusal(built, priced)
    if refused is not None:  # ADR-326 (1): the ONE place the after-charges test is made; every route reads this path
        return dataclasses.replace(built, trades=(), after=(), closed=(), warnings=(), warning_messages=(),
                                   whole_before_charges=None, refusal=refused.what_happened,
                                   refusal_message=refused), None
    return built, priced


def take_profit_after_charges_refusal(built: ApproachLegs, priced: Priced) -> UserFacingError | None:
    """ADR-326 (1) (D-25): an offerable Take profit (A-24, A-25: ``whole_before_charges`` is set) is refused when the
    whole trade closed at the planned prices is not in profit AFTER charges (the engine's ``after_charges`` and
    ``in_profit``; the before-charges test already passed in the builder). Charges not priced (no rates, no paid
    charges, no whole-trade figure) -> refused with its own reason (fail closed). Any other approach: None."""
    if built.whole_before_charges is None:
        return None
    if not priced.charges_known:
        return render("adjust_take_profit_charges_unknown")
    if priced.after is None:  # charges known, but the legs left span two expiries: no whole-trade figure (fail closed)
        return render("adjust_take_profit_two_expiries")
    after = adjust_money.after_charges(built.whole_before_charges, priced.after.total_charges)
    if not adjust_money.in_profit(after):
        return render("adjust_take_profit_not_in_profit_after_charges", after=_rupees(after))
    return None


def _after_block(priced: Priced, pop_on: bool) -> dict:
    if priced.after is None:
        return {"after": None, "charges": None, "pop": None, "after_reason": priced.reason}
    a = priced.after
    charges = ({"this_adjustment": _rupees(a.adjustment_charges), "paid_so_far": _rupees(a.paid_charges),
                "open_exit": _rupees(a.open_exit_charges), "not_available": None} if priced.charges_known else
               {"this_adjustment": None, "paid_so_far": None, "open_exit": None,
                "not_available": render_explanation("adjust_charges_unknown")})
    return {"after": {"gross": _figures(a.gross), "after_charges": _figures(a.after_charges)
                      if priced.charges_known else None, "booked_pnl": _rupees(a.booked_pnl)},
            "charges": charges, "pop": pop_block(a, pop_on, priced.charges_known), "after_reason": None}


def _trade_orders(built: ApproachLegs, underlying: str) -> list[ChargeOrder]:
    segment = charge_segment(underlying)
    return [ChargeOrder(segment, t.action, t.quantity, t.price) for t in built.trades]


def _leg_out(x: Any) -> dict:
    """A trade, a closed leg or a leg after, as the reply carries it (a leg's lot size stays on the server: the reply
    names the contract and its lots)."""
    return {k: v for k, v in dataclasses.asdict(x).items() if k != "lot"}


def _funds_first(margin_of: ApproachMargin, built_list: Sequence[tuple[str, ApproachLegs | None]]) -> None:
    """With MORE THAN ONE basket to read, the funds are read first, so a failed read sends none of them (a seam without
    ``funds``: nothing). One basket alone runs together with the funds, inside the browser's limit (issue 807). The
    baskets: each built approach with legs left open, and the current legs' when "No change" is not one of them."""
    built = [b for _a, b in built_list if b is not None and b.refusal_message is None]
    baskets = sum(1 for b in built if b.after) + (not any(is_no_change(b) for b in built))
    if baskets > 1 and (funds := getattr(margin_of, "funds", None)) is not None:
        funds.first = True


# ---- route --------------------------------------------------------------------------------------------------------

@router.post("/api/strategies/{strategy_id}/adjustment-approaches", response_model=AdjustApproachesOut)
async def adjustment_approaches(  # noqa: PLR0913, PLR0915 - FastAPI dependencies, one per input; one second pass
        strategy_id: int, body: ApproachesIn,
        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
        market_reader: Annotated[MarketReader, Depends(get_market_reader)],
        rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
        margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
        held_environ: Annotated[Mapping[str, str] | None, Depends(get_held_environ)],
        guards_of: Annotated[GuardsReader, Depends(get_guards_reader)],
        prefs: UserPreferences,
        more_reader: Annotated[MoreMarketReader, Depends(get_more_market_reader)],
        user_values: UserValuesIn,
        roll_inputs: Annotated[RollInputsReader, Depends(get_roll_inputs_reader)],
        db: Annotated[Any, Depends(get_db)]) -> AdjustApproachesOut:
    started = time.perf_counter()
    from ofo_app import adjustment_check as check  # noqa: PLC0415 - it imports this module's dataclasses
    from ofo_app.adjustment_readers import TrackedUnreadable  # noqa: PLC0415 - as above
    try:
        tracked = await tracked_reader(strategy_id, rates if isinstance(rates, ChargeRates) else None)
    except TrackedUnreadable as exc:  # the strategy is this user's but its legs cannot be read: named, not guessed
        log.warning("adjustment approaches: strategy %s unreadable: %s", strategy_id, exc)
        raise StrategyRefused("user_input_request_not_available", Failure.CONFLICT) from None
    if tracked is None:  # not this user's, or no such strategy: nothing priced (attack 1)
        raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
    _refuse_gone_contract(tracked)
    rates = rates if isinstance(rates, ChargeRates) else None
    # ADR-243: the roll basis in force for THIS strategy (plan, else the user's own, else the admin default) with its
    # stored entry facts; every roll below is built on it and names it (step_basis / step_value / basis_source)
    plan_layer, facts = await roll_inputs(strategy_id)
    basis = check.basis_in_force(user_values, plan_layer, facts)  # the same resolution as the adjustment check
    cfg = with_basis(prefs.approach, basis)
    await release_connection(db)  # D-36 (c): market and REST reads wait on the broker
    market = await market_reader(tracked, ctx)
    tracked = as_of_market(tracked, market)
    spot = await index_spot_of(market, rest_reader, tracked.position.underlying, ctx)
    pop_on = held_switches.held_on(held_switches.PROBABILITY_OF_PROFIT, held_environ)
    asked = list(dict.fromkeys(body.approaches)) if body.approaches is not None else list(APPROACH_IDS)
    reply: dict[str, Any] = {"strategy_id": strategy_id, "view": body.view, "spot": _spot_block(spot),
                             "pop_switch_on": pop_on}
    position = tracked.position
    engine = 0.0
    limits: liquidity.Limits | None = None
    max_profit: Decimal | None = None
    exits: ExitInputs | None = None
    if not spot.available:  # AC-5: no After at all
        reply |= {"before": None, "approaches": []}
        built_list: list[tuple[str, ApproachLegs | None]] = []
    else:
        t0 = time.perf_counter()
        # D-04 (ADR-318 (4)): the playbook is found by check.entry_type, the one function the server's limit uses
        # (shape at entry, else the current shape), with no spot at all, so offered == accepted
        guards = await guards_of(strategy_id, tracked, None, check.listed_of(ctx))
        guards = _guards_or_reason(guards, reply)
        # goal contract decision 14 / catalogue S-11: at the plan maximum only exit and reduce approaches are offered,
        # through THE filter the check's T-19 pick uses (offered.limit_filter), never a second copy
        asked = list(limit_filter(asked, guards, tracked.adjustments_used))
        reply["limit"] = limit_notice(guards, tracked.adjustments_used)  # ADR-297: the sentence
        mode = check.expiry_mode_of(user_values)  # ADR-358 C5
        exits = check.exit_inputs_of(guards, position, market.now, mode,  # ADR-238: the same playbook read
                                     kinds=market.expiry_kinds,
                                     missed_quiet=check.missed_exit_quiet(user_values, plan_layer))

        # ADR-331 (5): what a roll must clear, on the market it is built on
        alerts_of = functools.partial(check.alert_lines_of, getattr(guards, "body", None), position, config=cfg,
                                      mode=mode)

        # ADR-361 (6): both sides equally near -> a one-side approach is built for each side, never for one by default
        asked = list(dict.fromkeys(v for a in asked for v in side_variants(position, spot.value, a, exits)))

        def price_all(m: MarketInputs) -> tuple[Priced, liquidity.Limits | None, Decimal | None, list]:
            b = price_after(position.legs, position, tracked.booked, tracked.paid_charges, (), rates, m,
                            tracked.paid_exact)
            lim, mp = liquidity_inputs(guards, b)  # no playbook, no limits
            return b, lim, mp, [(a, priced_approach(a, tracked, m, spot.value, rates,  # type: ignore[arg-type]
                                                    cfg, roll_basis=basis, limits=lim, max_profit=mp,
                                                    alerts=alerts_of(market=m),
                                                    exits=exits))
                                for a in asked]
        before, limits, max_profit, answers = price_all(market)
        # GC-IC1 round 3: the landing strikes nobody held are held ONCE more and everything is built again; never a
        # third read, whatever is still unpriced after it (bounded: at most one more LEG_WAIT_S)
        extra = second_pass_ids([b for _, (b, _) in answers], market, position, cfg)
        if extra:
            await release_connection(db)  # D-36 (c): the second market read waits on the broker too
        more = await more_reader(tracked, ctx, extra) if extra else None
        if more is not None:
            market = more
            before, limits, max_profit, answers = price_all(market)
        reply["before"] = _after_block(before, pop_on)
        built_list = [(a, built) for a, (built, _) in answers]
        priced: dict[str, Priced] = {a: p for a, (_, p) in answers if p is not None}
        engine = time.perf_counter() - t0
        out = []
        columns: list[Column] = []
        # D-36 (c): every database read of this request is done; the request's session gives its connection back
        # BEFORE the broker is waited on (the pool is small: a held connection is a 503 for the next request)
        await release_connection(db)
        _funds_first(margin_of, built_list)
        margins = await _margins_of(built_list, margin_of, market)  # D-36 (d): the independent reads together
        for a, built in built_list:
            item = _approach_item(a, built, priced, pop_on, margins.get(a))
            _say_setting(item, built, user_values, tracked.position)
            item["liquidity_flags"] = strike_flags(built, position, market.chain, limits)
            if built is not None and built.refusal_message is None:
                columns.append(Column(built, priced[a].after, priced[a].reason, priced[a].charges_known,
                                      _margin_read(item["margin"]), priced[a].adjustment_charges, priced[a].near))
            out.append(item)
        reply["approaches"] = out
        from ofo_app import delta_neutral_reply  # noqa: PLC0415 - A-23 figures, no trade (GC-IC1 4a)
        reply["delta_neutral"] = delta_neutral_reply.block(position, market.chain, market.leg_greeks, spot.value,
                                                           market.future_lot)
        from ofo_app import adjust_current  # noqa: PLC0415 - as delta_neutral_reply
        reply["current"] = adjust_current.block(position, market, before, out)
        reply |= await _compare_reply(columns, tracked, spot.value, market, rates, pop_on, before,  # type: ignore[arg-type]
                                      margin_of, prefs, limits, guards)
        cfg = dataclasses.replace(cfg, alerts=alerts_of(market=market))  # the list below builds what the Compare builds
    _state_prices(reply, market)
    reply["available"] = _available(position, market.chain, spot.value if spot.available else None, dict(built_list),
                                    cfg, limits, max_profit, exits)
    reply["days_to_expiry"] = _days_to_expiry(position)
    reply["not_offered"] = _not_offered_by_limit(reply.get("limit"), reply["available"])
    total = time.perf_counter() - started
    log.info("adjustment approaches strategy=%s approaches=%s engine_s=%.4f total_s=%.4f",
             strategy_id, len(built_list), engine, total)
    if app_env() in _DEV_TIMING:
        reply["timing"] = {"engine_seconds": Decimal(f"{engine:.4f}"), "total_seconds": Decimal(f"{total:.4f}"),
                           "approaches": len(built_list)}
    return AdjustApproachesOut.model_validate(reply)


def _refuse_gone_contract(tracked: Tracked) -> None:
    """#126 (ADR-058): the market read prices a leg from the instrument list read at start-up, so a contract no longer
    live is still quoted there; nothing is built or priced from it. ADR-362: nor while an expired leg waits for its
    settlement price (the trade's result is not known, so no adjustment can be priced against it)."""
    if tracked.contract_gone or tracked.expired_waiting:
        raise StrategyRefused("gate_contract_not_live", Failure.CONFLICT)


def _state_prices(reply: dict[str, Any], market: MarketInputs) -> None:
    """ADR-272: the reply names its prices' age; on stale prices nothing is ranked (no leaders, no leads)."""
    reply["prices"] = _prices_block(market)
    if reply["prices"]["stale"]:
        for c in reply.get("criteria", []):
            c["leaders"] = []
        reply["leads"] = {a: {"n": 0, "m": 0} for a in reply.get("leads", {})}


def _prices_block(market: MarketInputs) -> dict[str, Any]:
    """ADR-272 / issues 79, 87, 77: how old the prices behind this reply are. Stale (the check's ``prices_fresh``, or an
    own leg without a live quote) names the age and the last-update time and blocks Prepare; an unknown or timezone-less
    time is stale with no age (fail closed). ``label`` is the "prices from hh:mm:ss" of the one frozen read."""
    at = market.prices_at
    if at is not None and (at.tzinfo is None or at.utcoffset() is None):
        at = None
    age = None if at is None else max(int((market.now - at).total_seconds() // 60), 0)
    stale = market.prices_stale
    banner = None
    if stale:
        if at is None:
            banner = render_explanation("adjust_prices_unknown_age")
        elif age:
            banner = render_explanation("adjust_prices_stale", minutes=age, time=at)
        else:  # D-39: a leg without a live quote beside seconds-old prices: never "0 min old"
            banner = render_explanation("adjust_prices_not_live_recent", time=at)
    return {"stale": stale, "as_of": at, "age_minutes": age, "banner": banner,
            "as_of_note": None if at is None else render_explanation("adjust_prices_as_of", time=at),
            "label": None if at is None else render_explanation("adjust_prices_from", time=at),
            "prepare_blocked_reason": render_explanation("adjust_prepare_wait_fresh") if stale else None,
            "checks_text": (render_explanation("adjust_checks_paused_prices", time=at) if at is not None
                            else render_explanation("adjust_checks_paused_prices_unknown")) if stale else None}


def _guards_or_reason(guards: Any, reply: dict[str, Any]) -> Mapping[str, Any] | None:
    """#624 item 1: an unreadable playbook applies no limit and the reply SAYS so (``limits_reason``); a mapping or
    None (no playbook matches: no reason) pass through."""
    from ofo_app.adjustment_readers import GUARDS_UNREADABLE  # noqa: PLC0415 - as above
    if guards is GUARDS_UNREADABLE:
        reply["limits_reason"] = render_explanation("adjust_limits_not_applied")
        return None
    return guards  # type: ignore[no-any-return]


def _available(position: Position, chain: Sequence[ChainRow], spot: Decimal | None,
               built: Mapping[str, ApproachLegs | None], config: Config, limits: liquidity.Limits | None = None,
               max_profit: Decimal | None = None, exits: ExitInputs | None = None) -> list[dict[str, Any]]:
    """REQ-046 AC-3 / REQ-045 AC-5: every generic approach with its one-line text and whether it can be built for this
    position now (else the refusal's own reason). No figure; nothing is priced here. No spot -> none can be built."""
    out: list[dict[str, Any]] = []
    for a in APPROACH_IDS:
        item: dict[str, Any] = {"id": a, "name": render_explanation(approach_name_id(a)),
                                "explanation": render_explanation(approach_about_id(a))}
        if spot is None:
            out.append(item | {"applicable": False, "reason": render_explanation("adjust_available_spot_missing")})
            continue
        each = [built.get(v) or build_approach(position, chain, spot, v, config, None, limits, max_profit, exits)
                for v in side_variants(position, spot, a, exits)]
        b = next((x for x in each if x.refusal_message is None), each[0])  # applicable when either side can be built
        out.append(item | {"applicable": b.refusal_message is None, "reason": b.refusal_message,
                           "liquidity_flags": strike_flags(b, position, chain, limits)})
    return out


def _not_offered_by_limit(limit: Mapping[str, Any] | None,
                          available: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """ADR-297 (3): at the limit each approach that applies but is not exit / reduce is listed as not offered with the
    limit reason (never silently dropped). Not in ``approaches``, so "Showing N of M" counts only what is offered."""
    if limit is None:
        return []
    reason = render_explanation("adjust_limit_reason", max=limit["max"])
    return [{"id": a["id"], "name": a["name"], "reason_id": "adjustment_limit_reached", "reason": reason}
            for a in available if a["applicable"] and a["id"] not in EXIT_REDUCE]


def _days_to_expiry(position: Position) -> int | None:
    """Whole days from the reply's market day (``position.today``) to the nearest open leg's expiry; None: no leg."""
    if not position.legs:
        return None
    return max((min(x.expiry for x in position.legs) - position.today).days, 0)


def take_profit_block(built: ApproachLegs | None, priced: Priced | None) -> dict[str, Any] | None:
    """D-25 (ADR-238 (6), ADR-294 (4)): an OFFERED Take profit (A-24, A-25) names the whole trade's result
    before charges
    (the figure its profit test used) and, beside it, the result after charges (before charges less every charge line,
    the engine's ``total_charges``). Refused, other approaches: None (charges not priced is a refusal now)."""
    if built is None or built.refusal_message is not None or built.whole_before_charges is None or priced is None \
            or priced.after is None:  # an offered take profit always has its whole-trade figure (ADR-326 (1))
        return None
    before = _rupees(built.whole_before_charges)
    after = _rupees(adjust_money.after_charges(built.whole_before_charges, priced.after.total_charges))
    return {"before_charges": before, "after_charges": after,
            "text": render_explanation("adjust_take_profit_basis", before=before, after=after)}


async def refuse_take_profit_at_loss(approach_id: str | None, strategy_id: int,  # noqa: PLR0913
                                     tracked_reader: TrackedReader, ctx: MarketContext | None,
                                     rates: ChargeRates | None, prefs: Preferences, roll_basis: RollBasis) -> None:
    """ADR-326 (1) (D-25): a basket placed as Take profit (A-24, A-25) is refused at an after-charges loss, by the SAME
    build path that offers it (``priced_approach``), so offered and accepted agree. Any other id (or none): nothing.
    Strategy not read / spot not available: refused (fail closed, nothing placed)."""
    if approach_id not in ("A-24", "A-25"):
        return
    tracked = await tracked_reader(strategy_id, rates)
    if tracked is None:
        raise StrategyRefused("user_input_request_not_available", Failure.NOT_FOUND)
    _refuse_gone_contract(tracked)
    market = await get_market_reader()(tracked, ctx)
    tracked = as_of_market(tracked, market)
    spot = await index_spot_of(market, get_rest_spot_reader(), tracked.position.underlying, ctx)
    if not spot.available:
        raise StrategyRefused("adjust_take_profit_charges_unknown")
    built, _ = priced_approach(approach_id, tracked, market, spot.value, rates, prefs.approach, roll_basis=roll_basis,
                               alerts={})  # A-24 / A-25 close legs; no strike is picked
    if built is not None and built.refusal_message is not None:
        raise StrategyRefused("adjust_take_profit_charges_unknown", Failure.CONFLICT, message=built.refusal_message)


async def release_connection(db: Any) -> None:
    """D-36 (c): end the request session's read-only transaction so its pooled connection goes back BEFORE the broker is
    waited on (DB_POOL_SIZE is small: a connection held across a Kite call is a 503 for the next request). The session
    stays usable (its next statement starts a new transaction; ``expire_on_commit`` is off, so rows read stay readable).
    A request with no real session (a test double without ``commit``) has nothing to give back."""
    commit = getattr(db, "commit", None)
    if commit is not None:
        await commit()


#: D-36 (d): the most basket reads asked of Zerodha together. Kite's "other" group allows 10 a second and a call waits
#: at most 5 s for its turn (ofo/broker/rate_limit.py), so 4 together stay inside both; more would only queue.
MARGIN_TOGETHER = 4


async def _margins_of(built_list: Sequence[tuple[str, ApproachLegs | None]], margin_of: ApproachMargin,
                      market: MarketInputs) -> dict[str, dict]:
    """The margin block of every built approach, read together under ``MARGIN_TOGETHER``. Each read's failure stays its
    own (``_margin`` turns it into that approach's "not available"; no retry, nothing guessed); a basket asked by two
    approaches is asked once (OutcomeMargin's in-flight read). Keyed by approach id."""
    gate = asyncio.Semaphore(MARGIN_TOGETHER)

    async def one(built: ApproachLegs) -> dict:
        async with gate:
            return await _margin(margin_of, built, market)
    todo = [(a, b) for a, b in built_list if b is not None and b.refusal_message is None]
    blocks = await asyncio.gather(*(one(b) for _a, b in todo))
    return {a: block for (a, _b), block in zip(todo, blocks, strict=True)}


_ROLL_WORDS = {"delta": "adjust_roll_by_delta", "points": "adjust_roll_by_points",
               ROLL_MARKET_PERCENT: "adjust_roll_by_percent", ROLL_ENTRY_DISTANCE: "adjust_roll_by_entry"}


def _number_owners(user_values: Mapping[str, Decimal] | None, kind: str, underlying: str) -> dict[str, str]:
    """For each way a strike is picked: whose number it used, "user" or "default" (only the basis can be a trade's
    own). The entry distance is the trade's measured one, so it has no owner. No user read -> nothing is claimed."""
    own = getattr(user_values, "own", None)
    if not isinstance(own, Mapping):
        return {}
    keys = {"delta": f"adjustments.short_delta_{kind}", ROLL_MARKET_PERCENT: f"adjustments.roll_percent_{kind}",
            "points": f"adjustments.roll_points_{underlying.lower()}"}
    return {how: "user" if key in own else "default" for how, key in keys.items()}


def _setting_words(built: ApproachLegs, owners: Mapping[str, str]) -> str | None:
    """Which setting picked a roll's strike and whose it is; None for a refused roll or an approach with no roll."""
    words = _ROLL_WORDS.get(built.step_basis)
    if words is None or built.step_value is None or built.refusal_message is not None \
            or built.basis_source not in ("strategy", "user", "default"):
        return None
    slots = {"value": format(built.step_value, "f"),
             "source": render_explanation(f"adjust_roll_source_{built.basis_source}")}
    if built.step_basis != ROLL_ENTRY_DISTANCE:
        whose = owners.get(built.step_basis)
        if whose is None:
            return None
        slots["whose"] = render_explanation(f"adjust_roll_value_{whose}")
    return render_explanation(words, **slots)


def _say_setting(item: dict[str, Any], built: ApproachLegs | None,
                 user_values: Mapping[str, Decimal] | None, position: Position) -> None:
    """ADR-331 (7): which way picked the strike and whose number it used, on an approach that was answered."""
    if built is not None and "setting_words" in item:
        # ADR-360 (6): whose number is asked of the expiry the roll landed on (the furthest one it trades)
        landed = max((t.expiry for t in built.trades), default=min((x.expiry for x in position.legs), default=None))
        kind = "" if landed is None else kind_of_expiry(position.expiry_kinds, position, landed, position.expiry_kind)
        item["setting_words"] = _setting_words(built, _number_owners(user_values, kind, position.underlying))


def shown_name(approach_id: str) -> Any:
    """The approach's catalogue name; a side variant (ADR-361 (6)) says its side and why there are two."""
    base, side = split_variant(approach_id)
    name = render_explanation(approach_name_id(base))
    return name if side is None else render_explanation(f"adjust_approach_tied_{side}", name=name)


def _approach_item(a: str, built: ApproachLegs | None, priced: Mapping[str, Priced], pop_on: bool,
                   margin: dict | None) -> dict[str, Any]:
    """One approach of the reply: unknown id -> refused by name (attack 2); refused -> its reason; else the full
    answer with its margin (read beforehand by ``_margins_of``)."""
    if built is None:
        return {"id": a, "refusal": render_explanation("adjust_unknown_approach", approach=a)}
    item: dict[str, Any] = {"id": built.id, "name": shown_name(built.id),
                            "kind": built.kind, "side": built.side, "step_basis": built.step_basis,
                            "step_value": None if built.step_value is None else _money(built.step_value),
                            "basis_source": built.basis_source,  # ADR-243: the basis's source per roll
                            "setting_words": None,
                            "refusal": built.refusal_message, "warnings": list(built.warning_messages)}
    if built.refusal_message is None:
        item |= {"trades": [_leg_out(t) for t in built.trades], "after_legs": [_leg_out(x) for x in built.after],
                 "closed_legs": [_leg_out(c) for c in built.closed], **_after_block(priced[a], pop_on)}
        item["margin"] = margin
        item["take_profit"] = take_profit_block(built, priced[a])
    return item


async def _compare_reply(columns: list[Column], tracked: Tracked, spot: Decimal, market: MarketInputs,  # noqa: PLR0913
                         rates: ChargeRates | None, pop_on: bool, before: Priced,
                         margin_of: ApproachMargin, prefs: Preferences,
                         limits: liquidity.Limits | None = None,
                         guards: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """REQ-156: the compare over the built approaches; the current legs' margin is "No change"'s (read once more
    only when A-36 was not asked)."""
    position = tracked.position
    no_change = next((c for c in columns if is_no_change(c.built)), None)
    unchanged = no_change.built if no_change is not None else build_approach(position, market.chain, spot, NO_CHANGE,
                                                                             prefs.approach)
    before_margin = no_change.margin if no_change is not None else _margin_read(
        await _margin(margin_of, unchanged, market))
    warn_pct, warn_off = warn_threshold(guards)  # REQ-159 AC-6: no playbook / no level -> no warning and a reason
    ctx = Context(position, spot, market.chain, rates, pop_on, before_margin, market.leg_greeks,
                  tracked.adjustments_used, prefs.compare, limits, plan_max(guards), warn_pct, warn_off,
                  leg_decay_left=market.leg_decay_left,
                  part_exits_count=prefs.part_exits_count)
    out = _compare_block(compare(columns, ctx, before.after, before.charges_known, before.near))
    # D-21 (ADR-320 (3)): the "What changes" block of each built approach, against the position as it stands (the Before
    # priced above: the same legs as "No change", so the block and the table read one engine answer)
    before_col = Column(unchanged, before.after, before.reason, before.charges_known, before_margin,
                        before.adjustment_charges, before.near)
    out["what_changes"] = {a: _what_changes_out(b) for a, b in what_changes.blocks(columns, ctx, before_col).items()}
    return out


def _what_changes_out(b: what_changes.Block) -> dict:
    return {"title": b.title, "reason_line": b.reason_line,
            "rows": [{"id": r.id, "label": r.label, "before_text": r.before_text, "after_text": r.after_text,
                      "direction": r.direction, "direction_text": r.direction_text,
                      "unavailable_reason": r.unavailable_reason, "before_at_zero": r.before_at_zero,
                      "after_at_zero": r.after_at_zero} for r in b.rows]}


def _margin_read(block: Mapping[str, Any]) -> MarginRead:
    """The margin block as the compare reads it: stated -> value; nothing open -> 0; anything else -> its reason."""
    if block["state"] == "stated":
        return MarginRead(block["value"])
    if block["state"] == "not_needed":
        return MarginRead(Decimal(0))
    return MarginRead(None, block["reason"])


def _compare_block(cmp: Any) -> dict:
    """REQ-156: criteria rows, leads per approach and the payoff curves, as the reply carries them."""
    criteria = [{"id": c.id, "group": c.group, "label": c.label, "leader_label": c.leader_label,
                 "leaders": list(c.leaders),
                 "values": {a: {"text": v.text, "value": v.value, "unavailable_reason": v.unavailable_reason,
                                **({"breakdown": breakdown_lines(v.breakdown)} if v.breakdown else {}),  # ADR-230 (3)
                                "warning": v.warning, "warning_off": v.warning_off,  # REQ-159 AC-6
                                "at_index_zero": v.at_index_zero, "no_cover_text": v.no_cover}
                            for a, v in c.values.items()}} for c in cmp.criteria]
    return {"criteria": criteria, "leads": {a: {"n": n, "m": m} for a, (n, m) in cmp.leads.items()},
            "curves": {k: [[level, pnl] for level, pnl in points] for k, points in cmp.curves.items()},
            # C12: a curve valued at the nearer expiry close (legs on two expiries) is an estimate, labelled so the
            # screen never draws it as an at-expiry line
            "curves_estimated": {k: render_explanation("adjust_cmp_curve_estimated") for k in cmp.estimated},
            # ADR-307 (2): one sentence whenever such a curve is drawn: the loss shown is not a limit
            "curves_estimate_note": render_explanation("adjust_cmp_curve_estimate_note") if cmp.estimated else None}


async def _margin(margin_of: ApproachMargin, built: ApproachLegs, market: MarketInputs) -> dict:
    """AC-6: the After legs' basket margin; one approach's failure never touches another's (attack 4)."""
    if not built.after:  # every leg exits (A-31): nothing stays open, so no margin is needed (no figure, not 0)
        return {"state": "not_needed", "value": None, "at": None, "reason": None}
    try:
        legs = [PlannedOrderIn(market.instrument_ids[x.tradingsymbol], x.side, x.lots, x.entry) for x in built.after]
        return margin_block(await margin_of(legs))
    except Exception:  # noqa: BLE001 - one approach's margin read failing is that approach's "not available"
        log.warning("adjustment margin read failed for %s", built.id)
        return margin_block(None)
