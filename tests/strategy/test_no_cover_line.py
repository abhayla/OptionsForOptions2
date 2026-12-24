"""ADR-364 (5) (proposed): sold units a two-lot-size position leaves with no cover are said in one line, counted by the
engine's one cover rule (``extremes.uncovered_units``). Every expected number is worked out by hand from the legs."""
from __future__ import annotations

import dataclasses
import datetime

import pytest
from ofo.engine.extremes import lot_size_shortfall
from ofo.engine.legs import Instrument
from ofo.outcome import build_outcome
from ofo.outcome.serialize import outcome_to_dict
from ofo.settings import defaults
from ofo.strategy.no_cover import no_cover_text
from outcome._both_curves_cases import CALENDAR, S54, VALUATION, definition, market, snapshot

CE, PE, FUT = Instrument.CE, Instrument.PE, Instrument.FUT
NEAR, MID, FAR = (datetime.date(2026, 11, d) for d in (3, 9, 16))
CALL_10 = "10 of the sold call units have no cover, so the loss on that side has no limit."
PUT_10 = "10 of the sold put units have no cover, so the loss on that side keeps growing until NIFTY is at zero."


def _leg(kind, expiry, lots, lot):
    return kind, expiry, lots * lot, lot


@pytest.mark.parametrize(("legs", "want"), [
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, 1, 65)], {CE: 10}, id="call calendar"),
    pytest.param([_leg(PE, NEAR, -1, 75), _leg(PE, FAR, 1, 65)], {PE: 10}, id="put calendar"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, 1, 65), _leg(PE, NEAR, -1, 75), _leg(PE, FAR, 1, 65)],
                 {CE: 10, PE: 10}, id="double calendar"),
    pytest.param([_leg(CE, NEAR, -3, 75), _leg(CE, FAR, 3, 65)], {CE: 30}, id="three lots"),
    pytest.param([_leg(CE, NEAR, -2, 75), _leg(CE, FAR, 1, 65)], {CE: 85}, id="one lot short as well"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, MID, -1, 75), _leg(CE, FAR, 2, 65)], {CE: 20}, id="two sold"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(FUT, FAR, 1, 65)], {CE: 10}, id="a bought future is cover"),
    pytest.param([_leg(PE, NEAR, -1, 75), _leg(FUT, FAR, -1, 65)], {PE: 10}, id="a sold future covers a put"),
    # nothing to say
    pytest.param([_leg(CE, NEAR, -1, 65), _leg(CE, FAR, 1, 75)], {}, id="more bought than sold"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, 2, 65)], {}, id="covered by a second lot"),
    pytest.param([_leg(CE, NEAR, -1, 65), _leg(CE, FAR, 1, 65)], {}, id="one lot size"),
    pytest.param([_leg(CE, NEAR, -2, 65), _leg(CE, FAR, 1, 65)], {}, id="fewer lots bought, one lot size"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, -1, 65)], {}, id="both sold: no cover meant"),
    pytest.param([_leg(CE, FAR, -1, 75), _leg(CE, NEAR, 1, 65)], {}, id="bought leg expires first"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, NEAR, 1, 65)], {}, id="one expiry: Max Loss says it"),
    pytest.param([(CE, NEAR, -75, None), _leg(CE, FAR, 1, 65)], {}, id="a lot size not known"),
    pytest.param([], {}, id="nothing open"),
])
def test_the_engine_counts_the_units_the_lot_sizes_leave_without_cover(legs, want):
    assert lot_size_shortfall(legs) == want
    assert lot_size_shortfall(legs[::-1]) == want  # the order of the legs does not decide


def test_the_sentences_are_exact_and_only_the_call_side_says_no_limit():
    call, put = ([_leg(k, NEAR, -1, 75), _leg(k, FAR, 1, 65)] for k in (CE, PE))
    assert no_cover_text("NIFTY", call) == CALL_10
    assert no_cover_text("NIFTY", put) == PUT_10
    assert no_cover_text("NIFTY", call + put) == f"{CALL_10} {PUT_10}"
    assert no_cover_text("NIFTY", [_leg(CE, NEAR, -1, 65), _leg(CE, FAR, 1, 65)]) is None


@pytest.fixture(scope="module")
def provider():
    return market()


def _summary(provider, legs, near_lot: int) -> dict:
    """The builder's and the create page's summary, the sold leg's contract at ``near_lot`` (the far one at 65)."""
    d = definition(provider, legs)
    snap = snapshot(provider, d)
    sold = next(iid for iid, action in legs if action.value == "SELL")
    lm = snap.legs[sold]
    listed = dataclasses.replace(lm.contract, contract=dataclasses.replace(lm.contract.contract, lot_size=near_lot))
    snap = dataclasses.replace(snap, legs={**snap.legs, sold: dataclasses.replace(lm, contract=listed)})
    return outcome_to_dict(build_outcome(d, snap, VALUATION, settings=defaults()))["summary"]


def test_the_outcome_summary_says_the_line_beside_a_max_loss_that_cannot_be_estimated(provider):
    got = _summary(provider, CALENDAR, 75)
    assert (got["max_loss"], got["max_loss_unlimited"], got["no_cover_text"]) == (None, False, CALL_10)
    assert "no_cover_text" not in _summary(provider, CALENDAR, 65)  # covered: the reply keeps its exact keys


def test_one_expiry_keeps_its_own_no_limit_words_and_gets_no_second_line(provider):
    got = _summary(provider, S54, 75)  # 65 bought, 75 sold, one expiry: Max Loss already reads Unlimited
    assert got["max_loss_unlimited"] is True and "no fixed limit" in got["what_can_i_lose"]
    assert "no_cover_text" not in got
