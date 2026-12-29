"""ADR-330 (57): the closed trade's one read-only plan line, from the stored plan and the order that closed the trade.

One reader for the builder page: the plan's rupee levels come from the plan sheet's own helpers
(``ofo.checks.rupee_figures`` / ``pnl_amount``, ``settings_in_force.sheet_stop``: a stored rupee level, else the percent
of the stop base fixed at entry), not from ``routes.adjustment_plan`` (a paper-exit module must not reach the alert
gate, REQ-170 AC-5); the ending is the LAST reducing order of the book (exit, stop or settle). Writes nothing.
"""
from __future__ import annotations

import datetime
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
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
from ofo_app import paper_store, playbook_store, tracked_contracts
from ofo_app import settings_in_force as sif

log = logging.getLogger(__name__)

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


def _stored_target(plan: Any) -> Decimal | str | None:
    """The plan's stored rupee target; NOT_SHOWN when it cannot be read; None when the plan stores none."""
    try:
        stored = rupee.level_of(_guards(plan.body).get(sl.RUPEE_PROFIT_KEY)
                                if isinstance(_guards(plan.body).get(sl.RUPEE_PROFIT_KEY), str) else None)
    except ValueError:
        return NOT_SHOWN
    if stored is None:
        return None
    return figs.from_rupees(stored, None, None).rupees or NOT_SHOWN


def _percent_plan(plan: Any) -> dict | None:
    """The plan body whose target is a percent (T-07 on and no stored rupee level), else None."""
    if _stored_target(plan) is not None:
        return None
    body = check.with_plan_target(plan.body)
    trigger = (body.get("triggers") or {}).get("T-07")
    return body if isinstance(trigger, dict) and trigger.get("on") else None


def _target_level(plan: Any, percent_target: Decimal | None) -> Decimal | str | None:
    """The plan's target in rupees: the stored rupee level; else the percent target as the plan watch had it when the
    trade closed (``percent_targets``), NOT_SHOWN when that could not be determined; no target on -> None."""
    stored = _stored_target(plan)
    if stored is not None:
        return stored
    return None if _percent_plan(plan) is None else percent_target or NOT_SHOWN


@dataclass(frozen=True)
class _Close:
    """One ended trade with a percent target: what its records say about the moment before the close."""
    body: dict
    orders: Sequence[Any]
    at: datetime.datetime
    closer: int  # the id of the closing order


@dataclass(frozen=True)
class _ByKind:
    """A limit that depends on the expiry kind, which is still to be read."""
    underlying: str
    expiry: datetime.date
    max_profit: Decimal
    weekly: Decimal | None
    monthly: Decimal | None


def _close_of(plan: Any, orders: Sequence[Any]) -> _Close | None:
    body, (_, at) = _percent_plan(plan), closing_order(orders)
    if body is None or at is None:
        return None
    closer = max(o.id for o in orders if o.order.kind in paper_store.REDUCING_KINDS and o.order.placed_at == at)
    return _Close(body, orders, at, closer)


def _rupees_of(max_profit: Decimal, percent: Decimal | None) -> Decimal | None:
    if percent is None:
        return None
    return adjust_money.pct_of(max_profit, percent).quantize(PAISE, rounding=ROUND_HALF_UP)


def _limit_at_close(close: _Close, found: Mapping[int, Any], closing: set[int]) -> Decimal | _ByKind | None:
    """The T-07 percent of max profit as the plan watch read it just before the closing request, from stored records
    only: the max profit of the book placed before it (engine, before charges; no price is read), and the evaluator's
    own limit for the closing day (stage, plan Target, expiry-day tightening). A closed trade's plan cannot be edited.
    None: the book before the close is not known, or max profit is unlimited, not positive or not worked out."""
    before = readers.book_before(close.orders, found, close.at, closing)
    if before is None:
        return None
    underlying, legs, booked = before
    gross = sif.gross_figures(legs, booked)
    max_profit = None if gross is None else gross.max_profit
    if not isinstance(max_profit, Decimal) or max_profit <= 0:
        return None
    at = close.at.astimezone(IST)
    expiry = min(x.expiry for x in legs)
    tighten = check.tighten_at(close.body, at.date(), expiry, at.strftime("%H:%M"))

    def percent(kind: str) -> Decimal | None:
        state = pe.StrategyState(expiry_kind=kind, days_left=(expiry - at.date()).days,  # type: ignore[arg-type]
                                 tighten_percent=tighten, stops=None)
        return pe.limit_in_force(close.body, state, "T-07")

    weekly, monthly = percent("weekly"), percent("monthly")
    if weekly == monthly:
        return _rupees_of(max_profit, weekly)
    return _ByKind(underlying, expiry, max_profit, weekly, monthly)


