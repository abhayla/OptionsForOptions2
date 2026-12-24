"""ADR-364 (5) (proposed): the units of a position with no cover are said in one line, whatever the cause, counted by
the engine's one cover rule (``extremes.bare_sides``). The numbers are worked out by hand from the legs, and a payoff
valued at far prices over random books must agree with the line, both ways."""
from __future__ import annotations

import dataclasses
import datetime
import random
from decimal import Decimal

import pytest
from ofo.engine.extremes import bare_sides
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.metrics import UNLIMITED, strategy_metrics
from ofo.engine.strategy import Strategy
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
    return kind, expiry, lots * lot


@pytest.mark.parametrize(("legs", "want"), [
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, 1, 65)], {CE: 10}, id="call calendar"),
    pytest.param([_leg(PE, NEAR, -1, 75), _leg(PE, FAR, 1, 65)], {PE: 10}, id="put calendar"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, 1, 65), _leg(PE, NEAR, -1, 75), _leg(PE, FAR, 1, 65)],
                 {CE: 10, PE: 10}, id="double calendar"),
    pytest.param([_leg(CE, NEAR, -3, 75), _leg(CE, FAR, 3, 65)], {CE: 30}, id="three lots"),
    pytest.param([_leg(CE, NEAR, -2, 75), _leg(CE, FAR, 1, 65)], {CE: 85}, id="one lot short as well"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, MID, -1, 75), _leg(CE, FAR, 2, 65)], {CE: 20}, id="two sold"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(FUT, FAR, 1, 65)], {CE: 10, PE: 65},
                 id="a bought future is cover above, and loses below"),
    pytest.param([_leg(PE, NEAR, -1, 75), _leg(FUT, FAR, -1, 65)], {CE: 65, PE: 10},
                 id="a sold future covers a put, and loses above"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(PE, NEAR, -1, 75), _leg(PE, FAR, 1, 65)], {CE: 75, PE: 10},
                 id="double calendar, the far call sold off"),
    pytest.param([_leg(CE, NEAR, -2, 65), (CE, FAR, 75)], {CE: 55}, id="130 sold, 75 bought, one lot size"),
    pytest.param([_leg(CE, NEAR, -2, 65), _leg(CE, FAR, 1, 65)], {CE: 65}, id="fewer lots bought"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, -1, 65)], {CE: 140}, id="both sold"),
    pytest.param([_leg(CE, FAR, -1, 75), _leg(CE, NEAR, 1, 75)], {CE: 75}, id="the bought leg expires first"),
    pytest.param([_leg(CE, FAR, -1, 65)], {CE: 65}, id="the cover has expired and is not in the legs"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, NEAR, 1, 65)], {CE: 10}, id="one expiry"),
    pytest.param([_leg(PE, NEAR, -1, 65)], {PE: 65}, id="a sold put alone"),
    pytest.param([_leg(FUT, NEAR, -1, 65)], {CE: 65}, id="a sold future alone loses as the index rises"),
    pytest.param([_leg(FUT, NEAR, 1, 65), _leg(CE, NEAR, -1, 65)], {PE: 65}, id="a covered call loses as it falls"),
    pytest.param([_leg(PE, NEAR, -1, 65), _leg(FUT, NEAR, -1, 65), _leg(FUT, FAR, 1, 65)], {PE: 65},
                 id="a bought future uses up the sold one"),
    # nothing to say
    pytest.param([_leg(CE, NEAR, -1, 65), _leg(CE, FAR, 1, 75)], {}, id="more bought than sold"),
    pytest.param([_leg(CE, NEAR, -1, 75), _leg(CE, FAR, 2, 65)], {}, id="covered by a second lot"),
    pytest.param([_leg(CE, NEAR, -1, 65), _leg(CE, FAR, 1, 65)], {}, id="one lot size"),
    pytest.param([], {}, id="nothing open"),
])
def test_the_engine_counts_every_unit_with_no_cover_whatever_the_cause(legs, want):
    assert {side: b.units for side, b in bare_sides(legs).items()} == want
    assert {side: b.units for side, b in bare_sides(legs[::-1]).items()} == want  # the order does not decide


