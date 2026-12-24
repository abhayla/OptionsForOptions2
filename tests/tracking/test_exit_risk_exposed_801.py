"""Issue 801 (ADR-256, ADR-330 (55), ADR-008): ``exit_risk(...).exposed`` names only the sold legs that lose cover,
judged per (option type, expiry), never every sold leg of the type. ``state`` is still decided by the type totals.
NIFTY strikes, one lot = 65, weekly expiries 29 Dec 2026 and 5 Jan 2027."""
from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from ofo.engine.extremes import ContractTerms, exit_risk
from ofo.engine.legs import Instrument
from ofo.engine.orderbook import PaperOrder

D = Decimal
NEAR, FAR = datetime.date(2026, 12, 29), datetime.date(2027, 1, 5)
AT = datetime.datetime(2026, 12, 23, 4, 30, tzinfo=datetime.UTC)
LOT = 65
PE, CE = Instrument.PE, Instrument.CE

TERMS = {
    "near_long_pe": ContractTerms(PE, D(25650), NEAR), "near_short_pe": ContractTerms(PE, D(25750), NEAR),
    "near_short_pe2": ContractTerms(PE, D(25700), NEAR), "near_long_pe2": ContractTerms(PE, D(25600), NEAR),
    "far_long_pe": ContractTerms(PE, D(25650), FAR), "far_short_pe": ContractTerms(PE, D(25750), FAR),
    "near_long_ce": ContractTerms(CE, D(26050), NEAR), "near_short_ce": ContractTerms(CE, D(25950), NEAR),
    "far_long_ce": ContractTerms(CE, D(26050), FAR), "far_short_ce": ContractTerms(CE, D(25950), FAR),
}


def _open(cid: str, lots: int = 1) -> PaperOrder:
    return PaperOrder(cid, "SELL" if "short" in cid else "BUY", lots * LOT, D("90.00"), "open", AT)


def _exit(cid: str, lots: int = 1) -> PaperOrder:
    return PaperOrder(cid, "BUY" if "short" in cid else "SELL", lots * LOT, D("60.00"), "exit",
                      AT + datetime.timedelta(hours=1))


def _book(*cids: str) -> list[PaperOrder]:
    return [_open(c) for c in cids]


@pytest.mark.parametrize("kind", ["pe", "ce"])
@pytest.mark.parametrize("gone", ["near", "far"])
def test_two_expiries_only_the_sold_leg_that_lost_its_cover_is_named(kind: str, gone: str) -> None:
    book = _book(f"near_long_{kind}", f"near_short_{kind}", f"far_long_{kind}", f"far_short_{kind}")
    got = exit_risk(book, [_exit(f"{gone}_long_{kind}")], TERMS)
    assert (got.state, got.exposed) == ("yes", (f"{gone}_short_{kind}",))


def test_a_far_long_covering_a_near_short_exposes_the_near_short() -> None:
    got = exit_risk(_book("near_short_pe", "far_long_pe"), [_exit("far_long_pe")], TERMS)
    assert (got.state, got.exposed) == ("yes", ("near_short_pe",))


def test_both_expiries_losing_cover_names_both() -> None:
    book = _book("near_long_pe", "near_short_pe", "far_long_pe", "far_short_pe")
    got = exit_risk(book, [_exit("near_long_pe"), _exit("far_long_pe")], TERMS)
    assert got.state == "yes" and set(got.exposed) == {"near_short_pe", "far_short_pe"}


def test_two_shorts_of_one_expiry_are_interchangeable_so_both_are_named() -> None:
    book = _book("near_long_pe", "near_long_pe2", "near_short_pe", "near_short_pe2")
    got = exit_risk(book, [_exit("near_long_pe")], TERMS)
    assert got.state == "yes" and set(got.exposed) == {"near_short_pe", "near_short_pe2"}


