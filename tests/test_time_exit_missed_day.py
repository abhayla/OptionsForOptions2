"""A plan's dated time exit whose day has passed, against a controlled clock: it is due on every later trading
day (one alert, ADR-351), never passed on a day the market is closed; an undated time exit (expiry
day) and a date still ahead are unchanged.

Spec basis: ADR-351; ADR-330 (7) (one date and one time, raised once); ADR-310 (2); ADR-283 (2).
"""
from __future__ import annotations

import datetime
import itertools
import sys
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent / "adjustment"))  # the evaluator tests' own builders
from ofo.adjustment import alert_gate as gate
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.approaches import _Refused, _time_exit_due
from ofo.adjustment.playbook_eval import Flag, exit_inputs
from ofo.timeutil import IST
from test_adjust_scenarios import load
from test_playbook_eval import body_of, entry_of, evaluate, state_of

D = datetime.date
TODAY, YESTERDAY, TOMORROW = D(2026, 11, 25), D(2026, 11, 24), D(2026, 11, 26)  # Wed, Tue, Thu
XMAS = D(2026, 12, 25)  # Friday, an NSE holiday
EXPIRY = D(2026, 12, 29)
AT = "14:30"


def _answers(today, hhmm, on, at=AT, *, quiet=False):
    """(the clock rule T-10b flags, the A-35 time-exit approach is offered) at this clock."""
    sc = load("ADJ-14")
    guard = {"at": at, "on": on}
    body = body_of(sc)
    body = {**body, "guards": {**body.get("guards", {}), "time_exit": guard}}
    state = replace(state_of(sc), today=today, expiry=EXPIRY, hhmm=hhmm, days_left=(EXPIRY - today).days,
                    missed_exit_quiet=quiet)
    entry = replace(entry_of(sc), today=D(2026, 11, 23), expiry=EXPIRY, hhmm="10:00")
    ev = evaluate(body, state, {}, entry)
    flagged = any(isinstance(r, Flag) and r.rule_id == "T-10b" for r in ev.results)
    position = SimpleNamespace(today=today, legs=[SimpleNamespace(expiry=EXPIRY)])
    try:
        _time_exit_due(position, exit_inputs(body, {"time_exit": guard}, state))
        offered = True
    except _Refused:
        offered = False
    return flagged, offered


@pytest.mark.parametrize(("today", "hhmm", "on", "due"), [
    pytest.param(TODAY, "09:20", YESTERDAY, True, id="past-date-before-the-time"),
    pytest.param(TODAY, AT, YESTERDAY, True, id="past-date-at-the-time"),
    pytest.param(D(2026, 11, 30), "10:00", D(2026, 11, 27), True, id="friday-date-on-monday"),
    pytest.param(D(2026, 11, 28), "15:00", D(2026, 11, 27), False, id="saturday-after-the-date"),
    pytest.param(D(2026, 12, 26), "15:00", XMAS, False, id="weekend-after-the-holiday"),
    pytest.param(D(2026, 12, 28), "09:20", XMAS, True, id="first-trading-day-after-the-holiday"),
    pytest.param(D(2026, 12, 24), "15:00", XMAS, False, id="holiday-still-ahead"),
    pytest.param(TODAY, "14:29", TODAY, False, id="today-before"),
    pytest.param(TODAY, AT, TODAY, True, id="today-at"),
    pytest.param(TODAY, "15:29", TODAY, True, id="today-after"),
    pytest.param(TODAY, "15:29", TOMORROW, False, id="future-date"),
    pytest.param(TODAY, "15:29", "expiry", False, id="undated-before-expiry-day"),
    pytest.param(EXPIRY, "14:29", "expiry", False, id="undated-expiry-day-before"),
    pytest.param(EXPIRY, AT, "expiry", True, id="undated-expiry-day-at"),
])
def test_clock_rule_and_time_exit_approach(today, hhmm, on, due):
    assert _answers(today, hhmm, on if isinstance(on, str) else on.isoformat()) == (due, due)


def test_a_time_after_the_market_close_is_raised_on_the_next_trading_day():
    """15:45 on its own day is never reached by a check in market hours; the next trading day is a passed date."""
    assert _answers(TODAY, "15:29", TODAY.isoformat(), at="15:45") == (False, False)
    assert _answers(TOMORROW, "09:15", TODAY.isoformat(), at="15:45") == (True, True)


@pytest.mark.parametrize(("today", "hhmm", "on", "passed"), [
    pytest.param(TODAY, "10:00", YESTERDAY, YESTERDAY, id="passed"),
    pytest.param(TODAY, AT, TODAY, None, id="on-the-day"),
    pytest.param(TODAY, "10:00", TOMORROW, None, id="ahead"),
    pytest.param(D(2026, 11, 28), "10:00", D(2026, 11, 27), None, id="closed-day"),
])
def test_the_check_names_the_passed_day(today, hhmm, on, passed):
    sc = load("ADJ-14")
    body = body_of(sc)
    body = {**body, "guards": {**body.get("guards", {}), "time_exit": {"at": AT, "on": on.isoformat()}}}
    state = replace(state_of(sc), today=today, expiry=EXPIRY, hhmm=hhmm, days_left=(EXPIRY - today).days)
    entry = replace(entry_of(sc), today=D(2026, 11, 23), expiry=EXPIRY, hhmm="10:00")
    ev = evaluate(body, state, {}, entry)
    hits = [h for r in ev.results if isinstance(r, Flag) and r.rule_id == "T-10b" for h in r.members]
    assert [h.passed_on for h in hits if h.passed_on is not None] == ([] if passed is None else [passed])


