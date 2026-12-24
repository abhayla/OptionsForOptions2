"""ADR-361 (6): two sold sides exactly equally near the index -> the app picks neither and offers both, each with its
own cover, buy-back first. ADJ-09 (call short 23450, put short 22600: the midpoint is 23025). Pure: no DB."""
from __future__ import annotations

import datetime
from dataclasses import replace
from decimal import Decimal as D

import pytest
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import ExitInputs, ExpiryMode, build_approach, side_variants
from ofo.adjustment.approaches import tested_side as side_under_test  # a bare test_* name would be collected
from ofo.errors import render
from test_adjust_scenarios import load
from test_approaches import CFG, inputs

from tests.adjustment.test_close_tested_side_two_expiries import _two_weeks

MIDPOINT = D(23025)


def _condor():
    return inputs(load("ADJ-09"))[:2]


def _fly():
    position, chain = _condor()
    return replace(position, legs=tuple(replace(x, strike=D(23050)) if x.side == "SELL" else x
                                        for x in position.legs)), chain


@pytest.mark.parametrize("approach", ["A-01", "A-05", "A-29", "A-28", "A-02", "A-04", "A-26"])
def test_at_the_midpoint_every_one_side_approach_is_offered_for_both_sides_and_never_for_one(approach):
    position, chain = _condor()
    assert side_under_test(position, MIDPOINT) == "both"
    assert side_variants(position, MIDPOINT, approach) == (f"{approach}.call", f"{approach}.put")
    got = build_approach(position, chain, MIDPOINT, approach, CFG)
    assert got.refusal == render("adjust_sides_equally_near").what_happened and got.trades == ()


@pytest.mark.parametrize(("side", "kind"), [("call", "CE"), ("put", "PE")])
def test_each_variant_closes_that_sides_sold_leg_and_cover_buy_back_first(side, kind):
    position, chain = _condor()
    got = build_approach(position, chain, MIDPOINT, f"A-28.{side}", CFG)
    assert got.refusal is None, got.refusal
    assert (got.id, got.side) == (f"A-28.{side}", side)
    assert [t.action for t in got.trades] == ["BUY", "SELL"] and {t.type for t in got.trades} == {kind}
    assert {x.type for x in got.after} == {"CE", "PE"} - {kind}


@pytest.mark.parametrize("approach", ["A-36", "A-31", "A-11", "A-28"])
def test_off_the_midpoint_nothing_changes(approach):
    position, chain = _condor()
    assert side_variants(position, MIDPOINT + 1, approach) == (approach,)
    assert side_under_test(position, MIDPOINT + 1) == "call" and side_under_test(position, MIDPOINT - 1) == "put"


def test_a_whole_trade_approach_has_no_side_variants_at_the_midpoint():
    position, _ = _condor()
    assert side_variants(position, MIDPOINT, "A-31") == ("A-31",)


def test_an_iron_fly_is_tied_only_with_the_index_exactly_at_its_strike():
    position, _ = _fly()
    assert side_under_test(position, D(23050)) == "both"
    assert side_under_test(position, D(22850)) == "put" and side_under_test(position, D(23250)) == "call"


@pytest.mark.parametrize("later", ["CE", "PE"])
def test_two_expiries_at_the_midpoint_both_sides_are_offered(later):
    position, rows, _ = _two_weeks(later)
    exits = ExitInputs(hhmm="14:45")
    assert side_variants(position, MIDPOINT, "A-28", exits) == ("A-28.call", "A-28.put")
    assert build_approach(position, rows, MIDPOINT, "A-28", CFG, exits=exits).refusal \
        == render("adjust_sides_equally_near").what_happened
    for side, kind in (("call", "CE"), ("put", "PE")):
        got = build_approach(position, rows, MIDPOINT, f"A-28.{side}", CFG, exits=exits)
        assert got.refusal is None, got.refusal
        assert [t.action for t in got.trades] == ["BUY", "SELL"] and {t.type for t in got.trades} == {kind}
        assert len({t.expiry for t in got.trades}) == 1


def test_two_expiries_not_tied_or_not_offered_has_no_variants():
    position, _, spot = _two_weeks()
    assert side_variants(position, spot, "A-28") == ("A-28",)
    first = ExitInputs(expiry_mode=ExpiryMode.FIRST_EXPIRY)
    assert side_variants(position, MIDPOINT, "A-28", first) == ("A-28",)
    day_before = replace(position, today=position.today - datetime.timedelta(days=1))
    assert side_variants(day_before, MIDPOINT, "A-28") == ("A-28",)
    pair, _, _ = _two_weeks(only="SELL")
    assert side_variants(pair, MIDPOINT, "A-28") == ("A-28",)


def _short(strike: int, kind: str) -> pe.ShortLeg:
    return pe.ShortLeg(D(strike), None, None, kind)


def test_the_live_checks_tested_side_says_both_on_a_tie():
    near = pe.nearest_short_side
    pair = (_short(23450, "CE"), _short(22600, "PE"))
    assert near(MIDPOINT, pair) == "both" and near(MIDPOINT + 1, pair) == "CE" and near(MIDPOINT - 1, pair) == "PE"
    fly = (_short(23050, "CE"), _short(23050, "PE"))
    assert near(D(23050), fly) == "both" and near(D(23000), fly) == "PE" and near(D(23100), fly) == "CE"
