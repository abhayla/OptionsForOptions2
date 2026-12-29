"""GC-ADJ2 step 1C item 1: the template -> playbook type map is data, closed to the catalogue and the twelve keys,
and ``type_of`` fails closed (B4 c) on any shape the matcher cannot name."""
from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
from decimal import Decimal as D

import pytest
from ofo.adjustment import strategy_type as st
from ofo.adjustment.playbook_types import TYPE_KEYS
from ofo.engine.legs import Action, Instrument, Leg
from ofo.strategy.loader import load_templates
from ofo.strategy.matching import lot_counts, match, protective_keys

FIX = pathlib.Path(__file__).resolve().parents[1] / "fixtures" / "adjust_scenarios"
EXPIRY = datetime.date(2026, 11, 9)


def _legs(sid: str) -> list[Leg]:
    doc = json.loads((FIX / f"{sid}.json").read_text(encoding="utf-8"))
    return [Leg(Action(x["side"]), Instrument(x["type"]), D(x["strike"]), datetime.date.fromisoformat(x["expiry"]),
                x["quantity"], D(x["entry"])) for x in doc["position"]["legs"]]


def test_every_mapped_id_is_a_catalogue_template_and_every_value_one_of_the_twelve():
    ids = {t.id for t in load_templates()}
    mapping = st.template_types()
    assert set(mapping) <= ids, set(mapping) - ids
    assert set(mapping.values()) <= set(TYPE_KEYS)
    assert mapping["iron_condor"] == "ic"


def test_an_unknown_type_value_is_refused_at_load(tmp_path, monkeypatch):
    bad = tmp_path / "t.json"
    bad.write_text('{"iron_condor": "condorish"}', encoding="utf-8")
    monkeypatch.setattr(st, "TEMPLATE_TYPES_PATH", bad)
    st.template_types.cache_clear()
    try:
        with pytest.raises(ValueError, match="condorish"):
            st.template_types()
    finally:
        st.template_types.cache_clear()


def test_adj02_iron_condor_is_ic():
    assert st.type_of(_legs("ADJ-02"), D("23420"), D("50"), counts=None) == "ic"


@pytest.mark.parametrize(("spot", "gap"),
                         [(None, D("50")), (D("23420"), None), (D("0"), D("50")), (D("23420"), D("0"))])
def test_missing_spot_or_gap_is_generic(spot, gap):
    assert st.type_of(_legs("ADJ-02"), spot, gap, counts=None) is None


def test_custom_shape_and_off_grid_strike_are_generic():
    legs = _legs("ADJ-02")
    assert st.type_of(legs[:3], D("23420"), D("50"), counts=None) is None  # three legs of a condor: Custom
    assert st.type_of(legs, D("23420"), D("300"), counts=None) is None  # off a 300 grid: cannot be placed
    assert st.type_of([], D("23420"), D("50"), counts=None) is None


def test_a_template_the_map_does_not_name_is_generic():
    jade = [t for t in load_templates() if t.id == "jade_lizard"]
    assert "jade_lizard" not in st.template_types()
    legs = [Leg(Action.SELL, Instrument.PE, D("23300"), EXPIRY, 65, D("50")),
            Leg(Action.SELL, Instrument.CE, D("23500"), EXPIRY, 65, D("50")),
            Leg(Action.BUY, Instrument.CE, D("23600"), EXPIRY, 65, D("20"))]
    assert st.type_of(legs, D("23400"), D("50"), jade, counts=None) is None


NEAR, FAR = datetime.date(2026, 11, 3), datetime.date(2026, 11, 9)


def _two_expiries(near_lots: int, far_lots: int) -> tuple[list[Leg], tuple[int, ...] | None]:
    """NIFTY 23000 CE sold on 3 Nov (75 a lot), bought on 9 Nov (65 a lot), with the lots counted per contract."""
    legs = [Leg(Action.SELL, Instrument.CE, D("23000"), NEAR, near_lots * 75, D("180.80")),
            Leg(Action.BUY, Instrument.CE, D("23000"), FAR, far_lots * 65, D("256.65"))]
    return legs, lot_counts([(near_lots * 75, 75), (far_lots * 65, 65)])


@pytest.mark.parametrize(("near", "far", "expected"), [
    (1, 1, "calendar"), (2, 2, "calendar"), (2, 1, None),
    (13, 15, "calendar"),  # 13 x 75 = 15 x 65 = 975 units: equal units are a calendar whatever the lots
])
def test_two_expiries_with_two_lot_sizes_are_typed_by_lots(near, far, expected):
    legs, counts = _two_expiries(near, far)
    assert st.type_of(legs, D("23000"), D("50"), counts=counts) == expected
    if near != far:
        return
    assert st.type_of(legs, D("23000"), D("50"), counts=None) is None  # the lot sizes not known: units only


def _condor(sold: int, bought: int) -> list[Leg]:
    return [Leg(Action.BUY, Instrument.PE, D("22800"), NEAR, bought, D("20")),
            Leg(Action.SELL, Instrument.PE, D("22900"), NEAR, sold, D("50")),
            Leg(Action.SELL, Instrument.CE, D("23200"), NEAR, sold, D("50")),
            Leg(Action.BUY, Instrument.CE, D("23300"), NEAR, bought, D("20"))]


def test_one_expiry_is_never_typed_by_lots():
    """75 sold against 65 bought on one expiry leaves 10 units with no bought unit against them: no name."""
    assert st.type_of(_condor(75, 65), D("23050"), D("50"), counts=[1, 1, 1, 1]) is None
    assert st.type_of(_condor(65, 65), D("23050"), D("50"), counts=[1, 1, 1, 1]) == "ic"


def test_two_expiries_are_not_typed_by_lots_when_one_expiry_holds_two_lot_sizes():
    near = [Leg(Action.SELL, Instrument.CE, D("23000"), NEAR, q, D("180.80")) for q in (75, 65)]
    legs = [*near, Leg(Action.BUY, Instrument.CE, D("23000"), FAR, 130, D("256.65"))]
    assert st.type_of(legs, D("23000"), D("50"), counts=[1, 1, 2]) is None


def test_a_shape_matched_on_lots_has_no_hedge_leg():
    """No catalogue shape on two expiries has a Hedge leg today; the rule holds when one is added."""
    calendar = next(t for t in load_templates() if t.id == "calendar_spread")
    hedged = dataclasses.replace(calendar, legs=tuple(
        dataclasses.replace(x, protective=x.action is Action.BUY) for x in calendar.legs))
    legs, counts = _two_expiries(1, 1)
    found = match(legs, spot=D("23000"), strike_gap=D("50"), templates=[hedged], counts=counts)
    assert (found.by_lots, protective_keys(found)) == (True, frozenset())
    equal, counts = _two_expiries(13, 15)
    found = match(equal, spot=D("23000"), strike_gap=D("50"), templates=[hedged], counts=counts)
    assert (found.by_lots, len(protective_keys(found))) == (False, 1)


def test_lots_are_not_counted_from_an_unknown_lot_size_or_a_part_lot():
    assert lot_counts([(75, 75), (130, 65)]) == (1, 2)
    assert lot_counts([(75, None), (65, 65)]) is None
    assert lot_counts([(75, 75), (70, 65)]) is None
