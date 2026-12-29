"""ADR-360: each sold leg is judged by its OWN expiry day (stage, expiry-day tightening, time exit, close rule).
Pure: no DB, no clock read. Real shape: a two-week iron condor (issue #925 item 1)."""
from __future__ import annotations

import datetime
from dataclasses import replace
from decimal import Decimal as D

import pytest
from ofo.adjustment import approaches
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import ExitInputs, build_approach
from test_adjust_scenarios import load
from test_approaches import CFG, inputs

from tests.adjustment.test_day_rules import GAP, _ic, _state

TODAY = datetime.date(2026, 11, 3)
NEXT = datetime.date(2026, 11, 10)


def _body(tid: str, last: str, other: str, *, cmp: str) -> dict:
    """The iron condor playbook with one rule on ``tid``: the user's own value ``last`` in the expiry-day stage and
    ``other`` in the earlier ones."""
    body = _ic()
    body["triggers"][tid] |= {"on": True, "cmp": cmp, "weekly": [other, other, last]}
    body["rules"] = [{"id": "r1", "any_of": [tid]}]
    body["day_rules"] = []
    return body


def _run(body: dict, *shorts: pe.ShortLeg, today=TODAY, spot="23500", tighten=None, **kw) -> pe.Evaluation:
    nearest = TODAY if today <= TODAY else NEXT
    state = _state(shorts=shorts, expiry=nearest, today=today, spot=spot, days_left=(nearest - today).days,
                   tighten_percent=None if tighten is None else D(tighten), **kw)
    return pe.evaluate(body, state, gap_until=GAP)


def _flag(ev: pe.Evaluation, leg: datetime.date | None = None):
    """The rule's answer about ``leg``'s sold leg(s); None = the trade has one expiry, the rule's plain id."""
    got = [r for r in ev.results if r.rule_id == ("r1" if leg is None else f"r1.x{leg:%y%m%d}")]
    assert len(got) <= 1
    return got[0] if got else None


BOTH = {"r1.x261103", "r1.x261110"}  # ADR-360 (8): one answer for each sold leg's expiry


def _asked(ev: pe.Evaluation) -> set[str]:
    return {i for i in ev.memory if i.startswith("r1")}


def _all_quiet(ev: pe.Evaluation) -> bool:
    """Each leg was read and is inside its own limit: no answer of the rule, under any id, says anything else."""
    return not [r for r in ev.results if r.rule_id.startswith("r1")] and _asked(ev) == BOTH <= set(ev.clear)


def _short(strike: int, expiry, *, delta="0.10", ltp="20", kind="CE") -> pe.ShortLeg:
    return pe.ShortLeg(D(strike), D(delta), D(ltp), kind, expiry)


@pytest.mark.parametrize(("tid", "last", "other", "cmp", "kw"), [
    ("T-01", "1.0", "0.3", "le", {}),  # 0.64 % away: inside the expiry-day limit, outside next week's own
    ("T-01b", "200", "70", "le", {}),  # 150 points
    ("T-03", "0.25", "0.40", "ge", {"delta": "0.30"}),
    ("T-09", "25", "3", "le", {"ltp": "20"}),
])
def test_next_weeks_short_is_not_judged_by_this_weeks_expiry_day(tid, last, other, cmp, kw):
    body = _body(tid, last, other, cmp=cmp)
    far = _short(23650, NEXT, **kw)
    today_far = _short(24500, TODAY, delta="0.01", ltp="50")  # this week's own short is far from every limit
    ev = _run(body, far, today_far)
    assert _all_quiet(ev), ev.results
    own_day = _run(body, far, today=NEXT)  # on ITS expiry day it fires
    assert isinstance(_flag(own_day), pe.Flag) and _flag(own_day).trigger_id == tid


def test_the_tightening_applies_only_to_the_leg_expiring_today():
    body = _body("T-01", "0.3", "0.3", cmp="le")
    body["tightened"] = ["T-01"]
    far = _short(23575, NEXT)  # 0.32 % away: inside 0.36 (tightened), outside 0.3
    ev = _run(body, far, _short(24500, TODAY), tighten="20")
    assert _all_quiet(ev)
    own = _run(body, _short(23575, TODAY), _short(24500, NEXT), tighten="20")
    assert isinstance(_flag(own, TODAY), pe.Flag) and _flag(own, TODAY).threshold == D("0.36")


