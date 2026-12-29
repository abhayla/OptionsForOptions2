# ruff: noqa: PLR2004 - exact expected amounts are the assertions
"""REQ-156 AC-1..AC-4 at data level: the approach compare's criteria, leaders, leads and curves.

Expected values never come from the code under test: max loss / max profit / breakevens and booked P&L are the
scenario library's hand values (``expected.approach_after``, the generator's intrinsic-value path), spot-move P&L is
``adjust_scenarios_gen.hand_pnl_at`` (intrinsic at spot x (1 + p)) less the stated charge lines, premium left and
credit are sums over the scenario's own chain rows and hand trades, and every leader is the hand ranking of those.
"""
from __future__ import annotations

import datetime
import itertools
import json
import re
from dataclasses import replace
from decimal import Decimal as D
from fractions import Fraction
from pathlib import Path

import adjust_scenarios_gen as gen
import pytest
from ofo.adjustment.approaches import (
    APPROACH_IDS,
    NO_STRATEGY_BASIS,
    ChainRow,
    Position,
    PositionLeg,
    build_approach,
)
from ofo.adjustment.compare import (
    OPEN_SIDE_RANK,
    Cell,
    Column,
    Context,
    MarginRead,
    _Rows,
    column_order,
    compare,
    leaders,
)
from ofo.adjustment.preferences import from_values as _prefs_from
from ofo.adjustment.what_changes import block
from ofo.engine.adjust_money import closed_booked, stand_in_basket_margin
from ofo.engine.black_scholes import Greeks
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.strategy import Strategy
from ofo.engine.whole_trade import whole_trade_after
from ofo.errors.explanations import (
    ADJUSTMENT_CRITERION_LABEL_TEXT,
    ADJUSTMENT_LEADER_LABEL_TEXT,
    render_explanation,
)
from ofo.rules.inputs import DataHealth
from ofo.settings import defaults as _registry_defaults

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "adjust_scenarios"
PREFS = _prefs_from(_registry_defaults())  # the registry defaults, passed explicitly
CFG = replace(PREFS.approach, roll_basis=NO_STRATEGY_BASIS)  # a pure caller: no strategy, stated
MOVES = PREFS.compare.moves()
PAID, ADJ, EXIT = D("150.25"), D("92.40"), D("60.10")  # stated charge lines (each subtracted once)
FORBIDDEN = re.compile(r"\b(best|winner|rank\w*|score\w*|better)\b", re.IGNORECASE)


def load(sid: str) -> dict:
    return json.loads((FIX / f"{sid}.json").read_text(encoding="utf-8"))


def gen_health(sc: dict) -> DataHealth:
    """ADR-241: the quotes' health as the scenario feed gives it (``feed: stale`` is read stale)."""
    state = sc.get("data_state") or {}
    fresh = state.get("feed", "ok") != "stale" and state.get("prices", "fresh") == "fresh"
    return DataHealth.AVAILABLE if fresh else DataHealth.STALE


def _d(v: object) -> D | None:
    return None if v is None else D(str(v))


def inputs(sc: dict) -> tuple[Position, list[ChainRow], D]:
    expiry = sc["expiry"]
    rows = [ChainRow(D(r["strike"]), r["type"], datetime.date.fromisoformat(c["expiry"]), r["tradingsymbol"],
                     _d(r["ltp"]), _d(r["bid"]), _d(r["ask"]), _d(r["delta"]), r["listed"], r["tradable"],
                     r["low_oi"]["state"], r["low_oi"]["blocked"], health=gen_health(sc), lot=sc["lot"])
            for c in sc["market"]["chains"] if c["expiry"] == expiry for r in c["rows"]]
    legs = tuple(PositionLeg(x["side"], x["type"], D(x["strike"]), datetime.date.fromisoformat(x["expiry"]), x["lots"],
                             D(x["entry"]), x["tradingsymbol"], lot=sc["lot"]) for x in sc["position"]["legs"])
    today = datetime.date.fromisoformat(sc["clock"]["ist"][:10])
    return (Position(sc["underlying"], sc["expiry_kind"], today, legs, D(sc["position"]["booked_pnl"])),
            rows, D(sc["market"]["spot"]))


def greeks_of(sc: dict) -> dict[str, Greeks]:
    """Per-unit Greeks from the scenario rows (delta, gamma stated; theta / vega 0 so those rows tie)."""
    return {r["tradingsymbol"]: Greeks(D(r["delta"]), D(r["gamma"]), D(0), D(0))
            for c in sc["market"]["chains"] for r in c["rows"] if r["delta"] is not None and r["gamma"] is not None}


