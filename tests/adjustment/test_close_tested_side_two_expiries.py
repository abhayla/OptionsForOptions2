"""ADR-361: on expiry day, a condor whose other side expires later offers closing just the side in danger (A-28): the
sold leg and the bought leg that covers it, always together. ADJ-09 (expiry day, 14:45; the call short is the nearer
one to the index) with one side moved to the next week. Pure: no DB."""
from __future__ import annotations

import datetime
from dataclasses import replace
from decimal import Decimal as D

import pytest
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import APPROACH_IDS, ExitInputs, ExpiryMode, build_approach
from ofo.errors import render
from test_adjust_scenarios import load
from test_approaches import CFG, inputs

from tests.adjustment.test_day_rules import _ic, _state


def _two_weeks(later_side: str = "PE", *, only: str | None = None):
    """ADJ-09 with the ``later_side`` legs (``only``: just that BUY / SELL one) on the next week."""
    position, chain, spot = inputs(load("ADJ-09"))
    later = position.today + datetime.timedelta(days=7)
    rows = [*chain, *(replace(r, expiry=later, tradingsymbol="N" + r.tradingsymbol) for r in chain)]
    legs = tuple(replace(x, expiry=later, tradingsymbol="N" + x.tradingsymbol)
                 if x.type == later_side and only in (None, x.side) else x for x in position.legs)
    return replace(position, legs=legs), rows, spot


def test_it_closes_the_expiring_sold_leg_and_its_cover_together_buy_back_first():
    position, rows, spot = _two_weeks()
    got = build_approach(position, rows, spot, "A-28", CFG)
    assert got.refusal is None, got.refusal
    assert [(t.action, str(t.strike), t.expiry) for t in got.trades] == [
        ("BUY", "23450", position.today), ("SELL", "23650", position.today)]  # the cover goes last
    assert got.side == "call" and got.after == tuple(x for x in position.legs if x.type == "PE")


def test_judged_from_the_first_expiry_the_two_expiry_trade_is_refused_as_before():
    """ADR-358 C5 value 2: no side of the trade is judged on its own, so there is no one-side close."""
    position, rows, spot = _two_weeks()
    got = build_approach(position, rows, spot, "A-28", CFG,
                         exits=ExitInputs(hhmm="14:45", expiry_mode=ExpiryMode.FIRST_EXPIRY))
    assert got.refusal == render("adjust_needs_two_spreads").what_happened and got.trades == ()


def test_no_other_two_spread_approach_is_offered():
    position, rows, spot = _two_weeks()
    for a in APPROACH_IDS:
        if a in ("A-01", "A-05", "A-29", "A-11", "A-02", "A-04", "A-26"):
            got = build_approach(position, rows, spot, a, CFG)
            assert got.refusal == render("adjust_needs_two_spreads").what_happened, a


@pytest.mark.parametrize("only", ["SELL", "BUY"])
def test_a_pair_that_would_need_guessing_is_refused_with_its_reason(only):
    position, rows, spot = _two_weeks(only=only)
    got = build_approach(position, rows, spot, "A-28", CFG)
    assert got.refusal == render("adjust_close_side_pair_unknown").what_happened and got.trades == ()


def test_the_index_nearer_the_later_side_is_refused_with_its_reason():
    position, rows, spot = _two_weeks("CE")  # the call short is the nearer one, and now it expires later
    got = build_approach(position, rows, spot, "A-28", CFG)
    assert got.refusal == render("adjust_close_side_far_is_nearer").what_happened and got.trades == ()


def test_not_before_the_expiry_day():
    position, rows, spot = _two_weeks()
    day_before = replace(position, today=position.today - datetime.timedelta(days=1))
    got = build_approach(day_before, rows, spot, "A-28", CFG)
    assert got.refusal == render("adjust_needs_two_spreads").what_happened


def test_one_expiry_is_unchanged():
    position, chain, spot = inputs(load("ADJ-09"))
    got = build_approach(position, chain, spot, "A-28", CFG)
    assert got.refusal is None and [t.action for t in got.trades] == ["BUY", "SELL"]
    assert got.after == tuple(x for x in position.legs if x.type == "PE")


