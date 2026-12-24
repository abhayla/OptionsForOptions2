"""GET /api/strategies/{id}/adjustment-history (GC-ADJ2 step 6; REQ-163 AC-1..AC-3, F-74, ADR-214, ADR-008).

The rows and whole-trade totals come only from ``ofo.engine.adjust_history`` over the stored paper orders; this module
reads, prices and words, and adds no arithmetic of its own.

Inputs, each from the reader the paper book already uses (never a second reader of the same source):
- orders: ``paper_book.load_owned`` (owner check in the query). None -> the adjustment-check route's not-found answer.
- current prices: the paper book's market read (``routes.paper.market_snapshot`` / ``_prices``, ADR-212 display prices);
  stale or missing for any open contract -> open P&L, P&L and premium left None with ``prices_reason`` and the
  domain's ``open_reason`` / ``premium_reason`` (pending, prices, no option leg, net long premium) worded (booked and
  credit still shown, never 0).
- charges: ``ofo.charges.paper_charges`` per order (the paper book's Charges figure, REQ-109 AC-10); rates unreadable
  or an order the rate table cannot price -> charges None with the paper book's reason.
- the plan's maximum: the strategy's own plan (``playbook_store.plan_for``), else the type's active playbook
  (``adjustment_check.resolve``), guard ``max_adjustments``; none found or not a whole number -> None with
  ``max_reason`` ("1 of -").
- why (GC-IC1 step 10 fix): an acted-on suggestion record names the paper orders its basket placed
  (``playbook_store.link_orders``, written in the placement's transaction; read by ``placed_links``). A row whose
  orders one record placed sends its ``rule_id`` and its condition line (``condition_text``, the inbox's catalogue
  words); several records -> each rule in ``rule_ids``, the group count as ``why_text`` and each line in
  ``why_lines``; a record whose condition cannot be worded -> ``adjust_history_why_unreadable`` (named, never a guess);
  no record -> "Your own change". Settle and stop rows are the server's, never linked.
- fill: every paper order is "Paper - not sent to Zerodha" (REQ-163 AC-1).

Suggest-only: nothing here places an order. The user comes from the session (``current_user_ref``).
"""
from __future__ import annotations

import datetime
import logging
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from ofo.charges import ChargeRates
from ofo.charges.paper_charges import PaperFill, paper_charges
from ofo.charges.round_trip import ChargesNotComputable, to_paise_up
from ofo.engine import adjust_history as ah
from ofo.engine.legs import Instrument
from ofo.errors import render
from ofo.errors.explanations import approach_name_id, render_explanation
from ofo.outcome.price_text import price_text
from ofo.strategy.definition import describe_contract
from ofo.tracking import paper as paper_prices
from ofo.tracking.orderbook import net_positions

from ofo_app import paper_book, playbook_store, strategy_money, tracked_contracts
from ofo_app.adjustment_readers import part_exits_count
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, Money
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.live_push import LiveFeed
from ofo_app.paper_reasons import reason_text
from ofo_app.routes import paper
from ofo_app.routes.adjustment import TrackedReader, get_tracked_reader, release_connection
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.outcome import MarketContext, get_market_context, load_charge_rates
from ofo_app.routes.planned_entry import get_live_feed
from ofo_app.strategy_refused import StrategyRefused

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
_NOT_AVAILABLE = "user_input_request_not_available"  # the adjustment-check route's not-found answer
NO_PLAN_MAX = "no_plan_max"
#: REQ-163 AC-1 / REQ-112 AC-3: the words of each fill state (a paper row: in place of a fill state)
FILL_TEXT = {"paper": "adjust_history_paper_fill", "confirmed": "adjust_history_fill_confirmed",
             "unconfirmed": "adjust_history_fill_unconfirmed", "failed": "adjust_history_fill_failed"}


class HistoryOrderOut(ApiModel):
    side: Literal["BUY", "SELL"]
    contract_text: CatalogueText
    quantity: int
    price: Money
    price_text: CatalogueText
    kind: Literal["open", "add", "exit", "settle", "stop"]