def build_columns(sid: str, margins: dict[str, D] | None = None, pop_on: bool = False):
    sc = load(sid)
    position, chain, spot = inputs(sc)
    cols = []
    for a in APPROACH_IDS:
        built = build_approach(position, chain, spot, a, CFG)
        if built.refusal is not None:
            continue
        booked = D(sc["expected"]["approach_after"][a]["booked_pnl"])
        strategy = Strategy(tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.lots * sc["lot"],
                                      x.entry) for x in built.after)) if built.after else None
        whole = whole_trade_after(strategy, booked_pnl=booked, paid_charges=PAID,
                                  adjustment_charges=ADJ if built.trades else D(0),
                                  open_exit_charges=EXIT if built.after else D(0))
        value = (margins or {}).get(a)
        empty = render_explanation("adjust_margin_not_available", reason=render_explanation("outcome_margin_empty"))
        cols.append(Column(built, whole, None, True, MarginRead(value, None if value is not None else empty)))
    ctx = Context(position, spot, chain, None, pop_on, MarginRead(D("100000")), greeks_of(sc),
                  sc["position"]["adjustments_used"], PREFS.compare)
    return sc, cols, ctx


def total(sc: dict, a: str) -> D:
    legs = sc["expected"]["approach_legs"][a]
    return PAID + (ADJ if legs["trades"] else 0) + (EXIT if legs["after"] else 0)


def row(cmp, rid: str):
    return next(c for c in cmp.criteria if c.id == rid)


def hand_leaders(values: dict[str, D | None], high: bool) -> tuple[str, ...]:
    ok = {k: v for k, v in values.items() if v is not None}
    best = max(ok.values()) if high else min(ok.values())
    return tuple(k for k in values if ok.get(k) == best)


def chain_rows(sc: dict) -> dict[str, dict]:
    return {r["tradingsymbol"]: r for c in sc["market"]["chains"] for r in c["rows"]}


@pytest.mark.parametrize("sid", ["ADJ-02", "ADJ-13"])
def test_core_every_criterion_has_a_value_or_reason_and_money_equals_the_hand_values(sid):
    """AC-2 (core proof): every AC-2 criterion has a value or "-" with a reason for each approach; max loss, max
    profit, spot moves, premium left and credit equal the hand computation to the paisa; leaders match the hand
    ranking."""
    sc, cols, ctx = build_columns(sid)
    cmp = compare(cols, ctx)
    ids = [c.built.id for c in cols]
    assert [c.id for c in cmp.criteria] == list(ADJUSTMENT_CRITERION_LABEL_TEXT)
    for crit in cmp.criteria:
        assert list(crit.values) == column_order(ids)
        for cell in crit.values.values():
            assert (cell.value is not None or cell.text == "Unlimited" or cell.unavailable_reason is not None
                    or cell.rank is not None), (crit.id, cell)
            if cell.text == "-":
                assert cell.unavailable_reason, crit.id
    after, legs = sc["expected"]["approach_after"], sc["expected"]["approach_legs"]
    spot = Fraction(sc["market"]["spot"])
    rows = chain_rows(sc)
    hand: dict[str, dict[str, D]] = {r: {} for r in ("max_loss", "max_profit", "premium_left", "credit", *MOVES)}
    for a in ids:
        hand["max_loss"][a] = D(after[a]["max_loss"]) + total(sc, a)
        hand["max_profit"][a] = D(after[a]["max_profit"]) - total(sc, a)
        hand["credit"][a] = sum((D(t["price"]) * t["quantity"] * (1 if t["action"] == "SELL" else -1)
                                 for t in legs[a]["trades"]), D(0))
        hand["premium_left"][a] = sum((-gen.sign(x["side"]) * x["quantity"] * D(rows[x["tradingsymbol"]]["ltp"])
                                       for x in legs[a]["after"]), D(0))
        for rid, p in MOVES.items():
            level = spot * (100 + Fraction(p)) / 100
            pnl = gen.hand_pnl_at(legs[a]["after"], Fraction(after[a]["booked_pnl"]), level)
            hand[rid][a] = D(pnl.numerator) / D(pnl.denominator) - total(sc, a)
    for rid, values in hand.items():
        crit = row(cmp, rid)
        assert {a: crit.values[a].value for a in ids} == values, rid
        high = rid not in ("max_loss",)
        assert crit.leaders == hand_leaders(values, high), rid
    if sid == "ADJ-02":  # the scenario's own stated premium left of the current legs
        assert row(cmp, "premium_left").values["A-36"].value == D(sc["expected"]["premium_left"])
    delta = row(cmp, "delta")
    for a in ids:
        want = sum((gen.sign(x["side"]) * x["quantity"] * D(rows[x["tradingsymbol"]]["delta"])
                    for x in legs[a]["after"]), D(0))
        # ADR-215: an approach that leaves nothing open has no delta after (no value), not a 0
        assert delta.values[a].value == (want.quantize(D("0.0001")) if legs[a]["after"] else None), a


