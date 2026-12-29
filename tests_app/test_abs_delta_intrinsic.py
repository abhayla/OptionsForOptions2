"""ADR-268 (1): a leg with no engine delta whose price is within one tick of intrinsic takes delta 1 (in the money) or
0 (out of the money), never "not available"; a stated delta or a price with time value left is unchanged. No DB.
Example from the ADR: expiry day, spot 23,600, sold 23,500 CE worth its intrinsic 100."""
from __future__ import annotations

import datetime
from decimal import Decimal as D
from types import SimpleNamespace

from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import PositionLeg
from ofo_app import adjustment_check as check
from ofo_app import playbook_store

EXP = datetime.date(2026, 11, 10)


def _leg(kind: str, strike: str) -> PositionLeg:
    return PositionLeg("SELL", kind, D(strike), EXP, 1, D("50"), f"NIFTY{strike}{kind}", lot=65)


def _market(greeks: dict) -> SimpleNamespace:
    return SimpleNamespace(leg_greeks=greeks)


def test_itm_call_at_intrinsic_is_delta_one():
    assert check._abs_delta(_market({}), _leg("CE", "23500"), D("100"), D("23600")) == D(1)


def test_itm_call_within_one_tick_of_intrinsic_is_delta_one():
    assert check._abs_delta(_market({}), _leg("CE", "23500"), D("100.05"), D("23600")) == D(1)


def test_itm_put_at_intrinsic_is_delta_one():
    assert check._abs_delta(_market({}), _leg("PE", "23500"), D("80"), D("23420")) == D(1)


def test_otm_option_at_zero_is_delta_zero():
    assert check._abs_delta(_market({}), _leg("CE", "24000"), D("0.05"), D("23600")) == D(0)


def test_time_value_left_stays_not_available():
    assert check._abs_delta(_market({}), _leg("CE", "23500"), D("100.10"), D("23600")) is None


def test_no_price_or_no_spot_stays_not_available():
    assert check._abs_delta(_market({}), _leg("CE", "23500"), None, D("23600")) is None
    assert check._abs_delta(_market({}), _leg("CE", "23500"), D("100"), None) is None


def test_a_stated_delta_wins():
    g = SimpleNamespace(delta=D("-0.42"))
    assert check._abs_delta(_market({"NIFTY23500CE": g}), _leg("CE", "23500"), D("100"), D("23600")) == D("0.42")


WORDS = "delta taken as 1: the option trades at intrinsic value"  # ADR-268 (1), exact words


def _t03(shorts) -> object:
    """T-03 alone over ``shorts`` (spot far enough for no other rule), the flag it gives."""
    body = {"triggers": {"T-03": {"on": True, "label": "Short delta at or above", "unit": "", "cmp": "ge",
                                  "weekly": ["0.35"], "monthly": ["0.35"]}},
            "rules": [{"id": "T-03", "any_of": ["T-03"]}], "guards": {},
            "stages": {"weekly": [{"name": "Early", "from": 0, "to": None}]}}
    ctx = pe._context(body, pe.StrategyState(stops=None, expiry_kind="weekly", days_left=1, hhmm="10:00",
                                             today=EXP - datetime.timedelta(days=1), expiry=EXP,  # ADR-360
                                             shorts=shorts))
    return pe._t03(ctx)


def _line(hit) -> str:
    return str(check.condition_line("T-03", "Short delta at or above", None, str(hit.value), str(hit.threshold),
                                    hit.beyond))


def test_a_delta_taken_as_1_says_so_on_the_rule_line():
    leg = check._short_leg(_market({}), _leg("CE", "23500"), D("100"), D("23600"))
    assert leg.abs_delta == D(1)
    hit = _t03((leg,))
    assert hit.fired and WORDS in _line(hit)


def test_an_engine_delta_of_1_never_says_it_was_taken():
    g = SimpleNamespace(delta=D("1"))
    leg = check._short_leg(_market({"NIFTY23500CE": g}), _leg("CE", "23500"), D("100"), D("23600"))
    assert WORDS not in _line(_t03((leg,)))


def test_the_stored_record_keeps_the_words():
    hit = _t03((check._short_leg(_market({}), _leg("CE", "23500"), D("100"), D("23600")),))
    stored = {"kind": hit.beyond[0], "strike": str(hit.beyond[1]), "points": str(hit.beyond[2])}
    record = SimpleNamespace(timeline=[{"beyond": stored}])
    assert playbook_store.Suggestion.beyond.fget(record) == hit.beyond