class HistoryRowOut(ApiModel):
    step: Literal["entry", "adjustment", "settle", "stop"]
    number: int | None
    at: datetime.datetime
    orders: list[HistoryOrderOut]
    cash: Money
    cash_text: CatalogueText
    booked: Money | None  # None = pending
    booked_text: CatalogueText | None
    booked_pending: CatalogueText | None
    charges: Money | None
    rule_id: Identifier | None  # the one rule the row acted on (None: own change, or several rules)
    rule_ids: list[Identifier]  # every rule of the records that placed the row ([] = own change)
    why_text: CatalogueText  # the record's condition / the group count / "Your own change"
    why_lines: list[CatalogueText]  # each record's condition when several records placed the row
    is_exit: bool = False  # ADR-255: the closing Exit all, labelled "Exit" (not "adjustment N")
    approach_text: CatalogueText | None = None  # ADR-273: an adjustment row's approach name (None: other steps)
    fill: Literal["paper", "confirmed", "unconfirmed", "failed"]
    fill_text: CatalogueText  # every state worded by the server (paper: in place of a fill state)


class HistoryTotalsOut(ApiModel):
    pnl: Money | None
    pnl_text: CatalogueText | None
    booked: Money
    booked_text: CatalogueText
    open_pnl: Money | None
    open_pnl_text: CatalogueText | None
    credit: Money
    credit_text: CatalogueText
    premium_left: Money | None
    premium_left_text: CatalogueText | None
    prices_reason: paper_prices.PauseReason | None
    prices_reason_text: CatalogueText | None
    open_reason: Literal["pending", "prices", "no_option_leg", "net_long_premium"] | None
    open_reason_text: CatalogueText | None  # why open P&L and P&L are absent
    premium_reason: Literal["pending", "prices", "no_option_leg", "net_long_premium"] | None
    premium_reason_text: CatalogueText | None  # why premium left is absent
    adjustments_used: int
    adjustments_max: int | None
    max_reason: Literal["no_plan_max"] | None
    max_reason_text: CatalogueText | None
    charges: Money | None
    charges_text: CatalogueText | None
    charges_reason: paper.ChargesReason | None
    charges_reason_text: CatalogueText | None
    # GC-ICFIX (ADR-263): the whole-trade P&L after charges, from ``book_after_charges``; None + reason, never 0
    total_after: Money | None = None
    total_after_text: CatalogueText | None = None
    charges_paid: Money | None = None
    charges_paid_text: CatalogueText | None = None
    charges_to_close: Money | None = None
    charges_to_close_text: CatalogueText | None = None
    after_charges_reason: paper.AfterChargesReason | None = None
    after_charges_reason_text: CatalogueText | None = None


class AdjustmentHistoryOut(ApiModel):
    strategy_id: int
    fill_column_text: CatalogueText  # the fill-state column's header (the broker's name comes from the server)
    rows: list[HistoryRowOut]
    totals: HistoryTotalsOut


def _per_order_charges(orders: Any, found: dict, underlying: str,
                       rates: ChargeRates | None) -> tuple[list[Decimal] | None, str | None]:
    if rates is None:
        return None, paper.RATES_UNAVAILABLE
    fills = [PaperFill(o.order.kind, o.order.side, o.order.quantity, o.order.price,
                       paper.identity(found[o.order.contract_id])[1] is not Instrument.FUT) for o in orders]
    try:
        return list(paper_charges(fills, underlying, rates).per_order), None
    except ChargesNotComputable:
        return None, paper.NOT_PRICED


async def _plan_max(db: Any, user_ref: str, strategy_id: int, reader: tuple[TrackedReader, ChargeRates | None],
                    ctx: MarketContext | None) -> int | None:
    plan = await playbook_store.plan_for(db, user_ref, strategy_id)  # ADR-330 (11): only the strategy's own plan
    body: Any = None if plan is None else plan.body
    mx = None if body is None else body.get("guards", {}).get("max_adjustments")
    return mx if type(mx) is int and mx >= 0 else None


def _reason_text(reason: str | None, prices_reason: str | None) -> Any:
    """The words of a domain reason: pending -> "pending"; prices -> the paper book's pause sentence; no option leg ->
    its catalogue line; net long premium -> the playbook check's catalogue reason (step 1B)."""
    if reason is None:
        return None
    if reason == "pending":
        return render_explanation("adjust_history_pending")
    if reason == "prices":
        return reason_text(prices_reason)
    if reason == "no_option_leg":
        return render_explanation("adjust_history_no_option_leg")
    return render("net_long_premium")


def _money_text(value: Decimal | None) -> Any:
    return paper.signed(value)