@pytest.mark.parametrize(("gone", "bare"), [("near_long_pe", "near_short_pe"), ("near_long_ce", "near_short_ce")])
def test_iron_condor_names_the_sold_leg_of_the_closed_side(gone: str, bare: str) -> None:
    got = exit_risk(_book("near_long_pe", "near_short_pe", "near_short_ce", "near_long_ce"), [_exit(gone)], TERMS)
    assert (got.state, got.exposed) == ("yes", (bare,))


def test_a_bare_short_added_by_the_basket_is_named_and_the_covered_one_is_not() -> None:
    got = exit_risk(_book("near_long_pe", "near_short_pe"), [_open("far_short_pe")], TERMS)
    assert (got.state, got.exposed) == ("yes", ("far_short_pe",))


def test_an_already_bare_short_whose_cover_did_not_change_is_not_named() -> None:
    book = _book("near_short_pe", "far_long_pe", "far_short_pe")  # the far long covers the far short: near is bare
    got = exit_risk(book, [_exit("far_long_pe")], TERMS)
    assert (got.state, got.exposed) == ("yes", ("far_short_pe",))


def test_cover_moved_between_expiries_names_the_leg_that_lost_it_and_leaves_state_alone() -> None:
    # near bare, far covered; the basket covers near and uncovers far: the type total stays at one lot, so state is not
    # "yes" by the count (two expiries: cannot_tell), while the far sold put did lose its cover
    book = _book("near_short_pe", "far_long_pe", "far_short_pe")
    got = exit_risk(book, [_open("near_long_pe"), _exit("far_long_pe")], TERMS)
    assert (got.state, got.exposed) == ("cannot_tell", ("far_short_pe",))


# --- with #825 (ADR-347): ``bare`` counts the ONE exposed leg's own (type, expiry) group ---------------------------

@pytest.mark.parametrize("kind", ["pe", "ce"])
def test_bare_of_a_partly_covered_leg_never_counts_another_expirys_bare_units(kind: str) -> None:
    # the far short is bare before and after; the near short keeps 1 of its 2 lots covered. The type total (2 lots
    # bare) would read "without protection" of a leg that is half covered
    book = [_open(f"near_short_{kind}", 2), _open(f"near_long_{kind}", 2), _open(f"far_short_{kind}")]
    got = exit_risk(book, [_exit(f"near_long_{kind}")], TERMS)
    assert (got.state, got.exposed, got.bare) == ("yes", (f"near_short_{kind}",), (LOT, 2 * LOT))


def test_bare_beside_a_fully_covered_other_expiry_is_the_exposed_legs_own() -> None:
    book = [_open("near_short_pe", 2), *_book("near_long_pe", "near_long_pe2", "far_short_pe", "far_long_pe")]
    got = exit_risk(book, [_exit("near_long_pe")], TERMS)
    assert (got.exposed, got.bare) == (("near_short_pe",), (LOT, 2 * LOT))


def test_bare_is_every_unit_when_the_exposed_leg_keeps_no_cover_beside_a_covered_other_expiry() -> None:
    book = _book("near_long_pe", "near_short_pe", "far_long_pe", "far_short_pe")
    got = exit_risk(book, [_exit("far_long_pe")], TERMS)
    assert (got.exposed, got.bare) == (("far_short_pe",), (LOT, LOT))


@pytest.mark.parametrize(("book", "gone"), [
    (("near_long_pe", "near_long_pe2", "near_short_pe", "near_short_pe2"), ("near_long_pe",)),  # one expiry
    (("near_long_pe", "near_short_pe", "far_long_pe", "far_short_pe"), ("near_long_pe", "far_long_pe")),  # two
    (("near_long_pe", "near_short_pe"), ()),  # none exposed
])
def test_bare_is_absent_with_several_or_no_exposed_legs(book: tuple[str, ...], gone: tuple[str, ...]) -> None:
    got = exit_risk(_book(*book), [_exit(c) for c in gone], TERMS)
    assert len(got.exposed) != 1 and got.bare is None
