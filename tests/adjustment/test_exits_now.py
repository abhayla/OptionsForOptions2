"""ADR-362 (6) (proposed; REQ-115 AC-4): which of a plan's exits can really run now. Every kind and every basis of the
time exit, each read off an evaluation of the shape the evaluator gives."""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo.adjustment import exits_now as xn
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.playbook_eval import AlreadyTrue, Evaluation, Hit, NotChecked, RuleValue
from ofo.timeutil import IST

from tests.adjustment.test_day_rules import GAP
from tests.adjustment.test_each_leg_alerts_alone import LATER, Leg, body_of, state_of

TODAY = datetime.date(2026, 11, 4)
WAITS = "adjust_trigger_waiting_settlement"
OFF = "adjust_trigger_switched_off"


def _body(*rules, time_exit=None):
    return {"rules": [{"id": i, how: list(m)} for i, how, m in rules], "guards": {"time_exit": time_exit}}


def _one(*ids):
    return [(i, "any_of", (i,)) for i in ids]


def _ev(results=(), values=(), withheld=None):
    return Evaluation(None, None, tuple(results), {}, (), withheld, values=tuple(values))


def _clock(fired=False):
    return Hit("T-10b", "10:00", "15:15", "ge", fired)


def _val(rule_id, *hits, fired=False):
    return RuleValue(rule_id, hits[0].trigger_id, hits[0].value, hits[0].threshold, "ge", fired, len(hits), hits=hits)


def _money(rule_id):
    return _val(rule_id, Hit(rule_id, D(10), D(50), "ge", False))


def _day(d: int) -> datetime.date:
    return datetime.date(2026, 11, d)


@pytest.mark.parametrize("rule_id", ["T-06", "T-16", "stop.credit_x", "plan.rupee_loss", "T-07", "plan.rupee_profit"])
def test_a_money_exit_runs_when_it_was_checked_and_not_when_it_was_not(rule_id):
    body = _body(*_one("T-06", "T-07", "T-16"))
    assert xn.exits_now(body, _ev(values=[_money(rule_id)]), TODAY) == (xn.ExitNow(rule_id, rule_id),)
    off = _ev(results=[NotChecked(rule_id, rule_id, WAITS)])
    assert xn.exits_now(body, off, TODAY) == (xn.ExitNow(rule_id, rule_id, WAITS),)


@pytest.mark.parametrize(("on", "code"), [("2026-11-03", xn.DAY_PASSED), ("2026-11-04", None),
                                          ("2026-11-05", xn.WAITS_DAY)])
def test_a_time_exit_with_its_own_date_runs_on_that_day_only(on, code):
    body = _body(*_one("T-10b"), time_exit={"at": "15:15", "on": on})
    (row,) = xn.exits_now(body, _ev(values=[_val("T-10b", _clock())]), TODAY)
    day = datetime.date.fromisoformat(on)
    assert (row.code, row.slots) == ((code, (("day", day),)) if code else (None, ()))


@pytest.mark.parametrize("guard", ["15:15", {"at": "15:15"}, {"at": "15:15", "on": "expiry"}, None])
def test_a_time_exit_on_expiry_day_runs_on_that_day_and_waits_before_it(guard):
    body = _body(*_one("T-10b"), time_exit=guard)  # None: the playbook's own stage time, also expiry day only
    waits = NotChecked("T-10b", "T-10b", "adjust_trigger_waits_expiry_day", (("day", _day(9)),))
    (row,) = xn.exits_now(body, _ev(results=[waits]), TODAY)
    assert (row.code, row.slots) == ("adjust_trigger_waits_expiry_day", (("day", _day(9)),))
    assert xn.exits_now(body, _ev(values=[_val("T-10b", _clock())]), _day(9)) == (xn.ExitNow("T-10b", "T-10b"),)


def test_a_fired_exit_is_one_that_runs():
    body = _body(*_one("T-10b"), time_exit={"at": "09:20", "on": "2026-11-04"})
    assert xn.exits_now(body, _ev(values=[_val("T-10b", _clock(True), fired=True)]), TODAY)[0].code is None


