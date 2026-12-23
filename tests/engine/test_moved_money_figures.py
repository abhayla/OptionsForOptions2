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
from types import SimpleNamespace

import pytest
from moved_money_cases import EDGE_STRATEGIES, FIXTURES, all_strategies, documents, exact, last_prices

from ofo.engine import UNLIMITED, strategy_metrics
from ofo.engine.legs import Action
from ofo.money import zerodha_paise
from ofo.orders.model import FillEvent, realised_pnl
from ofo.outcome.service import _summary
from ofo.rules.inputs import DataHealth, InputName, snapshot_from_strategy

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


# ---- max loss / max profit after charges (ofo.outcome.service._summary, ADR-082 (2)) -------------------------------


CHARGES = (None, D("0"), D("0.00"), D("47.71"), D("236.98"), D("23.6980820035"), D("25000"))


def _old_maximums(metrics, charges) -> tuple[object, object]:
    profit_unl, loss_unl = metrics.max_profit is UNLIMITED, metrics.max_loss is UNLIMITED
    max_loss = metrics.max_loss if loss_unl or charges is None else metrics.max_loss + charges
    max_profit = metrics.max_profit if profit_unl or charges is None else metrics.max_profit - charges
    return None if profit_unl else max_profit, None if loss_unl else max_loss


def _shown_summary(strategy, charges):
    """The Builder summary's own figures (None = Unlimited there); only the level lookups are stand-ins."""
    levels = SimpleNamespace(lower_be=None, upper_be=None, breakevens=(), risk_boundaries=())
    inputs = SimpleNamespace(underlying="NIFTY", strategy=strategy)
    return _summary(strategy_metrics(strategy), levels, inputs, charges)


def test_maximums_after_charges_equal_the_old_formula_on_every_position():
    compared = unlimited = 0
    for strategy in all_strategies():
        if not strategy.is_single_expiry:
            continue
        for charges in CHARGES:
            shown = _shown_summary(strategy, charges)
            old = _old_maximums(strategy_metrics(strategy), charges)
            assert (exact(shown.max_profit), exact(shown.max_loss)) == (exact(old[0]), exact(old[1]))
            assert (shown.max_profit_unlimited, shown.max_loss_unlimited) == (old[0] is None, old[1] is None)
            compared += 1
            unlimited += None in old
    assert compared > 300 * len(CHARGES) and unlimited > 0


@pytest.mark.parametrize("name, charges, profit, loss", [
    ("golden_condor", None, "6825.00", "8175.00"),
    ("golden_condor", "236.98", "6588.02", "8411.98"),
    ("golden_condor", "25000", "-18175.00", "33175.00"),  # charges larger than the most it can make
    ("unlimited_loss_short_call", "47.71", "5899.79", None),  # 91.5 x 65 - 47.71
    ("unlimited_profit_long_call", "47.71", None, "5995.21"),  # 91.50 x 65 + 47.71
    ("zero_max_loss", "47.71", "14952.29", "47.71"),
])
def test_maximums_after_charges_by_hand(name, charges, profit, loss):
    shown = _shown_summary(EDGE_STRATEGIES[name], None if charges is None else D(charges))
    assert shown.max_profit == (None if profit is None else D(profit))
    assert shown.max_loss == (None if loss is None else D(loss))


# ---- live P&L as a percent of max profit / max loss (ofo.rules.inputs, ADR-011) ------------------------------------


NOW = datetime.datetime(2026, 10, 17, 11, 15, tzinfo=datetime.UTC)


def _old_percents(strategy) -> tuple[object, object]:
    """(PNL_PCT_OF_MAX_PROFIT, PNL_PCT_OF_MAX_LOSS); None = the input is left missing."""
    if not strategy.is_single_expiry or any(leg.ltp is None for leg in strategy.legs):
        return None, None
    metrics, pnl = strategy_metrics(strategy), strategy.live_pnl()
    of_profit = of_loss = None
    if metrics.max_profit is not UNLIMITED and metrics.max_profit > 0:
        of_profit = pnl * 100 / metrics.max_profit
    if metrics.max_loss is not UNLIMITED and metrics.max_loss > 0:
        of_loss = -pnl * 100 / metrics.max_loss
    return of_profit, of_loss


def _rule_percents(strategy) -> tuple[object, object]:
    snapshot = snapshot_from_strategy(strategy, underlying_level=D("23200"), as_of=NOW,
                                      data_health=DataHealth.AVAILABLE)
    return snapshot.get(InputName.PNL_PCT_OF_MAX_PROFIT), snapshot.get(InputName.PNL_PCT_OF_MAX_LOSS)


def test_rule_percents_equal_the_old_formula_on_every_position():
    results = [(_rule_percents(s), _old_percents(s)) for s in all_strategies()]
    for new, old in results:
        assert tuple(map(exact, new)) == tuple(map(exact, old))
    stated = [v for _, old in results for v in old if v is not None]
    assert len(results) > 300 and len(stated) > 300
    assert any(v < 0 for v in stated) and any(v > 0 for v in stated) and any(v == 0 for v in stated)


@pytest.mark.parametrize("name, of_profit, of_loss", [
    ("golden_condor", "20", "-16.69724770642201834862385321"),  # 1,365 / 6,825; -1,365 / 8,175, to 28 digits
    ("unlimited_loss_short_call", "-31.20218579234972677595628415", None),  # -(28.55 / 91.50)
    ("unlimited_profit_long_call", None, "96.61202185792349726775956284"),  # 88.40 / 91.50
    ("zero_pnl", None, "0"),
    ("zero_max_loss", "5", None),  # (5 + 5) / 200; no loss to be a percent of
    ("cannot_win", None, "2.380952380952380952380952381"),  # -(-10 + 5) x 75 / (210 x 75)
    ("no_ltp_on_one_leg", None, None),
    ("calendar", None, None),
])
def test_rule_percents_by_hand(name, of_profit, of_loss):
    got = _rule_percents(EDGE_STRATEGIES[name])
    assert got == (None if of_profit is None else D(of_profit), None if of_loss is None else D(of_loss))
