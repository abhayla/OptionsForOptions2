"""Issue #400 (ADR-008): each figure moved into the one engine equals the formula it replaced, digit for digit.

The ``_old_*`` functions are the formulas as they stood outside the engine at c8fd9cbeb, kept here only as the
reference. They run beside the product's own public functions on every recorded position and on the edge shapes in
``moved_money_cases``. Amounts worked by hand stand beside them, so a shared mistake is not hidden.
"""
# ruff: noqa: PLR2004 - exact expected amounts and case counts are the assertions
from __future__ import annotations

import datetime
import json
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from moved_money_cases import EDGE_STRATEGIES, EXPIRY, FIXTURES, all_strategies, documents, exact, last_prices
from ofo.charges.calculator import ChargeOrder
from ofo.engine import UNLIMITED, Strategy, strategy_metrics
from ofo.engine.black_scholes import GREEK_STEP, Greeks
from ofo.engine.extremes import BookExtremes
from ofo.engine.extremes_charges import with_charges
from ofo.engine.inputs import LegInput, SpotReading, StrategyInput
from ofo.engine.legs import Action, Instrument, Leg, live_pnl
from ofo.engine.metrics import maximums_after_charges
from ofo.engine.model import leg_greeks_unrounded, model_inputs
from ofo.engine.whole_trade import whole_trade_after
from ofo.execution.cost import basket_cost, signed_premium
from ofo.execution.margin_gate import basket_requirement, required_from_basket_reply
from ofo.marketdata.forward import spot_fallback_forward
from ofo.money import zerodha_paise
from ofo.orders.model import FillEvent, realised_pnl
from ofo.outcome.money import CHECKED, funds_share
from ofo.outcome.service import _summary
from ofo.rules.inputs import DataHealth, InputName, snapshot_from_strategy
from ofo.table import ColumnId, build_table
from ofo.timeutil import IST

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
    """The old formula, except where it was wrong (#948): it added the charges to a max loss already floored at 0, so a
    position whose worst result is a profit showed the charges as its loss. The signed worst result takes them."""
    profit_unl, loss_unl = metrics.max_profit is UNLIMITED, metrics.max_loss is UNLIMITED
    max_loss = metrics.max_loss if loss_unl or charges is None else metrics.max_loss + charges
    if not loss_unl and charges is not None and metrics.min_pnl >= 0:
        # no loss is always the digits "0", as without charges (the old sum wrote 0 + 0.00 as "0.00", the same value)
        max_loss = charges - metrics.min_pnl if charges > metrics.min_pnl else D(0)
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
    # #948: credit (60 - 50) x 75 = 750 is the worst result. It pays 47.71 or 750 of charges in full, so there is no
    # loss (this read 47.71, the charges themselves, before the fix); 800 of charges leave a loss of 50.
    ("cannot_lose", None, "15750", "0"),
    ("cannot_lose", "47.71", "15702.29", "0"),
    ("cannot_lose", "750", "15000", "0"),
    ("cannot_lose", "800", "14950", "50"),
])
def test_maximums_after_charges_by_hand(name, charges, profit, loss):
    shown = _shown_summary(EDGE_STRATEGIES[name], None if charges is None else D(charges))
    assert shown.max_profit == (None if profit is None else D(profit))
    assert shown.max_loss == (None if loss is None else D(loss))


def test_every_after_charges_figure_agrees_on_every_position():
    """#948, the class: the Builder summary, the adjustment review (``whole_trade_after``) and the trade page (the
    signed ``with_charges``) state one max loss and max profit for the same legs and charges."""
    paisa_charges = [D("0"), D("47.71"), D("236.98"), D("25000")]  # the review takes whole paise only
    compared = no_loss = 0
    for strategy in all_strategies():
        if not strategy.is_single_expiry:
            continue
        metrics = strategy_metrics(strategy)
        for charges in paisa_charges:
            shown = maximums_after_charges(metrics, charges)
            review = whole_trade_after(strategy, booked_pnl=D(0), paid_charges=charges, adjustment_charges=D(0),
                                       open_exit_charges=D(0)).after_charges
            page = with_charges(BookExtremes(None, None, metrics.max_profit, metrics.min_pnl, None), charges)
            assert shown == (review.max_profit, review.max_loss)
            assert shown[0] == page.max_profit
            assert shown[1] == (UNLIMITED if page.max_loss is UNLIMITED else max(-page.max_loss, D(0)))
            compared += 1
            no_loss += shown[1] == 0
    assert compared > 300 * len(paisa_charges) and no_loss > 0


