"""A-23 (GC-IC1 step 4a): net delta over EVERY leg, lots to the nearest whole lot (not truncated), the lot size used,
the remaining delta stated, a leg with no delta named as not known (never 0)."""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D

import pytest
from ofo.adjustment import delta_neutral as dn

SHORT_STRANGLE = [dn.LegDelta("SELL 23500 CE", "SELL", 3, D("0.55"), lot=65),
                  dn.LegDelta("SELL 22700 PE", "SELL", 3, D("-0.05"), lot=65)]


def _figures(legs, lot, ce, pe):
    """One lot size everywhere (every leg, both ATM options and the future), as most positions have."""
    return dn.figures([replace(x, lot=lot) for x in legs], dn.AtmOption(ce, lot), dn.AtmOption(pe, lot), lot)


@pytest.mark.parametrize(("lot", "net", "future", "future_left"), [
    (65, D("-97.50"), 2, D("32.50")),  # 97.5 / 65 = 1.5 -> 2 (truncation would say 1)
    (75, D("-112.50"), 2, D("37.50")),  # 112.5 / 75 = 1.5 -> 2
])
def test_net_delta_sums_every_leg_and_the_future_lots_round_to_the_nearest_lot(lot, net, future, future_left):
    got = _figures(SHORT_STRANGLE, lot, D("0.50"), D("-0.50"))
    assert got.net_delta == net  # one leg only would give -107.25 / -123.75
    assert got.future == dn.Hedge(future, future_left)
    assert got.option_type == "CE"
    assert got.option == dn.Hedge(3, D("0"))  # 97.5 / 32.5 and 112.5 / 37.5 are exactly 3


def test_the_option_lots_round_down_below_a_half_and_state_what_is_left():
    got = _figures(SHORT_STRANGLE, 75, D("0.45"), D("-0.55"))
    assert got.option == dn.Hedge(3, D("-11.25"))  # 112.5 / 33.75 = 3.33 -> 3


def test_a_long_delta_position_is_brought_back_with_puts_and_a_short_future():
    got = _figures([dn.LegDelta("BUY 23500 CE", "BUY", 2, D("0.6"), lot=65)], 75, D("0.5"), D("-0.5"))
    assert (got.net_delta, got.option_type) == (D("90.0"), "PE")
    assert got.option == dn.Hedge(2, D("15.0"))  # 90 / 37.5 = 2.4 -> 2 long puts
    assert got.future == dn.Hedge(-1, D("15.0"))  # 1.2 -> 1 short future


def test_a_leg_with_no_delta_is_not_known_naming_the_leg():
    legs = [*SHORT_STRANGLE, dn.LegDelta("BUY 24000 CE", "BUY", 3, None, lot=65)]
    assert _figures(legs, 65, D("0.5"), D("-0.5")) == dn.NotKnown("BUY 24000 CE")


def test_an_atm_delta_not_known_still_gives_the_future():
    got = _figures(SHORT_STRANGLE, 65, None, D("-0.5"))
    assert got.option is None and got.future == dn.Hedge(2, D("32.50"))


@pytest.mark.parametrize("tiny", [D("0"), D("0.00004"), D("1e-30"), D("0.00005")])
@pytest.mark.parametrize("side", ["CE", "PE"])
def test_an_atm_delta_shown_as_zero_gives_no_option_figure(side, tiny):
    """0.0000 on the answer is 0: never millions of lots of an option whose delta is a float remainder."""
    legs = SHORT_STRANGLE if side == "CE" else [dn.LegDelta("BUY 23500 CE", "BUY", 2, D("0.6"), lot=65)]
    got = _figures(legs, 65, tiny, -tiny)
    assert (got.option_type, got.option) == (side, None)
    assert got.future.lots == (2 if side == "CE" else -1)  # the future figure is still given


def test_the_smallest_atm_delta_shown_above_zero_is_used_unrounded():
    got = _figures(SHORT_STRANGLE, 65, D("0.00006"), D("-0.5"))
    assert got.option is not None and got.option.lots == 25000  # noqa: PLR2004 - 97.5 / (65 x 0.00006); 0.0001: 15000


def test_a_lot_below_one_is_refused():
    with pytest.raises(ValueError, match="lot size"):
        _figures(SHORT_STRANGLE, 0, D("0.5"), D("-0.5"))


def test_two_lot_sizes_each_count_at_their_own_and_the_hedge_at_the_contract_it_names():
    """SELL 2 x 75 at 0.60 = -90; BUY 1 x 65 at 0.50 = +32.5; net -57.5. A 75-lot call of 0.50 moves 37.5 a lot:
    57.5 / 37.5 = 1.53 -> 2, leaving +17.5; a 65-lot future: 57.5 / 65 = 0.88 -> 1, leaving +7.5."""
    legs = [dn.LegDelta("near", "SELL", 2, D("0.60"), lot=75), dn.LegDelta("far", "BUY", 1, D("0.50"), lot=65)]
    got = dn.figures(legs, dn.AtmOption(D("0.50"), 75), None, 65)
    assert (got.net_delta, got.option, got.future) == (D("-57.5"), dn.Hedge(2, D("17.5")), dn.Hedge(1, D("7.5")))


def test_no_listed_future_gives_no_future_figure():
    got = dn.figures(SHORT_STRANGLE, dn.AtmOption(D("0.5"), 65), None, None)
    assert got.future is None and got.option == dn.Hedge(3, D("0"))