def _why_line(s: playbook_store.Suggestion) -> Any:
    from ofo_app.routes.adjustment_opportunities import condition_text  # noqa: PLC0415 - route-to-route, late
    line = condition_text(s)
    return line if line is not None else render_explanation("adjust_history_why_unreadable")


def _why(records: list[playbook_store.Suggestion]) -> dict:
    """REQ-163 AC-1: the row's Why from the records that placed it (see the module docstring)."""
    if not records:
        return {"rule_ids": [], "why_text": render_explanation("adjust_history_own_change"), "why_lines": []}
    ordered = sorted(records, key=lambda s: (s.rule_id, s.id))
    if len(ordered) == 1:
        return {"rule_ids": [ordered[0].rule_id], "why_text": _why_line(ordered[0]), "why_lines": []}
    return {"rule_ids": sorted({s.rule_id for s in ordered}),
            "why_text": render_explanation("suggestion_group_count", count=len(ordered)),
            "why_lines": [_why_line(s) for s in ordered]}


def approach_text(approach_id: str | None) -> Any:
    """ADR-273: the Compare screen's own name of the approach (one source: ``approach_name_id``); no stored approach,
    or an id the catalogue does not know -> None (the row shows no approach line; never a filler, never a raw id)."""
    if not approach_id:
        return None
    try:
        return render_explanation(approach_name_id(approach_id))
    except ValueError:
        return None


def _row(r: ah.HistoryRow, found: dict, records: list[playbook_store.Suggestion], is_paper: bool) -> dict:
    # shortcut: no applied approach is stored with a placed basket yet (ADR-273 write side, parked): always None here;
    # pass the stored id once the placement stores it.
    approach = approach_text(None) if r.step == "adjustment" else None
    return {"step": r.step, "number": r.number, "is_exit": r.is_exit, "at": r.at,
            "orders": [{"side": o.side,
                        "contract_text": describe_contract(paper.identity(found[int(o.instrument_id)])),
                        "quantity": o.quantity, "price": o.price, "price_text": price_text(o.price), "kind": o.kind}
                       for o in r.orders],
            "cash": r.cash, "cash_text": _money_text(r.cash),
            "booked": paper.exact(r.booked), "booked_text": _money_text(r.booked),
            "booked_pending": render_explanation("adjust_history_pending") if r.booked is None else None,
            "charges": paper.exact(r.charges), "rule_id": r.rule_id, **_why(records), "approach_text": approach,
            "fill": r.fill,
            # ADR-330 (73): a held (real) or unreadable position is never worded as paper
            "fill_text": render_explanation("adjust_history_held_fill" if r.fill == "paper" and not is_paper
                                            else FILL_TEXT[r.fill])}