def test_a_position_that_ends_above_zero_after_charges_reads_no_loss_everywhere_in_the_summary():
    """#948: the sentence (ADR-071: a zero amount reads the same way), the ratio (REQ-081) and % of margin needed."""
    shown = _shown_summary(EDGE_STRATEGIES["cannot_lose"], D("47.71"))
    assert str(shown.what_can_i_lose).startswith(
        "At most \u20b90.00 at expiry, including about \u20b947.71 of charges and taxes.")
    assert (shown.reward_risk, shown.risk_reward) == (None, None)
    assert str(shown.reward_risk_reason) == "max loss is 0"
    margin = SimpleNamespace(needed=D("61163"), checked_at=NOW, state=CHECKED)
    assert funds_share(shown.max_profit, shown.max_loss, margin).max_loss_percent == 0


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


# ---- the strategy table (ofo.table.model.build_table, REQ-035) ------------------------------------------------------


MONEY_CELLS = (ColumnId.ENTRY_VALUE, ColumnId.CURRENT_VALUE, ColumnId.UNREALIZED_PNL, ColumnId.PNL_PERCENT)
GREEK_CELLS = (ColumnId.DELTA, ColumnId.GAMMA, ColumnId.THETA, ColumnId.VEGA)


def _table_inputs(strategy):
    """The strategy as gated engine inputs: 12% IV on every option, spot near its strikes, 3 days before expiry."""
    nearest = min(leg.expiry for leg in strategy.legs)
    at = datetime.datetime.combine(nearest, datetime.time(11, 0), tzinfo=IST) - datetime.timedelta(days=3)
    strikes = [leg.strike for leg in strategy.legs if leg.strike is not None] or [D("23200")]
    spot = SpotReading(level=(min(strikes) + max(strikes)) / 2, at=at, health=DataHealth.AVAILABLE)
    legs = tuple(LegInput("NIFTY", f"LEG{i}", x.action, x.instrument, x.strike, x.expiry, x.quantity, x.entry_price,
                          x.ltp, D("0.12") if x.is_option else None) for i, x in enumerate(strategy.legs))
    si = StrategyInput(underlying="NIFTY", valuation_time=at, rate=D("0.065"), legs=legs, spot=spot)
    return model_inputs(si, {e: spot_fallback_forward(e, spot.level, at, at, si.rate, days_in_year=si.days_in_year,
                                                      spot_health=spot.health) for e in {x.expiry for x in legs}})


def _old_percent(top: D, bottom: D, step: str, rounding: str) -> D:
    with localcontext() as ctx:
        ctx.prec = 50
        ratio = (top / bottom) * 100
    return ratio.quantize(D(step), rounding=rounding)


def _old_leg_cells(leg) -> tuple[object, ...]:
    """(Entry Value, Current Value, Unrealised P&L, P&L %) of one leg."""
    entry = leg.entry_price * leg.quantity
    if leg.ltp is None:
        return entry, None, None, None
    pnl = live_pnl(leg)
    percent = None if entry == 0 else _old_percent(pnl, abs(entry), "0.01", ROUND_HALF_EVEN)
    return entry, leg.ltp * leg.quantity, pnl, percent


def _old_total_cells(strategy) -> tuple[object, ...]:
    """The TOTAL row's four cells, Entry and Current Value as (magnitude, Cr / Dr side)."""
    legs = strategy.legs
    futures = any(not leg.is_option for leg in legs)
    priced = all(leg.ltp is not None for leg in legs)

    def net(price: str) -> tuple[object, object]:
        if futures or (price == "ltp" and not priced):
            return None, None
        total = sum(((getattr(x, price) if x.action is Action.SELL else -getattr(x, price)) * x.quantity
                     for x in legs), D(0))
        return (total, None) if total == 0 else (abs(total), "Cr" if total > 0 else "Dr")

    pnl = sum((live_pnl(leg) for leg in legs), D(0)) if priced else None
    percent = None
    if priced and strategy.is_single_expiry:
        max_loss = strategy_metrics(strategy).max_loss
        if max_loss is not UNLIMITED and max_loss != 0:
            percent = _old_percent(pnl, max_loss, "0.1", ROUND_HALF_UP)
    return net("entry_price"), net("ltp"), pnl, percent


def _old_position_greeks(model, leg_input) -> list[D]:
    unit = (Greeks(D(1), D(0), D(0), D(0)) if leg_input.instrument is Instrument.FUT
            else leg_greeks_unrounded(model, leg_input))
    sign = D(1) if leg_input.action is Action.BUY else D(-1)
    return [getattr(unit, g) * sign * leg_input.quantity for g in ("delta", "gamma", "theta", "vega")]


