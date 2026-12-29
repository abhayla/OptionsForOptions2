"""REQ-155 AC-2..AC-8 at route level: POST /api/strategies/{id}/adjustment-approaches on the scenario library.

The tracked strategy and the market come from the scenario fixtures through the route's own seams (no database, no
Kite): every iron condor scenario's approaches equal ``expected.approach_after`` to the paisa (gross, booked P&L in).
"""
from __future__ import annotations

import asyncio
import datetime
import json
import re
import sys
from decimal import Decimal as D
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import APPROACH_IDS, ChainRow, Position, PositionLeg
from ofo.adjustment.compare import ROWS
from ofo.charges import ChargeRates
from ofo.engine.black_scholes import year_fraction
from ofo.marketdata.spot_source import SourceReading, SourceState
from ofo.outcome.service import MARGIN_CHECKED, Margin, margin_empty, margin_unreadable
from ofo.rules.inputs import DataHealth
from ofo_app import adjust_current, adjustment_check, paper_store, scenario_mode
from ofo_app import adjustment_readers as readers
from ofo_app.main import create_app
from ofo_app.regime_inputs import RegimeInputs
from ofo_app.routes import adjustment as route
from ofo_app.routes import outcome

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
import adjust_scenarios_gen as gen
import t19_support

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "adjust_scenarios"
IC_IDS = sorted(s["id"] for s in gen.scenarios() if s["family"] == "ic")


def load(sid: str) -> dict:
    return scenario_mode.read(sid)  # the one fixture reader


def _d(v):
    return None if v is None else D(str(v))


def tracked_of(sc: dict, booked="stated") -> route.Tracked:
    legs = tuple(PositionLeg(x["side"], x["type"], D(x["strike"]), datetime.date.fromisoformat(x["expiry"]), x["lots"],
                             D(x["entry"]), x["tradingsymbol"], lot=sc["lot"]) for x in sc["position"]["legs"])
    today = datetime.date.fromisoformat(sc["clock"]["ist"][:10])
    pos = Position(sc["underlying"], sc["expiry_kind"], today, legs)
    return route.Tracked(pos, None if booked == "unknown" else D(sc["position"]["booked_pnl"]), D("0"),
                         adjustments_used=sc["position"].get("adjustments_used"))


def market_of(sc: dict) -> route.MarketInputs:
    unpriced = {q["tradingsymbol"] for q in sc["broker"]["quote"]["legs"] if q["state"] != "stated"}
    rows, ids = [], {}
    later = sorted(c["expiry"] for c in sc["market"]["chains"] if c["expiry"] > sc["expiry"])
    for c in sc["market"]["chains"]:
        if c["expiry"] not in {sc["expiry"], *later[:1]}:  # its expiry + the next, as read_market (A-04, ADR-239)
            continue
        for r in c["rows"]:
            gone = r["tradingsymbol"] in unpriced
            rows.append(ChainRow(D(r["strike"]), r["type"], datetime.date.fromisoformat(c["expiry"]),
                                 r["tradingsymbol"], None if gone else _d(r["ltp"]), None if gone else _d(r["bid"]),
                                 None if gone else _d(r["ask"]), _d(r["delta"]), r["listed"], r["tradable"],
                                 r["low_oi"]["state"], r["low_oi"]["blocked"], r.get("oi"),
                                 None if gone else DataHealth.AVAILABLE,  # a stated book is a live one (ADR-172)
                                 lot=sc["lot"]))
            ids[r["tradingsymbol"]] = f"NSE_FO:{r['tradingsymbol']}"
    now = datetime.datetime.fromisoformat(sc["clock"]["ist"])
    spot = D(sc["market"]["spot"])
    feed_ok = sc["data_state"].get("feed", "ok") != "missing"
    return route.MarketInputs(tuple(rows), ids, spot, year_fraction(now, datetime.date.fromisoformat(sc["expiry"])),
                              D(sc["market"]["atm_iv"]),
                              SourceReading(SourceState.STATED, spot, now) if feed_ok else SourceReading(
                                  SourceState.ABSENT),
                              SourceReading(SourceState.ABSENT), now)


_SCENARIO_NOW: list = [None]
_REAL_SERVER_NOW = outcome.server_now


def _scenario_now() -> datetime.datetime:
    return _SCENARIO_NOW[0]


class Calls:
    def __init__(self):
        self.margin = 0


def client_for(sc: dict, *, booked="stated", margin=None, environ=None, rates=None,  # noqa: PLR0913 - one keyword per route seam
               calls: Calls | None = None, guards=None, real_guards=False):
    app = create_app()
    rest_ok = sc["data_state"].get("rest", "ok") == "ok" and sc["data_state"].get("spot_source") != "none"
    now = datetime.datetime.fromisoformat(sc["clock"]["ist"])
    _SCENARIO_NOW[0] = now
    # #905 / #902, GC-IC1 step 9: with no market context the routes judge the spot at ``outcome.server_now``; the
    # readings are stamped at the scenario's clock, so that clock is the server's in EVERY module using this client
    # (conftest puts the real one back after each test). A test that set its own clock keeps it.
    if outcome.server_now is _REAL_SERVER_NOW:
        outcome.server_now = _scenario_now

    async def tracked(sid, _rates):
        return tracked_of(sc, booked) if sid == 72 else None  # noqa: PLR2004 - the one strategy of this user

    async def market(_t, _ctx):
        return market_of(sc)

    async def rest(_u):
        return (SourceReading(SourceState.STATED, D(sc["market"]["spot"]), now) if rest_ok
                else SourceReading(SourceState.FAILED))

    async def read_guards(_sid, _position, _spot, _listed):
        return guards  # None: the strategy has no playbook

    async def default_margin(legs):
        if calls is not None:
            calls.margin += 1
        return Margin(MARGIN_CHECKED, margin_unreadable().reason, D("100000"), D("100000"), D("500000"), now)

    app.dependency_overrides |= {
        route.get_tracked_reader: lambda: tracked, route.get_market_reader: lambda: market,
        route.get_rest_spot_reader: lambda: rest, route.get_approach_margin: lambda: margin or default_margin,
        route.get_held_environ: lambda: environ, outcome.load_charge_rates: lambda: rates,
        outcome.get_market_context: lambda: None}
    if not real_guards:  # real_guards: the route's own reader (adjustment_readers.read_guards) runs
        app.dependency_overrides[route.get_guards_reader] = lambda: read_guards
    return TestClient(app)