def test_a_later_leg_still_fires_by_its_own_limit_and_names_its_own_stage():
    body = _body("T-03", "0.40", "0.30", cmp="ge")
    ev = _run(body, _short(23650, NEXT, delta="0.31"), _short(24500, TODAY, delta="0.05"))
    hit = _flag(ev, NEXT)
    assert isinstance(hit, pe.Flag) and hit.threshold == D("0.30") and hit.stage_name == "Early"
    assert _flag(ev, TODAY) is None and "r1.x261103" in ev.clear


def test_a_leg_whose_own_reading_is_missing_is_not_checked():
    body = _body("T-03", "0.25", "0.40", cmp="ge")
    far = pe.ShortLeg(D(23650), None, D("20"), "CE", NEXT)
    ev = _run(body, far, _short(24500, TODAY, delta="0.05"))
    got = _flag(ev, NEXT)
    assert isinstance(got, pe.NotChecked) and got.code == f"{pe.P}missing_short_delta"
    assert "r1.x261110" not in ev.clear and "r1.x261103" in ev.clear  # this week's own leg was read, and says so


def test_one_expiry_reads_as_before():
    body = _body("T-03", "0.25", "0.40", cmp="ge")
    with_expiry = _run(body, _short(23650, TODAY, delta="0.30"), _short(23300, TODAY, delta="0.10", kind="PE"))
    bare = (pe.ShortLeg(D(23650), D("0.30"), D("20"), "CE"), pe.ShortLeg(D(23300), D("0.10"), D("20"), "PE"))
    without = _run(body, *bare)
    assert with_expiry == without and _flag(with_expiry).members[0].at is None


def test_the_one_expiry_day_of_a_trade():
    expiry_day_of = approaches.expiry_day_of
    assert expiry_day_of(TODAY, TODAY, [NEXT]) == NEXT  # only a bought leg expires today: not its expiry day
    assert expiry_day_of(TODAY, TODAY, [TODAY, NEXT]) == TODAY
    assert expiry_day_of(NEXT, TODAY, [TODAY, NEXT]) == NEXT
    assert expiry_day_of(TODAY, TODAY, []) == TODAY  # nothing sold: the nearest leg, as before


def _timed(today, *shorts, hhmm="14:45"):
    body = _ic()
    body["triggers"]["T-10b"] |= {"on": True, "weekly": ["14:30", "14:30", "14:30"]}
    body["rules"] = [{"id": "r1", "any_of": ["T-10b"]}]
    body["day_rules"] = []
    body.get("guards", {}).pop("time_exit", None)
    return _run(body, *shorts, today=today, hhmm=hhmm)


def test_the_time_exit_waits_for_a_sold_legs_own_expiry_day():
    got = _flag(_timed(TODAY, _short(23650, NEXT)))  # only a bought leg expires today
    assert isinstance(got, pe.NotChecked) and got.code == "adjust_trigger_waits_expiry_day"
    assert dict(got.slots) == {"day": NEXT}
    assert isinstance(_flag(_timed(NEXT, _short(23650, NEXT))), pe.Flag)
    assert isinstance(_flag(_timed(TODAY, _short(23650, TODAY), _short(23300, NEXT, kind="PE")), TODAY), pe.Flag)


def test_the_time_exit_approach_waits_for_a_sold_legs_own_expiry_day():
    position, chain, spot = inputs(load("ADJ-09"))  # expiry day, past 14:30
    exits = ExitInputs(None, "14:30", "14:45")
    assert build_approach(position, chain, spot, "A-35", CFG, exits=exits).refusal is None
    later = position.today + datetime.timedelta(days=7)
    rows = [*chain, *(replace(r, expiry=later, tradingsymbol="N" + r.tradingsymbol) for r in chain)]
    moved = tuple(replace(x, expiry=later, tradingsymbol="N" + x.tradingsymbol) if x.side == "SELL" else x
                  for x in position.legs)
    got = build_approach(replace(position, legs=moved), rows, spot, "A-35", CFG, exits=exits)
    assert got.refusal is not None and "14:30" in got.refusal