def test_ac2_breakevens_and_margin_change_and_adjustments_rows():
    """AC-2: breakevens show the hand levels with the profit range; margin change = After - current; adjustments
    used +1 when the approach trades, with no plan maximum set."""
    sc, cols, ctx = build_columns("ADJ-02", margins={"A-36": D("100000"), "A-01": D("98000.50"),
                                                     "A-05": D("103000"), "A-31": D(0)})
    cmp = compare(cols, ctx)
    be = row(cmp, "breakevens")
    legs, after = sc["expected"]["approach_legs"], sc["expected"]["approach_after"]
    def hand_zeros(a):  # hand zeros of the intrinsic payoff less the charges, between strikes
        def pnl(x):
            return gen.hand_pnl_at(legs[a]["after"], Fraction(after[a]["booked_pnl"]), x) - Fraction(total(sc, a))
        points = sorted({Fraction(x["strike"]) for x in legs[a]["after"]})
        zeros = []
        for lo, hi in itertools.pairwise(points):
            if (pnl(lo) < 0) != (pnl(hi) < 0):
                z = lo + (hi - lo) * pnl(lo) / (pnl(lo) - pnl(hi))
                zeros.append((D(z.numerator) / D(z.denominator)).quantize(D("0.01")))
        return zeros, pnl

    for a in ("A-36", "A-01", "A-11"):
        zeros, _ = hand_zeros(a)
        assert len(zeros) == 2, a
        cell = be.values[a]
        assert cell.text.startswith(f"{zeros[0]}/{zeros[1]} (profit range ") and cell.value == zeros[1] - zeros[0]

    def hand_rank(a):  # D-21 round 3: two zeros -> the width; ONE zero -> open on the side the P&L at index 0 gives;
        zeros, pnl = hand_zeros(a)  # no zero -> a loss everywhere (0) or a profit everywhere (above every width)
        if len(zeros) >= 2:
            return zeros[-1] - zeros[0]
        if len(zeros) == 1:
            word = "Profit below" if pnl(Fraction(0)) > 0 else "Profit above"
            assert be.values[a].text.startswith(f"{word} {zeros[0]:,}") and be.values[a].value is None, a
            return OPEN_SIDE_RANK
        return D(0) if pnl(Fraction(0)) < 0 else D("Infinity")
    assert be.leaders == hand_leaders({a: hand_rank(a) for a in be.values}, True)
    assert be.values["A-31"].text == "No breakeven: a loss at every level" and be.values["A-31"].value == 0
    mc = row(cmp, "margin_change")
    assert mc.values["A-36"].value == D(0) and mc.values["A-01"].value == D("-1999.50")
    assert mc.values["A-31"].value == D("-100000") and mc.leaders == ("A-31",)
    # the leader is the LOWEST value (frees the most margin), so it is never called "smallest"; the row says the sign
    assert (mc.label, mc.leader_label) == ("Margin change (negative = margin freed)", "Lowest margin change")
    a29 = mc.values["A-29"]
    assert a29.text == "-" and "Zerodha returned no margin figure for this basket" in a29.unavailable_reason
    adj = row(cmp, "adjustments")
    assert adj.values["A-36"].text == "0 used; no plan maximum set" and adj.values["A-05"].value == 1
    assert adj.leaders == ("A-36", "A-31")  # D-04: Exit all adds no adjustment, so it ties the fewest