def post(c, sid=72, body=None):
    return c.post(f"/api/strategies/{sid}/adjustment-approaches", json=body or {})


@pytest.mark.parametrize("sid", IC_IDS)
def test_ac2_every_scenario_approach_gross_equals_the_hand_values(sid):
    sc = load(sid)
    hand = sc["expected"].get("approach_after") or {}
    # ADR-331 (5): a roll clears the strategy's own alerts, so the route reads them from the family's playbook, the one
    # the hand values use; no limit is set here
    r = post(client_for(sc, guards=adjustment_check.PlaybookGuards({}, t19_support.body_of(sc))))
    assert r.status_code == 200, r.text
    body = r.json()
    if sc["data_state"].get("spot_source") == "none":
        assert body["approaches"] == [] and body["spot"]["value"] is None
        return
    by_id = {a["id"]: a for a in body["approaches"]}
    tied = [i for i in by_id if i.endswith((".call", ".put"))]
    if tied:  # ADR-361 (6): the index midway, both sides answered; the hand values derive "the call side is tested"
        assert [i.split(".")[0] for i in tied[::2]] == [i.split(".")[0] for i in tied[1::2]]
        for i in tied:
            base, side = i.split(".")
            if side == ("put" if base in ("A-01", "A-26") else "call"):
                by_id[base] = by_id[i]
        by_id = {a: by_id[a] for a in APPROACH_IDS}
    assert list(by_id) == list(APPROACH_IDS)
    for a, h in hand.items():
        got = by_id[a]
        if got["refusal"] is not None or not h.get("exact", True):
            continue
        if h.get("multi_expiry"):  # A-04 spans two expiries: no whole-trade After by design (ADR-239)
            assert got["after"] is None or got["after"]["gross"] is None, (sid, a, got["after"])
            want = (sc["expected"].get("approach_legs") or {}).get(a)  # figure-less: compared on its trades
            assert want is not None and got["trades"], (sid, a)
            keys = ("action", "type", "strike", "expiry", "lots", "price")
            assert [{k: str(t[k]) for k in keys} for t in got["trades"]] ==                 [{k: str(t[k]) for k in keys} for t in want["trades"]], (sid, a)  # noqa: E501
            continue
        g = got["after"]["gross"]
        if str(h["max_profit"]).upper() == "UNLIMITED":  # a text answer, not a number (A-26 leaves only the long wing)
            assert str(g["max_profit"]).upper() == "UNLIMITED", (sid, a, g, h)
        else:
            assert D(g["max_profit"]) == D(h["max_profit"]), (sid, a, g, h)
        assert D(g["max_loss"]) == D(h["max_loss"]), (sid, a, g, h)
        assert [D(b) for b in g["breakevens"]] == [D(b).quantize(D("0.01")) for b in h["breakevens"]], (sid, a)
        assert D(got["after"]["booked_pnl"]) == D(h["booked_pnl"]), (sid, a)


def test_ac2_adj13_booked_pnl_is_in_the_after():
    body = post(client_for(load("ADJ-13"))).json()
    a36 = next(a for a in body["approaches"] if a["id"] == "A-36")
    assert a36["after"]["booked_pnl"] == "962.00" and a36["after"]["gross"]["max_loss"] == "20858.50"


def test_gcmu_a5_adj13_compare_adjustments_used_reads_the_history_count():
    """REQ-156 AC-2 "adjustments used": ADJ-13 has one adjustment made; the cell reads 1 for no change and 2 for an
    approach that trades, never "-"."""
    sc = load("ADJ-13")
    body = post(client_for(sc)).json()
    row = next(c for c in body["criteria"] if c["id"] == "adjustments")
    trades = {a["id"]: a for a in body["approaches"]}
    assert row["values"], row
    for aid, cell in row["values"].items():
        assert cell["text"] != "-" and cell["unavailable_reason"] is None, (aid, cell)
        assert D(cell["value"]) in (D(1), D(1) + 1), (aid, cell)
    assert any(D(c["value"]) == 1 for c in row["values"].values()) and trades
    assert any(D(c["value"]) == D(1) + 1 for c in row["values"].values())


def test_f93_compare_shows_the_accepted_plans_maximum_as_used_of_max():
    """F-93: the plan's guards.max_adjustments 2 reads "1 of 2" for no change (ADJ-13 has made one) and "2 of 2" for an
    approach that trades; no guards, no key or a non-number keeps "no plan maximum set" (fail closed)."""
    sc = load("ADJ-13")

    def texts(guards):
        body = post(client_for(sc, guards=guards)).json()
        row = next(c for c in body["criteria"] if c["id"] == "adjustments")
        return {a: c["text"] for a, c in row["values"].items()}

    shown = texts({"max_adjustments": 2})
    assert shown["A-36"] == "1 of 2" and "2 of 2" in shown.values() and not any("no plan" in t for t in shown.values())
    for guards in (None, {}, {"max_adjustments": "2"}, {"max_adjustments": True}, {"max_adjustments": -1}):
        assert texts(guards)["A-36"] == "1 used; no plan maximum set", guards


def test_ac4_adj23_pop_present_and_held_switch_off_gives_dash_with_reason():
    sc = load("ADJ-23")
    # held_switches: ON in development and test
    on = post(client_for(sc, rates=RATES, environ={"APP_ENV": "test"})).json()
    assert on["pop_switch_on"] is True
    pops = {a["id"]: a["pop"] for a in on["approaches"] if a["refusal"] is None}
    assert all(p["value"] is not None for p in pops.values()), pops
    off = post(client_for(sc, environ={"APP_ENV": "production"})).json()
    assert off["pop_switch_on"] is False
    for a in off["approaches"]:
        if a["refusal"] is None:
            assert a["pop"]["value"] is None and a["pop"]["reason"].startswith("POP not available")


