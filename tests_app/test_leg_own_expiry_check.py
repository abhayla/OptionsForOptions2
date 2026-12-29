"""ADR-360 on the check's own inputs (screen and worker share them): tightening, roll alert lines and the starting
point judge each sold leg by its own expiry. Pure: no DB."""
from __future__ import annotations

import datetime
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.adjustment.approaches import ExpiryMode, Position, PositionLeg, strictest
from ofo_app import adjustment_check as check

from tests.adjustment.test_day_rules import _ic

PREFS = SimpleNamespace(near_level_percent=D(1))  # the one preference these lines read
EACH, FIRST = ExpiryMode.EACH_LEG, ExpiryMode.FIRST_EXPIRY
TODAY = datetime.date(2026, 11, 3)
NEXT = datetime.date(2026, 11, 10)
BODY = {"day_rules": [{"on": True, "action": 4, "when": "expiry", "percent": "20", "at": "13:00"}]}


def _position(*legs: tuple[str, datetime.date]) -> Position:
    return Position("NIFTY", "weekly", TODAY, tuple(
        PositionLeg(side, "CE", D(23600 + n * 100), expiry, 1, D(10), f"L{n}", lot=65)
        for n, (side, expiry) in enumerate(legs)))


def test_the_tightening_is_due_only_when_a_sold_leg_expires_today():
    due = check._trade_tighten
    assert due(BODY, _position(("SELL", TODAY), ("BUY", TODAY)), TODAY, "14:00") == D(20)
    assert due(BODY, _position(("SELL", NEXT), ("BUY", TODAY)), TODAY, "14:00") is None
    assert due(BODY, _position(("BUY", TODAY)), TODAY, "14:00") == D(20)  # nothing sold: the nearest leg, as before


def test_the_starting_point_states_each_short_with_its_own_expiry_only_when_there_are_two():
    state = SimpleNamespace(expiry_kind="weekly", days_left=0, adjustments_used=0, s02_delta_per_lot=None,
                            expiry_mode=EACH)
    clock = datetime.datetime(2026, 11, 3, 10, 0, tzinfo=check.IST)
    two = check._entry_state(clock, D(23500), D("0.12"), state,
                             _position(("SELL", TODAY), ("SELL", NEXT)))
    assert [x.expiry for x in two.shorts] == [TODAY, NEXT] and (two.today, two.expiry) == (TODAY, TODAY)
    one = check._entry_state(clock, D(23500), D("0.12"), state, _position(("SELL", TODAY)))
    assert [x.expiry for x in one.shorts] == [None] and (one.today, one.expiry) == (None, None)


# ---- ADR-360 policy in both modes on the check's inputs --------------------------------------------------------------


def test_the_tightening_in_both_modes():
    position = _position(("SELL", NEXT), ("BUY", TODAY))
    assert check._trade_tighten(BODY, position, TODAY, "14:00", EACH) is None
    assert check._trade_tighten(BODY, position, TODAY, "14:00", FIRST) == D(20)


def test_the_roll_alert_lines_in_both_modes():
    market = SimpleNamespace(now=datetime.datetime(2026, 11, 3, 14, 0, tzinfo=check.IST), expiry_kind="weekly",
                             chain=())
    position = _position(("SELL", TODAY), ("SELL", NEXT))
    body = _ic()
    body["triggers"]["T-01"]["weekly"] = ["0.3", "0.3", "1.0"]  # the user's expiry-day distance is the wider one
    each = check.alert_lines_of(body, position, market, PREFS, EACH)
    first = check.alert_lines_of(body, position, market, PREFS, FIRST)
    assert each == check.alert_lines_of(body, position, market, PREFS)
    assert first[TODAY] == each[TODAY] and first[NEXT] == strictest(each[NEXT], each[TODAY]) != each[NEXT]


def test_the_starting_point_in_both_modes():
    state = SimpleNamespace(expiry_kind="weekly", days_left=0, adjustments_used=0, s02_delta_per_lot=None,
                            expiry_mode=FIRST)
    clock = datetime.datetime(2026, 11, 3, 10, 0, tzinfo=check.IST)
    got = check._entry_state(clock, D(23500), D("0.12"), state, _position(("SELL", TODAY), ("SELL", NEXT)))
    assert [x.expiry for x in got.shorts] == [None, None] and (got.today, got.expiry) == (None, None)
    assert got.expiry_mode is FIRST


@pytest.mark.parametrize(("mode", "later"), [(EACH, [NEXT]), (FIRST, [])])
def test_the_exit_inputs_in_both_modes(mode, later):
    got = check.exit_inputs_of(check.guards_of_body(_ic()), _position(("SELL", TODAY), ("SELL", NEXT)),
                               datetime.datetime(2026, 11, 3, 14, 45, tzinfo=check.IST), mode)
    assert [d for d, _ in got.t09_by_expiry] == later and got.expiry_mode is mode
    assert got.close_within_pct == D("0.3")
