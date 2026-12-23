"""Issue #400 (ADR-008): each figure moved into the one engine equals the formula it replaced, digit for digit.

The ``_old_*`` functions are the formulas as they stood outside the engine at c8fd9cbeb, kept here only as the
reference. They run beside the product's own public functions on every recorded position and on the edge shapes in
``moved_money_cases``. Amounts worked by hand stand beside them, so a shared mistake is not hidden.
"""
# ruff: noqa: PLR2004 - exact expected amounts and case counts are the assertions
from __future__ import annotations

import datetime
import json
from decimal import Decimal as D

import pytest
from moved_money_cases import FIXTURES, documents, exact, last_prices

from ofo.engine.legs import Action
from ofo.money import zerodha_paise
from ofo.orders.model import FillEvent, realised_pnl

AT = datetime.datetime(2026, 10, 16, 10, 0, tzinfo=datetime.UTC)
OTHER = {Action.BUY: Action.SELL, Action.SELL: Action.BUY}


# ---- realised P&L (ofo.orders.model.realised_pnl) ---------------------------------------------------------------


def _old_realised(fills) -> D:
    cash = D(0)
    for f in fills:
        signed = f.quantity if f.side is Action.BUY else -f.quantity
        cash -= f.price * signed
    return zerodha_paise(cash)


def _fill(n: int, contract: str, side: Action, quantity: int, price: D) -> FillEvent:
    return FillEvent(f"T{n}", f"B{n}", contract, side, quantity, price, AT)


def _closed_position(doc: dict) -> list[FillEvent]:
    """The recorded trade closed out: earlier closed legs at their recorded exit, open legs at their recorded last
    price in partial exits of one lot each, the first at the last price and each next one a tick further away."""
    prices, lot, rows = last_prices(doc), doc["lot"], []
    for x in doc["position"]["history"]:
        contract = f"{x['type']}{x['strike']}-{x['expiry']}"
        rows += [(contract, Action(x["side"]), x["quantity"], D(x["entry"])),
                 (contract, OTHER[Action(x["side"])], x["quantity"], D(x["exit"]))]
    for x in doc["position"]["legs"]:
        price = prices.get(x["tradingsymbol"])
        if not price:  # not recorded, or a zero price that no fill can carry
            continue
        side = Action(x["side"])
        rows.append((x["tradingsymbol"], side, x["quantity"], D(x["entry"])))
        rows += [(x["tradingsymbol"], OTHER[side], lot, price + i * D("0.05")) for i in range(x["quantity"] // lot)]
    return [_fill(n, *row) for n, row in enumerate(rows)]


def _recorded_zerodha_fills() -> list[FillEvent]:
    """The real 2026-10-16 round trip in Zerodha's own order reply (BUY 65 at 5.1, SELL 65 at 3.1)."""
    reply = json.loads((FIXTURES / "kite_replies" / "orders-151006.json").read_text(encoding="utf-8"), parse_float=D)
    return [_fill(n, o["tradingsymbol"], Action(o["transaction_type"]), o["filled_quantity"], D(o["average_price"]))
            for n, o in enumerate(reply["data"]) if o["status"] == "COMPLETE"]


def test_realised_pnl_equals_the_old_formula_on_every_recorded_position():
    compared = 0
    for doc in documents():
        fills = _closed_position(doc)
        if not fills:
            continue
        assert exact(realised_pnl(fills)) == exact(_old_realised(fills)), doc["id"]
        compared += 1
    assert compared > 300


@pytest.mark.parametrize("rows, by_hand", [
    ([("A", "BUY", 65, "5.1"), ("A", "SELL", 65, "3.1")], "-130.00"),  # (3.10 - 5.10) x 65
    ([("A", "SELL", 65, "91.50"), ("A", "BUY", 65, "78")], "877.50"),  # a short: (91.50 - 78) x 65
    ([("A", "BUY", 130, "10"), ("A", "SELL", 65, "12"), ("A", "SELL", 65, "7.05")], "-61.75"),  # +130 - 191.75
    ([("A", "SELL", 65, "10"), ("A", "BUY", 65, "10.00")], "0.00"),
    ([("A", "SELL", 20, "401.35"), ("B", "BUY", 20, "300.05"), ("B", "SELL", 20, "288.95"),
      ("A", "BUY", 20, "377.10")], "263.00"),  # 24.25 x 20 - 11.10 x 20
])
def test_realised_pnl_edge_cases_by_hand(rows, by_hand):
    fills = [_fill(n, c, Action(s), q, D(p)) for n, (c, s, q, p) in enumerate(rows)]
    assert str(realised_pnl(fills)) == str(_old_realised(fills)) == by_hand


def test_realised_pnl_of_the_recorded_zerodha_round_trip():
    fills = _recorded_zerodha_fills()
    assert len(fills) >= 2
    assert str(realised_pnl(fills)) == str(_old_realised(fills)) == "-130.00"


def test_realised_pnl_still_refuses_a_partial_exit():
    fills = [_fill(1, "A", Action.BUY, 130, D("10")), _fill(2, "A", Action.SELL, 65, D("12"))]
    with pytest.raises(ValueError, match="still open"):
        realised_pnl(fills)
