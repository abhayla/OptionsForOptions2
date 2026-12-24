# ruff: noqa: PLR2004 - exact expected amounts are the assertions
"""ADR-248 / ADR-249 / ADR-365: which approaches "Suggested for you" shows, in which order, and why the rest are not.

Real scenario library data (ADJ-02, ADJ-13); expected orders and per-side losses are worked out here from the hand
trades and the scenario generator's intrinsic values, never read from the code under test.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
from fractions import Fraction

import adjust_scenarios_gen as gen
import pytest
from ofo.adjustment import approaches
from ofo.adjustment import suggested as s
from ofo.adjustment.approaches import APPROACH_IDS, build_approach
from ofo.adjustment.compare import Column
from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.metrics import UNLIMITED, MultiExpiryError
from ofo.engine.strategy import Strategy
from ofo.engine.whole_trade import side_max_losses, whole_trade_after
from ofo.errors.explanations import render_explanation
from ofo.settings import registry
from test_approach_compare import CFG, build_columns, inputs, load

FULL_EXITS = {"A-31", "A-24", "A-35"}


def suggest(sid="ADJ-02", code=2, *, change=None, flags=None, alert=False, pop_on=False):
    sc, cols, ctx = build_columns(sid, pop_on=pop_on)
    position, chain, spot = inputs(sc)
    if change:
        cols = change(cols)
    built_ids = {c.built.id for c in cols}
    refused = [b for a in APPROACH_IDS if a not in built_ids
               and (b := build_approach(position, chain, spot, a, CFG)).refusal is not None]
    before = next(c for c in cols if c.built.id == "A-36")
    return sc, cols, s.suggest(cols, refused, ctx, before, code, flags or {}, alert)


def credit(sc, a):
    return sum((D(t["price"]) * t["quantity"] * (1 if t["action"] == "SELL" else -1)
                for t in sc["expected"]["approach_legs"][a]["trades"]), D(0))


def candidates(cols):
    return [c.built.id for c in cols if c.built.id != "A-36" and c.built.id not in FULL_EXITS]


def by_order(ids, key):
    return sorted(ids, key=lambda a: (key(a), APPROACH_IDS.index(a)))


@pytest.mark.parametrize("sid", ["ADJ-02", "ADJ-13"])
def test_order_2_takes_the_two_highest_credits_by_the_hand_trades(sid):
    sc, cols, got = suggest(sid)
    want = by_order(candidates(cols), lambda a: -credit(sc, a))
    assert len(want) > 2 and [c.id for c in got.cards] == want[:2]
    assert got.more == len(want) - 2


def test_order_1_is_the_fixed_list_without_no_change_and_full_exits():
    _, cols, got = suggest(code=1)
    assert [c.id for c in got.cards] == by_order(candidates(cols), lambda a: 0)[:2]
    listed = {c.id for c in got.cards} | {n.id for n in got.not_offered}
    assert not listed & (FULL_EXITS | {"A-36"})


def test_order_3_takes_the_smallest_max_loss_and_5_the_highest_max_profit_by_the_hand_values():
    from test_approach_compare import total
    sc, cols, low = suggest(code=3)
    after = sc["expected"]["approach_after"]
    ids = candidates(cols)
    assert [c.id for c in low.cards] == by_order(ids, lambda a: D(after[a]["max_loss"]) + total(sc, a))[:2]
    _, _, high = suggest(code=5)
    assert [c.id for c in high.cards] == by_order(ids, lambda a: total(sc, a) - D(after[a]["max_profit"]))[:2]


def test_order_4_is_the_pnl_at_the_small_move_toward_the_tested_side():
    from test_approach_compare import total
    sc, cols, got = suggest(code=4)
    position, _, spot = inputs(sc)
    move = 1 if approaches.tested_side(position, spot) == "call" else -1

    def pnl(a):
        legs = sc["expected"]["approach_legs"][a]["after"]
        level = Fraction(sc["market"]["spot"]) * (100 + move) / 100
        v = gen.hand_pnl_at(legs, Fraction(sc["expected"]["approach_after"][a]["booked_pnl"]), level)
        return D(v.numerator) / D(v.denominator) - total(sc, a)
    assert [c.id for c in got.cards] == by_order(candidates(cols), lambda a: -pnl(a))[:2]
    row = next(r for r in got.cards[0].rows if r.orders)
    assert "1%" in row.label and row.id == "small_move"


def test_a_tie_is_decided_by_the_catalogue_order():
    def same(cols):  # every candidate trades alike, so every credit is equal; the columns arrive in reverse
        first = next(c for c in cols if c.built.id == "A-28")
        return [c if c.built.id == "A-36" else replace(c, built=replace(c.built, trades=first.built.trades))
                for c in reversed(cols)]
    _, cols, got = suggest(change=same)
    assert [c.id for c in got.cards] == sorted(candidates(cols), key=APPROACH_IDS.index)[:2]


def test_two_lot_sizes_count_each_leg_at_its_own_quantity():
    """A leg's own lot size sets its quantity: the call side at 65, the put side at 75, one lot each."""
    _, cols, ctx = build_columns("ADJ-02")
    before = next(c for c in cols if c.built.id == "A-36")
    legs = tuple(replace(x, lot=65 if x.type == "CE" else 75, lots=1) for x in before.built.after)
    built = replace(before.built, after=legs)
    col = replace(before, built=built)
    mixed = replace(col, whole=whole_trade_after(strategy(col), booked_pnl=D(0), paid_charges=D(0),
                                                 adjustment_charges=D(0), open_exit_charges=D(0)))
    falls, rises = s._sides(mixed, ctx)
    net = sum(x.entry * x.units * (1 if x.side == "SELL" else -1) for x in legs)

    def width(t):
        ks = [x.strike for x in legs if x.type == t]
        return max(ks) - min(ks)
    assert (falls, rises) == (width("PE") * 75 - net, width("CE") * 65 - net)