@router.get("/api/strategies/{strategy_id}/adjustment-history", response_model=AdjustmentHistoryOut)
async def adjustment_history(  # noqa: PLR0913 - FastAPI dependencies, one per input
        strategy_id: int,
        db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        feed: Annotated[LiveFeed | None, Depends(get_live_feed)],
        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)]) -> AdjustmentHistoryOut:
    rates = rates if isinstance(rates, ChargeRates) else None
    orders = await paper_book.load_owned(db, user_ref, strategy_id)
    if not orders:
        raise StrategyRefused(_NOT_AVAILABLE, Failure.NOT_FOUND)
    found = {c.contract_id: c for c in await tracked_contracts.resolve(db, sorted({o.order.contract_id
                                                                                     for o in orders}))}
    underlying = paper.identity(found[orders[0].order.contract_id])[0]
    open_ids = paper.open_ids(orders)
    plan_max = await _plan_max(db, user_ref, strategy_id, (tracked_reader, rates), ctx)
    part_counts = await part_exits_count(db, user_ref)  # ADR-358
    links = await playbook_store.placed_links(db, user_ref, strategy_id)  # order id -> every record that placed it
    from ofo_app import position_kind, strategy_store  # noqa: PLC0415 - late: strategy_store reaches the order modules
    is_paper = position_kind.is_paper((await strategy_store.kinds_of(db, [strategy_id])).get(strategy_id))
    await release_connection(db)  # D-36 (c): every database read is done; the feed hold below waits on the market
    snapshot = None
    keys = [k for k in (found[c].feed_key for c in open_ids) if k is not None]
    if paper.connected(ctx) and keys:
        snapshot = await paper.market_snapshot(ctx, feed, underlying, keys)  # type: ignore[arg-type]
    elif keys:  # Lane B1b item 5: no session: the book's rule (the stored close of a market KNOWN to be closed)
        snapshot = await paper.stored_close_snapshot(ctx, underlying, keys)
    prices = paper.open_prices(open_ids, found, snapshot)
    if not paper.served(paper.connected(ctx), snapshot, prices):
        prices = paper.open_prices(open_ids, found, None)  # nothing priced with a time: paused, as the book reads
    live = strategy_money.live_prices(prices)  # B6: the one pick of the open contracts that have a live price
    per_order, charges_reason = _per_order_charges(orders, found, underlying, rates)
    by_batch: dict[datetime.datetime, dict[int, playbook_store.Suggestion]] = {}
    for o in orders:  # a batch = every order of one placed_at (the engine's batch rule)
        if o.order.kind not in ah.OWN_KINDS:
            for s in links.get(o.id, ()):
                by_batch.setdefault(o.order.placed_at, {})[s.id] = s
    one_rule = {at: next(iter({s.rule_id for s in rs.values()})) for at, rs in by_batch.items()
                if len({s.rule_id for s in rs.values()}) == 1}
    history = ah.adjustment_history(
        [ah.HistoryOrder(str(o.order.contract_id), o.order.side,  # type: ignore[arg-type]
                         o.order.quantity, o.order.price, o.order.kind, o.order.placed_at,  # type: ignore[arg-type]
                         rule_id=one_rule.get(o.order.placed_at) if o.order.kind not in ah.OWN_KINDS else None,
                         is_option=paper.identity(found[o.order.contract_id])[1] is not Instrument.FUT)
         for o in orders], live, adjustments_max=plan_max,
        per_order_charges=per_order, part_exit_counts=part_counts)
    t = history.totals
    paused = "prices" in (t.open_reason, t.premium_reason)
    prices_reason = None
    if paused:
        prices_reason = next((found[c].state for c in prices if found[c].state != tracked_contracts.LIVE),
                             paper_prices.PRICES_NOT_LIVE)
    shown_charges = None if t.charges is None else to_paise_up(t.charges)
    totals = {"pnl": paper.exact(t.pnl), "pnl_text": _money_text(t.pnl),
              "booked": paper.exact(t.booked), "booked_text": _money_text(t.booked),
              "open_pnl": paper.exact(t.open_pnl), "open_pnl_text": _money_text(t.open_pnl),
              "credit": t.credit, "credit_text": _money_text(t.credit),
              "premium_left": t.premium_left, "premium_left_text": _money_text(t.premium_left),
              "prices_reason": prices_reason, "prices_reason_text": reason_text(prices_reason),
              "open_reason": t.open_reason, "open_reason_text": _reason_text(t.open_reason, prices_reason),
              "premium_reason": t.premium_reason,
              "premium_reason_text": _reason_text(t.premium_reason, prices_reason),
              "adjustments_used": t.adjustments_used, "adjustments_max": t.adjustments_max,
              "max_reason": NO_PLAN_MAX if t.adjustments_max is None else None,
              "max_reason_text": (render_explanation("adjust_history_no_plan_max") if t.adjustments_max is None
                                  else None),
              "charges": paper.exact(t.charges),
              "charges_text": None if shown_charges is None else render_explanation(paper.PAPER_CHARGES,
                                                                                   amount=shown_charges),
              "charges_reason": None if t.charges is not None else charges_reason,
              "charges_reason_text": None if t.charges is not None else reason_text(charges_reason),
              **_after(orders, found, live, t, underlying, charges_reason, rates)}
    return AdjustmentHistoryOut.model_validate({"strategy_id": strategy_id,
                                                "fill_column_text": render_explanation("adjust_history_col_fill"),
                                                "rows": [_row(r, found, [] if r.step in ah.OWN_KINDS else
                                                              list(by_batch.get(r.at, {}).values()), is_paper)
                                                         for r in history.rows], "totals": totals})


AFTER_KEYS = ("total_after", "total_after_text", "charges_paid", "charges_paid_text", "charges_to_close",
              "charges_to_close_text", "after_charges_reason", "after_charges_reason_text")


def _after(orders: Any, found: dict, live: dict, t: Any, underlying: str,  # noqa: PLR0913
           charges_reason: str | None, rates: ChargeRates | None) -> dict:
    """ADR-263 / ADR-259: the total after charges from the one engine function (``book_after_charges``); paid = the
    history's own charges sum, shown rounded up to the paisa. Nothing is subtracted here."""
    view = net_positions(paper.engine_orders(orders), live)
    paid = None if t.charges is None else to_paise_up(t.charges)
    return paper.after_charges_fields(paper.after_charges(view, paper.terms_of(orders, found), live, paid,
                                                          charges_reason, underlying, rates))