def test_ac5_adj24a_spot_from_rest_quote_and_adj24b_no_after():
    a = post(client_for(load("ADJ-24a"))).json()
    assert a["spot"]["source"] == "rest_quote" and a["spot"]["source_text"] == "Spot from a one-time price request"
    b = post(client_for(load("ADJ-24b"))).json()
    assert b["spot"]["value"] is None and b["spot"]["text"].startswith("Spot not available") and b["approaches"] == []


def test_ac6_margin_failed_is_not_available_with_reason_other_figures_shown():
    async def failed(legs):
        return margin_unreadable()
    body = post(client_for(load("ADJ-20a"), margin=failed)).json()
    a01 = next(a for a in body["approaches"] if a["id"] == "A-01")
    assert a01["margin"]["value"] is None and a01["margin"]["reason"].startswith("Margin not available")
    assert a01["after"]["gross"]["max_profit"] is not None


def test_ac6_margin_empty_is_never_zero():
    async def empty(legs):
        return Margin(MARGIN_CHECKED, margin_unreadable().reason)
    body = post(client_for(load("ADJ-20b"), margin=empty)).json()
    for a in body["approaches"]:
        if a["refusal"] is None and a["after_legs"]:
            assert a["margin"]["state"] == "empty" and a["margin"]["value"] is None


EMPTY_WORDS = "Margin not available: Zerodha returned no margin figure for this basket."
AMBIGUOUS_WORDS = ("Margin not available: Margin from Zerodha could not be read just now, so no margin figure is "
                   "shown.")


@pytest.mark.parametrize(("answer", "state", "words"), [(margin_empty, "empty", EMPTY_WORDS),
                                                        (margin_unreadable, "unreadable", AMBIGUOUS_WORDS)],
                         ids=["empty", "ambiguous"])
def test_adj20b_empty_margin_is_worded_as_empty_and_ambiguous_as_could_not_be_read(answer, state, words):
    """ADJ-20b: Zerodha's EMPTY answer (stated no figure) reads "returned no margin figure", an AMBIGUOUS one keeps
    "could not be read just now"; both carry no figure, never 0, and the compare's margin row shows "-" with them."""
    async def read(legs):
        return answer()
    body = post(client_for(load("ADJ-20b"), margin=read)).json()
    kept = [a for a in body["approaches"] if a["refusal"] is None and a["after_legs"]]
    assert kept
    for a in kept:
        assert a["margin"] == {**a["margin"], "state": state, "value": None, "reason": words}, a["id"]
    mc = next(c for c in body["criteria"] if c["id"] == "margin_change")
    for a in kept:
        cell = mc["values"][a["id"]]
        assert cell["text"] == "-" and cell["value"] is None and cell["unavailable_reason"] == words, a["id"]


def test_attack4_one_approach_margin_raises_others_keep_theirs():
    async def flaky(legs):
        if any(x.lots == 1 for x in legs):
            raise RuntimeError("boom")
        return Margin(MARGIN_CHECKED, margin_unreadable().reason, D("1"), D("1"), D("9"),
                      datetime.datetime(2026, 10, 30, 13, tzinfo=datetime.UTC))
    body = post(client_for(load("ADJ-13"), margin=flaky)).json()
    states = {a["id"]: a["margin"]["state"] for a in body["approaches"] if a["refusal"] is None and a["after_legs"]}
    assert states["A-29"] == "failed" and states["A-36"] == "stated"


@pytest.mark.parametrize("sid", ["ADJ-20c", "ADJ-20d", "ADJ-20e"])
def test_ac8_refusal_or_warning_while_others_still_show(sid):
    sc = load(sid)
    body = post(client_for(sc, rates=RATES)).json()
    hand = sc["expected"]["approach_legs"]
    shown = [a for a in body["approaches"] if a["refusal"] is None]
    assert len(shown) >= 2  # noqa: PLR2004 - the other approaches still show
    for a in body["approaches"]:
        h = hand[a["id"]]
        if "refused" in h:
            assert a["refusal"] is not None and a["after"] is None, (sid, a["id"])
        else:
            assert a["refusal"] is None and len(a["warnings"]) == len(h["warnings"]), (sid, a["id"])
    if sid != "ADJ-20e":
        assert any(a["refusal"] for a in body["approaches"])


def test_attack1_unknown_strategy_404_nothing_priced():
    calls = Calls()
    r = post(client_for(load("ADJ-02"), calls=calls), sid=999)
    assert r.status_code == 404 and calls.margin == 0  # noqa: PLR2004


def test_attack2_unknown_approach_refused_others_answer():
    body = post(client_for(load("ADJ-02")), body={"approaches": ["A-99", "A-36"]}).json()
    assert body["approaches"][0]["refusal"].startswith("A-99 is not") and body["approaches"][1]["after"] is not None


def test_attack3_booked_unreadable_gives_no_whole_trade_figure():
    body = post(client_for(load("ADJ-13"), booked="unknown")).json()
    for a in body["approaches"]:
        if a["refusal"] is None:
            assert a["after"] is None and a["after_reason"].startswith("The booked P&L")


def test_attack5_rates_unreadable_gross_shown_after_charges_withheld():
    body = post(client_for(load("ADJ-02"), rates=None)).json()
    a = next(x for x in body["approaches"] if x["id"] == "A-36")
    assert a["after"]["gross"]["max_profit"] and a["after"]["after_charges"] is None
    assert a["charges"]["not_available"].startswith("Charges not available")


def test_adj20a_charges_unknown_withholds_pop_and_no_pop_leader():
    """A-31 / ADJ-20a: unreadable charge rates -> POP "-" with the charges-unknown reason, in the route and the
    compare."""
    body = post(client_for(load("ADJ-20a"), rates=None, environ={"APP_ENV": "test"})).json()
    shown = [a for a in body["approaches"] if a["refusal"] is None and a["after"] is not None]
    assert shown
    for a in shown:
        assert a["charges"]["not_available"].startswith("Charges not available")
        assert a["pop"]["value"] is None and a["pop"]["not_available"] is True, (a["id"], a["pop"])
        assert a["pop"]["reason"].startswith("Charges not available"), a["pop"]
    pop = next(c for c in body["criteria"] if c["id"] == "pop")
    assert pop["leaders"] == []
    assert all(v["text"] == "-" and v["unavailable_reason"].startswith("Charges not available")
               for v in pop["values"].values())


