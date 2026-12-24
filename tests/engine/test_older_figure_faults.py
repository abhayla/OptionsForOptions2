"""ADR-364 (proposed): a Max Profit under half a rupee says why the tile reads 0, and on the trade's expiry day the loss
and start-losing sentences say their charges are those of an exit, which settlement never charges (ADR-320 (2))."""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo.engine.extremes import BookExtremes, ContractTerms
from ofo.engine.legs import Instrument
from ofo.engine.orderbook import PaperOrder, net_positions
from ofo.outcome.summary_words import lose_words, placed_lose_words, under_half_words
from ofo.outcome.whole_trade_words import whole_trade_words

EXPIRY = datetime.date(2026, 11, 17)
AT = datetime.datetime(2026, 11, 16, 10, 0, tzinfo=datetime.UTC)
TERMS = {"1": ContractTerms(Instrument.CE, D(23000), EXPIRY), "2": ContractTerms(Instrument.CE, D(23200), EXPIRY)}


@pytest.mark.parametrize(("net", "charges", "exit_now", "said"), [
    ("0.38", "191.01", False, "If you exit before expiry, charges and taxes of about ₹191.01 leave at most ₹0.38 of "
                              "the ₹191.39 this strategy can make."),
    ("0.49", "191.01", True, "If exited now, charges and taxes of about ₹191.01 leave at most ₹0.49 of the ₹191.50 "
                             "this strategy can make."),
    ("0.38", None, False, "This strategy can make at most ₹0.38, before charges and taxes."),
])
def test_a_profit_that_shows_as_zero_says_why(net, charges, exit_now, said):
    got = under_half_words(D(net), None if charges is None else D(charges), exit_now=exit_now)
    assert str(got) == said


@pytest.mark.parametrize("net", ["0.50", "1.00", "0.00", "-0.38", None])
def test_other_profits_get_no_under_half_sentence(net):
    assert under_half_words(None if net is None else D(net), D("191.01")) is None


def test_expiry_day_loss_sentence_says_the_charges_are_of_an_exit():
    assert str(lose_words(D("5047.71"), "NIFTY", D("47.71"), None, exit_now=True)) == (
        "At most ₹5,047.71 if exited now, including about ₹47.71 of charges and taxes.")
    assert str(placed_lose_words(D("702.29"), "NIFTY", D("47.71"), None, exit_now=True)) == (
        "Worst result at expiry: +Rs 702.29, counting about ₹47.71 of charges and taxes as if exited now.")


def _spread_words(exit_now: bool, *, booked: str = "0", max_profit: str = "7452.29"):
    orders = [PaperOrder("1", "BUY", 75, D("100"), "open", AT), PaperOrder("2", "SELL", 75, D("40"), "open", AT)]
    got = BookExtremes(None, None, D(max_profit), D("-4547.71"), None)
    return whole_trade_words("NIFTY", net_positions(orders, {}), TERMS, got, D("47.71"), exit_now=exit_now)


def test_expiry_day_whole_trade_sentences():
    words = _spread_words(True)
    assert "as if exited now" in str(words.where_do_i_start_losing)
    assert " at expiry, counting about ₹47.71 of charges and taxes as if exited now." in str(
        words.where_do_i_start_losing)
    assert "including about" not in str(words.where_do_i_start_losing)
    assert str(words.what_can_i_lose).startswith(
        "At most ₹4,547.71 if exited now, including about ₹47.71 of charges and taxes.")
    other = _spread_words(False)
    assert "at expiry, including about" in str(other.where_do_i_start_losing)
    assert str(other.what_can_i_lose).startswith("At most ₹4,547.71 at expiry")


def test_whole_trade_note_for_a_profit_under_half_a_rupee():
    words = _spread_words(False, max_profit="0.38")
    assert str(words.max_profit_note_text) == (
        "If you exit before expiry, charges and taxes of about ₹47.71 leave at most ₹0.38 of the ₹48.09 this "
        "strategy can make. Whole trade: the booked P&L of Rs 0.00 is included.")
    # the sentence under "What can I make?" and the ratio's reason are not replaced by the note
    assert str(words.what_can_i_make).startswith("At most ₹0.38 at expiry")
