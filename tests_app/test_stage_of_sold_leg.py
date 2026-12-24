"""ADR-360 on the check's own state (``adjustment_check.state_of``): each expiry's weekly / monthly kind, and the stage
whole-trade limits are read at. Pure: no DB, stated inputs."""
from __future__ import annotations

import datetime
from decimal import Decimal as D

from ofo import settings
from ofo.adjustment import preferences
from ofo.adjustment.approaches import Position, PositionLeg
from ofo.marketdata.spot_source import SpotAnswer
from ofo_app import adjustment_check as check
from ofo_app.routes.adjustment import MarketInputs, Tracked

from tests.adjustment.test_day_rules import _ic

TODAY = datetime.date(2026, 11, 3)
NEXT = datetime.date(2026, 11, 10)
MONTH = datetime.date(2026, 11, 24)
NOW = datetime.datetime(2026, 11, 3, 14, 0, tzinfo=check.IST)
CONFIG = preferences.from_values(settings.defaults()).approach


def _position(*legs: tuple[str, str, int, datetime.date]) -> Position:
    return Position("NIFTY", 65, "weekly", TODAY, tuple(
        PositionLeg(side, kind, D(strike), expiry, 1, D(10), f"L{n}") for n, (side, kind, strike, expiry) in
        enumerate(legs)))


def _market(**kw) -> MarketInputs:
    return MarketInputs((), {}, None, None, None, None, None, NOW, "weekly", **kw)


def _state(position: Position, market: MarketInputs, user_values=None):
    spot = SpotAnswer(D(23500), None, None)
    return check.state_of(Tracked(position, None, None), market, spot, None, None, True, _ic(), config=CONFIG,
                          user_values=user_values, strategy_layer=None, entry_facts=None, resolved=None)


CALENDAR = (("SELL", "CE", 23600, TODAY), ("SELL", "PE", 23300, MONTH))


def test_each_short_states_its_own_expiry_kind():
    state = _state(_position(*CALENDAR), _market(expiry_kinds={TODAY: "weekly", MONTH: "monthly"}))
    assert [(x.expiry, x.expiry_kind) for x in state.shorts] == [(TODAY, "weekly"), (MONTH, "monthly")]


def test_a_kind_the_market_does_not_state_for_a_later_expiry_is_not_known_never_the_nearest_ones():
    state = _state(_position(*CALENDAR), _market(expiry_kinds={TODAY: "weekly"}))
    assert [x.expiry_kind for x in state.shorts] == ["weekly", ""]


def test_the_roll_alert_lines_of_a_monthly_expiry_read_the_monthly_numbers():
    body = _ic()
    body["triggers"]["T-01"] |= {"on": True, "weekly": ["0.3"] * 3,
                                 "monthly": ["2.0"] * len(body["stages"]["monthly"])}
    lines = check.alert_lines_of(body, _position(*CALENDAR),
                                 _market(expiry_kinds={TODAY: "weekly", MONTH: "monthly"}), CONFIG)
    assert (lines[TODAY].percent, lines[MONTH].percent) == (D("0.3"), D("2.0"))


def test_the_exit_inputs_read_a_monthly_shorts_own_t09():
    body = _ic()
    body["triggers"]["T-09"] |= {"on": True, "weekly": ["2", "2", "2"],
                                 "monthly": ["9"] * len(body["stages"]["monthly"])}
    got = check.exit_inputs_of(check.guards_of_body(body), _position(*CALENDAR), NOW,
                               kinds={TODAY: "weekly", MONTH: "monthly"})
    assert got.t09[0] == D(2) and [(d, t[0]) for d, t in got.t09_by_expiry] == [(MONTH, D(9))]