def test_buying_back_cheap_shorts_reads_each_legs_own_limit():
    position, chain, spot = inputs(load("ADJ-09"))
    later = position.today + datetime.timedelta(days=7)
    rows = [*chain, *(replace(r, expiry=later, tradingsymbol="N" + r.tradingsymbol) for r in chain)]
    legs = tuple(replace(x, expiry=later, tradingsymbol="N" + x.tradingsymbol) if x.type == "CE" else x
                 for x in position.legs)
    high = (D("1000"), "le")
    low = (D("0.01"), "le")
    exits = ExitInputs(high, None, "14:45", t09_by_expiry=((later, low),))
    got = build_approach(replace(position, legs=legs), rows, spot, "A-27", CFG, exits=exits)
    assert got.refusal is None and [t.tradingsymbol for t in got.trades] == [
        x.tradingsymbol for x in legs if x.side == "SELL" and x.type == "PE"]


def test_the_exit_inputs_carry_each_expirys_own_t09():
    body = _ic()
    state = _state(shorts=(_short(23650, TODAY), _short(23300, NEXT, kind="PE")), expiry=TODAY, today=TODAY,
                   days_left=0)
    got = pe.exit_inputs(body, {}, state)
    assert got.t09 is not None and got.t09[0] == D("2")
    assert [(d, t[0]) for d, t in got.t09_by_expiry] == [(NEXT, D("3"))]


def test_with_nothing_fired_each_legs_own_reading_is_shown():
    body = _body("T-03", "0.40", "0.30", cmp="ge")
    ev = _run(body, _short(23650, NEXT, delta="0.29"), _short(24500, TODAY, delta="0.05"))
    shown = {v.rule_id: (v.value, v.threshold) for v in ev.values if v.rule_id.startswith("r1")}
    assert shown == {"r1.x261103": (D("0.05"), D("0.40")), "r1.x261110": (D("0.29"), D("0.30"))}


@pytest.mark.parametrize(("body", "near", "far", "today", "later"), [
    # this week's short is just past its own limit; next week's is far past its own
    (_body("T-03", "0.40", "0.30", cmp="ge"), _short(23650, TODAY, delta="0.42"),
     _short(23650, NEXT, delta="0.95"), ("0.42", "0.40"), ("0.95", "0.30")),
    (_body("T-01b", "200", "70", cmp="le"), _short(23600, TODAY), _short(23505, NEXT), ("100", "200"), ("5", "70")),
])
def test_every_fired_reading_is_reported_each_against_its_own_limit(body, near, far, today, later):
    ev = _run(body, near, far)
    for leg, (value, limit) in ((TODAY, today), (NEXT, later)):
        hit = _flag(ev, leg)
        assert isinstance(hit, pe.Flag) and (hit.value, hit.threshold) == (D(value), D(limit))


def test_every_breached_short_is_reported():
    body = _body("T-01", "1.0", "0.3", cmp="le")
    ev = _run(body, _short(23490, TODAY), _short(23300, NEXT))
    assert _flag(ev, TODAY).beyond == ("CE", D(23490), D(10)) and _flag(ev, NEXT).beyond == ("CE", D(23300), D(200))


# ---- the one expiry policy, both modes -------------------------------------------------------------------------------

EACH, FIRST = approaches.ExpiryMode.EACH_LEG, approaches.ExpiryMode.FIRST_EXPIRY


@pytest.mark.parametrize(("leg", "first", "each", "whole"), [
    (NEXT, TODAY, NEXT, TODAY), (TODAY, TODAY, TODAY, TODAY), (None, TODAY, TODAY, TODAY), (NEXT, None, NEXT, None)])
def test_the_policy_function_in_both_modes(leg, first, each, whole):
    assert approaches.judged_expiry(leg, first) == each
    assert approaches.judged_expiry(leg, first, FIRST) == whole


def test_the_trades_expiry_day_in_both_modes():
    assert approaches.expiry_day_of(TODAY, TODAY, [NEXT]) == NEXT
    assert approaches.expiry_day_of(TODAY, TODAY, [NEXT], FIRST) == TODAY


@pytest.mark.parametrize(("tid", "last", "other", "cmp", "kw"), [
    ("T-01", "1.0", "0.3", "le", {}), ("T-03", "0.25", "0.40", "ge", {"delta": "0.30"}),
    ("T-09", "25", "3", "le", {"ltp": "20"}), ("T-01b", "200", "70", "le", {})])
