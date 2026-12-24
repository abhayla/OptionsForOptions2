"""ADR-008: a position's Greeks are summed from the UNROUNDED per-unit engine Greeks and rounded once, on the answer.

Real case ADJ-16 (NIFTY 65 x 2 lots, monthly condor): the Compare multiplied each leg's 4-decimal Greeks by the
quantity, so it read gamma -0.0780 / delta -0.2340 where the builder's TOTAL row reads -0.0685 / -0.2222, and named
A-28 and A-11 both "Gamma closest to zero" (exact -0.0366 and -0.0524). Every case goes through the real market read
(``adjustment_readers.read_market``, ``background.market_inputs``); the expected sums are worked out here with
``math.erf``, not with the engine. No database.
"""
from __future__ import annotations

import asyncio
import dataclasses
import datetime
import math
import statistics
from decimal import Decimal as D

import pytest
from ofo.adjustment import delta_neutral as dn
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import PositionLeg
from ofo.engine import adjust_ratios
from ofo.engine.black_scholes import Greeks
from ofo.engine.legs import Action
from ofo.marketdata.shared_compute import FeedScope
from ofo_app import adjustment_check as check
from ofo_app import adjustment_readers as readers
from ofo_app import background, scenario_mode
from ofo_app.routes import adjustment as route
from ofo_app.routes import outcome
from ofo_app.routes import paper as paper_route
from test_adjustment_approaches_route import client_for, load, post, tracked_of
from test_background_cycle import (  # noqa: F401 - the fixtures are used by name
    DEFAULTS,
    Prov,
    _price_time,
    _watched,
    scenario_on,
    scn,
)

STEP = D("0.0001")
NAMES = ("delta", "gamma", "theta", "vega")


def _read(monkeypatch, sid: str):
    """(scenario, tracked, the screen's real market read) of one scenario of the library."""
    sc, scene = load(sid), scenario_mode.load(sid)
    monkeypatch.setattr(readers, "_scenario", lambda: scene)
    tracked = tracked_of(sc)
    ctx = outcome.MarketContext(scene.provider, scene.clock, scene.rate)
    return sc, tracked, asyncio.run(readers.read_market(tracked, ctx))


def _hand(market, leg) -> dict[str, float]:
    """One leg's per-unit Greeks by hand (Hull; theta on the forward, ADR-234) at the engine's IV."""
    f = market.forward_model
    s, k, t, r, q = map(float, (f.spot, leg.strike, f.years, f.rate, f.implied_yield))
    v = float(market.leg_ivs[leg.tradingsymbol])
    d1 = (math.log(s / k) + (r - q + v * v / 2) * t) / (v * math.sqrt(t))
    pdf, cdf = math.exp(-d1 * d1 / 2) / math.sqrt(2 * math.pi), (1 + math.erf(d1 / math.sqrt(2))) / 2
    qf = math.exp(-q * t)
    return {"delta": qf * (cdf if leg.type == "CE" else cdf - 1), "gamma": qf * pdf / (s * v * math.sqrt(t)),
            "theta": -s * qf * pdf * v / (2 * math.sqrt(t)) / 365, "vega": s * qf * pdf * math.sqrt(t) / 100}


def _hand_total(market, legs) -> dict[str, float]:
    unit = [(_hand(market, x), x.lots * x.lot * (1 if x.side == "BUY" else -1)) for x in legs]
    return {n: sum(g[n] * qty for g, qty in unit) for n in NAMES}


def _answer(monkeypatch, sid: str):
    """(tracked, market, the Compare's reply) of one scenario, on the screen's real market read."""
    sc, tracked, market = _read(monkeypatch, sid)
    client = client_for(sc)

    async def real_read(_tracked, _ctx):
        return market
    client.app.dependency_overrides[route.get_market_reader] = lambda: real_read
    reply = post(client)
    assert reply.status_code == 200, reply.text  # noqa: PLR2004
    return tracked, market, reply.json()


@pytest.fixture
def adj16(monkeypatch):
    return _answer(monkeypatch, "ADJ-16")


def _values(body, row: str) -> dict[str, str | None]:
    return {a: c["value"] for a, c in next(x for x in body["criteria"] if x["id"] == row)["values"].items()}


def test_the_compare_greeks_are_rounded_once_after_the_sum(adj16):
    tracked, market, body = adj16
    hand = _hand_total(market, tracked.position.legs)
    same = {n: _values(body, n)["A-36"] for n in NAMES}  # A-36 changes nothing: the position as it stands
    assert same == {"delta": "-0.2222", "gamma": "-0.0685", "theta": "907.1483", "vega": "-676.8995"}
    for n in NAMES:
        assert abs(float(same[n]) - hand[n]) <= 0.00006, (n, same[n], hand[n])  # noqa: PLR2004 - half a shown step


