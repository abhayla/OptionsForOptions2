"""One position, two lot sizes: every leg counts at ITS OWN contract's lot size (ADR-348, ADR-349).

NSE changes the NIFTY lot size from one expiry on, so a calendar can hold a 75-lot near contract and a 65-lot far one.
The reader used to keep the LAST leg's lot size for the whole position, so 2 lots of the near contract read as 130
units, not 150. Case: the library's calendar ADJ-37 (NIFTY 23000 CE, 3 Nov and 9 Nov 2026), the near expiry at 75:

    SELL 2 lots 3 Nov 23000 CE, entry 180.80, now 106.90 (mid 106.90): 2 x 75 = 150 units
    BUY  1 lot  9 Nov 23000 CE, entry 256.65, now 219.90 (mid 219.90): 1 x 65 =  65 units

Every figure is worked out by hand from those lines. The position is read from the paper orders and the market from the
screen's real ``read_market``. No database.
"""
from __future__ import annotations

import asyncio
import copy
import dataclasses
import datetime
from decimal import Decimal as D
from types import SimpleNamespace as NS

import pytest
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.preferences import from_values
from ofo.charges import ChargeOrder, charges_for_orders
from ofo.charges.round_trip import charge_segment
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.product import Product
from ofo.engine.whole_trade import near_pnl_at
from ofo.instruments.catalogue import Catalogue
from ofo.marketdata.spot_source import SpotAnswer
from ofo.reconciliation import grouping
from ofo.reconciliation.grouping import SuggestedPosition
from ofo.settings import defaults
from ofo.tracking import paper
from ofo_app import adjustment_check as check
from ofo_app import adjustment_readers as readers
from ofo_app import delta_neutral_reply, paper_book, scenario_mode, tracked_contracts
from ofo_app.routes import adjustment as route
from ofo_app.routes import leg_edit, outcome, tracking
from ofo_app.routes.leg_edit import cached_templates
from test_adjustment_approaches_route import client_for, gen, load, post

NEAR, FAR = "NIFTY26N0323000CE", "NIFTY26N0923000CE"
NEAR_UNITS, FAR_UNITS = 150, 65
T0 = datetime.datetime(2026, 10, 28, 4, 30, tzinfo=datetime.UTC)
PNL = D("8696.25")  # (180.80 - 106.90) x 150 = 11,085.00; (219.90 - 256.65) x 65 = -2,388.75
PREMIUM_LEFT = D("1741.50")  # 106.90 x 150 = 16,035.00 less 219.90 x 65 = 14,293.50


@pytest.fixture
def mixed(monkeypatch):
    """(scenario, tracked, market, the Compare's client) of the 75 / 65 calendar."""
    sc = copy.deepcopy(load("ADJ-37"))
    sc["market"]["chains"][0]["lot"] = 75
    monkeypatch.setattr(scenario_mode, "read", lambda _sid: sc)
    scene = scenario_mode.load("ADJ-37")
    monkeypatch.setattr(readers, "_scenario", lambda: scene)
    listed = {lc.broker_refs[0].broker_symbol: lc for lc in scene.provider.instrument_master()}
    assert (listed[NEAR].contract.lot_size, listed[FAR].contract.lot_size) == (75, 65)
    found = {i: NS(contract_id=i, stored=NS(listed=listed[s]), state=tracked_contracts.LIVE)
             for i, s in ((1, NEAR), (2, FAR))}
    orders = [NS(order=paper_book.NewOrder(1, "SELL", NEAR_UNITS, D("180.80"), "open", T0)),
              NS(order=paper_book.NewOrder(2, "BUY", FAR_UNITS, D("256.65"), "open", T0))]
    position = readers.entry_position_of(orders, found)
    today = datetime.datetime.fromisoformat(sc["clock"]["ist"]).date()
    position = dataclasses.replace(position, expiry_kind="weekly", today=today)
    tracked = route.Tracked(position, D(0), D(0), adjustments_used=0)
    market = asyncio.run(readers.read_market(tracked, outcome.MarketContext(scene.provider, scene.clock, scene.rate)))
    client = client_for(sc, rates=gen.RATES)

    async def read_tracked(_sid, _rates):
        return tracked

    async def read_market(_tracked, _ctx):
        return market
    client.app.dependency_overrides[route.get_tracked_reader] = lambda: read_tracked
    client.app.dependency_overrides[route.get_market_reader] = lambda: read_market
    return NS(sc=sc, tracked=tracked, market=market, client=client)