def test_one_and_none():
    _, _, one = suggest(change=lambda cols: [c for c in cols if c.built.id in ("A-36", "A-31", "A-28")])
    assert [c.id for c in one.cards] == ["A-28"] and one.more == 0
    _, _, none = suggest(change=lambda cols: [c for c in cols if c.built.id in ("A-36", "A-31")])
    assert none.cards == () and none.more == 0


def test_a_figure_that_cannot_be_worked_out_is_not_offered_with_its_reason_never_zero():
    why = render_explanation("adjust_booked_unknown")

    def unknown(cols):
        return [Column(c.built, None, why, False, c.margin) if c.built.id == "A-28" else c for c in cols]
    for code in (3, 4, 5):
        _, _, got = suggest(code=code, change=unknown)
        assert "A-28" not in [c.id for c in got.cards]
        assert next(n for n in got.not_offered if n.id == "A-28").reason == why
    _, _, got = suggest(code=2, change=unknown)  # the credit needs only the trades
    assert "A-28" not in [n.id for n in got.not_offered]


def test_an_unlimited_max_loss_is_never_first_under_order_3():
    def bare(cols):
        out = []
        for c in cols:
            if c.built.id == "A-28":
                figures = replace(c.whole.after_charges, max_loss=UNLIMITED)
                c = replace(c, whole=replace(c.whole, after_charges=figures))
            out.append(c)
        return [c for c in out if c.built.id in ("A-36", "A-28")]
    _, _, got = suggest(code=3, change=bare)
    assert got.cards == () and "no limit" in next(n for n in got.not_offered if n.id == "A-28").reason


def test_a_flagged_strike_is_not_offered_with_the_flag():
    flag = render_explanation("adjust_flag_oi_unknown")
    _, _, free = suggest()
    first = free.cards[0].id
    _, _, got = suggest(flags={first: [flag]})
    assert first not in [c.id for c in got.cards]
    assert "OI not known" in next(n for n in got.not_offered if n.id == first).reason


def outward(c):
    gone = {x.type: x.strike for x in c.built.closed if x.side == "BUY"}
    held = {(x.type, x.strike) for x in c.built.after if x.side == "BUY"}
    return any((k > gone[t] if t == "CE" else k < gone[t]) for t, k in held if t in gone)


def test_a_bought_leg_moving_out_is_held_back_only_while_the_alert_is_open():
    _, cols, open_ = suggest(alert=True)
    moved = {c.built.id for c in cols if outward(c)}
    assert "A-05" in moved
    assert moved <= {n.id for n in open_.not_offered} and not moved & {c.id for c in open_.cards}
    _, _, closed = suggest(alert=False)
    assert not moved & {n.id for n in closed.not_offered}
    _, _, unread = suggest(alert=None)  # the records could not be read: held back, with that reason
    texts = {n.id: n.reason for n in unread.not_offered}
    assert moved <= set(texts) and all("could not be read" in texts[a] for a in moved)


