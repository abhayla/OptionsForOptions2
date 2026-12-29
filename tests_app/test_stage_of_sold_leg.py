"""ADR-360 on the check's own state (``adjustment_check.state_of``): each expiry's weekly / monthly kind, and the stage
whole-trade limits are read at. Pure: no DB, stated inputs."""
from __future__ import annotations

import datetime
from dataclasses import replace
from decimal import Decimal as D

import pytest
from ofo import settings
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import preferences
from ofo.adjustment.approaches import ExpiryMode, Position, PositionLeg
from ofo.marketdata.spot_source import SpotAnswer
from ofo_app import adjustment_check as check
from ofo_app import settings_in_force as sif
from ofo_app.routes import adjustment_plan as plan_route
from ofo_app.routes.adjustment import MarketInputs, Tracked

from tests.adjustment.test_day_rules import _ic

TODAY = datetime.date(2026, 11, 3)
NEXT = datetime.date(2026, 11, 10)
MONTH = datetime.date(2026, 11, 24)
NOW = datetime.datetime(2026, 11, 3, 14, 0, tzinfo=check.IST)
CONFIG = preferences.from_values(settings.defaults()).approach


def _position(*legs: tuple[str, str, int, datetime.date]) -> Position:
    return Position("NIFTY", "weekly", TODAY, tuple(
        PositionLeg(side, kind, D(strike), expiry, 1, D(10), f"L{n}", lot=65) for n, (side, kind, strike, expiry) in
        enumerate(legs)))


def _market(**kw) -> MarketInputs:
    return MarketInputs((), {}, None, None, None, None, None, NOW, "weekly", **kw)


class _Values(dict):
    """The store's shape: the merged values, with the user's own on ``.own``."""

    def __init__(self, own: dict) -> None:
        super().__init__(own)
        self.own, self.admin = own, {}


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


# ---- whole-trade limits take their stage from the nearest SOLD leg, never from a bought leg -------------------------

#: a bought leg expires today; the nearest sold leg next week, the other sold leg in the monthly expiry
BOUGHT_FIRST = (("BUY", "CE", 23800, TODAY), ("SELL", "CE", 23600, NEXT), ("SELL", "PE", 23300, MONTH))
KINDS = {TODAY: "weekly", NEXT: "weekly", MONTH: "monthly"}


def test_the_stage_is_the_nearest_sold_legs_never_a_bought_legs():
    state = _state(_position(*BOUGHT_FIRST), _market(expiry_kinds=KINDS))
    assert (state.expiry, state.days_left, state.expiry_kind, state.first_expiry) == (NEXT, 7, "weekly", TODAY)


def test_a_nearer_monthly_sold_leg_gives_the_whole_trade_the_monthly_table():
    legs = (("BUY", "CE", 23800, TODAY), ("SELL", "CE", 23600, MONTH))
    state = _state(_position(*legs), _market(expiry_kinds={TODAY: "weekly", MONTH: "monthly"}))
    assert (state.expiry_kind, state.days_left) == ("monthly", 21)


def test_no_sold_leg_and_the_first_expiry_setting_read_as_before():
    bought = _state(_position(("BUY", "CE", 23800, TODAY), ("BUY", "PE", 23000, NEXT)), _market(expiry_kinds=KINDS))
    assert (bought.expiry, bought.days_left) == (TODAY, 0)
    first = _state(_position(*BOUGHT_FIRST), _market(expiry_kinds=KINDS),
                   _Values({"adjustments.two_expiry_day_basis": D(2)}))
    assert (first.expiry, first.days_left, first.expiry_mode) == (TODAY, 0, ExpiryMode.FIRST_EXPIRY)


@pytest.mark.parametrize(("tid", "cmp"), [("T-07", "ge"), ("T-03", "ge")])
def test_a_whole_trade_limit_is_read_at_the_sold_legs_stage(tid, cmp):
    body = _ic()
    body["triggers"][tid] |= {"on": True, "cmp": cmp, "weekly": ["50", "40", "30"]}
    state = _state(_position(*BOUGHT_FIRST), _market(expiry_kinds=KINDS))
    today = _state(_position(("SELL", "CE", 23600, TODAY)), _market(expiry_kinds=KINDS))
    stage = pe.stage_of(body, "weekly", 7)
    assert pe.limit_in_force(body, state, tid) == D(["50", "40", "30"][stage])
    assert pe.limit_in_force(body, today, tid) == D(30)


def test_the_expiry_day_close_rule_still_answers_when_only_a_bought_leg_expires_today():
    state = _state(_position(*BOUGHT_FIRST), _market(expiry_kinds=KINDS))
    body = _ic()
    body["day_rules"] = [r for r in body["day_rules"] if r.get("action") == pe.DAY_ACTION_PREPARE_EXIT]
    (got,) = pe.day_answers(body, replace(state, hhmm="14:45"))
    assert got.hit is not None and got.hit.fired is False  # a reading: an open alert clears after a roll


def test_the_stop_and_exit_inputs_and_starting_point_use_the_sold_legs_stage():
    position, market = _position(*BOUGHT_FIRST), _market(expiry_kinds=KINDS)
    money = sif.money_inputs(Tracked(position, None, None), market, None)
    assert (money.at.expiry_kind, money.at.days_left) == ("weekly", 7)
    first = sif.money_inputs(Tracked(position, None, None), market, None, ExpiryMode.FIRST_EXPIRY)
    assert first.at.days_left == 0
    body = _ic()
    body["triggers"]["T-09"] |= {"on": True, "weekly": ["7", "5", "1"]}
    exits = check.exit_inputs_of(check.guards_of_body(body), position, NOW, kinds=KINDS)
    assert exits.t09[0] == D(["7", "5", "1"][pe.stage_of(body, "weekly", 7)])
    entry = check._entry_state(NOW, D(23500), D("0.12"), _state(position, market), position)
    assert (entry.expiry, entry.days_left) == (NEXT, 7)


@pytest.mark.asyncio
async def test_the_plan_sheet_reads_and_writes_the_row_of_the_sold_leg():
    position = _position(("BUY", "CE", 23800, TODAY), ("SELL", "CE", 23600, MONTH))
    market = _market(expiry_kinds={TODAY: "weekly", MONTH: "monthly"})
    got = await plan_route._known_kind(None, Tracked(position, None, None), market)
    assert got.kind == "monthly"


# ---- both sides equally near: the line says so and picks neither -------------------------------------------------


def test_the_condition_line_says_both_sides_are_equally_near():
    line = check.condition_line("T-01", "Spot near a short", "%", "0.3", "0.5", side="both")
    assert "both sides equally near" in str(line) and "side tested" not in str(line)


def test_the_nearest_expiry_keeps_the_positions_stored_kind_when_the_read_cannot_tell():
    """The worker's read says "" (no future listed); the position carries the kind it was stored with: still checked."""
    position = _position(("SELL", "CE", 23600, TODAY), ("SELL", "PE", 23300, MONTH))
    market = MarketInputs((), {}, None, None, None, None, None, NOW, "", expiry_kinds={TODAY: "", MONTH: "monthly"})
    state = _state(position, market)
    assert (state.expiry_kind, state.days_left) == ("weekly", 0)
    assert [x.expiry_kind for x in state.shorts] == ["weekly", "monthly"]


def test_a_position_with_no_legs_still_states_its_alert_lines():
    market = _market(expiry_kinds={TODAY: "weekly"})
    assert check.alert_lines_of(_ic(), _position(), market, CONFIG) == {}
