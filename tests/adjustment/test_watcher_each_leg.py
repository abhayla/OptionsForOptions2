"""#640: a day rule judges only the legs that expire today. #764: an unknown comparison word is "not checked", never
"checked, not met". Pure: no DB, no clock read."""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo.adjustment import playbook_eval as pe

from tests.adjustment.test_day_rules import GAP, RID, _day, _ic, _state, _value

TODAY = datetime.date(2026, 11, 3)
NEXT = datetime.date(2026, 11, 10)
TODAYS = f"{RID}.x261103"  # ADR-360 (8): on a trade with two expiries the rule is kept for today's own legs


def _two_expiries(put: tuple[str, datetime.date], call: tuple[str, datetime.date], *,
                  put_ltp: str = "1.95", call_ltp: str = "60") -> pe.StrategyState:
    shorts = (pe.ShortLeg(D(put[0]), D("0.01"), D(put_ltp), "PE", put[1]),
              pe.ShortLeg(D(call[0]), D("0.40"), D(call_ltp), "CE", call[1]))
    return _state(shorts=shorts, expiry=TODAY, today=TODAY)


def test_640_a_short_of_a_later_week_never_fires_the_expiry_day_close():
    ev = pe.evaluate(_ic(), _two_expiries(("22600", TODAY), ("23450", NEXT)), gap_until=GAP)  # spot 23400: next week's
    assert [(v.rule_id, v.fired) for v in ev.values if v.rule_id.startswith(RID)] == [(TODAYS, False)]
    assert TODAYS in ev.clear and not [r for r in ev.results if r.rule_id.startswith(RID)]  # today's put short is far
    later = _two_expiries(("23350", NEXT), ("23450", NEXT))  # only a long leg expires today
    ev = pe.evaluate(_ic(), later, gap_until=GAP)
    assert _value(ev).fired is False and RID in ev.clear  # a reading, so an open alert clears after a roll


def test_640_todays_short_within_the_limit_fires_and_a_later_far_short_is_not_named():
    ev = pe.evaluate(_ic(), _two_expiries(("23350", TODAY), ("24500", NEXT), call_ltp="1.00"), gap_until=GAP)
    (v,) = [x for x in ev.values if x.rule_id.startswith(RID)]
    assert v.rule_id == TODAYS
    assert v.fired is True and v.approaches == ("A-28",)  # A-27 is for a cheap far short that expires today


def test_640_two_shorts_expiring_today_are_judged_as_before():
    ev = pe.evaluate(_ic(), _two_expiries(("22600", TODAY), ("23410", TODAY), put_ltp="1"), gap_until=GAP)
    assert _value(ev).fired is True and _value(ev).approaches == ("A-28", "A-27")


@pytest.mark.parametrize("cmp", ["gt", "lt", "GE", "", None])
def test_764_an_unknown_comparison_word_is_not_checked(cmp):
    body = _ic()
    body["triggers"]["T-01"]["cmp"] = cmp
    body["triggers"]["T-01"]["on"] = True
    body["rules"] = [{"id": "r1", "any_of": ["T-01"]}]
    ev = pe.evaluate(body, _state(days_left=3, hhmm="11:00"), gap_until=GAP)
    got = [r for r in ev.results if r.rule_id == "r1"]
    assert [type(r).__name__ for r in got] == ["NotChecked"] and got[0].code == f"{pe.P}not_evaluated", got
    assert "r1" not in ev.clear


@pytest.mark.parametrize("cmp", ["gt", "", None])
def test_764_a_breached_short_is_never_not_checked(cmp):  # ADR-268
    body = _ic()
    body["triggers"]["T-01"] |= {"cmp": cmp, "on": True}
    body["rules"] = [{"id": "r1", "any_of": ["T-01"]}]
    shorts = (pe.ShortLeg(D(23450), D("0.60"), D("90"), "CE"),)  # spot 23500 is beyond the sold call
    ev = pe.evaluate(body, _state(spot="23500", days_left=3, hhmm="11:00", shorts=shorts), gap_until=GAP)
    assert [type(r).__name__ for r in ev.results if r.rule_id == "r1"] == ["Flag"]
