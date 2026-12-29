"""Issue #957 (ADR-338 proposed): the Builder's plain sentences for a WHOLE TRADE (booked P&L in, paper book).

The tiles of a paper trade with "Add Booked P&L" on are the paper book's: booked P&L in, after charges (ADR-263). The
sentences beside them must be the same figures. Expected values are worked out by hand from the issue, never by the
code under test.
"""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo.engine.extremes import ContractTerms, book_breakevens, book_extremes
from ofo.engine.extremes_charges import with_charges
from ofo.engine.legs import Instrument
from ofo.engine.orderbook import PaperOrder, net_positions
from ofo.outcome.whole_trade_words import whole_trade_words

EXPIRY, LATER = datetime.date(2026, 12, 29), datetime.date(2027, 1, 5)
AT = datetime.datetime(2026, 12, 23, 10, 0, tzinfo=datetime.UTC)
CE = Instrument.CE
TERMS = {"1": ContractTerms(CE, D(23000), EXPIRY), "2": ContractTerms(CE, D(23200), EXPIRY),
         "3": ContractTerms(CE, D(24000), EXPIRY), "4": ContractTerms(CE, D(23000), LATER)}
CHARGES = D("47.71")
STT = ("Holding a bought option to expiry in the money adds STT on its value. STT is not charged if the option is "
       "exited before expiry.")


def _order(cid: str, side: str, price: str, kind: str = "open", quantity: int = 75) -> PaperOrder:
    return PaperOrder(cid, side, quantity, D(price), kind, AT)


def _closed(first: str, last: str) -> list[PaperOrder]:
    """100 units of contract 3 bought at ``first`` and sold at ``last``: books (last - first) x 100."""
    return [_order("3", "BUY", first, quantity=100), _order("3", "SELL", last, "exit", 100)]


def _words(orders: list[PaperOrder], charges: D | None):
    view = net_positions(orders, {})
    return whole_trade_words("NIFTY", view, TERMS, with_charges(book_extremes(view, TERMS, {}), charges), charges)


SPREAD = [_order("1", "BUY", "50"), _order("2", "SELL", "50")]
LOST_5000 = _closed("100", "50")
BASIS = "Whole trade: the booked P&L of \u2212Rs 5,000.00 is included."


def test_core_the_issue_trade_says_where_the_whole_trade_loses():
    """CE spread 23,000/23,200 at 50/50, booked -5,000, charges 47.71: (L - 23,000) x 75 = 5,047.71 -> 23,067.30; worst
    5,047.71; best 200 x 75 - 5,047.71 = 9,952.29; 9,952.29 / 5,047.71 = 1.97 and its inverse 0.51."""
    got = _words([*SPREAD, *LOST_5000], CHARGES)
    assert str(got.where_do_i_start_losing) == (
        f"If NIFTY ends below 23,067.30 at expiry, including about ₹47.71 of charges and taxes. {BASIS}")
    assert str(got.what_can_i_lose) == (
        f"At most ₹5,047.71 at expiry, including about ₹47.71 of charges and taxes. {STT} {BASIS}")
    assert str(got.what_can_i_make) == (
        f"At most ₹9,952.29 at expiry, including about ₹47.71 of charges and taxes. {BASIS}")
    assert (got.reward_risk, got.risk_reward, got.reward_risk_reason) == (D("1.97"), D("0.51"), None)


def test_charges_that_were_not_read_say_before_charges_and_give_no_ratio():
    """Before charges (L - 23,000) x 75 = 5,000 -> 23,066.67."""
    got = _words([*SPREAD, *LOST_5000], None)
    assert str(got.where_do_i_start_losing) == (
        f"If NIFTY ends below 23,066.67 at expiry, before charges and taxes. {BASIS}")
    assert str(got.what_can_i_lose) == f"At most ₹5,000.00 at expiry, before charges and taxes. {BASIS}"
    assert got.reward_risk is None and got.risk_reward is None
    assert str(got.reward_risk_reason) == "the charges could not be priced, so the ratio is not shown"


def test_unread_charges_with_no_loss_before_them_never_read_as_no_loss():
    """Booked 0 on the zero-cost spread: worst 0 before charges. No sentence or reason says no loss."""
    got = _words([*SPREAD, *_closed("50", "50")], None)
    assert str(got.where_do_i_start_losing).startswith("At no level at expiry, before charges and taxes. ")
    assert STT in str(got.where_do_i_start_losing)
    assert str(got.what_can_i_lose).startswith("At most ₹0.00 at expiry, before charges and taxes. ")
    assert str(got.reward_risk_reason) == "the charges could not be priced, so the ratio is not shown"


