"""ADR-361: on expiry day, a condor whose other side expires later offers closing just the side in danger (A-28): the
sold leg and the bought leg that covers it, always together. ADJ-09 (expiry day, 14:45; the call short is the nearer
one to the index) with one side moved to the next week. Pure: no DB."""
from __future__ import annotations

import datetime
from dataclasses import replace

import pytest
from ofo.adjustment.approaches import APPROACH_IDS, build_approach
from ofo.errors import render
from test_adjust_scenarios import load
from test_approaches import CFG, inputs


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