def _far_market(sc, market, expiry: datetime.date):
    """The market with the later expiry's own time and yield, by put-call parity on that chain's mids (ADR-061)."""
    f = market.forward_model
    years = f.years + D((expiry - f.expiry).days) / 365
    t, r = float(years), float(f.rate)
    chain = next(c for c in sc["market"]["chains"] if c["expiry"] == expiry.isoformat())
    mid = {(x["strike"], x["type"]): (float(x["bid"]) + float(x["ask"])) / 2 for x in chain["rows"]}
    forward = statistics.median(float(k) + math.exp(r * t) * (mid[k, "CE"] - mid[k, "PE"]) for k in {k for k, _ in mid})
    own = dataclasses.replace(f, expiry=expiry, years=years, implied_yield=D(r - math.log(forward / float(f.spot)) / t))
    return dataclasses.replace(market, forward_model=own)


def test_a_far_expiry_leg_is_summed_unrounded_too(monkeypatch):
    """ADJ-37, a calendar (SELL 23000 CE 3 Nov, BUY 23000 CE 9 Nov, 65 x 1): the far leg's Greeks come from the later
    expiry's own chain model. Rounded per unit first, its gamma 0.000905 is 0.0009 and the net reads -0.0796."""
    tracked, market, body = _answer(monkeypatch, "ADJ-37")
    near, far = sorted(tracked.position.legs, key=lambda x: x.expiry)
    assert near.expiry < far.expiry
    near_hand = _hand_total(market, [near])
    far_hand = _hand_total(_far_market(load("ADJ-37"), market, far.expiry), [far])
    same = {n: _values(body, n)["A-36"] for n in NAMES}
    assert same == {"delta": "-3.9079", "gamma": "-0.0793", "theta": "1022.2664", "vega": "501.6098"}
    assert body["delta_neutral"]["net_delta"] == same["delta"]
    for n in NAMES:
        want = near_hand[n] + far_hand[n]
        assert abs(float(same[n]) - want) <= 0.00015, (n, same[n], want)  # noqa: PLR2004 - 0.0001 step, 6 dp IVs


def test_only_the_approach_with_the_smallest_real_gamma_leads(adj16):
    _tracked, _market, body = adj16
    gamma = _values(body, "gamma")
    assert (gamma["A-28"], gamma["A-11"]) == ("-0.0366", "-0.0524")
    assert next(x for x in body["criteria"] if x["id"] == "gamma")["leaders"] == ["A-28"]


def test_the_delta_neutral_figures_and_the_what_changes_block_read_the_same_net_delta(adj16):
    _tracked, _market, body = adj16
    block = body["delta_neutral"]
    assert (block["net_delta"], block["option_remaining"], block["future_remaining"]) == ("-0.2222",) * 3
    assert (block["option_type"], block["option_lots"], block["future_lots"]) == ("CE", 0, 0)
    assert _values(body, "delta")["A-36"] == block["net_delta"]


def test_the_chain_rows_and_one_short_legs_delta_stay_at_four_decimals(adj16):
    """The shown figure of ONE option is what a roll picks by and what T-03 compares: unchanged."""
    tracked, market, _body = adj16
    shorts = [x for x in tracked.position.legs if x.side == "SELL"]
    row = {r.tradingsymbol: r.delta for r in market.chain}
    assert [row[x.tradingsymbol] for x in shorts] == [D("-0.1467"), D("0.1281")]
    assert [check._abs_delta(market, x, None, None) for x in shorts] == [D("0.1467"), D("0.1281")]


@pytest.mark.parametrize(("sid", "value", "fires"), [("ADJ-25a", "0.3500", True), ("ADJ-25b", "0.3400", False)])
def test_the_delta_limit_boundary_still_reads_the_shown_delta(monkeypatch, sid, value, fires):
    _sc, tracked, market = _read(monkeypatch, sid)
    shorts = tuple(check._short_leg(market, x, None, None) for x in tracked.position.legs if x.side == "SELL")
    delta = pe.sold_leg_delta(shorts)
    assert delta == D(value) and (delta >= D("0.35")) is fires


