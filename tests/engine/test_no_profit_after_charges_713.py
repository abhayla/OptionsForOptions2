"""Issue #713 (ADR-346 proposed): a Max Profit at or below zero says why beside the figure.

The two cards of the 15 Nov 2026 walk-through, worked by hand from Zerodha's published rates (ADR-082), never by the
code under test. Per order: brokerage 20, STT 0.0015 of a sell, transaction 0.0003553, SEBI 0.000001, stamp 0.00003 of a
buy, GST 18% of brokerage + SEBI + transaction.
"""
from __future__ import annotations

import datetime
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest
from ofo.engine.extremes import ContractTerms, book_extremes
from ofo.engine.extremes_charges import max_after_charges, open_round_trip_charges, with_charges
from ofo.engine.legs import Instrument
from ofo.engine.orderbook import PaperOrder, net_positions
from ofo.outcome.money import reward_risk
from ofo.outcome.summary_words import make_words, no_profit_words
from ofo.outcome.whole_trade_words import whole_trade_words

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "charges"))
from test_rates_reproduce_kite import rates

EXPIRY = datetime.date(2026, 11, 17)
AT = datetime.datetime(2026, 11, 16, 10, 0, tzinfo=datetime.UTC)
PE, CE = Instrument.PE, Instrument.CE
#: PATH-31's strikes (tests/fixtures/adjust_paths/PATH-31.json), long put, short put, short call, long call
TERMS = {"1": ContractTerms(PE, D(22950), EXPIRY), "2": ContractTerms(PE, D(23150), EXPIRY),
         "3": ContractTerms(CE, D(23500), EXPIRY), "4": ContractTerms(CE, D(23700), EXPIRY)}
EATEN = ("If you exit before expiry, charges and taxes of about ₹191.01 use up all of the ₹156.00 this strategy can "
         "make.")
EATEN_NOW = EATEN.replace("If you exit before expiry", "If exited now")
BOOKED_0 = "Whole trade: the booked P&L of Rs 0.00 is included."
NONE = "This strategy cannot make money at expiry."


def _condor(quantity: int, *prices: str) -> list[PaperOrder]:
    return [PaperOrder(cid, side, quantity, D(p), "open", AT)
            for cid, side, p in zip("1234", ("BUY", "SELL", "SELL", "BUY"), prices, strict=True)]


def _figures(orders: list[PaperOrder], paid: str, live: dict[str, D]):
    view = net_positions(orders, {})
    charges = open_round_trip_charges(view, TERMS, "NIFTY", rates(), D(paid), live)
    return view, max_after_charges(view, TERMS, live, "NIFTY", rates(), D(paid)), charges


def test_core_a_thin_credit_condor_gives_the_first_cards_minus_35_01_and_says_why():
    """65 units, premiums 2.75 + 3.90 + 4.45 + 3.20 = 14.30, credit 2.40 x 65 = 156.00. Each leg is bought once and sold
    once, so premium 929.50 each way: 8 x 23.60 = 188.80; STT 1.39425; stamp 0.027885; (0.0003553 + 0.000001) x 1859 x
    1.18 = 0.78158...; sum 191.0037 -> 191.01 rounded up. 156.00 - 191.01 = -35.01."""
    orders = _condor(65, "2.75", "3.90", "4.45", "3.20")
    # paid = the four entry orders: 94.40 + 0.0015 x 542.75 + 0.00003 x 386.75 + 0.0003563 x 929.50 x 1.18
    paid = (D("94.40") + D("0.0015") * D("542.75") + D("0.00003") * D("386.75")
            + D("0.0003563") * D("929.50") * D("1.18"))
    live = {"1": D("2.75"), "2": D("3.90"), "3": D("4.45"), "4": D("3.20")}
    view, got, charges = _figures(orders, str(paid), live)
    assert (got.max_profit, charges) == (D("-35.01"), D("191.01"))
    assert str(no_profit_words(got.max_profit, charges)) == EATEN
    words = whole_trade_words("NIFTY", view, TERMS, got, charges)
    assert str(words.what_can_i_make) == f"{EATEN} {BOOKED_0}"
    assert str(words.max_profit_note_text) == str(words.reward_risk_reason) == f"{EATEN} {BOOKED_0}"
    now = whole_trade_words("NIFTY", view, TERMS, got, charges, exit_now=True)  # beside the ADR-320 (2) pair
    assert (str(now.what_can_i_make) == str(now.max_profit_note_text) == str(now.reward_risk_reason)
            == f"{EATEN_NOW} {BOOKED_0}")