def test_refused_approaches_are_listed_with_the_refusal_and_everything_is_listed_once():
    sc, cols, got = suggest("ADJ-02")
    refused = {a for a, v in sc["expected"]["approach_legs"].items() if "refused" in v} - FULL_EXITS
    ids = [n.id for n in got.not_offered]
    assert refused & set(APPROACH_IDS) <= set(ids) and len(ids) == len(set(ids))
    assert ids == sorted(ids, key=APPROACH_IDS.index) and all(n.reason for n in got.not_offered)


def test_the_card_shows_each_sides_max_loss_change_and_both_larger_moves():
    from test_approach_compare import total
    sc, _, got = suggest()
    spot = Fraction(sc["market"]["spot"])
    after, legs = sc["expected"]["approach_after"], sc["expected"]["approach_legs"]

    def worst(a, side):
        strikes = [Fraction(x["strike"]) for x in legs[a]["after"]]
        far = [Fraction(0), *[k for k in strikes if k <= spot]] if side == "falls" else \
            [*[k for k in strikes if k >= spot], max(strikes) * 2]
        low = min(gen.hand_pnl_at(legs[a]["after"], Fraction(after[a]["booked_pnl"]), k) for k in [spot, *far])
        return max(D(0), total(sc, a) - D(low.numerator) / D(low.denominator))
    for card in got.cards:
        rows = {r.id: r for r in card.rows}
        assert list(rows) == ["credit", "loss_falls", "loss_rises", "large_down", "large_up"]
        for side in ("falls", "rises"):
            text = rows[f"loss_{side}"].text.replace(",", "")
            assert format(worst("A-36", side).quantize(D("0.01")), "f") in text, (card.id, side, text)
            assert format(worst(card.id, side).quantize(D("0.01")), "f") in text, (card.id, side, text)
        assert "2%" in rows["large_down"].label and "2%" in rows["large_up"].label
        assert [r.id for r in card.rows if r.orders] == ["credit"]


def test_chance_of_profit_is_absent_while_the_switch_is_off_and_never_an_order():
    _, _, off = suggest(pop_on=False)
    assert all(r.id != "pop" for c in off.cards for r in c.rows)
    _, _, on = suggest(pop_on=True)
    assert all([r.id for r in c.rows if r.id == "pop"] == ["pop"] for c in on.cards)
    offered = registry()["adjustments.suggestion_order"]
    assert [v for v, _ in offered.choices] == [D(n) for n in range(1, 6)] and offered.max == D(5)
    assert not any("chance" in w.lower() or "probab" in w.lower() for _, w in offered.choices)
    with pytest.raises(ValueError, match="6"):
        suggest(code=6)


def test_the_engines_side_losses_agree_with_its_max_loss_and_name_the_open_side():
    _, cols, ctx = build_columns("ADJ-02")
    for c in cols:
        if c.built.after:
            sides = side_max_losses(strategy(c), c.whole, ctx.spot)
            assert max(sides) == c.whole.after_charges.max_loss, c.built.id
    short = Strategy((Leg(Action.SELL, Instrument.CE, D(24000), ctx.position.legs[0].expiry, 75, D(100)),))
    whole = whole_trade_after(short, booked_pnl=D(0), paid_charges=D(0), adjustment_charges=D(0),
                              open_exit_charges=D(0))
    below, above = side_max_losses(short, whole, D(23000))
    assert below == D(0) and above is UNLIMITED


def test_side_losses_refuse_two_expiries():
    _, cols, ctx = build_columns("ADJ-02")
    c = cols[0]
    legs = strategy(c).legs
    two = Strategy((replace(legs[0], expiry=load("ADJ-02") and legs[0].expiry.replace(year=2027)), *legs[1:]))
    with pytest.raises(MultiExpiryError):
        side_max_losses(two, c.whole, ctx.spot)


def strategy(c):
    return Strategy(tuple(Leg(Action(x.side), Instrument(x.type), x.strike, x.expiry, x.units, x.entry,
                              exact_entry=True) for x in c.built.after))