def _net(market, name: str) -> D:
    return (getattr(market.leg_greeks[FAR], name) * FAR_UNITS - getattr(market.leg_greeks[NEAR], name) * NEAR_UNITS)


def _state(mixed) -> pe.StrategyState:
    at = mixed.market.now
    spot = SpotAnswer(D(mixed.sc["market"]["spot"]), "feed", at, ())
    return check.state_of(mixed.tracked, mixed.market, spot, None, gen.RATES, True, None,
                          config=from_values(defaults()).approach, user_values=None, strategy_layer=None,
                          entry_facts=None, resolved=None)


def _row(body, name: str) -> dict:
    return next(x for x in body["criteria"] if x["id"] == name)["values"]


def test_the_check_reads_profit_and_premium_at_each_legs_own_units(mixed):
    state = _state(mixed)
    assert (state.pnl, state.premium_left) == (PNL, PREMIUM_LEFT)


def test_the_rules_per_lot_and_in_rupees_count_each_leg_at_its_own_lot_size(mixed, monkeypatch):
    """The measure each rule compares (numerator, denominator), read where the rule hands it to the comparison."""
    ctx, hit = NS(state=dataclasses.replace(_state(mixed), max_profit=D(10000))), {}
    monkeypatch.setattr(pe, "_compare", lambda _c, tid, num, den=D(1): hit.setdefault(tid, (num, den)))
    for rule in (pe._t04, pe._t06b, pe._t14t, pe._t14v):
        rule(ctx)
    num, den = hit["T-04"]  # ADR-348: units of delta over the units of the largest leg
    assert abs(num / den - abs(_net(mixed.market, "delta")) / NEAR_UNITS) < D("1e-15")
    # credit: 180.80 x 150 = 27,120.00 less 256.65 x 65 = 16,682.25
    assert hit["T-06b"] == (D(0), D("10437.75"))
    assert abs(hit["T-14t"][0] - _net(mixed.market, "theta") * 100) < D("1e-9")
    assert abs(hit["T-14v"][0] - max(-_net(mixed.market, "vega"), D(0)) * 100) < D("1e-9")


def test_the_after_charges_profit_closes_each_leg_at_its_own_quantity(mixed):
    seg = charge_segment("NIFTY")
    exits = charges_for_orders([ChargeOrder(seg, "BUY", NEAR_UNITS, D("106.90")),
                                ChargeOrder(seg, "SELL", FAR_UNITS, D("219.90"))], gen.RATES).total
    after = _state(mixed).pnl_after
    assert after is not None and abs(after - (PNL - exits)) <= D("0.01")


def test_the_compare_reply_trades_and_sums_each_leg_at_its_own_quantity(mixed):
    reply = post(mixed.client)
    assert reply.status_code == 200, reply.text  # noqa: PLR2004
    body = reply.json()
    exit_all = next(a for a in body["approaches"] if a["id"] == "A-31")
    assert sorted((t["action"], t["lots"], t["quantity"]) for t in exit_all["trades"]) == \
        [("BUY", 2, NEAR_UNITS), ("SELL", 1, FAR_UNITS)]
    assert _row(body, "premium_left")["A-36"]["value"] == str(PREMIUM_LEFT)
    # the exit: SELL 219.90 x 65 less BUY 106.90 x 150
    assert D(_row(body, "credit")["A-31"]["value"]) == -PREMIUM_LEFT
    for name in ("delta", "gamma", "theta", "vega"):
        assert D(_row(body, name)["A-36"]["value"]) == _net(mixed.market, name).quantize(D("0.0001")), name


def test_the_near_expiry_payoff_scales_each_leg_by_its_own_units(mixed):
    """Far below both strikes each call is worth nothing: 180.80 x 150 = 27,120.00 less 256.65 x 65 = 16,682.25."""
    t = mixed.tracked
    priced = route.price_after(t.position.legs, t.position, D(0), D(0), (), None, mixed.market)
    low = near_pnl_at(priced.near, D("1000"))
    assert abs(low - D("10437.75")) <= D("0.01")