def test_a_mixed_rule_runs_only_when_something_in_it_still_can():
    passed = {"at": "15:15", "on": "2026-11-03"}
    loss = Hit("T-06", D(10), D(50), "ge", False)
    for how, code in (("any_of", None), ("all_of", xn.DAY_PASSED)):
        body = _body(("MIX", how, ("T-10b", "T-06")), time_exit=passed)
        assert [x.code for x in xn.exits_now(body, _ev(values=[_val("MIX", _clock(), loss)]), TODAY)] == [code]


def test_an_exit_switched_off_is_no_exit_but_a_time_the_plan_holds_is_said():
    off = _ev(results=[NotChecked("T-06", "T-06", OFF), NotChecked("T-10b", "T-10b", OFF)])
    assert xn.exits_now(_body(*_one("T-06", "T-10b")), off, TODAY) == ()
    rows = xn.exits_now(_body(*_one("T-06", "T-10b"), time_exit="15:15"), off, TODAY)
    assert [(x.rule_id, x.code) for x in rows] == [("T-10b", OFF)]
    mixed = _body(("MIX", "any_of", ("T-16", "T-07")))  # its other trigger may still act: never left out in silence
    assert [x.code for x in xn.exits_now(mixed, _ev(results=[NotChecked("MIX", "T-16", OFF)]), TODAY)] == [OFF]


def test_a_time_exit_no_rule_reads_is_said():
    rows = xn.exits_now(_body(*_one("T-06"), time_exit="15:15"), _ev(values=[_money("T-06")]), TODAY)
    assert [(x.rule_id, x.code) for x in rows] == [("T-06", None), ("T-10b", xn.NO_RULE)]


def test_an_exit_already_true_at_the_start_does_not_run_and_other_rules_have_no_row():
    ev = _ev(results=[AlreadyTrue("T-07", "T-07", D(60), D(50)), AlreadyTrue("T-06", "T-06", D(60), D(50), after=2),
                      NotChecked("T-03", "T-03", WAITS)], values=[_money("T-01")])
    rows = xn.exits_now(_body(*_one("T-01", "T-03", "T-06", "T-07")), ev, TODAY)
    assert [(x.rule_id, x.code, x.slots) for x in rows] == [
        ("T-07", "adjust_trigger_already_true", ()), ("T-06", "adjust_trigger_already_true_after", (("n", 2),))]


@pytest.mark.parametrize(("day", "hour"), [(3, 14), (3, 10), (24, 14)])
def test_a_two_expiry_trades_time_exit_is_an_exit_that_can_run_under_its_legs_own_id(day, hour):
    """ADR-360: the time exit is asked per sold leg (``T-10b.x261103``); it is still the plan's time exit, never "no
    exit can run"."""
    legs = (Leg("PE", 24000, datetime.date(2026, 11, 3)), Leg("CE", 26000, LATER))
    body = body_of()
    body["rules"] = [{"id": "T-10b", "any_of": ["T-10b"]}]
    body["guards"]["time_exit"] = "14:30"
    body["triggers"]["T-10b"]["on"] = True
    now = datetime.datetime(2026, 11, day, hour, 31, tzinfo=IST)
    ev = pe.evaluate(body, state_of(legs, 25000, now), {}, None, gap_until=GAP)
    rows = xn.exits_now(body, ev, now.date())
    assert [(x.rule_id, x.code) for x in rows] == [(f"T-10b.x2611{day:02d}", None)]


def test_a_passed_time_exit_that_gives_its_one_missed_alert_is_still_no_exit_that_can_run():
    """ADR-351 fires the dated time exit once after its day passed unseen; ADR-362 (6): a passed day never comes back,
    so the trade does not read watched on it."""
    hit = Hit("T-10b", "11:40", "15:15", "ge", True, passed_on=datetime.date(2026, 11, 3))
    body = _body(*_one("T-10b"), time_exit={"at": "15:15", "on": "2026-11-03"})
    (row,) = xn.exits_now(body, _ev(values=[_val("T-10b", hit, fired=True)]), TODAY)
    assert (row.code, row.slots) == (xn.DAY_PASSED, (("day", datetime.date(2026, 11, 3)),))