def test_f93_adjustments_row_shows_the_plan_maximum_as_used_of_max():
    """F-93: a plan that sets a maximum shows "0 of 2" (+1 when the approach trades); 0 shows "0 of 0";
    no maximum keeps the "no plan maximum set" words; the leader is still the fewest used."""
    _, cols, ctx = build_columns("ADJ-02")
    for mx, first, trading in ((2, "0 of 2", "1 of 2"), (0, "0 of 0", "1 of 0")):  # D-04: the true count, never capped
        adj = row(compare(cols, replace(ctx, adjustments_max=mx)), "adjustments")
        assert adj.values["A-36"].text == first and adj.values["A-05"].text.startswith(trading), mx
        assert adj.values["A-05"].value == 1 and adj.leaders == ("A-36", "A-31")  # Exit all adds none: a tie
    none = row(compare(cols, replace(ctx, adjustments_max=None)), "adjustments")
    assert none.values["A-36"].text == "0 used; no plan maximum set"


def test_ac3_pop_held_every_value_dash_no_leader():
    """AC-3 / attack 2: POP held (switch off) -> every POP value "-" with the held reason, no leader."""
    _, cols, ctx = build_columns("ADJ-02", pop_on=False)
    pop = row(compare(cols, ctx), "pop")
    assert pop.leaders == ()
    assert all(c.text == "-" and c.unavailable_reason == render_explanation("adjust_pop_held")
               for c in pop.values.values())


def test_ac3_tie_names_every_leader():
    """AC-3 / attack 1: two approaches with exactly equal max loss are both named leaders."""
    _, cols, ctx = build_columns("ADJ-02")
    same = replace(cols[0], built=replace(cols[0].built, id="A-01"))  # the No change answer under a second id
    crit = row(compare([cols[0], same], ctx), "max_loss")
    assert crit.values["A-36"].value == crit.values["A-01"].value
    assert crit.leaders == ("A-36", "A-01")


def test_ac3_unavailable_cannot_lead_and_row_nobody_computes_has_no_leader():
    """AC-3: a rankless cell never leads even when its shown value would; a row of only dashes has no leader."""
    dash = Cell(render_explanation("adjust_cmp_dash"), None, render_explanation("adjust_pop_held"), None)
    low = Cell(render_explanation("adjust_cmp_value", value=D(1)), D(1), None, D(1))
    hidden = Cell(render_explanation("adjust_cmp_value", value=D(0)), D(0), None, None)  # e.g. "Unlimited"
    assert leaders({"A-36": low, "A-01": hidden, "A-05": dash}, "low") == ("A-36",)
    assert leaders({"A-36": dash, "A-01": dash}, "high") == ()
    assert leaders({"A-36": low, "A-01": low}, "high") == ("A-36", "A-01")


def test_ac3_unlimited_max_loss_shown_and_cannot_lead():
    """Attack 4: an After with a naked short call -> max loss "Unlimited", never the "Smallest max loss" leader."""
    _, cols, ctx = build_columns("ADJ-02")
    base = cols[0]
    naked = tuple(x for x in base.built.after if not (x.type == "CE" and x.side == "BUY"))
    strategy = Strategy(tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.lots * 65, x.entry)
                              for x in naked))
    whole = whole_trade_after(strategy, booked_pnl=D(0), paid_charges=PAID, adjustment_charges=D(0),
                              open_exit_charges=EXIT)
    col = Column(replace(base.built, id="A-01", after=naked), whole, None, True, MarginRead(None, None))
    crit = row(compare([base, col], ctx), "max_loss")
    assert crit.values["A-01"].text == "Unlimited" and crit.values["A-01"].rank is None
    assert crit.leaders == ("A-36",)


def test_ac2_liquidity_no_bid_dashes_that_approach_only():
    """Attack 5: a NEW leg with no bid -> liquidity "-" with its reason for that approach; the others keep values."""
    _, cols, ctx = build_columns("ADJ-02")
    a05 = next(c for c in cols if c.built.id == "A-05")
    a11 = next(c for c in cols if c.built.id == "A-11")
    new = ({x.tradingsymbol for x in a05.built.after} - {x.tradingsymbol for x in ctx.position.legs}
           - {x.tradingsymbol for x in a11.built.after})
    assert new
    chain = [replace(r, bid=None) if r.tradingsymbol in new else r for r in ctx.chain]
    crit = row(compare(cols, replace(ctx, chain=chain)), "liquidity")
    assert crit.values["A-05"].text == "-" and "has no bid or no ask" in crit.values["A-05"].unavailable_reason
    assert crit.values["A-11"].value is not None and crit.values["A-36"].text == "-"  # No change opens nothing
    sc = load("ADJ-02")
    rows = chain_rows(sc)
    hand = max((D(rows[s]["ask"]) - D(rows[s]["bid"])) / ((D(rows[s]["ask"]) + D(rows[s]["bid"])) / 2) * 100
               for s in {x.tradingsymbol for x in a11.built.after} - {x.tradingsymbol for x in ctx.position.legs})
    assert crit.values["A-11"].value == hand.quantize(D("0.01"))