def test_ac7_seven_approaches_engine_time_at_most_one_second_and_no_order_path(monkeypatch):
    def no_order(*_a, **_k):
        raise AssertionError("an order path was called")
    monkeypatch.setattr(paper_store, "place", no_order)
    monkeypatch.setattr(route, "app_env", lambda: "production")
    assert "timing" not in post(client_for(load("ADJ-02"))).json() or post(
        client_for(load("ADJ-02"))).json()["timing"] is None  # dev/test only
    monkeypatch.setattr(route, "app_env", lambda: "test")
    body = post(client_for(load("ADJ-02"))).json()
    assert body["timing"]["approaches"] == len(APPROACH_IDS)
    assert D(body["timing"]["engine_seconds"]) <= 1


# ---- REQ-156: the compare criteria, leads and curves in the same reply ---------------------------------------------

RATES = ChargeRates(
    brokerage_per_order=D("20"), stt_sell_rate=D("0.0015"), stt_exercise_rate=D("0.0015"),
    transaction_rates={"NSE_FO": D("0.0003553"), "BSE_FO": D("0.000325")}, sebi_rate=D("0.000001"),
    stamp_buy_rate=D("0.00003"), gst_rate=D("0.18"), read_on=datetime.date(2026, 10, 15),
    source_url="https://zerodha.com/charges")
RANKING = re.compile(r"\b(best|winner|rank\w*|score\w*|better)\b", re.IGNORECASE)


def test_req156_ac2_adj02_reply_carries_every_criterion_for_every_approach_and_the_hand_money():
    """REQ-156 AC-2/AC-3: 19 rows in AC-2's groups, each built approach a value or "-" with a reason; max loss and the
    -2 % move equal the hand intrinsic value less the reply's own three charge lines; curves for before + each."""
    sc = load("ADJ-02")
    body = post(client_for(sc, rates=RATES)).json()
    built = [a["id"] for a in body["approaches"] if a["refusal"] is None]
    assert [c["id"] for c in body["criteria"]] == [r for r, _, _ in ROWS]  # the catalogue order (domain test pins it)
    assert {c["group"] for c in body["criteria"]} == {"money_now", "risk_after", "reward_after", "greeks_after",
                                                     "practical"}
    for c in body["criteria"]:
        assert list(c["values"]) == built, c["id"]
        for cell in c["values"].values():
            assert cell["text"] and (cell["text"] != "-" or cell["unavailable_reason"]), (c["id"], cell)
    rows = {c["id"]: c for c in body["criteria"]}
    legs, after = sc["expected"]["approach_legs"], sc["expected"]["approach_after"]
    for a in built:
        if after[a].get("multi_expiry"):  # A-04: two expiries, no whole-trade figure by design: a dash with its reason
            assert rows["max_loss"]["values"][a]["value"] is None and rows["move_m2"]["values"][a]["value"] is None, a
            continue
        ch = next(x for x in body["approaches"] if x["id"] == a)["charges"]
        lines = D(ch["this_adjustment"]) + D(ch["paid_so_far"]) + D(ch["open_exit"])
        assert D(rows["max_loss"]["values"][a]["value"]) == D(after[a]["max_loss"]) + lines, a
        level = Fraction(sc["market"]["spot"]) * Fraction(98, 100)
        h = gen.hand_pnl_at(legs[a]["after"], Fraction(after[a]["booked_pnl"]), level)
        assert D(rows["move_m2"]["values"][a]["value"]) == D(h.numerator) / D(h.denominator) - lines, a
    assert set(body["curves"]) == {"before", *(a for a in built if not after[a].get("multi_expiry"))}  # A-04: no curve
    assert all(len(p) == 2 for pts in body["curves"].values() for p in pts)  # noqa: PLR2004 - [level, P&L]
    m = sum(1 for c in body["criteria"] if c["leaders"])
    assert list(body["leads"]) == built and all(v["m"] == m for v in body["leads"].values())
    assert RANKING.search(json.dumps(body)) is None


def test_req156_ac1_refused_approach_absent_from_criteria_and_curves():
    """REQ-156 AC-1 / attack 3: ADJ-20d's A-05 is listed with its reason and takes no part in criteria or curves."""
    body = post(client_for(load("ADJ-20d"), rates=RATES)).json()
    a05 = next(a for a in body["approaches"] if a["id"] == "A-05")
    assert a05["refusal"]
    assert all("A-05" not in c["values"] for c in body["criteria"]) and "A-05" not in body["curves"]
    assert "A-05" not in body["leads"]


def test_req156_ac3_pop_held_row_has_no_leader():
    """REQ-156 AC-3 / attack 2: the held POP switch -> every POP cell "-" with the held reason, no leader."""
    body = post(client_for(load("ADJ-02"), rates=RATES, environ={"APP_ENV": "production"})).json()
    pop = next(c for c in body["criteria"] if c["id"] == "pop")
    assert pop["leaders"] == []
    assert all(v["text"] == "-" and v["unavailable_reason"].startswith("POP not available")
               for v in pop["values"].values())


def test_req156_no_spot_no_criteria():
    """No spot -> no After, so no criteria, no leads and no curves (nothing made up)."""
    body = post(client_for(load("ADJ-24b"), rates=RATES)).json()
    assert body["approaches"] == [] and body["criteria"] == [] and body["leads"] == {} and body["curves"] == {}


def test_adr230_3_known_cost_cell_carries_the_charge_breakdown_and_unknown_rates_carry_none():
    """ADR-230 (3): a trading approach's cost cell lists its charge lines (reply model declares them); with no rates
    there is no breakdown, and the reply still answers 200."""
    known = post(client_for(load("ADJ-02"), rates=RATES))
    assert known.is_success
    cost = next(c for c in known.json()["criteria"] if c["id"] == "cost")["values"]
    lines = cost["A-01"]["breakdown"]
    assert [x["id"] for x in lines] == ["brokerage", "stt", "exchange", "gst", "stamp", "sebi", "charges_total",
                                        "bid_ask"]
    assert all(x["label"] and x["text"] for x in lines)
    assert not cost["A-36"].get("breakdown")  # no trade, nothing itemised
    unknown = post(client_for(load("ADJ-02"), rates=None))
    assert unknown.is_success
    assert all(not v.get("breakdown") for c in unknown.json()["criteria"] for v in c["values"].values())