def test_table_money_cells_equal_the_old_formulas_on_every_position():
    legs_compared = 0
    for strategy in all_strategies():
        rows = build_table(_table_inputs(strategy)).rows
        for leg, row in zip(strategy.legs, rows, strict=False):
            assert [exact(row.cell(c).value) for c in MONEY_CELLS] == [exact(v) for v in _old_leg_cells(leg)]
            legs_compared += 1
        entry, current, pnl, percent = _old_total_cells(strategy)
        total = rows[-1]
        for column, (value, side) in ((ColumnId.ENTRY_VALUE, entry), (ColumnId.CURRENT_VALUE, current)):
            assert (exact(total.cell(column).value), total.cell(column).side) == (exact(value), side)
        assert exact(total.cell(ColumnId.UNREALIZED_PNL).value) == exact(pnl)
        assert exact(total.cell(ColumnId.PNL_PERCENT).value) == exact(percent)
    assert legs_compared > 1200


def test_table_greek_cells_equal_the_old_signed_position_on_every_position():
    """A zero is 0.0000: the old cell could carry -0.0000, the sign of the pricing model's remainder."""
    for strategy in all_strategies():
        model = _table_inputs(strategy)
        rows = build_table(model).rows
        positions = [_old_position_greeks(model, leg) for leg in model.legs]
        for row, position in zip(rows, positions, strict=False):
            assert [exact(row.cell(c).value) for c in GREEK_CELLS] == [
                exact(v.quantize(GREEK_STEP, rounding=ROUND_HALF_EVEN) + 0) for v in position]
        totals = [sum(column, D(0)) for column in zip(*positions, strict=True)]
        assert [exact(rows[-1].cell(c).value) for c in GREEK_CELLS] == [
            exact(v.quantize(GREEK_STEP, rounding=ROUND_HALF_EVEN) + 0) for v in totals]


@pytest.mark.parametrize("name, entry, side, current, current_side, pnl, percent", [
    ("golden_condor", "6825.00", "Cr", "5460.00", "Cr", "1365.00", "16.7"),
    ("unlimited_loss_short_call", "5947.5", "Cr", "7803.25", "Cr", "-1855.75", None),
    ("cannot_win", "15750.00", "Dr", "15375.00", "Dr", "-375.00", "-2.4"),
    ("ratio_1_2", "1500", "Cr", "2422.50", "Cr", "-922.50", None),
    ("zero_ltp", "217.75", "Cr", "0", None, "217.75", None),
    ("futures_hedge", None, None, None, None, "78.75", "0.3"),  # 825 - 746.25; most it can lose 24,750
    ("no_ltp_on_one_leg", "3000", "Dr", None, None, None, None),
])
def test_table_total_row_by_hand(name, entry, side, current, current_side, pnl, percent):  # noqa: PLR0913
    total = build_table(_table_inputs(EDGE_STRATEGIES[name])).rows[-1]
    shown = [(total.cell(c).value, total.cell(c).side) for c in MONEY_CELLS]
    assert shown == [(None if v is None else D(v), s) for v, s in (
        (entry, side), (current, current_side), (pnl, None), (percent, None))]


def test_leg_percent_rounds_half_even_on_a_tie():
    """0.01 on an entry of 200 is 0.005 %: half-even gives 0.00, half-up would give 0.01."""
    leg = Leg(Action.BUY, Instrument.CE, D("23000"), EXPIRY, 65, D("200"), D("200.01"))
    row = build_table(_table_inputs(Strategy((leg,)))).rows[0]
    assert str(row.cell(ColumnId.PNL_PERCENT).value) == "0.00"


# ---- order preview net premium (ofo.execution.cost, ADR-097) --------------------------------------------------------


def _old_net_premium(orders) -> D:
    sign = {"BUY": D(-1), "SELL": D(1)}
    return sum((sign[o.side] * o.price * o.quantity for o in orders), D(0))


def _baskets(strategy) -> list[list[ChargeOrder]]:
    """The entry basket at the entry prices and, where every leg has a price, the exit basket at the last prices. An
    order cannot carry a price of 0, so such a leg is left out."""
    entry = [ChargeOrder("NSE_FO", x.action.value, x.quantity, x.entry_price) for x in strategy.legs if x.entry_price]
    exits = [ChargeOrder("NSE_FO", OTHER[x.action].value, x.quantity, x.ltp) for x in strategy.legs if x.ltp]
    return [basket for basket in (entry, exits) if basket]


def test_basket_net_premium_equals_the_old_formula_on_every_position():
    baskets = [b for s in all_strategies() for b in _baskets(s)]
    assert len(baskets) > 600
    for orders in baskets:
        assert exact(basket_cost(orders, None).net_premium) == exact(_old_net_premium(orders))
        assert [exact(signed_premium(o)) for o in orders] == [exact(_old_net_premium([o])) for o in orders]


