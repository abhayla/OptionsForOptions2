"""ADR-330 (71) on the engine's one count of bare lots, per (option type, sold expiry) (PR 976)."""
from __future__ import annotations

import datetime
from decimal import Decimal

from ofo.engine.extremes import ContractTerms
from ofo.engine.legs import Instrument
from ofo.tracking.orderbook import PaperOrder
from ofo_app.paper_limit import bare_grown

W1, W2 = datetime.date(2026, 12, 29), datetime.date(2027, 1, 5)
AT = datetime.datetime(2026, 12, 24, 5, 0, tzinfo=datetime.UTC)
TERMS = {f"{kind}{n}": ContractTerms(Instrument.CE, Decimal(strike), expiry)
         for n, expiry in ((1, W1), (2, W2)) for kind, strike in (("sold", "26000"), ("wing", "26200"))}


def _o(cid, side, kind="open"):
    return PaperOrder(cid, side, 65, Decimal("10"), kind, AT)


SPREAD = [_o("wing1", "BUY"), _o("sold1", "SELL")]


def test_selling_the_bought_wing_leaves_the_sold_lot_bare():
    assert bare_grown(SPREAD, [_o("wing1", "SELL", "exit")], TERMS) == {(Instrument.CE, W1): 65}


def test_rolling_a_covered_spread_to_the_next_week_leaves_nothing_bare():
    roll = [_o("sold1", "BUY", "exit"), _o("wing1", "SELL", "exit"), _o("wing2", "BUY", "add"),
            _o("sold2", "SELL", "add")]
    assert bare_grown(SPREAD, roll, TERMS) == {}


def test_a_later_week_wing_covering_an_earlier_sale_cannot_be_sold_alone():
    calendar = [_o("wing2", "BUY"), _o("sold1", "SELL")]
    assert bare_grown(calendar, [_o("wing2", "SELL", "exit")], TERMS) == {(Instrument.CE, W1): 65}


def test_a_new_uncovered_sale_in_the_next_week_is_not_the_exits_doing():
    """The wing sold could never have covered week 2: the same answer as entering the sale alone (not refused)."""
    roll = [_o("sold1", "BUY", "exit"), _o("wing1", "SELL", "exit"), _o("sold2", "SELL", "add")]
    assert bare_grown(SPREAD, roll, TERMS) == {}


def test_a_bare_lot_moved_between_weeks_cannot_hide_a_rise_in_the_total():
    """Issue 1029: 2 lots sold, 1 bought; buy back one, drop the wing, sell next week: two lots bare, was one."""
    book = [_o("wing1", "BUY"), _o("sold1", "SELL"), _o("sold1", "SELL", "add")]
    order = [_o("sold1", "BUY", "exit"), _o("wing1", "SELL", "exit"), _o("sold2", "SELL", "add")]
    assert bare_grown(book, order, TERMS) == {(Instrument.CE, W1): 65, (Instrument.CE, W2): 65}