def test_a_booked_loss_is_named_wherever_the_note_stands():
    """ADR-338 (1). The same condor after a booked loss of 6,019.00 (65 units of contract 4 lost 92.60 each): 156.00 -
    6,019.00 is below zero before any charge, so the sentence blames no charges and the booked loss is named; with a
    booked loss of 100.10 (1.54 each) 55.90 is left before the charges."""
    for last, said in (("7.40", NONE), ("98.46", EATEN.replace("156.00", "55.90"))):
        orders = [PaperOrder("4", "BUY", 65, D("100"), "open", AT),
                  PaperOrder("4", "SELL", 65, D(last), "exit", AT),
                  *_condor(65, "2.75", "3.90", "4.45", "3.20")]
        view = net_positions(orders, {})
        got = with_charges(book_extremes(view, TERMS, {}), D("191.01"))
        words = whole_trade_words("NIFTY", view, TERMS, got, D("191.01"))
        loss = {"7.40": "6,019.00", "98.46": "100.10"}[last]
        want = f"{said} Whole trade: the booked P&L of \u2212Rs {loss} is included."
        assert {str(words.what_can_i_make), str(words.max_profit_note_text), str(words.reward_risk_reason)} == {want}


def test_the_path_31_card_is_ten_orders_at_five_paise_with_no_credit():
    """PATH-31, 9 Nov 14:40: each of its four contracts trades at 0.05, so a condor opened there takes in 0. 130 units a
    leg, one lot of the call spread closed, the rest still to close: 4 + 2 + 4 = 10 orders, 520 units (premium 26.00)
    each way: 236.00 + 0.0015 x 26 + 0.00003 x 26 + 0.0003563 x 52 x 1.18 = 236.0616... -> 236.07; 0 - 236.07."""
    orders = [*_condor(130, "0.05", "0.05", "0.05", "0.05"),
              PaperOrder("3", "BUY", 65, D("0.05"), "exit", AT),
              PaperOrder("4", "SELL", 65, D("0.05"), "exit", AT)]
    paid = 6 * D("23.60") + (D("0.0015") + D("0.00003")) * D("16.25") + D("0.0003563") * D("32.50") * D("1.18")
    view, got, charges = _figures(orders, str(paid), dict.fromkeys("1234", D("0.05")))
    assert (got.max_profit, charges) == (D("-236.07"), D("236.07"))
    note = whole_trade_words("NIFTY", view, TERMS, got, charges).max_profit_note_text
    assert str(note) == f"{NONE} {BOOKED_0}"  # nothing for the charges to use up: 0 before them


@pytest.mark.parametrize(("net", "charges", "said"), [
    ("0", "191.01", EATEN.replace("156.00", "191.01")), ("-0.01", "191.01", EATEN.replace("156.00", "191.00")),
    ("-191.01", "191.01", NONE), ("-300", "191.01", NONE), ("-5", None, NONE), ("0", None, NONE),
    ("0.01", "191.01", None), ("100", None, None), (None, "191.01", None)])
def test_every_answer_state(net, charges, said):
    """None = no fixed limit (nothing to explain). Charges not read: no charges figure is named."""
    top, cost = None if net is None else D(net), None if charges is None else D(charges)
    got = no_profit_words(top, cost)
    assert (got if got is None else str(got)) == said
    if said is not None:
        assert str(make_words(top, "NIFTY", cost)) == said
        assert str(reward_risk(top, D("500"), charges_priced=True, no_profit=got).reason) == said


@pytest.mark.parametrize(("net", "charges", "exit_now", "said"), [
    ("8307.76", "192.24", False,
     "At most \u20b98,307.76 at expiry, if NIFTY falls to 0, including about \u20b9192.24 of charges and taxes."),
    ("8307.76", "192.24", True,
     "At most \u20b98,307.76 if exited now, if NIFTY falls to 0, including about \u20b9192.24 of charges and taxes."),
    ("8500", None, False, "At most \u20b98,500.00 at expiry, if NIFTY falls to 0, before charges and taxes."),
    ("-35.01", "191.01", False, EATEN), ("-35.01", "191.01", True, EATEN_NOW)])
def test_a_maximum_only_at_index_zero_keeps_both_conditions(net, charges, exit_now, said):
    """#692 beside #713: the index-at-0 condition stays on the expiry-day pair; a figure not above zero says why."""
    cost = None if charges is None else D(charges)
    assert str(make_words(D(net), "NIFTY", cost, True, exit_now=exit_now)) == said