@pytest.mark.parametrize("name, entry, exits", [
    ("golden_condor", "6825.00", "-5460.00"),
    ("cannot_win", "-15750.00", "15375.00"),
    ("ratio_1_2", "1500", "-2422.50"),
])
def test_basket_net_premium_by_hand(name, entry, exits):
    got = [basket_cost(b, None).net_premium for b in _baskets(EDGE_STRATEGIES[name])]
    assert got == [D(entry), D(exits)]


# ---- margin the basket needs (ofo.execution.margin_gate, ADR-094) ---------------------------------------------------


RECORDED_BASKETS = [
    FIXTURES.parents[1] / "docs/research/kite-proof-2026-10-07/rest-2026-10-15/margins_basket.json",
    *(FIXTURES / "kite_margins" / f"basket-2026-10-16-{name}.json" for name in (
        "buy-ce-otm-bump0", "exit-sell-held", "long-strangle-bump5", "sensex-long-strangle-bump5")),
]


def _old_requirement(data, orders) -> tuple[D, D]:
    top_up = D(0)
    for row, o in zip(data["orders"], orders, strict=True):
        if o.transaction_type == "BUY" and o.tradingsymbol[-2:] in ("CE", "PE"):
            top_up += max(D(0), o.quantity * o.price - zerodha_paise(D(row["option_premium"])))
    return max(zerodha_paise(D(data["final"]["total"])), D(0)), top_up


def _same_requirement(data, orders) -> tuple[D, D]:
    got, old = basket_requirement(data, orders), _old_requirement(data, orders)
    assert tuple(map(exact, got)) == tuple(map(exact, old))
    assert exact(required_from_basket_reply(data, orders)) == exact(old[0] + old[1])
    return got


def _order(symbol: str, side: str, quantity: int, price: D) -> SimpleNamespace:
    return SimpleNamespace(exchange="NFO", tradingsymbol=symbol, transaction_type=side, quantity=quantity, price=price)


@pytest.mark.parametrize("path", RECORDED_BASKETS, ids=lambda p: p.stem)
@pytest.mark.parametrize("bump", ["0", "0.05", "5"])  # the recorded limit, and limits above it
def test_margin_requirement_equals_the_old_formula_on_zerodhas_recorded_replies(path, bump):
    doc = json.loads(path.read_text(encoding="utf-8"), parse_float=D)
    orders = [_order(r["tradingsymbol"], r["transaction_type"], r["quantity"], D(str(r["price"])) + D(bump))
              for r in doc["request"]]
    for order, r in zip(orders, doc["request"], strict=True):
        order.exchange = r["exchange"]
    data = doc["reply"]["data"]  # one recording keeps its numbers as text ("numbers recorded as strings")
    rows = [r | {"option_premium": D(r["option_premium"])} for r in data["orders"]]
    _same_requirement({"final": {"total": D(data["final"]["total"])}, "orders": rows}, orders)


def test_margin_requirement_equals_the_old_formula_on_every_position():
    """Each position as a basket at its entry prices, with Zerodha pricing every BUY leg at the last price."""
    compared = topped_up = 0
    for strategy in all_strategies():
        legs = [x for x in strategy.legs if x.entry_price and x.ltp is not None]
        orders = [_order(f"L{i}{x.instrument.value}", x.action.value, x.quantity, x.entry_price)
                  for i, x in enumerate(legs)]
        rows = [{"tradingsymbol": o.tradingsymbol, "exchange": "NFO", "option_premium": x.ltp * x.quantity}
                for o, x in zip(orders, legs, strict=True)]
        for total in (D("68498.85000000001"), D("-214.5"), 0):
            _, top_up = _same_requirement({"final": {"total": total}, "orders": rows}, orders)
            compared += 1
            topped_up += top_up > 0
    assert compared > 900 and 0 < topped_up < compared


@pytest.mark.parametrize("price, charged, top_up", [
    ("91.50", "5200", "747.50"),  # 65 x 91.50 = 5,947.50
    ("91.50", "5947.50", "0"),
    ("80", "5947.50", "0"),  # Zerodha counts more than the limit: never a credit
    ("91.50", "0", "5947.50"),
])
def test_margin_top_up_by_hand(price, charged, top_up):
    data = {"final": {"total": D("1000")}, "orders": [
        {"tradingsymbol": "ACE", "exchange": "NFO", "option_premium": D(charged)}]}
    assert _same_requirement(data, [_order("ACE", "BUY", 65, D(price))]) == (D("1000"), D(top_up))
