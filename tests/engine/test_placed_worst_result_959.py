"""Issue #959 (ADR-341): a trade whose worst result at expiry is above zero.

Building shows 0; a placed trade shows the signed worst result, and the tile, the sentence and the ratio's reason say
the same one. Every expected figure is worked out by hand from the issue and the owner's card, never by the code under test.
"""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo.engine import Action, Instrument, Leg, Strategy, strategy_metrics
from ofo.engine.extremes import UNLIMITED, BookExtremes, ContractTerms, book_extremes
from ofo.engine.extremes_charges import placed_maximums, with_charges
from ofo.engine.metrics import maximums_after_charges, worst_after_charges
from ofo.engine.orderbook import PaperOrder, net_positions
from ofo.outcome.whole_trade_words import whole_trade_words

EXPIRY = datetime.date(2026, 12, 29)
AT = datetime.datetime(2026, 12, 23, 10, 0, tzinfo=datetime.UTC)
CE = Instrument.CE
TERMS = {"1": ContractTerms(CE, D(23000), EXPIRY), "2": ContractTerms(CE, D(23200), EXPIRY),
         "3": ContractTerms(CE, D(24000), EXPIRY)}
CHARGES = D("47.71")


def _spread(sold: str) -> Strategy:
    return Strategy((Leg(Action.BUY, CE, D(23000), EXPIRY, 75, D(50)),
                     Leg(Action.SELL, CE, D(23200), EXPIRY, 75, D(sold))))


def _book(booked: str):
    """The issue's spread at 50 / 50 with ``booked`` rupees booked on 100 units of a closed contract."""
    def order(cid, side, price, kind="open", quantity=75):
        return PaperOrder(cid, side, quantity, D(price), kind, AT)

    return net_positions([order("1", "BUY", "50"), order("2", "SELL", "50"), order("3", "BUY", "100", quantity=100),
                          order("3", "SELL", str(100 + D(booked) / 100), "exit", 100)], {})


def _shown(booked: str, charges: D | None):
    view = _book(booked)
    got = placed_maximums(with_charges(book_extremes(view, TERMS, {}), charges), charges)
    return got.max_loss, whole_trade_words("NIFTY", view, TERMS, got, charges)


def test_the_owners_card_0_while_building_and_702_29_once_placed():
    """(60 - 50) x 75 = 750; 750 - 47.71 = 702.29."""
    metrics = strategy_metrics(_spread("60"))
    assert maximums_after_charges(metrics, CHARGES)[1] == D(0)
    assert worst_after_charges(metrics, CHARGES) == D("702.29")


def test_the_signed_worst_is_absent_when_not_priced_and_unlimited_when_uncapped():
    assert worst_after_charges(strategy_metrics(_spread("60")), None) is None
    naked = strategy_metrics(Strategy((Leg(Action.SELL, CE, D(23000), EXPIRY, 75, D(50)),)))
    assert worst_after_charges(naked, CHARGES) is UNLIMITED


@pytest.mark.parametrize(("booked", "charges", "tile", "sentence", "reason"), [
    ("5000", "47.71", "4952.29", "Worst result at expiry: +Rs 4,952.29, after about ₹47.71 of charges and taxes. ",
     "the worst result at expiry is above zero"),
    ("30", "30", "0.00", "At most ₹0.00 at expiry, including about ₹30.00 of charges and taxes. ", "max loss is 0"),
    ("30", "47.71", "-17.71", "At most ₹17.71 at expiry, including about ₹47.71 of charges and taxes. ", None),
    ("-5000", "47.71", "-5047.71", "At most ₹5,047.71 at expiry, including about ₹47.71 of charges and taxes. ", None),
    # not priced: +30 before charges is really -17.71, so no positive figure is shown as the worst result
    ("30", None, "0", "At most ₹0.00 at expiry, before charges and taxes. ",
     "the charges could not be priced, so the ratio is not shown"),
    ("5000", None, "0", "At most ₹0.00 at expiry, before charges and taxes. ",
     "the charges could not be priced, so the ratio is not shown"),
    ("-5000", None, "-5000.00", "At most ₹5,000.00 at expiry, before charges and taxes. ",
     "the charges could not be priced, so the ratio is not shown"),
])
def test_tile_sentence_and_ratio_reason_say_one_result(booked, charges, tile, sentence, reason):
    worst, words = _shown(booked, None if charges is None else D(charges))
    assert worst == D(tile)
    said = str(words.what_can_i_lose)
    assert said.startswith(sentence)
    assert "Whole trade: the booked P&L of " in said
    assert (None if words.reward_risk_reason is None else str(words.reward_risk_reason)) == reason
    for banned in ("cannot lose", "no loss", "risk-free", "guarantee"):  # ADR-003
        assert banned not in f"{said} {words.reward_risk_reason}".lower()


def test_a_bought_option_still_names_the_exercise_tax_that_is_not_in_the_worst_result():
    assert "Holding a bought option to expiry in the money adds STT on its value." in str(
        _shown("5000", CHARGES)[1].what_can_i_lose)


def test_an_unread_figure_and_no_fixed_limit_pass_through():
    absent = BookExtremes(None, None, None, None, "multi_expiry")
    assert placed_maximums(absent, None) == absent
    uncapped = BookExtremes(None, None, D(10), UNLIMITED, None)
    assert placed_maximums(uncapped, None).max_loss is UNLIMITED