# ---- GC-ADJ1 step 3: the Review adjustment drawer's one read (REQ-046 AC-2 / AC-3, REQ-045 AC-5) -------------------

def test_drawer_a36_only_builds_no_change_and_lists_every_generic_approach_without_a_figure():
    """Asking for A-36 alone builds ONLY the current position; `available` still names all seven, with no number."""
    body = post(client_for(load("ADJ-02"), rates=RATES), body={"approaches": ["A-36"]}).json()
    assert [a["id"] for a in body["approaches"]] == ["A-36"]
    assert [a["id"] for a in body["available"]] == list(APPROACH_IDS)
    for a in body["available"]:
        assert set(a) == {"id", "name", "explanation", "applicable", "reason", "liquidity_flags"}
        assert a["name"] and a["explanation"] and not re.search(r"\d", a["explanation"]), a  # REQ-045 AC-5: no figure
    # the generator's hand path says which approaches ADJ-02 cannot build (the rest are applicable)
    cannot = {a for a, v in load("ADJ-02")["expected"]["approach_legs"].items() if "refused" in v}
    assert body["available"][0]["name"] == "No change"
    assert {a["id"] for a in body["available"] if not a["applicable"]} == cannot, [
        (a["id"], a["reason"]) for a in body["available"] if not a["applicable"]]


def test_drawer_layer2_current_state_comes_from_the_a36_column_and_days_to_expiry_from_the_legs():
    sc = load("ADJ-02")
    tracked, market = tracked_of(sc), market_of(sc)
    body = post(client_for(sc, rates=RATES), body={"approaches": ["A-36"]}).json()
    rows = {c["id"]: c["values"]["A-36"] for c in body["criteria"]}
    for need in ("delta", "gamma", "theta", "vega", "breakevens", "max_profit", "max_loss"):
        assert rows[need]["text"], need
    nearest = min(x.expiry for x in tracked.position.legs)
    assert body["days_to_expiry"] == (nearest - market.now.astimezone(route.IST).date()).days
    assert body["approaches"][0]["margin"]["state"] == "stated"


@pytest.mark.parametrize("sid", ["ADJ-02", "ADJ-20c", "ADJ-20d", "ADJ-13"])
def test_drawer_applicable_equals_the_full_replys_refusal_state_with_the_same_reason(sid):
    sc = load(sid)
    full = {a["id"]: a for a in post(client_for(sc, rates=RATES)).json()["approaches"]}
    only = post(client_for(sc, rates=RATES), body={"approaches": ["A-36"]}).json()["available"]
    for a in only:
        assert a["applicable"] == (full[a["id"]]["refusal"] is None), (sid, a["id"])
        assert a["reason"] == full[a["id"]]["refusal"], (sid, a["id"])


def test_drawer_no_spot_means_no_approach_can_be_built_and_the_reason_says_so():
    body = post(client_for(load("ADJ-24b"), rates=RATES), body={"approaches": ["A-36"]}).json()
    assert [a["id"] for a in body["available"]] == list(APPROACH_IDS)
    assert all(not a["applicable"] and a["reason"].startswith("Not checked now") for a in body["available"])


def test_spot_not_available_words_every_source_reason_never_a_raw_code():
    b = post(client_for(load("ADJ-24b"))).json()
    assert b["spot"]["text"] == ("Spot not available (live feed: the feed is not connected; one-time price request: "
                                 "the quote request failed; last close: no close is stored), so no After is computed.")
    assert route._spot_why("feed", "not_finite") == "the feed's last price was not a number"
    assert route._spot_why("rest_quote", "empty") == "the quote had no price"
    assert route._spot_why("last_close", "not_finite") == "its last price was not a number"
    assert route._spot_why("rest_quote", "absent") == "no quote was requested"
    assert "not_finite" not in b["spot"]["text"] and "absent" not in b["spot"]["text"]


# ---- GC-MU A1 round 2 (ADR-230 (1), F-78): the route resolves the strategy's playbook guards and applies them ----

LIMITS = {"hide_oi_below": 10000, "hide_spread_pct_of_mid_above": "5", "roll_debit_limit": "Rs 500"}


def _liquidity_text(reply: dict, approach: str) -> str:
    row = next(r for r in reply["criteria"] if r["id"] == "liquidity")
    return row["values"].get(approach, {}).get("text") or ""


def test_a1_route_refuses_an_over_limit_roll_with_the_catalogue_reason():
    reply = post(client_for(load("ADJ-02"), guards=LIMITS)).json()
    refusal = next(a for a in reply["approaches"] if a["id"] == "A-05")["refusal"]
    assert refusal["code"] == "USER_INPUT_176" and "more than the" in refusal["what_happened"]


def test_a1_route_flags_the_strike_below_the_playbook_oi_limit_in_the_compare():
    """The strike A-05 opens is thinned in a copy. (ADJ-02: under ADR-331 ADJ-50's tested short is already farther
    out than its 0.30 delta setting, so nothing is rolled there.)"""
    sc = load("ADJ-02")
    guards = {"hide_oi_below": 10000}  # no debit limit: the rolls build, so their new strikes reach the Compare
    first = post(client_for(sc, guards=guards)).json()
    assert all("liquidity limit" not in _liquidity_text(first, a["id"]) for a in first["approaches"])  # all deep
    opened = {t["tradingsymbol"] for t in next(a for a in first["approaches"] if a["id"] == "A-05")["trades"]
              if t["action"] == "SELL" and t["strike"] == "23600"}
    assert len(opened) == 1
    for c in sc["market"]["chains"]:
        for r in c["rows"]:
            if r["tradingsymbol"] in opened:
                r["oi"] = 500
    reply = post(client_for(sc, guards=guards)).json()
    assert f"(Below your liquidity limit: {next(iter(opened))})" in _liquidity_text(reply, "A-05")
    assert "liquidity limit" not in _liquidity_text(reply, "A-01")  # the other approaches open other strikes