def test_ac1_refused_approach_takes_no_part():
    """AC-1 / attack 3: ADJ-20d's A-05 is refused by the builder; the compare refuses to rank a refused column."""
    sc, cols, ctx = build_columns("ADJ-20d")
    assert "A-05" not in [c.built.id for c in cols]
    position, chain, spot = inputs(sc)
    refused = build_approach(position, chain, spot, "A-05", CFG)
    assert refused.refusal is not None
    with pytest.raises(ValueError, match="refused approach"):
        compare([*cols, Column(refused, None, None, False, MarginRead(None, None))], ctx)
    cmp = compare(cols, ctx)
    assert "A-05" not in cmp.curves and all("A-05" not in c.values for c in cmp.criteria)


def test_ac4_leads_n_of_m_fixed_order_and_no_ranking_words():
    """AC-4: "Leads on N of M" per approach, M = rows with a leader; No change first then catalogue order whatever
    the input order; no best / winner / rank / score / better word in any label or rendered text."""
    _, cols, ctx = build_columns("ADJ-02")
    cmp = compare(list(reversed(cols)), ctx)
    assert list(cmp.leads) == ["A-36", *[a for a in APPROACH_IDS[1:] if a in cmp.leads]]
    m = sum(1 for c in cmp.criteria if c.leaders)
    for a, (n, mm) in cmp.leads.items():
        assert mm == m and n == sum(1 for c in cmp.criteria if a in c.leaders)
    texts = [*ADJUSTMENT_CRITERION_LABEL_TEXT.values(), *ADJUSTMENT_LEADER_LABEL_TEXT.values()]
    texts += [str(x) for c in cmp.criteria for x in (c.label, c.leader_label)]
    texts += [str(x) for c in cmp.criteria for v in c.values.values() for x in (v.text, v.unavailable_reason) if x]
    assert [t for t in texts if FORBIDDEN.search(t)] == []
    assert FORBIDDEN.search("Best approach")  # the check itself bites


def test_ac2_curves_equal_the_hand_payoff_at_every_level():
    """REQ-156 AC-5 data: each curve point = intrinsic whole-trade P&L less charges at that level (hand path)."""
    sc, cols, ctx = build_columns("ADJ-13")
    before = cols[0].whole
    cmp = compare(cols, ctx, before=before, before_charges_known=True)
    legs, after = sc["expected"]["approach_legs"], sc["expected"]["approach_after"]
    assert set(cmp.curves) == {"before", *[c.built.id for c in cols]}
    for a, points in cmp.curves.items():
        key = "A-36" if a == "before" else a
        lo, hi = points[0][0], points[-1][0]
        assert lo == (D(sc["market"]["spot"]) * D("0.94")).quantize(D("0.01"))
        assert hi == (D(sc["market"]["spot"]) * D("1.06")).quantize(D("0.01"))
        for level, pnl in points:
            h = gen.hand_pnl_at(legs[key]["after"], Fraction(after[key]["booked_pnl"]), Fraction(level))
            assert pnl == D(h.numerator) / D(h.denominator) - total(sc, key), (a, level)


def test_ac2_liquidity_cell_carries_the_low_oi_warning():
    """REQ-155 AC-8 warning carried into REQ-156's liquidity cell: a new leg whose low-OI state is not known is
    named in that approach's cell; the value and leader rule are unchanged."""
    _, cols, ctx = build_columns("ADJ-02")
    a11 = next(c for c in cols if c.built.id == "A-11")
    new = sorted({x.tradingsymbol for x in a11.built.after} - {x.tradingsymbol for x in ctx.position.legs})
    chain = [replace(r, low_oi_state="unknown") if r.tradingsymbol == new[0] else r for r in ctx.chain]
    plain = row(compare(cols, ctx), "liquidity").values["A-11"]
    warned = row(compare(cols, replace(ctx, chain=chain)), "liquidity").values["A-11"]
    assert warned.value == plain.value and warned.rank == plain.rank
    assert warned.text == (f"{plain.value}% (Zerodha may refuse fresh orders in {new[0]} "
                           "if its open interest is too low; this app could not check that)")