def _closes_of(trades: Sequence[tuple[Any, Sequence[Any]]]) -> dict[int, _Close]:
    closes: dict[int, _Close] = {}
    for plan, orders in trades:
        try:
            close = None if plan is None else _close_of(plan, orders)
        except ValueError:
            log.error("percent target of strategy %s left out", plan.strategy_id, exc_info=True)
            continue
        if close is not None:
            closes[plan.strategy_id] = close
    return closes


def _limits(closes: Mapping[int, _Close], found: Mapping[int, Any],
            requests: Mapping[int, set[int]]) -> tuple[dict[int, Decimal], dict[str, dict[int, _ByKind]]]:
    """(the figures already settled, by underlying those still waiting for the expiry kind)."""
    targets: dict[int, Decimal] = {}
    pending: dict[str, dict[int, _ByKind]] = {}
    for sid, close in closes.items():
        try:
            got = _limit_at_close(close, found, requests.get(close.closer, set()))
        except ValueError:
            log.error("percent target of strategy %s left out", sid, exc_info=True)
            continue
        if isinstance(got, _ByKind):
            pending.setdefault(got.underlying, {})[sid] = got
        elif got is not None:
            targets[sid] = got
    return targets, pending


async def _by_kind(db: Any, underlying: str, waiting: Mapping[int, _ByKind]) -> dict[int, Decimal]:
    try:
        kinds = await readers.stored_kinds(db, underlying, {w.expiry for w in waiting.values()})
    except readers.CatalogueUnreadable:
        return {}
    out: dict[int, Decimal] = {}
    for sid, w in waiting.items():
        kind = kinds[w.expiry]
        amount = _rupees_of(w.max_profit, w.weekly if kind == "weekly" else w.monthly) if kind else None
        if amount is not None:
            out[sid] = amount
    return out


async def percent_targets(db: Any, trades: Sequence[tuple[Any, Sequence[Any]]],
                          found: Mapping[int, Any] | None = None) -> dict[int, Decimal]:
    """Strategy id -> the rupee figure of its percent target at the close, for the ``(plan, orders)`` of fully closed
    books; a trade whose figure cannot be determined is absent. The one door for the book page and the Positions list.
    Database work does not grow with the number of trades: no percent target -> none; else one read of the closing
    requests, plus one catalogue read per underlying only where the percent differs between weekly and monthly.
    ``found``: the books' resolved contracts, read here when not given."""
    closes = _closes_of(trades)
    if not closes:
        return {}
    if found is None:
        ids = sorted({o.order.contract_id for c in closes.values() for o in c.orders})
        found = {c.contract_id: c for c in await tracked_contracts.resolve(db, ids)}
    requests = await paper_store.same_request_ids(db, sorted(c.closer for c in closes.values()))
    targets, pending = _limits(closes, found, requests)
    for underlying, waiting in pending.items():
        targets |= await _by_kind(db, underlying, waiting)
    return targets


async def plan_final_text(db: Any, user_ref: str, strategy_id: int, orders: Sequence[Any],  # noqa: PLR0913
                          today: datetime.date | None, found: Mapping[int, Any] | None = None) -> ExplanationText:
    """The line for a fully closed book (the caller decides it is closed)."""
    plan = await playbook_store.plan_for(db, user_ref, strategy_id)
    targets = await percent_targets(db, [(plan, orders)], found)
    return line_of(plan, orders, today, targets.get(strategy_id))


def line_of(plan: Any, orders: Sequence[Any], today: datetime.date | None,
            percent_target: Decimal | None) -> ExplanationText:
    """``plan_final_text`` on a plan and percent target already read (a list reads them all at once)."""
    ending, at = closing_order(orders)
    if plan is None:
        return plan_final_line(None, ending, at, today)
    base = sif.stop_base_from_json(plan.stop_base)
    loss = base.max_loss if base is not None and isinstance(base.max_loss, Decimal) else None
    levels = PlanLevels(_stop_level(plan, loss), _target_level(plan, percent_target))
    return plan_final_line(levels, ending, at, today)