def _assert_net_per_lot_is_exact(market, position):
    held = check.held_legs(position, market)
    num, den = adjust_ratios.net_delta_per_lot(tuple((h.greeks, Action(h.side), h.lots, h.lot) for h in held))
    want = _hand_total(market, position.legs)
    assert abs(float(num / den) - abs(want["delta"]) / max(x.lots * x.lot for x in position.legs)) < 1e-9  # noqa: PLR2004
    total = adjust_ratios.position_total(tuple((h.greeks, Action(h.side), h.lots, h.lot) for h in held))
    for n in NAMES:  # T-14t reads theta, T-14v vega
        assert abs(float(getattr(total, n)) - want[n]) < 1e-6, n  # noqa: PLR2004


def test_the_position_rules_on_the_screen_read_unrounded_greeks(monkeypatch):
    _sc, tracked, market = _read(monkeypatch, "ADJ-16")
    _assert_net_per_lot_is_exact(market, tracked.position)


def test_the_worker_carries_the_same_unrounded_greeks(scn, scenario_on):  # noqa: F811
    prov = Prov(scn)
    at, watched = _price_time(prov), _watched(scn)[0]
    read = background.read_prices(prov, watched, at)
    market = background.market_inputs(watched, read, FeedScope(background.SharedCompute(), "owner"), at, DEFAULTS)
    _assert_net_per_lot_is_exact(market, watched.tracked.position)
    ctx = outcome.ctx_in_force(outcome.MarketContext(prov, lambda: at, scn.rate), DEFAULTS)
    screen = asyncio.run(readers.read_market(watched.tracked, ctx))
    for leg in watched.tracked.position.legs:
        assert market.leg_greeks[leg.tradingsymbol] == screen.leg_greeks[leg.tradingsymbol]
    shown = {r.tradingsymbol: r.delta for r in market.chain}
    assert all(shown[x.tradingsymbol] == market.leg_greeks[x.tradingsymbol].delta.quantize(STEP)
               for x in watched.tracked.position.legs)


def test_the_starting_point_state_sums_unrounded_greeks_and_keeps_the_short_delta_as_shown():
    """The rule state at the fill (F-71): S-02 / T-04 sum unrounded Greeks, T-03 reads the shown delta."""
    clock = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
    leg = PositionLeg("SELL", "CE", D(23500), datetime.date(2026, 11, 10), 2, D("90"), "NIFTY26N1023500CE", lot=65)
    position = dataclasses.replace(tracked_of(load("ADJ-16")).position, legs=(leg,))
    now = pe.StrategyState(stops=None, expiry_kind="weekly")
    state = check._entry_state(clock, D("23300"), D("0.12"), now, position)
    exact = state.held[0].greeks.delta
    assert exact != exact.quantize(STEP)
    assert state.shorts[0].abs_delta == abs(exact).quantize(STEP)


def test_a_net_that_rounds_to_zero_reads_zero_without_a_sign():
    """The float remainder of a sum that is zero on the answer is neither shown as -0.0000 nor flips the side."""
    legs = [dn.LegDelta("A", "BUY", 1, D("0.5"), lot=65), dn.LegDelta("B", "SELL", 1, D("0.4999999999999"), lot=65)]
    ce, pe = dn.AtmOption(D("0.5"), 65), dn.AtmOption(D("-0.5"), 65)
    got = dn.figures(legs, ce, pe, 65)
    assert (format(got.net_delta, "f"), got.option_type, got.option.lots, got.future.lots) == ("0.0000", "CE", 0, 0)
    flipped = dn.figures([dataclasses.replace(x, side="SELL" if x.side == "BUY" else "BUY") for x in legs],
                         ce, pe, 65)
    assert (format(flipped.net_delta, "f"), flipped.option_type) == ("0.0000", "CE")


@pytest.mark.parametrize("noise", ["-0.000021", "-0.00000053", "0.000049", "-0.00005"])
def test_a_paper_greek_that_is_zero_at_four_decimals_shows_zero(noise):
    """The remainder of a sum that nets to zero is never printed: 0.00 (gamma 0.0000), as before the single rounding."""
    got = paper_route._greek_figures(Greeks(*[D(noise)] * 4))
    assert [str(got[n]) for n in NAMES] == ["0.0000"] * 4
    assert [got[f"{n}_text"] for n in NAMES] == ["0.00", "0.0000", "0.00", "0.00"]


def test_a_paper_greek_text_is_still_rounded_once_from_the_unrounded_value():
    got = paper_route._greek_figures(Greeks(D("1.23496"), D("-0.00126"), D("-0.00499"), D("0.00006")))
    assert [got[f"{n}_text"] for n in NAMES] == ["1.23", "-0.0013", "-0.0050", "0.00006"]