def test_a1_route_with_no_playbook_applies_no_limits():
    reply = post(client_for(load("ADJ-02"), guards=None)).json()
    assert all("liquidity limit" not in _liquidity_text(reply, a["id"]) for a in reply["approaches"])
    assert next(a for a in reply["approaches"] if a["id"] == "A-05")["refusal"] is None


# ---- #624 round 3 (ADR-230 (1)): an unreadable playbook says so; "no playbook" does not -----------------------------

UNREADABLE_WORDS = "limits not applied: playbook unreadable"


def _break_playbook_read(monkeypatch):
    async def boom(*_a, **_k):
        raise RuntimeError("store down")
    monkeypatch.setattr(adjustment_check, "resolve", boom)


def test_624_1_unreadable_playbook_reply_says_limits_not_applied_and_a_limit_roll_is_not_refused(monkeypatch):
    _break_playbook_read(monkeypatch)
    reply = post(client_for(load("ADJ-02"), real_guards=True)).json()
    assert reply["limits_reason"] == UNREADABLE_WORDS
    assert next(a for a in reply["approaches"] if a["id"] == "A-05")["refusal"] is None  # no limit applied, said so


def test_624_1_no_playbook_and_empty_guards_carry_no_reason():
    for guards in (None, {}):
        reply = post(client_for(load("ADJ-50"), guards=guards)).json()
        assert reply["limits_reason"] is None, guards


def test_624_1_read_guards_answer_states(monkeypatch):
    sc = load("ADJ-50")
    tracked, market = tracked_of(sc), market_of(sc)

    class Resolved:
        def __init__(self, body):
            self.body = body

    async def run(body=None, *, raises=False):
        async def resolve(*_a, **_k):
            if raises:
                raise RuntimeError("store down")
            return Resolved(body)
        class Session:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_a):
                return False
        monkeypatch.setattr(readers, "get_sessionmaker", lambda: Session)
        monkeypatch.setattr(readers, "current_user_ref", lambda: "u")
        monkeypatch.setattr(adjustment_check, "resolve", resolve)
        monkeypatch.setattr(adjustment_check, "strategy_type", lambda *_a: "x")
        return await readers.read_guards(72, tracked, market.forward, None)
    assert asyncio.run(run(raises=True)) is readers.GUARDS_UNREADABLE
    assert asyncio.run(run({"guards": LIMITS})) == LIMITS
    assert asyncio.run(run({"guards": {}})) == {}


def test_624_2_each_approach_and_available_row_carries_the_new_strike_flag_the_compare_shows():
    """ADJ-02, A-05's new strike thinned: the approach and its `available` row carry the Compare's flag."""
    sc = load("ADJ-02")
    guards = {"hide_oi_below": 10000}
    first = post(client_for(sc, guards=guards)).json()
    opened = {t["tradingsymbol"] for t in next(a for a in first["approaches"] if a["id"] == "A-05")["trades"]
              if t["action"] == "SELL" and t["strike"] == "23600"}
    for c in sc["market"]["chains"]:
        for r in c["rows"]:
            if r["tradingsymbol"] in opened:
                r["oi"] = 500
    reply = post(client_for(sc, guards=guards)).json()
    by_id = {a["id"]: a for a in reply["approaches"]}
    assert by_id["A-05"]["liquidity_flags"] == ["Below your liquidity limit"]
    assert "liquidity limit" in _liquidity_text(reply, "A-05")  # the Compare cell flags the same approach
    assert next(a for a in reply["available"] if a["id"] == "A-05")["liquidity_flags"] == ["Below your liquidity limit"]
    assert by_id["A-01"]["liquidity_flags"] == []
    none = post(client_for(sc, guards=None)).json()
    assert all(a["liquidity_flags"] == [] for a in none["approaches"] + none["available"])


# ---- GC-IC1 round 3: the landing strikes nobody held get ONE second pass --------------------------------------------

def test_gcic1_r3_second_pass_is_asked_once_with_the_unpriced_landing_strikes():
    """The first read has no engine Greeks for any landing strike (the fake market carries none): the route asks the
    second-pass reader exactly ONCE with those ids, rebuilds from its answer, and never asks again although the
    answer is still missing them (bounded: at most one more wait)."""
    sc = load("ADJ-02")
    c = client_for(sc)
    asked: list[list[str]] = []

    async def more(_t, _ctx, ids):
        asked.append(list(ids))
        return market_of(sc)
    c.app.dependency_overrides[route.get_more_market_reader] = lambda: more
    r = post(c)
    assert r.status_code == 200, r.text  # noqa: PLR2004 - HTTP OK
    assert len(asked) == 1 and asked[0] and len(asked[0]) == len(set(asked[0]))
    a05 = next(a for a in r.json()["approaches"] if a["id"] == "A-05")
    ids = market_of(sc).instrument_ids
    assert {ids[x["tradingsymbol"]] for x in a05["after_legs"]} <= set(asked[0])


def test_gcic1_r3_unpriced_ids_lists_builder_gaps_and_after_legs_without_greeks():
    import dataclasses  # noqa: PLC0415
    sc = load("ADJ-02")
    market = market_of(sc)
    position = tracked_of(sc).position
    spot = D(sc["market"]["spot"])
    from ofo.adjustment.preferences import from_values  # noqa: PLC0415
    from ofo.settings import defaults  # noqa: PLC0415
    cfg = from_values(defaults()).approach
    built = route.build_approach(position, market.chain, spot, "A-05", cfg)
    every = route.unpriced_ids([built, None], market)
    assert every == list(dict.fromkeys(market.instrument_ids[x.tradingsymbol] for x in built.after))
    greeks = {x.tradingsymbol: object() for x in built.after}
    assert route.unpriced_ids([built], dataclasses.replace(market, leg_greeks=greeks)) == []