def test_the_delta_neutral_lots_are_counted_in_the_lot_size_of_the_contract_named(mixed):
    """The option is the 3 Nov 23050 CE or PE, a 75-lot contract (ADR-349)."""
    got = delta_neutral_reply.block(mixed.tracked.position, mixed.market.chain, mixed.market.leg_greeks, D("23060"),
                                    future_lot=65)
    net = _net(mixed.market, "delta")
    assert got["net_delta"] == net.quantize(D("0.0001"))
    unit = mixed.market.leg_greeks[f"NIFTY26N0323050{got['option_type']}"].delta
    assert got["option_lots"] == int((-net / (unit * 75)).quantize(D(1)))
    assert got["option_remaining"] == (net + got["option_lots"] * 75 * unit).quantize(D("0.0001"))
    assert got["future_lots"] == int((-net / 65).quantize(D(1)))
    assert got["future_remaining"] == (net + got["future_lots"] * 65).quantize(D("0.0001"))


def _one_lot_each(mixed) -> route.Position:
    p = mixed.tracked.position
    return dataclasses.replace(p, legs=tuple(dataclasses.replace(x, lots=1) for x in p.legs))


def test_a_one_lot_calendar_of_two_lot_sizes_is_still_a_calendar(mixed):
    """75 units against 65 is one lot each: the calendar's own rules apply. 2 lots against 1 is no template."""
    listed = scenario_mode.load("ADJ-37").provider.instrument_master()
    spot = D(mixed.sc["market"]["spot"])
    assert check.strategy_type(_one_lot_each(mixed), spot, listed) == "calendar"
    assert check.strategy_type(_one_lot_each(mixed), None, listed) == "calendar"
    assert check.strategy_type(mixed.tracked.position, spot, listed) is None


def test_the_builder_the_tracking_page_and_the_import_label_read_the_shape_in_lots(mixed):
    scene = scenario_mode.load("ADJ-37")
    ctx = outcome.MarketContext(scene.provider, scene.clock, scene.rate)
    contracts = {lc.broker_refs[0].broker_symbol: lc for lc in scene.provider.instrument_master()}
    cat, spot = Catalogue(), D(mixed.sc["market"]["spot"])
    cat.load(contracts.values())
    legs, tracked, held = [], [], []
    for symbol, side, price in ((NEAR, "SELL", "180.80"), (FAR, "BUY", "256.65")):
        c = contracts[symbol].contract
        leg = Leg(Action(side), Instrument.CE, c.strike, c.expiry, c.lot_size, D(price))
        legs.append(leg_edit.edit.EditLeg(leg, lots=1, base_lots=1))
        tracked.append(paper.TrackedLeg(symbol, leg.action, leg.instrument, leg.strike, leg.expiry, leg.quantity,
                                        leg.entry_price, T0, c.lot_size))
        held.append(SuggestedPosition(symbol, symbol, "NIFTY", leg.instrument, leg.strike, leg.expiry,
                                      -c.lot_size if side == "SELL" else c.lot_size, leg.entry_price, Product.NRML,
                                      c.lot_size, c.tick_size))
    template, _hedged = leg_edit.shape_and_marks(cat, ctx, "NIFTY", legs)
    assert template is not None and template.id == "calendar_spread"
    book, view = NS(legs=[NS(exited=False)] * 2), NS(index=NS(price=spot))
    assert tracking._playbook_type(ctx, "NIFTY", tracked, book, view) == "calendar"
    label = grouping._make_labeller(cat, cached_templates(), {"NIFTY": spot})
    assert label(held) == "Long Calendar with Calls"


def test_the_entry_guide_reads_the_shape_in_lots(mixed, monkeypatch):
    seen = []
    monkeypatch.setattr(outcome, "entry_guide_for", lambda _deltas, stype: seen.append(stype))
    scene = scenario_mode.load("ADJ-37")
    ctx = outcome.MarketContext(scene.provider, scene.clock, scene.rate)
    legs = [NS(action=Action(x.side), instrument=Instrument(x.type), strike=x.strike, expiry=x.expiry, lots=x.lots,
               quantity=x.units, planned_entry=x.entry) for x in _one_lot_each(mixed).legs]
    out = NS(state=outcome.OutcomeState.COMPUTED, sold_deltas=(D("0.5"),), legs=legs, underlying="NIFTY",
             spot_level=D(mixed.sc["market"]["spot"]))
    outcome.entry_guide_fields(out, ctx)
    assert seen == ["calendar"]
