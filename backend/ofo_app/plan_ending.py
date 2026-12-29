"""ADR-330 (57): the closed trade's one read-only plan line, from the stored plan and the order that closed the trade.

One reader for the builder page: the plan's rupee levels come from the plan sheet's own helpers
(``ofo.checks.rupee_figures`` / ``pnl_amount``, ``settings_in_force.sheet_stop``: a stored rupee level, else the percent
of the stop base fixed at entry), not from ``routes.adjustment_plan`` (a paper-exit module must not reach the alert
gate, REQ-170 AC-5); the ending is the LAST reducing order of the book (exit, stop or settle). Writes nothing.
"""
from __future__ import annotations

import datetime
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import stop_lines as sl
from ofo.checks import pnl_amount as rupee
from ofo.checks import rupee_figures as figs
from ofo.engine import adjust_money
from ofo.errors.explanations import ExplanationText
from ofo.money import PAISE
from ofo.timeutil import IST
from ofo.tracking.plan_final import NOT_SHOWN, Ending, PlanLevels, plan_final_line

from ofo_app import adjustment_check as check
from ofo_app import adjustment_readers as readers
from ofo_app import exit_alert_link, paper_store, playbook_store, tracked_contracts
from ofo_app import settings_in_force as sif

_ENDING: dict[str, Ending] = {"exit": "exit", "stop": "stop", "settle": "settle"}


def closing_order(orders: Sequence[Any]) -> tuple[Ending | None, datetime.datetime | None]:
    """The ending and time of the last order that reduced the book (kind exit, stop or settle); (None, None) when the
    book holds none (nothing recorded says how it ended, so nothing is guessed)."""
    reducing = [o.order for o in orders if o.order.kind in paper_store.REDUCING_KINDS]
    if not reducing:
        return None, None
    last = max(reversed(reducing), key=lambda o: o.placed_at)  # equal times: the last one stored
    return _ENDING.get(last.kind), last.placed_at


def _guards(body: Any) -> dict:
    found = body.get("guards") if isinstance(body, dict) else None
    return found if isinstance(found, dict) else {}


def _stop_level(plan: Any, loss: Decimal | None) -> Decimal | str | None:
    """The plan's stop in rupees: the stored rupee level, else its percent-of-max-loss stop worked out from the stop
    base fixed at entry (the plan sheet's own helpers); set but not worked out -> NOT_SHOWN; none set -> None."""
    try:
        stored = rupee.level_of(_guards(plan.body).get(sl.RUPEE_LOSS_KEY)
                                if isinstance(_guards(plan.body).get(sl.RUPEE_LOSS_KEY), str) else None)
    except ValueError:
        return NOT_SHOWN
    if stored is not None:
        return figs.from_rupees(stored, loss, None).rupees or NOT_SHOWN
    percent = sif.sheet_stop(plan.body, None)
    if percent is None:
        return None
    return figs.from_percent(percent, loss, None).rupees or NOT_SHOWN


async def _target_level(db: Any, plan: Any, orders: Sequence[Any],
                        closed_at: datetime.datetime | None) -> Decimal | str | None:
    """The plan's target in rupees: the stored rupee level; else the percent target as the plan watch had it when the
    trade closed (``_percent_target_at_close``), NOT_SHOWN when that cannot be determined; no target on -> None."""
    try:
        stored = rupee.level_of(_guards(plan.body).get(sl.RUPEE_PROFIT_KEY)
                                if isinstance(_guards(plan.body).get(sl.RUPEE_PROFIT_KEY), str) else None)
    except ValueError:
        return NOT_SHOWN
    if stored is not None:
        return figs.from_rupees(stored, None, None).rupees or NOT_SHOWN
    body = check.with_plan_target(plan.body)
    trigger = (body.get("triggers") or {}).get("T-07")
    if not (isinstance(trigger, dict) and trigger.get("on")):
        return None
    if closed_at is None:
        return NOT_SHOWN
    return await _percent_target_at_close(db, body, orders, closed_at) or NOT_SHOWN


async def _percent_target_at_close(db: Any, body: Any, orders: Sequence[Any],
                                   closed_at: datetime.datetime) -> Decimal | None:
    """The T-07 percent of max profit as the plan watch read it just before the closing order, from stored records
    only: the max profit of the book placed before that order (engine, before charges; no price is read), and the
    evaluator's own limit for the closing day (stage, plan Target, expiry-day tightening). A closed trade's plan cannot
    be edited. None: max profit unlimited, not positive or not worked out, or the expiry kind decides the percent and
    is not known."""
    found = {c.contract_id: c for c in await tracked_contracts.resolve(
        db, sorted({o.order.contract_id for o in orders}))}
    closer = max((o for o in orders if o.order.kind in paper_store.REDUCING_KINDS and o.order.placed_at == closed_at),
                 key=lambda o: o.id)
    closing = await paper_store.same_request_ids(db, closer.strategy_id, closer.id)
    before = readers.book_before(orders, found, closed_at, closing)
    if before is None:
        return None
    underlying, legs, booked = before
    gross = sif.gross_figures(legs, booked)
    max_profit = None if gross is None else gross.max_profit
    if not isinstance(max_profit, Decimal) or max_profit <= 0:
        return None
    at = closed_at.astimezone(IST)
    expiry = min(x.expiry for x in legs)
    tighten = check.tighten_at(body, at.date(), expiry, at.strftime("%H:%M"))

    def percent(kind: str) -> Decimal | None:
        state = pe.StrategyState(expiry_kind=kind, days_left=(expiry - at.date()).days,  # type: ignore[arg-type]
                                 tighten_percent=tighten, stops=None)
        return pe.limit_in_force(body, state, "T-07")

    value = percent("weekly")
    if value != percent("monthly"):
        try:
            kind = await readers.stored_kind(db, underlying, expiry)
        except readers.CatalogueUnreadable:
            return None
        value = percent(kind) if kind else None
    if value is None:
        return None
    return adjust_money.pct_of(max_profit, value).quantize(PAISE, rounding=ROUND_HALF_UP)


async def plan_final_text(db: Any, user_ref: str, strategy_id: int, orders: Sequence[Any],
                          today: datetime.date | None) -> ExplanationText:
    """The line for a fully closed book (the caller decides it is closed)."""
    plan = await playbook_store.plan_for(db, user_ref, strategy_id)
    ending, at = closing_order(orders)
    if ending == "exit":
        closer = [o for o in orders if o.order.kind in paper_store.REDUCING_KINDS and o.order.placed_at == at][-1]
        if await exit_alert_link.followed_plan_alert(db, strategy_id, closer.id):
            ending = "exit_after_alert"
    if plan is None:
        return plan_final_line(None, ending, at, today)
    base = sif.stop_base_from_json(plan.stop_base)
    loss = base.max_loss if base is not None and isinstance(base.max_loss, Decimal) else None
    levels = PlanLevels(_stop_level(plan, loss), await _target_level(db, plan, orders, at))
    return plan_final_line(levels, ending, at, today)