def test_adr238_the_five_exit_and_reduce_approaches_come_back_as_columns():
    """GC-IC1 step 2 (ADR-238, REQ-155 AC-1): with the iron condor playbook read through the route's guards seam, ADJ-02
    returns A-24, A-25, A-26, A-27 and A-35; each built one's trades and After equal the generator's (A-27 with the
    playbook's T-09 of the stage), A-35 says its time, and every built one is a compare column."""

    sc = load("ADJ-02")
    body = pe.body_from_fixture(json.loads((FIX / "_playbooks.json").read_text(encoding="utf-8")), "ic")
    guards = adjustment_check.guards_of_body(body)
    guards.pop("roll_debit_limit", None)  # the liquidity limits are another test's; this one reads T-09 and the time
    reply = post(client_for(sc, guards=guards)).json()
    by_id = {a["id"]: a for a in reply["approaches"]}
    assert list(by_id) == list(APPROACH_IDS) and list(APPROACH_IDS)[-7:-2] == ["A-24", "A-25", "A-26", "A-27", "A-35"]
    hand = {**sc["expected"]["approach_legs"], **sc["expected"]["playbook_exits"]["approach_legs"]}

    def norm(rows, keys):
        return [{k: str(r[k]) for k in keys} for r in rows]
    for a in ("A-24", "A-25"):  # ADR-238 (6): ADJ-02's whole trade is at a loss, so take profit is refused
        assert by_id[a]["refusal"]["what_happened"] == hand[a]["refused"], a
    for a in ("A-26", "A-27"):
        got, want = by_id[a], hand[a]
        assert got["refusal"] is None, (a, got["refusal"])
        keys = ("action", "type", "strike", "lots", "quantity", "price", "tradingsymbol")
        assert norm(got["trades"], keys) == norm(want["trades"], keys), a
        assert norm(got["after_legs"], ("side", "strike", "lots")) == norm(want["after"], ("side", "strike", "lots")), a
    assert by_id["A-35"]["refusal"]["what_happened"] == hand["A-35"]["refused"]
    columns = next(c for c in reply["criteria"] if c["id"] == "cost")["values"]
    assert {"A-26", "A-27"} <= set(columns) and not {"A-24", "A-25", "A-35"} & set(columns)


def test_adr239_the_three_roll_approaches_come_back_as_columns():
    """GC-IC1 step 3 (ADR-239, REQ-155 AC-1): ADJ-02 through the route returns A-02 and A-04 built; each one's
    trades and After equal the generator's engine-free copy (A-04 on the 17 Nov chain the route read in its one hold),
    each is a compare column with a cost, and A-04's After (two expiries) is a dash with the engine's reason."""
    sc = load("ADJ-02")
    reply = post(client_for(sc, rates=RATES)).json()
    by_id = {a["id"]: a for a in reply["approaches"]}
    assert list(by_id) == list(APPROACH_IDS) and list(APPROACH_IDS)[-2:] == ["A-02", "A-04"]
    hand = sc["expected"]["approach_legs"]

    def norm(rows, keys):
        return [{k: str(r[k]) for k in keys} for r in rows]
    for a in ("A-02", "A-04"):
        got, want = by_id[a], hand[a]
        assert got["refusal"] is None, (a, got["refusal"])
        keys = ("action", "type", "strike", "expiry", "lots", "quantity", "price", "tradingsymbol")
        assert norm(got["trades"], keys) == norm(want["trades"], keys), a
        assert norm(got["after_legs"], ("side", "strike", "expiry", "lots")) == norm(
            want["after"], ("side", "strike", "expiry", "lots")), a
    rows = {c["id"]: c["values"] for c in reply["criteria"]}
    assert {"A-02", "A-04"} <= set(rows["cost"])
    assert all(rows["cost"][a]["value"] is not None for a in ("A-02", "A-04"))
    assert rows["max_profit"]["A-04"]["value"] is None


# ---- goal contract design decision 14 / catalogue S-11: at the adjustment limit only exit and reduce are offered -----

def _at_used(sid: str, used: int | None) -> dict:
    sc = load(sid)
    sc["position"]["adjustments_used"] = used
    return sc


def test_s11_at_the_limit_the_route_offers_only_exit_and_reduce_approaches():
    """Decision 14: adjustments used 2 of a plan maximum of 2 -> POST {} returns exit / reduce approaches only (no
    roll), the same S-11 filter the check's T-19 pick uses (``offered.limit_filter``); an explicit roll is not built."""
    from ofo.adjustment.offered import EXIT_REDUCE  # noqa: PLC0415
    guards = {"max_adjustments": 2}
    reply = post(client_for(_at_used("ADJ-02", 2), guards=guards, rates=RATES)).json()
    ids = [a["id"] for a in reply["approaches"]]
    assert ids == [a for a in APPROACH_IDS if a in EXIT_REDUCE], ids
    assert not {"A-01", "A-02", "A-04", "A-05", "A-11"} & set(ids)
    cost = next(c for c in reply["criteria"] if c["id"] == "cost")["values"]
    assert set(cost) <= EXIT_REDUCE, sorted(cost)
    explicit = post(client_for(_at_used("ADJ-02", 2), guards=guards, rates=RATES),
                    body={"approaches": ["A-05", "A-26"]}).json()
    assert [a["id"] for a in explicit["approaches"]] == ["A-26"]


@pytest.mark.parametrize(("used", "guards"), [(1, {"max_adjustments": 2}), (None, {"max_adjustments": 2}),
                                              (2, {}), (2, None)])
def test_s11_below_the_limit_or_no_limit_known_the_route_still_offers_every_approach(used, guards):
    """Attack 4: below the maximum, an unread count, or no maximum set -> every approach, as before."""
    reply = post(client_for(_at_used("ADJ-02", used), guards=guards, rates=RATES)).json()
    assert [a["id"] for a in reply["approaches"]] == list(APPROACH_IDS)