def test_a_booked_profit_larger_than_the_open_risk_names_the_charges_and_the_exercise_tax():
    """Booked +5,000 on the zero-cost spread: worst 5,000 - 47.71 is above zero. The answer names what it took off and
    the tax it did not (STT on exercise)."""
    got = _words([*SPREAD, *_closed("50", "100")], CHARGES)
    basis = "Whole trade: the booked P&L of +Rs 5,000.00 is included."
    assert str(got.where_do_i_start_losing) == (
        f"At no level at expiry, after about ₹47.71 of charges and taxes. {STT} {basis}")
    assert str(got.what_can_i_lose) == (
        f"Worst result at expiry: +Rs 4,952.29, after about ₹47.71 of charges and taxes. {STT} {basis}")  # ADR-341
    assert str(got.reward_risk_reason) == "the worst result at expiry is above zero"


def test_a_booked_loss_larger_than_the_open_legs_can_make_is_a_loss_at_every_level():
    """Booked -20,000 against a best of 15,000."""
    got = _words([*SPREAD, *_closed("250", "50")], CHARGES)
    assert str(got.where_do_i_start_losing).startswith(
        "At every level at expiry, including about ₹47.71 of charges and taxes. ")
    assert str(got.what_can_i_make).startswith("This strategy cannot make money at expiry. Whole trade: ")
    assert str(got.reward_risk_reason) == str(got.max_profit_note_text) == str(got.what_can_i_make)
    assert str(_words([*SPREAD, *_closed("250", "50")], None).where_do_i_start_losing).startswith(
        "At every level at expiry, before charges and taxes. ")


def test_a_loss_everywhere_but_one_level():
    """A bought butterfly 23,000/23,200/23,400 that costs its whole width (200 a unit): its best is 0, at 23,200."""
    terms = {**TERMS, "5": ContractTerms(CE, D(23400), EXPIRY)}
    orders = [_order("1", "BUY", "300"), _order("2", "SELL", "100", quantity=150), _order("5", "BUY", "100")]
    for charges, words in ((None, "At every level except exactly 23,200 at expiry, before charges and taxes. "),
                           (D(0), "At every level except exactly 23,200 at expiry, including about ₹0.00 of charges")):
        view = net_positions(orders, {})
        got = whole_trade_words("NIFTY", view, terms, with_charges(book_extremes(view, terms, {}), charges), charges)
        assert str(got.where_do_i_start_losing).startswith(words)


def test_an_unlimited_side_keeps_its_sentence_and_names_the_booked_amount():
    got = _words([_order("2", "SELL", "50"), *LOST_5000], CHARGES)
    assert str(got.what_can_i_lose) == (
        f"Your loss has no fixed limit if NIFTY rises far enough by expiry. {BASIS}")
    assert got.reward_risk is None and str(got.reward_risk_reason) == "No fixed maximum"


def test_legs_on_two_expiries_give_no_figure():
    got = _words([_order("2", "SELL", "50"), _order("4", "BUY", "60"), *LOST_5000], CHARGES)
    assert str(got.where_do_i_start_losing) == (
        "Where losses start cannot be estimated: the legs are on more than one expiry.")
    assert str(got.reward_risk_reason) == "no maximum loss for legs on different expiries"


@pytest.mark.parametrize("last", ["0.05", "40", "60", "99.95", "100", "130", "250", "400"])
@pytest.mark.parametrize("charges", [None, D(0), CHARGES, D(800)])
def test_the_named_loss_side_agrees_with_the_breakevens_and_the_maximums(last, charges):
    """The class: the sentence, the breakevens and Max Loss are one P&L. Checked by a hand payoff at both ends."""
    orders = [*SPREAD, *_closed("100", last)]
    view = net_positions(orders, {})
    shift = (D(last) - 100) * 100 - (charges or 0)
    levels = book_breakevens(view, TERMS, charges or D(0))
    low, high = shift, 15000 + shift  # the spread is worth 0 up to 23,000 and 15,000 from 23,200
    text = str(_words(orders, charges).where_do_i_start_losing)
    assert text.startswith("At no level") == (low >= 0)
    assert text.startswith("At every level") == (high <= 0)
    if low < 0 < high:
        assert len(levels.levels) == 1
        assert f"ends below {levels.levels[0]:,.2f}".rstrip("0").rstrip(".") in text
