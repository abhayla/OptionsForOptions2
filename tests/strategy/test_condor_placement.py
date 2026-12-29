"""ADR-262: where the ready-made Short Iron Condor places its strikes (pure rule; not wired to a route yet).

Proof chain: NIFTY spot 24,693 with 50 listed strikes 23,450 .. 25,900. Deltas are a lognormal curve (12 % IV, 7 days)
built here; the SD is the engine's own ``ExpectedMove.exact_points``. Expected strikes are hand computed:
points 100 -> 24593 / 24793 -> 24600 / 24800; 1 SD = 410.4 -> 24282.6 / 25103.4 -> 24300 / 25100;
delta 0.20 -> the strikes near 24353 / 25044 -> 24350 / 25050.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from math import log, sqrt
from statistics import NormalDist

import pytest
from ofo.engine.legs import Action, Instrument
from ofo.scenario.levels import ExpectedMove
from ofo.strategy.condor_placement import CondorMethod, place_condor
from ofo.strategy.loader import load_templates
from ofo.strategy.placement import Market, PlacedLeg, PlacementRefused, Refusal

D = Decimal
EXPIRY = date(2026, 12, 29)
SPOT = D("24693")
LISTED = frozenset(D(23450 + 50 * i) for i in range(50))
TEMPLATE = next(t for t in load_templates() if t.id == "iron_condor")


def _call_delta(strike: Decimal) -> Decimal:
    vol = 0.12 * sqrt(7 / 365)
    return D(str(round(NormalDist().cdf((log(float(SPOT) / float(strike)) + vol * vol / 2) / vol), 4)))


CALLS = {k: _call_delta(k) for k in LISTED}
PUTS = {k: _call_delta(k) - 1 for k in LISTED}
SD = ExpectedMove(D("0.12"), 7).exact_points(SPOT)


def _place(method, value, *, width=D(200), spot=SPOT, fresh=True, listed=LISTED, calls=CALLS, puts=PUTS,  # noqa: B008, PLR0913
           sd_points=SD, fallback=D(100)):  # noqa: B008
    return place_condor(TEMPLATE, EXPIRY, Market(spot, fresh, D(50)), listed, method=method, value=D(value),
                        wing_width=width, fallback_points=fallback, call_deltas=calls, put_deltas=puts,
                        sd_points=sd_points)


def _strikes(result) -> list[int]:
    """[bought put, sold put, sold call, bought call]."""
    return [int(leg.strike) for leg in result.legs]


def _refused(reason, *args, **kwargs):
    with pytest.raises(PlacementRefused) as caught:
        _place(*args, **kwargs)
    assert caught.value.reason is reason


def test_points_method_and_the_template_shape():
    result = _place(CondorMethod.POINTS, 100)
    assert len(LISTED) == 50  # noqa: PLR2004
    assert result.legs == (
        PlacedLeg(Action.BUY, Instrument.PE, D(24400), EXPIRY),
        PlacedLeg(Action.SELL, Instrument.PE, D(24600), EXPIRY),
        PlacedLeg(Action.SELL, Instrument.CE, D(24800), EXPIRY),
        PlacedLeg(Action.BUY, Instrument.CE, D(25000), EXPIRY))
    assert (result.method, result.fell_back) == (CondorMethod.POINTS, False)


def test_sd_method_uses_the_given_sd():
    assert _strikes(_place("sd", "1.0")) == [24100, 24300, 25100, 25300]
    assert _strikes(_place("sd", "0.5")) == [24300, 24500, 24900, 25100]


def test_delta_method_picks_the_nearest_absolute_delta():
    result = _place("delta", "0.20")
    assert _strikes(result) == [24150, 24350, 25050, 25250]
    assert (result.method, result.fell_back) == (CondorMethod.DELTA, False)


def test_sensex_width():
    assert _strikes(_place("points", 100, width=D(500))) == [24100, 24600, 24800, 25300]


@pytest.mark.parametrize("calls,puts", [(None, None), ({}, {}), (CALLS, None), (None, PUTS),
                                        (dict.fromkeys(LISTED), PUTS)])
def test_delta_without_greeks_falls_back_to_points_and_says_so(calls, puts):
    result = _place("delta", "0.20", calls=calls, puts=puts)
    assert _strikes(result) == [24400, 24600, 24800, 25000]
    assert (result.method, result.fell_back) == (CondorMethod.POINTS, True)


def test_greeks_that_stop_short_of_the_target_fall_back():
    narrow = {k: v for k, v in CALLS.items() if k <= 24900}  # noqa: PLR2004 - 24900 CE is above 0.20; further strikes are unknown
    assert _place("delta", "0.20", calls=narrow).fell_back
    far = {k: v for k, v in CALLS.items() if k >= 25200}  # noqa: PLR2004 - only strikes below 0.20: the nearer ones are unknown
    assert _place("delta", "0.20", calls=far).fell_back


def test_points_and_sd_ties_go_further_from_spot():
    assert _strikes(_place("points", 125, spot=D(24700))) == [24350, 24550, 24850, 25050]  # 24575 and 24825 are ties
    assert _strikes(_place("sd", 1, spot=D(24700), sd_points=D(125))) == [24350, 24550, 24850, 25050]


def test_delta_tie_goes_further_from_spot():
    calls = {D(24800): D("0.25"), D(24850): D("0.15")}
    puts = {D(24600): D("-0.25"), D(24550): D("-0.15")}
    assert _strikes(_place("delta", "0.20", calls=calls, puts=puts)) == [24350, 24550, 24850, 25050]


@pytest.mark.parametrize("missing", [24400, 25000])
def test_an_unlisted_wing_refuses(missing):
    _refused(Refusal.STRIKE_NOT_LISTED, "points", 100, listed=LISTED - {D(missing)})


def test_no_listed_strikes_refuses():
    _refused(Refusal.STRIKE_NOT_LISTED, "points", 100, listed=frozenset())


def test_a_sold_strike_that_is_not_otm_refuses():
    _refused(Refusal.SOLD_NOT_OTM, "points", 10)  # nearest to 24683 and 24703 is 24700 on both sides
    _refused(Refusal.SOLD_NOT_OTM, "points", 25, spot=D(24700), listed=frozenset({D(24500), D(24700), D(24900)}))


def test_sd_method_without_an_sd_refuses():
    _refused(Refusal.SD_UNAVAILABLE, "sd", 1, sd_points=None)


def test_missing_or_stale_spot_refuses():
    _refused(Refusal.SPOT_MISSING, "points", 100, spot=None)
    _refused(Refusal.SPOT_STALE, "points", 100, fresh=False)


@pytest.mark.parametrize("method,value,width", [("delta", "0", 200), ("delta", "1", 200), ("sd", "-1", 200),
                                                ("points", "0", 200), ("points", "100", 0), ("vega", "1", 200)])
def test_bad_inputs_are_rejected(method, value, width):
    with pytest.raises(ValueError):
        _place(method, value, width=D(width))