@pytest.mark.parametrize(("today", "hhmm", "on", "due"), [
    pytest.param(TODAY, "09:20", YESTERDAY, False, id="missed-day"),
    pytest.param(TODAY, AT, TODAY, True, id="own-day-still-met"),
    pytest.param(EXPIRY, AT, "expiry", True, id="undated-expiry-day"),
])
def test_stay_quiet_silences_a_missed_day_only(today, hhmm, on, due):
    """ADR-358 ``adjustments.missed_time_exit`` = 2: neither the clock rule nor the A-35 approach."""
    assert _answers(today, hhmm, on if isinstance(on, str) else on.isoformat(), quiet=True) == (due, due)


OTHERS = sorted(t for t in body_of(load("ADJ-14"))["triggers"] if t != "T-10b")
GROUPS = [(t,) for t in OTHERS] + list(itertools.combinations(("T-01", "T-06", "T-07", "T-09", "T-16"), 2))


def _evaluated(rules, on, *, hhmm, spot_shift, quiet=False):
    sc = load("ADJ-14")
    body = body_of(sc)
    body = {**body, "rules": rules, "guards": {**body.get("guards", {}), "time_exit": {"at": AT, "on": on}}}
    state = replace(state_of(sc), today=TODAY, expiry=EXPIRY, hhmm=hhmm, days_left=(EXPIRY - TODAY).days,
                    missed_exit_quiet=quiet)
    if spot_shift is not None and state.pnl is not None:
        state = replace(state, pnl=state.pnl + spot_shift)
    entry = replace(entry_of(sc), today=D(2026, 11, 23), expiry=EXPIRY, hhmm="10:00")
    return evaluate(body, state, {}, entry)


@pytest.mark.parametrize("kind", ["any_of", "all_of"])
@pytest.mark.parametrize("others", GROUPS, ids="+".join)
@pytest.mark.parametrize("shift", [None, Decimal(-100000), Decimal(100000)], ids=["as-is", "big-loss", "big-profit"])
def test_a_passed_date_changes_no_other_rule_or_member(kind, others, shift):
    """A passed date reads, for every rule that is more than the time exit, exactly as a date not yet due (what the
    app did before ADR-351): the only extra result is the "date has passed" one of its own."""
    rules = [{"id": "MIX", kind: [*others, "T-10b"]}, *({"id": t, "any_of": [t]} for t in others)]
    ahead = _evaluated(rules, TOMORROW.isoformat(), hhmm="15:00", spot_shift=shift)
    past = _evaluated(rules, YESTERDAY.isoformat(), hhmm="15:00", spot_shift=shift)
    own = sl.MISSED_EXIT_RULE
    assert [r for r in past.results if r.rule_id != own] == list(ahead.results)
    # ADR-371: in an "or" rule the time exit is a condition of its own (``own``): not yet due, it is in ``clear``
    assert [x for x in past.clear if x != own] == [x for x in ahead.clear if x != own]
    assert [v for v in past.values if v.rule_id != own] == [v for v in ahead.values if v.rule_id != own]
    if kind == "all_of":
        assert own not in ahead.clear
    [told] = [r for r in past.results if r.rule_id == own]
    assert isinstance(told, Flag) and [h.passed_on for h in told.members] == [YESTERDAY]
    assert own in sl.plan_exit_rule_ids({"rules": rules})


def test_stay_quiet_adds_no_result_for_a_combined_rule():
    ev = _evaluated([{"id": "MIX", "any_of": ["T-06", "T-10b"]}], YESTERDAY.isoformat(), hhmm="15:00", spot_shift=None,
                    quiet=True)
    assert sl.MISSED_EXIT_RULE not in [r.rule_id for r in ev.results]  # quiet: nothing is told
    assert sl.MISSED_EXIT_RULE in ev.clear  # ADR-371: its own condition of the "or" rule, not met


def test_a_new_day_drops_the_sample_taken_before_it():
    """A worker left on overnight: yesterday's sample still waiting for its candle close must not open the alert with
    yesterday's words."""
    spec = gate.RuleSpec("T-10b", "bool", (), plan_exit=True)
    state = gate.rearm_for(gate.initial_state(), "T-10b", "d False")
    state = state.with_rule("T-10b", replace(state.rule("T-10b"), pending=gate._Pending(
        datetime.datetime(2026, 11, 24, 15, 30, tzinfo=IST), True, spec)))
    assert gate.rearm_for(state, "T-10b", "d True").rule("T-10b").pending is None