def _none_figures() -> dict:
    return {"final_pnl": None, "final_pnl_text": None, "adjustments_made": None, "adjustment_cost": None,
            "adjustment_cost_text": None, "completed_reason_text": render_explanation("completed_figures_unavailable"),
            **dict.fromkeys(AFTER_KEYS),
            "after_charges_reason": "not_priced", "after_charges_reason_text": reason_text("not_priced")}


async def closed_figures(db: Any, user_ref: str, strategy_id: int, rates: ChargeRates | None) -> dict:
    """One strategy's Completed-list figures: ``closed_figures_many`` with one id (one code path)."""
    return (await closed_figures_many(db, user_ref, [strategy_id], rates))[strategy_id]


async def closed_figures_many(db: Any, user_ref: str, strategy_ids: list[int], rates: ChargeRates | None
                              ) -> dict[int, dict]:
    """GC-ICGUIDE g23 (contract task 23): the Completed list's figures of CLOSED strategies - final P&L, adjustments
    made (the history page's ADR-255 counter) and their cost (charges of the adjustment rows) - from the same engine
    call as the history page, with no open contract (so no price is read). The orders of every id are read in ONE
    query and every contract resolved in ONE call, however many strategies (the list's time must not grow with the
    closed count). Each figure the engine cannot give is None and the reply carries the catalogue reason; a failed
    read never shows 0 (savepoint, logged): a failed batched read gives every id the ``none`` figures, an engine step
    that raises only its own strategy."""
    ids = list(dict.fromkeys(strategy_ids))
    try:
        async with db.begin_nested():
            by_id = await paper_book.load_owned_many(db, user_ref, ids)
            found = {c.contract_id: c for c in await tracked_contracts.resolve(
                db, sorted({o.order.contract_id for orders in by_id.values() for o in orders}))}
    except Exception:  # noqa: BLE001 - any read failure only costs these figures
        log.warning("closed strategies %s figures could not be read", ids, exc_info=True)
        return {i: _none_figures() for i in ids}
    part_counts = await part_exits_count(db, user_ref)  # ADR-358, read once
    return {i: _closed_one(i, by_id.get(i, ()), found, rates, part_counts) for i in ids}


def _closed_one(strategy_id: int, orders: Any, found: dict, rates: ChargeRates | None,  # noqa: PLR0913
                part_counts: bool) -> dict:
    if not orders:
        return _none_figures()
    try:
        underlying = paper.identity(found[orders[0].order.contract_id])[0]
        per_order, charges_reason = _per_order_charges(orders, found, underlying, rates)
        h = ah.adjustment_history(
            [ah.HistoryOrder(str(o.order.contract_id), o.order.side,  # type: ignore[arg-type]
                             o.order.quantity, o.order.price, o.order.kind,  # type: ignore[arg-type]
                             o.order.placed_at,
                             is_option=paper.identity(found[o.order.contract_id])[1] is not Instrument.FUT)
             for o in orders], {}, adjustments_max=None, per_order_charges=per_order,
            part_exit_counts=part_counts)
        t = h.totals
        after = _after(orders, found, {}, t, underlying, charges_reason, rates)  # closed: nothing open to price
    except Exception:  # noqa: BLE001 - any engine failure only costs this strategy's figures
        log.warning("closed strategy %s figures could not be read", strategy_id, exc_info=True)
        return _none_figures()
    made = t.adjustments_before_exit  # the engine drops the closing batch: it is the exit, not an adjustment
    cost = None if t.adjustment_charges_before_exit is None else to_paise_up(t.adjustment_charges_before_exit)
    reason = None
    if cost is None:
        reason = reason_text(charges_reason) if charges_reason else render_explanation("completed_figures_unavailable")
    elif t.pnl is None:
        reason = render_explanation("completed_figures_unavailable")
    return {"final_pnl": paper.exact(t.pnl), "final_pnl_text": _money_text(t.pnl), **after,
            "adjustments_made": made, "adjustment_cost": paper.exact(cost),
            "adjustment_cost_text": None if cost is None else _money_text(cost.copy_negate()),  # a cost reads as a cost
            "completed_reason_text": reason}
