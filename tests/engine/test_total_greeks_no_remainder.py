"""Issue #400 (ADR-008, D-46): a Greek that is zero reads zero on every screen, never the pricing model's remainder.

Before the fix the Builder's TOTAL Delta of a box printed "0.0000000000000023" and its per-unit "0.00000000000000003",
while the paper page printed 0.00 for the same legs.
"""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo.engine.inputs import DataHealth, LegInput, SpotReading, StrategyInput
from ofo.engine.legs import Action, Instrument
from ofo.engine.model import model_inputs
from ofo.engine.position import settled, settled_total
from ofo.marketdata.forward import spot_fallback_forward
from ofo.outcome.target import _greeks
from ofo.table import ColumnId, build_table
from ofo.timeutil import IST

EXPIRY = datetime.date(2026, 10, 27)
AT = datetime.datetime(2026, 10, 16, 10, 0, tzinfo=IST)
SPOT = D("23200")
GREEKS = {ColumnId.DELTA: "0.00", ColumnId.GAMMA: "0.0000", ColumnId.THETA: "0.00", ColumnId.VEGA: "0.00"}


def _model(*legs: tuple[str, str, str | None], at: datetime.datetime = AT):
    rows = tuple(LegInput("NIFTY", f"{side}-{kind}-{strike}", Action(side), Instrument(kind),
                          None if strike is None else D(strike), EXPIRY, 75, D("100"), D("110"),
                          None if kind == "FUT" else D("0.13")) for side, kind, strike in legs)
    si = StrategyInput(underlying="NIFTY", valuation_time=at, rate=D("0.065"), legs=rows,
                       spot=SpotReading(level=SPOT, at=at, health=DataHealth.AVAILABLE))
    return model_inputs(si, {EXPIRY: spot_fallback_forward(EXPIRY, SPOT, at, at, si.rate, days_in_year=si.days_in_year,
                                                           spot_health=DataHealth.AVAILABLE)})


CANCELLING = {
    "box": [("BUY", "CE", "23000"), ("SELL", "CE", "23400"), ("BUY", "PE", "23400"), ("SELL", "PE", "23000")],
    "conversion": [("BUY", "CE", "23200"), ("SELL", "PE", "23200"), ("SELL", "FUT", None)],
}


@pytest.mark.parametrize("name", CANCELLING)
def test_builder_total_greeks_of_cancelling_legs_read_zero(name):
    total = build_table(_model(*CANCELLING[name])).rows[-1]
    for column, zero in GREEKS.items():
        cell = total.cells[column]
        assert (str(cell.display), str(cell.per_unit_display)) == (zero, zero), column
        assert str(cell.value) == "0.0000", column  # never -0.0000


@pytest.mark.parametrize("name", CANCELLING)
def test_what_if_target_greeks_of_cancelling_legs_read_zero(name):
    got = _greeks(_model(*CANCELLING[name]), SPOT, AT)
    assert {k: str(v) for k, v in got.total_display.items()} == {"delta": "0.00", "gamma": "0.0000", "theta": "0.00",
                                                         "vega": "0.00"}


CONDOR = [("BUY", "PE", "22600"), ("SELL", "PE", "22800"), ("SELL", "CE", "23600"), ("BUY", "CE", "23800")]


def test_far_legs_in_the_last_hours_of_expiry_day_read_zero_not_a_hundred_zeros():
    """At 15:15 on expiry day the condor's Gamma cells printed "-0.000...058" with more than 100 zeros."""
    late = datetime.datetime(2026, 10, 27, 15, 15, tzinfo=IST)
    model = _model(*CONDOR, at=late)
    rows = build_table(model).rows
    assert len(rows) == 5  # noqa: PLR2004 - four legs and the TOTAL
    for row in rows:
        for column, zero in GREEKS.items():
            if column is ColumnId.THETA:  # Decay left today on expiry day (D-12)
                continue
            cell = row.cells[column]
            assert (str(cell.display), str(cell.per_unit_display)) == (zero, zero), (row, column)
    assert {k: str(v) for k, v in _greeks(model, SPOT, late).total_display.items() if k != "theta"} == {
        "delta": "0.00", "gamma": "0.0000", "vega": "0.00"}


def test_a_real_small_figure_still_keeps_its_two_digits():
    """D-46 stays: only what is zero at the engine's four decimals is zero; 0.0042 is a real figure."""
    assert settled_total([D("0.5042"), D("-0.5")]) == D("0.0042")
    assert settled_total([D("0.50001"), D("-0.5")]) == 0
    # the boundary is round_greek's half-even: 0.00005 is 0.0000, the next digit up is not
    assert (settled(D("0.00005")), settled(D("-0.000051"))) == (0, D("-0.000051"))
    cell = build_table(_model(("BUY", "CE", "23800"), ("SELL", "CE", "23850"))).rows[-1].cells[ColumnId.GAMMA]
    assert cell.value != 0
    assert D(str(cell.per_unit_display)) != 0  # 0.0000xx per unit is kept: its position figure is not zero


def test_no_legs_sum_to_zero():
    assert settled_total([]) == 0