def _fly(later_side: str, spot: str, within: str | None = None, approach: str = "A-28"):
    """ADJ-09 with both sold legs at 23050 (an iron fly), the ``later_side`` legs on the next week, the index at
    ``spot``, the user's close-within limit ``within``."""
    position, rows, _ = _two_weeks(later_side)
    legs = tuple(replace(x, strike=D(23050), tradingsymbol=f"{x.tradingsymbol}-FLY") if x.side == "SELL" else x
                 for x in position.legs)
    exits = ExitInputs(hhmm="14:45", close_within_pct=None if within is None else D(within))
    return build_approach(replace(position, legs=legs), rows, D(spot), approach, CFG, exits=exits)


@pytest.mark.parametrize(("spot", "itm_side"), [("22850", "PE"), ("23250", "CE")])
def test_a_shared_strike_tie_reads_which_short_is_in_the_money(spot, itm_side):
    today_side = itm_side
    other = "CE" if itm_side == "PE" else "PE"
    offered = _fly(other, spot)  # the in-the-money side expires today
    assert offered.refusal is None, offered.refusal
    assert offered.side == {"CE": "call", "PE": "put"}[today_side]
    assert {x.type for x in offered.after} == {other}
    refused = _fly(itm_side, spot)  # the side expiring today is the safe one
    assert refused.refusal == render("adjust_close_side_far_is_nearer").what_happened and refused.trades == ()


@pytest.mark.parametrize("later", ["CE", "PE"])
@pytest.mark.parametrize("within", [None, "0.3"])
def test_the_index_exactly_at_a_shared_strike_picks_neither_side(later, within):
    """ADR-361 (6) (changes (5)'s "neither side is offered", and the within-limit offer of one side only): the sides are
    equally near, so the plain approach picks none; each side's variant is offered."""
    got = _fly(later, "23050", within)
    assert got.refusal == render("adjust_sides_equally_near").what_happened and got.trades == ()
    for side in ("call", "put"):
        one = _fly(later, "23050", within, f"A-28.{side}")
        assert one.refusal is None and one.side == side and [t.action for t in one.trades] == ["BUY", "SELL"]


def _far_is_nearer(within: str | None):
    """The call short (23450) expires today; the put short (22600), next week, is nearer the index."""
    position, rows, _ = _two_weeks("PE")
    spot = D("22900")  # call 2.40 % away, put (22600) 1.31 % away
    exits = ExitInputs(hhmm="14:45", close_within_pct=None if within is None else D(within))
    return build_approach(position, rows, spot, "A-28", CFG, exits=exits)


@pytest.mark.parametrize(("within", "offered"), [
    (None, False), ("0.3", False), ("2.41", True), ("2.40", False)])
def test_within_the_users_own_close_within_limit_the_side_expiring_today_is_in_danger(within, offered):
    got = _far_is_nearer(within)
    if offered:
        assert got.refusal is None and got.side == "call"
    else:
        assert got.refusal == render("adjust_close_side_far_is_nearer").what_happened and got.trades == ()


def test_the_builder_reads_the_limit_the_alert_reads():
    body = _ic()  # the system playbook's close rule: 0.3 %
    state = _state(shorts=(pe.ShortLeg(D(23450), None, None, "CE", None),))
    assert pe.exit_inputs(body, {}, state).close_within_pct == D("0.3")
    for rule in body["day_rules"]:
        rule.pop("close_if_short_within_pct", None)
    assert pe.exit_inputs(body, {}, state).close_within_pct is None


@pytest.mark.parametrize(("within", "offered"), [("25", True), ("24.99", False)])
def test_exactly_at_the_limit_is_within_it(within, offered):
    position, rows, _ = _two_weeks("PE")  # spot 18760: the call short (23450) is exactly 25 % away
    got = build_approach(position, rows, D(18760), "A-28", CFG,
                         exits=ExitInputs(hhmm="14:45", close_within_pct=D(within)))
    assert (got.refusal is None) is offered, got.refusal