def test_stand_in_basket_margin_formula_is_test_data():
    assert stand_in_basket_margin([("SELL", D("22100"), 75), ("BUY", D("45.55"), 75)]) == D("195483.75")
    assert stand_in_basket_margin([("BUY", D("45.55"), 75)]) == D("0.00")


def test_closed_booked_is_the_engines_exit_less_entry_times_signed_quantity():
    """ADR-008: the booked P&L of the legs an approach closes is the engine's figure (the route only calls it). Hand
    values: BUY 65 @ 10.05 closed at 15.10 -> +328.25; SELL 130 @ 20.40 closed at 12.15 -> +1072.50."""
    assert closed_booked([("BUY", D("10.05"), D("15.10"), 65)]) == D("328.25")
    assert closed_booked([("SELL", D("20.40"), D("12.15"), 130)]) == D("1072.50")
    assert closed_booked([("BUY", D("10.05"), D("15.10"), 65), ("SELL", D("20.40"), D("12.15"), 130)]) == D("1400.75")
    assert closed_booked([]) == D(0)
    with pytest.raises(ValueError, match="BUY or SELL"):
        closed_booked([("buy", D(1), D(2), 1)])
    _, cols, _ = build_columns("ADJ-02")  # every closed leg of a real approach: the hand sum, side by side
    for c in cols:
        hand = sum(((x.exit - x.entry) * x.quantity * (1 if x.side == "BUY" else -1) for x in c.built.closed), D(0))
        assert closed_booked((x.side, x.entry, x.exit, x.quantity) for x in c.built.closed) == hand, c.built.id
    assert any(c.built.closed for c in cols)


GREEK_ROWS = ("delta", "gamma", "theta", "vega")


def test_adr215_nothing_open_shows_no_position_left_and_cannot_lead_the_greeks_rows():
    """ADR-215 (REQ-156 AC-3): an approach that leaves no open leg (A-31 exit) shows "No position left after exit" in
    the four Greeks-after rows, never 0, and cannot lead them; it still leads the rows where it really differs."""
    _, cols, ctx = build_columns("ADJ-02", margins={"A-36": D("100000"), "A-01": D("98000.50"),
                                                    "A-05": D("103000"), "A-31": D(0)})
    cmp = compare(cols, ctx)
    assert not next(c for c in cols if c.built.id == "A-31").built.after
    for rid in GREEK_ROWS:
        crit = row(cmp, rid)
        cell = crit.values["A-31"]
        assert (cell.text, cell.value, cell.rank) == ("-", None, None), rid
        assert cell.unavailable_reason == "No position left after exit", rid
        assert "A-31" not in crit.leaders and crit.leaders, rid  # the approaches that keep a position still lead
        kept = crit.values["A-36"]
        assert kept.unavailable_reason is None and kept.rank is not None, rid
    led = [c.id for c in cmp.criteria if "A-31" in c.leaders]
    assert led == ["margin_change", "max_loss", "adjustments"]  # Exit all adds no adjustment (ADR-318)
    assert cmp.leads["A-31"][0] == 3


def test_max_profit_cell_says_when_the_top_is_the_value_at_index_zero():
    """#685 item 5c: the issue's case (one long put left after an adjustment) flags its Max profit cell; a bounded
    whole trade does not."""
    _sc, cols, ctx = build_columns("ADJ-02")
    long_put = Strategy((Leg(Action.BUY, Instrument.PE, D("23000"), datetime.date(2026, 10, 27), 75, D("80")),))
    put_whole = whole_trade_after(long_put, booked_pnl=D(0), paid_charges=D(0), adjustment_charges=D(0),
                                  open_exit_charges=D(0))
    flagged = _Rows(replace(cols[0], whole=put_whole), ctx).max_profit()
    assert flagged.at_index_zero is True and flagged.value == D("1719000")
    assert _Rows(cols[0], ctx).max_profit().at_index_zero is False


def _rows_at(used, mx):
    _, cols, ctx = build_columns("ADJ-02")
    return row(compare(cols, replace(ctx, adjustments_used=used, adjustments_max=mx)), "adjustments")


EXIT_TEXT = "Not an adjustment: closes every open leg"


def over(n, mx):
    return f"{n} of {mx}; this would be adjustment {n}, over your plan maximum of {mx}"


