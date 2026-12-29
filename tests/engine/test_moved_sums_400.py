"""Issue #400, second part (ADR-008): the sums the money scan could not see, each equal to the formula it replaced.

The ``_old`` expressions are the ones that stood outside the engine at 0d26dcc15, run on every recorded position and
edge shape beside the engine's function. Compared by digits and exponent unless a line says why only by value.
"""
# ruff: noqa: PLR2004 - exact expected amounts and case counts are the assertions
from __future__ import annotations

from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest
from moved_money_cases import all_strategies, exact
from ofo.adjustment.delta_neutral import AtmOption, LegDelta, figures
from ofo.engine import adjust_money, adjust_ratios
from ofo.engine.book_totals import signed_decay
from ofo.engine.extremes_charges import sum_or_none
from ofo.engine.legs import Action, Instrument
from ofo.engine.model import leg_greeks_unrounded
from ofo.engine.position import FUTURES_PER_UNIT_GREEKS, position_greeks, position_total, round_greek_total
from ofo.engine.target import greeks_total
from ofo.money import PAISE, zerodha_paise
from test_moved_money_figures import _table_inputs

NAMES = ("delta", "gamma", "theta", "vega")


@pytest.fixture(scope="module")
def positions():
    """(per-unit Greeks, action, quantity) of every leg of every position, from the engine at 12 % IV."""
    out = []
    for strategy in all_strategies():
        model = _table_inputs(strategy)
        out.append([(FUTURES_PER_UNIT_GREEKS if x.instrument is Instrument.FUT else leg_greeks_unrounded(model, x),
                     x.action, x.quantity) for x in model.legs])
    assert len(out) > 300
    return out


def test_compare_and_paper_net_greeks_equal_the_old_sums(positions):
    for legs in positions:
        total = greeks_total([position_greeks(g, action, quantity) for g, action, quantity in legs])
        for name in NAMES:
            old = D(0)
            for g, action, quantity in legs:
                old += getattr(g, name) * (quantity * (1 if action is Action.BUY else -1))
            assert exact(getattr(total, name)) == exact(old)


def test_decay_left_today_equals_the_old_sum(positions):
    for legs in positions:
        old = D(0)
        for g, action, quantity in legs:
            old += g.theta * quantity * (1 if action is Action.BUY else -1)
        assert exact(signed_decay([(g.theta, q if a is Action.BUY else -q) for g, a, q in legs])) == exact(old)


def test_table_per_unit_total_equals_the_old_weighted_sum(positions):
    for legs in positions:
        for name in NAMES:
            rows = [(getattr(g, name), action, quantity, n) for n, (g, action, quantity) in enumerate(legs, 1)]
            old = D(0)
            for unit, action, _, weight in rows:
                old += weight * (unit * (D(1) if action is Action.BUY else D(-1)) * 1)
            assert exact(position_total(rows).per_unit) == exact(old)


def test_delta_neutral_net_equals_the_old_sum(positions):
    for legs in positions:
        rows = [LegDelta(str(i), side.value, units, g.delta, lot=1) for i, (g, side, units) in enumerate(legs)]
        old = D(0)
        for x in rows:
            old += {"BUY": D(1), "SELL": D(-1)}[x.side] * x.lots * x.lot * x.delta
        got = figures(rows, AtmOption(D("0.52"), 65), AtmOption(D("-0.48"), 65), 65)
        assert exact(got.net_delta) == exact(round_greek_total(old))
        assert got.option_type == ("CE" if round_greek_total(-old) >= 0 else "PE")


FIGURES = [D(x) for x in ("-23897.04", "-0.01", "0", "0.00", "0.01", "1363.00", "17836.5")]


@pytest.mark.parametrize("figure", FIGURES)
def test_ratio_pairs_equal_the_old_expressions(figure):
    base = D("8918.25")
    assert exact(adjust_ratios.loss_amount(figure)) == exact(max(-figure, D(0)))
    assert tuple(map(exact, adjust_ratios.pct_pair(figure, base))) == (exact(figure * 100), exact(base))
    assert tuple(map(exact, adjust_ratios.loss_pct_pair(figure, base))) == (exact(-figure * 100), exact(base))
    assert exact(adjust_money.pnl_change(figure, base)) == exact(figure - base)
    assert exact(adjust_money.per_lot(abs(figure), 3)) == exact((abs(figure) / 3).quantize(PAISE, ROUND_HALF_UP))
    assert exact(zerodha_paise(figure)) == exact(figure.quantize(PAISE, rounding=ROUND_HALF_UP) + 0)


def test_by_hand():
    # SELL 65 at theta -9.5 and BUY 65 at theta -4: 617.50 - 260 = +357.50 a day
    assert signed_decay([(D("-9.5"), -65), (D("-4"), 65)]) == D("357.5")
    # a worst move of -1,500 on a margin of 60,000 is 2.5 %
    num, den = adjust_ratios.loss_pct_pair(D("-1500"), D("60000"))
    assert num / den == D("2.5")
    assert adjust_money.per_lot(D("1002.30"), 4) == D("250.58")
    # Unbooked over three books, and never a partial sum
    assert sum_or_none([D("100.05"), D("-40"), D("0")]) == D("60.05")
    assert sum_or_none([D("100.05"), None]) is None
    assert sum_or_none([]) == 0
