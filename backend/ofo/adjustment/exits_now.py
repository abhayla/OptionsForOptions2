"""Which of a plan's own exits can really run now, and why each other one cannot (ADR-362 (6), proposed; REQ-115 AC-4).

Read off one evaluation, never worked out a second way: every exit of the plan (rupee and percent stops, the credit and
margin stops, the profit targets, the time exit of every basis, and any mixed rule that names one of them) is one row.
An exit runs now when this check could answer it (fired or not). It does not run now when the check could not answer it
(the evaluator's own reason), when it was already true at the start (it alerts only after it clears), or when it is a
time exit whose day is another day: a passed day never comes back, a later day is not today; or whose time is at or
after the market close, so no check ever reaches it (issue 1033). An exit that is switched
off, or that does not apply to this shape, is no exit of the trade and has no row. Pure: the day is passed in.
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from ofo.adjustment import leg_rules
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.playbook_eval import AlreadyTrue, Evaluation, NotChecked, RuleValue
from ofo.checks.time_of_day import ON_EXPIRY, day_of, time_exit_parts
from ofo.market_calendar import session_close_on
from ofo.timeutil import SESSION_CLOSE

_P: Final = "adjust_trigger_"
DAY_PASSED: Final = f"{_P}time_exit_day_passed"
WAITS_DAY: Final = f"{_P}time_exit_waits_day"
NO_RULE: Final = f"{_P}time_exit_no_rule"
AFTER_CLOSE: Final = f"{_P}time_exit_after_close"
#: not an exit of this trade: the user (or the shape) has it off
_OFF: Final = frozenset({f"{_P}switched_off", f"{_P}greyed", f"{_P}unknown"})


@dataclass(frozen=True)
class ExitNow:
    rule_id: str
    trigger_id: str
    #: None = it can run now; else the catalogue code of why not, with its values
    code: str | None = None
    slots: tuple[tuple[str, Any], ...] = ()


def _rule_of(body: Any, rule_id: str) -> Mapping:
    """The plan's rule this id is, or is a leg of (ADR-360 (8)); {} when it has none."""
    rules = body.get("rules") if isinstance(body, Mapping) else None
    by_id = {r["id"]: r for r in rules or () if isinstance(r, Mapping) and isinstance(r.get("id"), str)}
    return by_id.get(leg_rules.named_in(rule_id, by_id) or "", {})


def _after_close(at: object, day: datetime.date | None) -> tuple[tuple[str, Any], ...] | None:
    """The values of ``AFTER_CLOSE`` when the clock ``at`` is never reached on ``day``: the last check is before the
    close (15:30, or a special session's later end). None = it is reached, or ``at`` is no clock. A blank day (on
    expiry) is judged on the regular close."""
    close = (SESSION_CLOSE if day is None else session_close_on(day)).strftime("%H:%M")
    if not isinstance(at, str) or at < close:
        return None
    return (("time", at), ("close", close))


def _not_today(v: RuleValue, body: Any, guard: tuple[str, str] | None,
               today: datetime.date) -> tuple[str, tuple[tuple[str, Any], ...]] | None:
    """Why a checked, unfired rule still cannot run today: its time exit has a date of its own that is not today, or a
    time (the plan's, else the playbook's) that is not before the close. In an any_of rule another member can still fire
    it; in an all_of rule nothing can."""
    fired = [h for h in v.hits if h.fired]
    if v.fired and not (fired and all(h.passed_on is not None for h in fired)):
        return None  # a fire of a passed day (ADR-351's one missed alert) is judged below: that day never comes back
    members = {h.trigger_id for h in v.hits} or {v.trigger_id}
    if sl.TRIGGER_TIME_EXIT not in members or (len(members) > 1 and "all_of" not in _rule_of(body, v.rule_id)):
        return None
    # with no date of its own the evaluator answers it on expiry day only (``waits_expiry_day``)
    day = None if guard is None or guard[1] == ON_EXPIRY else day_of(guard[1])
    if day is not None and day < today:
        return DAY_PASSED, (("day", day),)
    at = next((h.threshold for h in v.hits if h.trigger_id == sl.TRIGGER_TIME_EXIT), v.threshold)
    late = _after_close(at, day)
    if late is not None:
        return AFTER_CLOSE, late
    return None if day is None or day == today else (WAITS_DAY, (("day", day),))


def exits_now(body: Any, ev: Evaluation, today: datetime.date) -> tuple[ExitNow, ...]:
    """One row per exit the plan has, in the evaluator's order; () = the plan has no exit switched on."""
    ids = sl.plan_exit_rule_ids(body)
    guards = body.get("guards") if isinstance(body, Mapping) else None
    guard = time_exit_parts(guards.get("time_exit") if isinstance(guards, Mapping) else None)
    rows: dict[str, ExitNow] = {}
    timed = False  # a rule of the plan reads the time exit
    for r in ev.results:
        if not sl.is_plan_exit(r.rule_id, ids) or not isinstance(r, (NotChecked, AlreadyTrue)):
            continue
        clock = r.trigger_id == sl.TRIGGER_TIME_EXIT
        timed |= clock
        rule = _rule_of(body, r.rule_id)
        if r.code in _OFF and not (clock and guard is not None) and len(rule.get("any_of") or rule.get("all_of") or ()) < 2:  # noqa: PLR2004, E501 - one trigger
            continue  # off, except a time the plan itself holds: the user typed it, so it is said that it cannot run
        after = r.after if isinstance(r, AlreadyTrue) else 0
        code = f"{r.code}_after" if after else r.code
        slots = (("n", after),) if after else getattr(r, "slots", ())
        if clock and guard is not None and r.code not in _OFF:  # waiting for its day says nothing of a time too late
            day = None if guard[1] == ON_EXPIRY else day_of(guard[1])
            late = None if day is not None and day < today else _after_close(guard[0], day)
            code, slots = (code, slots) if late is None else (AFTER_CLOSE, late)
        rows[r.rule_id] = ExitNow(r.rule_id, r.trigger_id, code, slots)
    for v in ev.values:
        if sl.is_plan_exit(v.rule_id, ids) and v.rule_id not in rows:
            timed |= sl.TRIGGER_TIME_EXIT in {v.trigger_id, *(h.trigger_id for h in v.hits)}
            why = _not_today(v, body, guard, today)
            rows[v.rule_id] = ExitNow(v.rule_id, v.trigger_id, *(why or ()))
    if guard is not None and not timed and ev.withheld is None and not any(
            sl.TRIGGER_TIME_EXIT in (_rule_of(body, rid).get("any_of") or _rule_of(body, rid).get("all_of") or ())
            for rid in ids):
        rows[sl.TRIGGER_TIME_EXIT] = ExitNow(sl.TRIGGER_TIME_EXIT, sl.TRIGGER_TIME_EXIT, NO_RULE)
    return tuple(rows.values())


__all__ = ["AFTER_CLOSE", "DAY_PASSED", "NO_RULE", "WAITS_DAY", "ExitNow", "exits_now"]
