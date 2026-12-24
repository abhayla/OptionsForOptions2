"""ADR-360 on the check's own inputs (screen and worker share them): tightening, roll alert lines and the starting
point judge each sold leg by its own expiry. Pure: no DB."""
from __future__ import annotations

import datetime
from decimal import Decimal as D
from types import SimpleNamespace

from ofo.adjustment.approaches import Position, PositionLeg
from ofo_app import adjustment_check as check

TODAY = datetime.date(2026, 11, 3)
NEXT = datetime.date(2026, 11, 10)
BODY = {"day_rules": [{"on": True, "action": 4, "when": "expiry", "percent": "20", "at": "13:00"}]}


def _position(*legs: tuple[str, datetime.date]) -> Position:
    return Position("NIFTY", 65, "weekly", TODAY, tuple(
        PositionLeg(side, "CE", D(23600 + n * 100), expiry, 1, D(10), f"L{n}")
        for n, (side, expiry) in enumerate(legs)))


def test_the_tightening_is_due_only_when_a_sold_leg_expires_today():
    due = check._trade_tighten
    assert due(BODY, _position(("SELL", TODAY), ("BUY", TODAY)), TODAY, "14:00") == D(20)
    assert due(BODY, _position(("SELL", NEXT), ("BUY", TODAY)), TODAY, "14:00") is None
    assert due(BODY, _position(("BUY", TODAY)), TODAY, "14:00") == D(20)  # nothing sold: the nearest leg, as before


def test_the_starting_point_states_each_short_with_its_own_expiry_only_when_there_are_two():
    state = SimpleNamespace(expiry_kind="weekly", days_left=0, adjustments_used=0, s02_delta_per_lot=None)
    clock = datetime.datetime(2026, 11, 3, 10, 0, tzinfo=check.IST)
    two = check._entry_state(clock, D(23500), D("0.12"), state,
                             _position(("SELL", TODAY), ("SELL", NEXT)))
    assert [x.expiry for x in two.shorts] == [TODAY, NEXT] and (two.today, two.expiry) == (TODAY, TODAY)
    one = check._entry_state(clock, D(23500), D("0.12"), state, _position(("SELL", TODAY)))
    assert [x.expiry for x in one.shorts] == [None] and (one.today, one.expiry) == (None, None)
