"""GC-TP step 1a part 4: ofo.tracking.book shows a paper order book as one leg per contract (REQ-109 AC-4).

Real figures: strategy 48's leg 2 (SELL 65 x 22600 CE at 166.90, exited at 190.05 -> booked -1,504.75) and leg 0
(BUY 65 x 22300 PE at 114.25), tests/fixtures/paper/before-2026-10-29.json.
"""
from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from ofo.tracking.book import contract_legs
from ofo.tracking.orderbook import PaperOrder, lifecycles

D = Decimal
T0 = datetime.datetime(2026, 10, 28, 5, 2, 45, tzinfo=datetime.UTC)


def _at(minutes: int) -> datetime.datetime:
    return T0 + datetime.timedelta(minutes=minutes)


def test_open_and_exited_contracts_in_first_order_order():
    orders = [PaperOrder("53663", "BUY", 65, D("114.25"), "open", _at(0)),
              PaperOrder("53720", "SELL", 65, D("166.90"), "open", _at(0)),
              PaperOrder("53720", "BUY", 65, D("190.05"), "exit", _at(48))]
    legs = contract_legs(orders)
    assert [(leg.instrument_id, leg.side, leg.quantity, leg.average, leg.exit_price, leg.booked) for leg in legs] == [
        ("53663", "BUY", 65, D("114.25"), None, D(0)),
        ("53720", "SELL", 65, D("166.90"), D("190.05"), D("-1504.75"))]
    assert (legs[1].exited, legs[1].exited_at, legs[1].entry_at, legs[0].exited) == (True, _at(48), _at(0), False)


def test_a_partly_exited_contract_shows_its_open_quantity_and_keeps_its_booked_part():
    orders = [PaperOrder("53663", "BUY", 65, D("114.25"), "open", _at(0)),
              PaperOrder("53663", "SELL", 25, D("21.70"), "exit", _at(5))]
    (leg,) = contract_legs(orders)
    # (21.70 - 114.25) x 25 = -2,313.75
    assert (leg.side, leg.quantity, leg.average, leg.exited, leg.booked) == ("BUY", 40, D("114.25"), False,
                                                                            D("-2313.75"))


def test_an_exited_contract_shows_the_quantity_and_average_it_closed():
    orders = [PaperOrder("1", "BUY", 65, D("100.00"), "open", _at(0)),
              PaperOrder("1", "BUY", 65, D("100.05"), "add", _at(1)),
              PaperOrder("1", "SELL", 130, D("101.00"), "exit", _at(2))]
    (leg,) = contract_legs(orders)
    # average 100.025; booked (101.00 - 100.025) x 130 = 126.75
    assert (leg.side, leg.quantity, leg.average, leg.exit_price, leg.booked) == ("BUY", 130, D("100.025"),
                                                                                 D("101.00"), D("126.75"))


def test_no_orders_is_refused():
    with pytest.raises(ValueError, match="at least one order"):
        contract_legs([])


#: SELL 195 at 12.15, bought back in two exits: (110.20 x 65 + 46.00 x 130) / 195 = 13,143 / 195 = 67.40 an exit
TWO_EXITS = [PaperOrder("1", "SELL", 195, D("12.15"), "open", _at(0)),
             PaperOrder("1", "BUY", 65, D("110.20"), "exit", _at(1)),
             PaperOrder("1", "BUY", 130, D("46.00"), "exit", _at(2))]


def test_a_contract_closed_in_two_exits_reads_as_the_closed_row_of_the_legs_table():
    """ADR-321 (6), ADR-328 (3): the whole lifecycle, never the part its last order closed (130 at 46.00)."""
    (leg,) = contract_legs(TWO_EXITS)
    assert (leg.side, leg.quantity, leg.average, leg.exit_price, leg.exit_fills) == ("SELL", 195, D("12.15"),
                                                                                    D("67.4"), 2)
    assert leg.booked == D("-10773.75")  # (12.15 - 67.40) x 195
    assert (leg.entry_at, leg.exited_at) == (_at(0), _at(2))


@pytest.mark.parametrize("again", [[], [("SELL", 65, "20.00", 5)], [("SELL", 65, "20.00", 5), ("BUY", 65, "30.00", 6)],
                                   [("SELL", 130, "20.00", 5), ("BUY", 65, "30.00", 6), ("BUY", 65, "31.00", 7)]])
def test_every_leg_is_the_last_lifecycle_of_its_contract(again):
    """The class: whatever came before, side, quantity, entry, exit, booked and both times are the last lifecycle's."""
    orders = [*TWO_EXITS, *(PaperOrder("1", s, q, D(p), "open", _at(m)) for s, q, p, m in again)]
    view = lifecycles(orders, {})
    (leg,), (row,) = contract_legs(orders), view.positions
    assert leg.booked == row.booked
    if row.net_quantity:
        assert (leg.quantity, leg.average, leg.entry_at, leg.exited) == (abs(row.net_quantity), row.average, _at(5),
                                                                         False)
        return
    last = view.closed[-1]
    assert (leg.side, leg.quantity, leg.average, leg.exit_price, leg.exit_fills) == (
        last.side, last.quantity, last.average_entry, last.average_exit, last.exit_fills)
    assert (leg.entry_at, leg.exited_at) == (last.opened_at, last.closed_at)


def test_a_flipped_contract_was_entered_when_it_flipped():
    """One BUY of 130 closes a short of 65 and opens a long of 65: the long's entry time is that order's."""
    (leg,) = contract_legs([PaperOrder("1", "SELL", 65, D("10.00"), "open", _at(0)),
                            PaperOrder("1", "BUY", 130, D("12.00"), "add", _at(9))])
    assert (leg.side, leg.quantity, leg.average, leg.entry_at) == ("BUY", 65, D("12.00"), _at(9))