def test_d04_below_the_maximum_a_trading_row_counts_one_more_and_is_not_marked():
    adj = _rows_at(0, 2)
    assert adj.values["A-36"].text == "0 of 2" and adj.values["A-05"].text == "1 of 2"
    assert _rows_at(1, 2).values["A-05"].text == "2 of 2"  # the 2nd of 2: at the maximum, not over it


@pytest.mark.parametrize("used", [2, 3])
def test_d04_at_or_over_the_maximum_every_trading_row_shows_the_true_count_and_says_it_is_over(used):
    """ADR-318 (2): never capped for display. Header and No change show the stored count; Reduce, Close tested spread
    and every other trading row show stored + 1 with the sentence."""
    adj = _rows_at(used, 2)
    assert adj.values["A-36"].text == f"{used} of 2"
    for a in ("A-29", "A-28", "A-05"):
        assert adj.values[a].text == over(used + 1, 2), a
        assert adj.values[a].value == used + 1


@pytest.mark.parametrize(("used", "mx"), [(0, 2), (2, 2), (3, 2), (5, None), (0, 0)])
def test_d04_exit_all_shows_no_count_at_every_state(used, mx):
    """ADR-318 (3) / ADR-255: closing every open leg is not an adjustment, so no count and no marker."""
    cell = _rows_at(used, mx).values["A-31"]
    assert cell.text == EXIT_TEXT and cell.value == used


def test_d04_max_zero_the_first_adjustment_is_already_over():
    adj = _rows_at(0, 0)
    assert adj.values["A-36"].text == "0 of 0" and adj.values["A-05"].text == over(1, 0)


def test_d04_no_plan_maximum_keeps_counting_the_proposed_adjustment_in_the_old_words():
    adj = _rows_at(5, None)
    assert adj.values["A-36"].text == "5 used; no plan maximum set"
    assert adj.values["A-05"].text == "6 used; no plan maximum set"
    assert adj.values["A-31"].text == EXIT_TEXT


def test_d04_a_strategy_with_no_open_leg_counts_nothing_it_does_not_trade():
    _, cols, ctx = build_columns("ADJ-02")
    empty = replace(cols[0], built=replace(cols[0].built, trades=(), after=(), closed=()))
    adj = row(compare([empty], replace(ctx, adjustments_used=2, adjustments_max=2)), "adjustments")
    assert adj.values["A-36"].text == "2 of 2"


def _long_put_column():
    """A column whose whole trade is one long put: its max profit is only the payoff with the index at 0."""
    _sc, cols, ctx = build_columns("ADJ-02")
    put = next(x for x in cols[0].built.after if x.type == "PE")
    after = (replace(put, side="BUY"),)
    long_put = Strategy((Leg(Action.BUY, Instrument.PE, put.strike, put.expiry, 75, D("80")),))
    whole = whole_trade_after(long_put, booked_pnl=D(0), paid_charges=D(0), adjustment_charges=D(0),
                              open_exit_charges=D(0))
    return replace(cols[0], whole=whole, built=replace(cols[0].built, after=after)), cols[0], ctx


def test_fresh_cell_says_when_its_profit_is_the_value_at_index_zero():
    flagged, plain, ctx = _long_put_column()
    from test_compare_cost_rows import RATES  # noqa: PLC0415 - that module imports this one

    ctx = replace(ctx, rates=RATES)
    assert _Rows(flagged, ctx).fresh().at_index_zero is True
    assert _Rows(plain, ctx).fresh().at_index_zero is False


def test_change_in_max_profit_says_when_either_figure_is_the_value_at_index_zero():
    flagged, plain, ctx = _long_put_column()
    top = plain.whole.after_charges.max_profit
    assert _Rows(flagged, ctx, top).max_profit_change().at_index_zero is True
    assert _Rows(plain, ctx, top, True).max_profit_change().at_index_zero is True
    assert _Rows(plain, ctx, top).max_profit_change().at_index_zero is False


def test_what_changes_max_profit_row_says_which_side_is_the_value_at_index_zero():
    flagged, plain, ctx = _long_put_column()
    rows = {r.id: r for r in block(flagged, ctx, plain).rows}
    assert (rows["max_profit"].before_at_zero, rows["max_profit"].after_at_zero) == (False, True)
    assert all(not r.before_at_zero and not r.after_at_zero for r in rows.values() if r.id != "max_profit")