@pytest.mark.parametrize("used", [2, 3])
def test_d4_at_the_limit_the_reply_states_it_and_lists_each_withheld_approach_with_the_reason(used):
    """ADR-297 (D4): 2 of 2 (and 3 of 2 by old data) -> the sentence with the trade's own numbers, closing approaches
    offered, every OTHER approach that applies listed as not offered with the limit reason. A withheld approach is not
    an offered one, so it takes no part in "Showing N of M" (ADR-308: M counts what is offered)."""
    from ofo.adjustment.offered import EXIT_REDUCE  # noqa: PLC0415
    reply = post(client_for(_at_used("ADJ-02", used), guards={"max_adjustments": 2}, rates=RATES)).json()
    assert reply["limit"] == {"used": used, "max": 2, "text": f"Adjustment limit reached ({used} of 2)"}
    offered_ids = {a["id"] for a in reply["approaches"]}
    assert offered_ids <= EXIT_REDUCE
    held = [a["id"] for a in reply["available"] if a["applicable"] and a["id"] not in EXIT_REDUCE]
    assert held, "the scenario must have applicable non-closing approaches to withhold"
    assert [n["id"] for n in reply["not_offered"]] == held
    assert not offered_ids & set(held)
    for n in reply["not_offered"]:
        assert n["reason_id"] == "adjustment_limit_reached" and n["reason"] == "plan maximum of 2 reached"
        assert n["name"]


@pytest.mark.parametrize(("used", "guards"), [(1, {"max_adjustments": 2}), (None, {"max_adjustments": 2}),
                                              (2, {}), (2, None)])
def test_d4_below_the_limit_or_no_limit_the_reply_has_no_notice_and_nothing_withheld(used, guards):
    reply = post(client_for(_at_used("ADJ-02", used), guards=guards, rates=RATES)).json()
    assert reply["limit"] is None and reply["not_offered"] == []
    assert [a["id"] for a in reply["approaches"]] == list(APPROACH_IDS)


def test_gcicguide_g16_current_max_loss_is_signed_like_the_paper_book_and_compare_is_its_magnitude():
    body = post(client_for(load("ADJ-02"), rates=RATES), body={"approaches": ["A-36"]}).json()
    cell = next(c for c in body["criteria"] if c["id"] == "max_loss")["values"]["A-36"]
    shown = body["current"]["max_loss"]["text"]
    assert shown.startswith("\N{MINUS SIGN}") and cell["value"] in shown.replace(",", "")  # minus, same number


def test_gcicguide_g20_current_figures_name_each_state():
    sc = load("ADJ-02")
    cur = post(client_for(sc, rates=RATES), body={"approaches": ["A-36"]}).json()["current"]
    assert len(cur["legs"]) == len(sc["position"]["legs"])
    for leg in cur["legs"]:  # no live IV source in this harness: IV named absent
        assert leg["iv"].startswith("not available: ")
        assert leg["text"] == f"IV {leg['iv']}, OI {leg['oi']}, LTP {leg['ltp']}"
    # funds were not read in this harness: utilisation absent with its reason, never a guessed figure
    assert cur["margin_utilisation"] == {
        "text": None, "reason": "not available: Zerodha's available funds were not read"}


def test_gcicguide_g20_margin_utilisation_is_t15s_measure_and_stale_prices_are_said():
    sc = load("ADJ-02")
    tracked, market = tracked_of(sc), market_of(sc)
    sym = tracked.position.legs[0].tradingsymbol
    market = route.dataclasses.replace(market, regime=RegimeInputs(available_margin=D("300000")),
                                       leg_ivs={sym: D("0.1134")}, prices_stale=True)
    item = {"id": "A-36", "margin": {"state": "stated", "value": D("100000"), "reason": None}}
    out = adjust_current.block(tracked.position, market, route.Priced(None, False), [item])
    assert out["margin_utilisation"]["text"] == "25.0%"  # 100000 x 100 / (100000 + 300000)
    assert out["legs"][0]["iv"] == "11.34% (older price)"
    assert out["max_loss"]["text"] is None and out["max_loss"]["reason"]


def test_adr331_the_drawer_builds_rolls_with_the_users_own_alerts_like_the_compare():
    """The drawer (No change only) says whether each approach can be built. A roll must clear the strategy's alerts
    there too: with an alert 20% wide no listed strike clears it, and both replies say so."""
    sc = load("ADJ-02")
    body = t19_support.body_of(sc)
    body["triggers"]["T-01"] = {**body["triggers"]["T-01"], "on": True, "weekly": ["20", "20", "20"],
                                "monthly": ["20", "20", "20"]}
    guards = adjustment_check.PlaybookGuards({}, body)
    full = post(client_for(sc, guards=guards)).json()
    drawer = post(client_for(sc, guards=guards), body={"approaches": ["A-36"]}).json()
    refused = {a["id"] for a in full["approaches"] if a["refusal"] is not None}
    assert "A-05" in refused
    assert {a["id"] for a in drawer["available"] if not a["applicable"]} == {
        a["id"] for a in full["available"] if not a["applicable"]}
    assert not next(a for a in drawer["available"] if a["id"] == "A-05")["applicable"]


def test_adr361_on_expiry_day_a_two_week_condor_offers_closing_just_the_expiring_side():
    """ADJ-09 (expiry day, the call short nearer the index) with the put spread on the next week: the route returns
    "Close the tested spread" built, buying the sold call back before its cover is sold."""
    sc = load("ADJ-09")
    later = (datetime.date.fromisoformat(sc["expiry"]) + datetime.timedelta(days=7)).isoformat()
    puts = [x for x in sc["position"]["legs"] if x["type"] == "PE"]
    for x in puts:
        x["expiry"], x["tradingsymbol"] = later, "N" + x["tradingsymbol"]
    rows = [{**r, "tradingsymbol": "N" + r["tradingsymbol"]} for r in sc["market"]["chains"][0]["rows"]]
    sc["market"]["chains"].append({**sc["market"]["chains"][0], "expiry": later, "rows": rows})
    body = post(client_for(sc), body={"approaches": ["A-28"]}).json()
    got = body["approaches"][0]
    assert got["refusal"] is None, got["refusal"]
    assert [(t["action"], D(t["strike"]), t["expiry"]) for t in got["trades"]] == [
        ("BUY", D(23450), sc["expiry"]), ("SELL", D(23650), sc["expiry"])]
    assert {(x["type"], x["expiry"]) for x in got["after_legs"]} == {("PE", later)}