def test_the_evaluator_judges_the_whole_trade_from_the_first_expiry_when_told(tid, last, other, cmp, kw):
    body = _body(tid, last, other, cmp=cmp)
    legs = (_short(23650, NEXT, **kw), _short(24500, TODAY, delta="0.01", ltp="50"))
    assert _all_quiet(_run(body, *legs, expiry_mode=EACH))
    hit = _flag(_run(body, *legs, expiry_mode=FIRST))
    assert isinstance(hit, pe.Flag) and hit.threshold == D(last)


def test_the_time_exit_and_close_rule_in_both_modes():
    far = _short(23505, NEXT)  # only a bought leg expires today
    body = _ic()
    body["day_rules"] = [r for r in body["day_rules"] if r.get("action") == pe.DAY_ACTION_PREPARE_EXIT]
    state = _state(shorts=(far,), expiry=TODAY, today=TODAY, days_left=0, hhmm="14:45", spot="23500")
    for mode, fired in ((EACH, False), (FIRST, False)):  # a later short never expires today, in either mode
        (got,) = pe.day_answers(body, replace(state, expiry_mode=mode))
        assert got.hit is not None and got.hit.fired is fired
    assert pe.trade_expiry_day(state) == NEXT
    assert pe.trade_expiry_day(replace(state, expiry_mode=FIRST)) == TODAY
    position, chain, spot = inputs(load("ADJ-09"))
    later = position.today + datetime.timedelta(days=7)
    rows = [*chain, *(replace(r, expiry=later, tradingsymbol="N" + r.tradingsymbol) for r in chain)]
    moved = replace(position, legs=tuple(replace(x, expiry=later, tradingsymbol="N" + x.tradingsymbol)
                                         if x.side == "SELL" else x for x in position.legs))
    each = build_approach(moved, rows, spot, "A-35", CFG, exits=ExitInputs(None, "14:30", "14:45"))
    whole = build_approach(moved, rows, spot, "A-35", CFG,
                           exits=ExitInputs(None, "14:30", "14:45", expiry_mode=FIRST))
    assert each.refusal is not None and whole.refusal is None


def test_the_exit_inputs_carry_no_later_stage_from_the_first_expiry():
    state = _state(shorts=(_short(23650, TODAY), _short(23300, NEXT, kind="PE")), expiry=TODAY, today=TODAY,
                   days_left=0, expiry_mode=FIRST)
    got = pe.exit_inputs(_ic(), {}, state)
    assert got.t09_by_expiry == () and got.expiry_mode is FIRST


def test_a_single_expiry_trade_reads_the_same_in_both_modes():
    body = _body("T-03", "0.25", "0.40", cmp="ge")
    legs = (_short(23650, TODAY, delta="0.30"), _short(23300, TODAY, delta="0.10", kind="PE"))
    assert _run(body, *legs, expiry_mode=EACH) == _run(body, *legs, expiry_mode=FIRST)


# ---- a monthly sold leg reads the monthly numbers (weekly and monthly are separate settings) ------------------------


@pytest.mark.parametrize(("tid", "last", "other", "cmp", "kw"), [
    ("T-01", "1.0", "0.3", "le", {}), ("T-01b", "200", "70", "le", {}),
    ("T-03", "0.25", "0.40", "ge", {"delta": "0.30"}), ("T-09", "25", "3", "le", {"ltp": "20"})])
def test_a_later_monthly_sold_leg_reads_the_monthly_numbers(tid, last, other, cmp, kw):
    body = _body(tid, other, other, cmp=cmp)  # weekly: never fires
    body["triggers"][tid]["monthly"] = [last] * len(body["stages"]["monthly"])
    monthly = replace(_short(23650, NEXT, **kw), expiry_kind="monthly")
    hit = _flag(_run(body, monthly, _short(24500, TODAY, delta="0.01", ltp="50")), NEXT)
    assert isinstance(hit, pe.Flag) and hit.trigger_id == tid and hit.threshold == D(last)
    weekly = replace(monthly, expiry_kind="weekly")
    assert _all_quiet(_run(body, weekly, _short(24500, TODAY, delta="0.01", ltp="50")))


def test_a_later_leg_whose_kind_is_not_known_is_not_checked():
    body = _body("T-03", "0.25", "0.40", cmp="ge")
    far = replace(_short(23650, NEXT, delta="0.95"), expiry_kind="")
    got = _flag(_run(body, far, _short(24500, TODAY, delta="0.05")), NEXT)
    assert isinstance(got, pe.NotChecked) and got.code == f"{pe.P}missing_days_left"