def test_the_sentences_are_exact_and_only_the_upper_side_says_no_limit():
    call, put = ([_leg(k, NEAR, -1, 75), _leg(k, FAR, 1, 65)] for k in (CE, PE))
    assert no_cover_text("NIFTY", call) == CALL_10
    assert no_cover_text("NIFTY", put) == PUT_10
    assert no_cover_text("NIFTY", call + put) == f"{CALL_10} {PUT_10}"
    assert no_cover_text("NIFTY", call + put, says_unlimited=True) is None  # never said twice
    assert no_cover_text("NIFTY", [_leg(CE, NEAR, -1, 65), _leg(CE, FAR, 1, 65)]) is None
    assert no_cover_text("NIFTY", [_leg(FUT, NEAR, -1, 65)]) == (
        "65 of the sold futures units have no cover, so the loss on that side has no limit.")
    assert no_cover_text("SENSEX", [_leg(FUT, NEAR, 1, 20)]) == (
        "20 of the bought futures units have no cover, so the loss on that side keeps growing until SENSEX is at zero.")
    assert no_cover_text("NIFTY", [_leg(FUT, NEAR, -1, 65), _leg(CE, NEAR, -1, 75)]) == (
        "140 of the sold call and sold futures units have no cover, so the loss on that side has no limit.")
    assert no_cover_text("NIFTY", [_leg(FUT, NEAR, 1, 65), _leg(PE, NEAR, -1, 75)]) == (
        "140 of the sold put and bought futures units have no cover, so the loss on that side keeps growing until "
        "NIFTY is at zero.")


_STRIKES = (22000, 22500, 23000, 23500, 24000)


def _worth(kind, strike, level) -> int:
    """One unit at its own expiry, written out here and not taken from the engine."""
    return {CE: max(level - strike, 0), PE: max(strike - level, 0), FUT: level - strike}[kind]


def _lost_per_point(book, level, step) -> int:
    """The worst units lost for each point from ``level`` to ``level + step``, over the expiry days: on each, the legs
    that expired before it are settled and gone, and every leg still open is worth what it would pay out."""
    worst = 0
    for day in {e for _, e, _, _ in book}:
        change = sum(q * (_worth(k, s, level + step) - _worth(k, s, level)) for k, e, q, s in book if e >= day)
        worst = max(worst, -change // abs(step))
    return worst


def test_the_line_and_a_brute_force_payoff_agree_on_thousands_of_random_books():
    rng = random.Random(364)  # noqa: S311 - test books, not a secret
    seen = {"call": 0, "put": 0, "neither": 0, "unlimited said by Max Loss": 0}
    for _ in range(6000):
        days = [NEAR, FAR][:rng.choice((1, 2))]
        book = [(rng.choice((CE, CE, PE, PE, FUT)), rng.choice(days),
                 rng.choice((-3, -2, -1, 1, 2, 3)) * rng.choice((75, 65)), rng.choice(_STRIKES))
                for _ in range(rng.randint(1, 6))]
        up = _lost_per_point(book, 10**7, 10**6)  # far above every strike
        down = _lost_per_point(book, 100, -100)  # from below every strike to zero
        got = bare_sides([x[:3] for x in book])
        assert {side: b.units for side, b in got.items()} == {
            side: units for side, units in ((CE, up), (PE, down)) if units}, book
        said_unlimited = False
        if len({e for _, e, _, _ in book}) == 1:  # one expiry: Max Loss is exact, and says it when there is no limit
            strategy = Strategy(tuple(Leg(Action.BUY if q > 0 else Action.SELL, k, None if k is FUT else Decimal(s), e,
                                          abs(q), Decimal(s) if k is FUT else Decimal(0)) for k, e, q, s in book))
            said_unlimited = strategy_metrics(strategy).max_loss is UNLIMITED
        text = no_cover_text("NIFTY", [x[:3] for x in book], says_unlimited=said_unlimited) or ""
        no_limit = said_unlimited + text.count("has no limit")
        assert no_limit == (1 if up else 0), (book, text)  # said when true, once, and never otherwise
        assert ("NIFTY is at zero" in text) is bool(down and not said_unlimited), (book, text)
        seen["call"] += bool(up)
        seen["put"] += bool(down)
        seen["neither"] += not up and not down
        seen["unlimited said by Max Loss"] += said_unlimited
    assert min(seen.values()) > 100, seen  # noqa: PLR2004 - every case was really met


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


def test_one_expiry_that_already_reads_unlimited_gets_no_second_line(provider):
    got = _summary(provider, S54, 75)  # 65 bought, 75 sold, one expiry: Max Loss already reads Unlimited
    assert got["max_loss_unlimited"] is True and "no fixed limit" in got["what_can_i_lose"]
    assert "no_cover_text" not in got
