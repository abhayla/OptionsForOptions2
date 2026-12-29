# ruff: noqa: E501 - catalogue texts quoted whole
"""ADR-239 (GC-IC1 step 3, REQ-155 AC-1 / AC-8): the roll approaches A-02 and A-04 (A-06 removed, ADR-331 (4)) - every answer state of the
brief (next expiry listed with prices / with none / not listed; deltas present / absent; target listed / not; debit
within / over the limit) and the brief's attack list. The equality with the generator's engine-free copy on every
iron condor scenario is ``test_approaches.test_every_scenario_and_approach_equals_the_hand_derived_legs``."""
from __future__ import annotations

import datetime
from dataclasses import replace
from decimal import Decimal as D

import pytest
from ofo.adjustment import liquidity
from ofo.adjustment.approaches import AlertLines, build_approach, planned_price
from test_approaches import CFG, inputs, load

N9, N17 = datetime.date(2026, 11, 9), datetime.date(2026, 11, 17)
OVER = liquidity.Limits(debit_state=liquidity.SET, debit=liquidity.DebitLimit(D("1")))
ROOMY = liquidity.Limits(debit_state=liquidity.SET, debit=liquidity.DebitLimit(D("1000000")))


def adj02():
    return inputs(load("ADJ-02"))  # call side tested: short 23,500 CE, wing 23,700 CE (09 Nov), next expiry 17 Nov


def _ce(after, side):
    return next(x for x in after if x.type == "CE" and x.side == side)


def test_a02_moves_only_the_short_and_keeps_the_wing():
    """Attack 1: the wing stays (else A-02 equals A-05); the spread narrows."""
    position, chain, spot = adj02()
    built = build_approach(position, chain, spot, "A-02", CFG)
    assert built.refusal is None
    assert _ce(built.after, "SELL").strike == D("23600") and _ce(built.after, "BUY").strike == D("23700")
    assert [(t.action, t.strike) for t in built.trades] == [("BUY", D("23500")), ("SELL", D("23600"))]


def test_a02_short_landing_at_its_wing_is_refused_naming_both_strikes():
    """Attack 1 boundary (>= not >): every strike below the wing is over the target delta, so the pick IS the wing."""
    position, chain, spot = adj02()
    hot = [replace(r, delta=D("0.50")) if r.expiry == N9 and r.type == "CE" and D("23500") < r.strike < D("23700")
           else r for r in chain]
    built = build_approach(position, hot, spot, "A-02", CFG)
    assert built.refusal == ("Moving Leg 3 (SELL NIFTY 23,500 CE, expiry 09 Nov 2026) to 23,700 would put it at or "
                             "beyond its wing at 23,700, so the wing would no longer protect it.")
    assert built.trades == ()


def test_a04_prices_the_new_legs_from_the_next_expiry_rows():
    """Attack 2: the new legs are the next expiry's contracts at that expiry's prices, never the current rows'."""
    position, chain, spot = adj02()
    built = build_approach(position, chain, spot, "A-04", CFG)
    assert built.refusal is None
    rows = {(r.expiry, r.type, r.strike): r for r in chain}
    opened = [t for t in built.trades if t.expiry == N17]
    assert {(t.action, t.strike) for t in opened} == {("SELL", D("23800")), ("BUY", D("24000"))}  # width 200 kept
    for t in opened:
        assert t.price == planned_price(rows[(N17, t.type, t.strike)])
        assert t.price != planned_price(rows[(N9, t.type, t.strike)])  # the two expiries really differ here
    assert {x.expiry for x in built.after} == {N9, N17}


def test_a04_into_an_expiry_with_another_lot_size_keeps_the_lots_and_takes_the_new_contracts_quantity():
    """2 lots close at 2 x 65 = 130 units and open at 2 x 75 = 150: the new contract's own lot size (REQ-076 AC-5)."""
    position, chain, spot = adj02()
    lots = _ce(position.legs, "SELL").lots
    mixed = [replace(r, lot=75) if r.expiry == N17 else r for r in chain]
    built = build_approach(position, mixed, spot, "A-04", CFG)
    assert built.refusal is None
    assert {(t.expiry, t.lots, t.quantity) for t in built.trades} == {(N9, lots, lots * 65), (N17, lots, lots * 75)}
    assert {(x.expiry, x.lot, x.units) for x in built.after} == {(N9, 65, lots * 65), (N17, 75, lots * 75)}


def test_a04_next_expiry_listed_with_no_prices_is_refused_naming_it():
    position, chain, spot = adj02()
    dark = [replace(r, ltp=None, bid=None, ask=None) if r.expiry == N17 else r for r in chain]
    built = build_approach(position, dark, spot, "A-04", CFG)
    assert built.refusal == "The 17 Nov 2026 expiry has no prices in the chain read, so this approach is not built."


def test_a04_next_expiry_not_listed_is_refused_naming_the_position_expiry():
    position, chain, spot = adj02()
    built = build_approach(position, [r for r in chain if r.expiry == N9], spot, "A-04", CFG)
    assert built.refusal == "No expiry after 09 Nov 2026 is listed in the chain read, so this approach is not built."


def test_a04_without_deltas_on_the_next_expiry_moves_the_points_fallback():
    """Deltas absent on the next expiry (present on the current one): the points fallback, labelled."""
    position, chain, spot = adj02()
    flat = [replace(r, delta=None) if r.expiry == N17 else r for r in chain]
    built = build_approach(position, flat, spot, "A-04", CFG)
    assert (built.step_basis, built.step_value) == ("points", D("200"))
    assert {(t.action, t.strike) for t in built.trades if t.expiry == N17} == {("SELL", D("23650")), ("BUY", D("23850"))}


def test_a04_target_not_listed_on_the_next_expiry_is_the_landing_refusal():
    position, chain, spot = adj02()
    gone = [replace(r, listed=False) if (r.expiry, r.type, r.strike) == (N17, "CE", D("24000")) else r for r in chain]
    built = build_approach(position, gone, spot, "A-04", CFG)
    assert built.refusal == "No 24,000 CE is listed for 17 Nov 2026, so leg 4 cannot move there."


def test_every_roll_over_the_debit_limit_is_refused_and_within_it_builds():
    """Attack 4 (ADR-230): each new roll passes the roll debit guard."""
    position, chain, spot = adj02()
    for a in ("A-02", "A-04"):
        refused = build_approach(position, chain, spot, a, CFG, limits=OVER)
        assert refused.refusal is not None and refused.refusal.startswith("This roll costs "), a
        assert refused.refusal.endswith("more than the ₹1 your playbook allows for one roll."), a
        assert build_approach(position, chain, spot, a, CFG, limits=ROOMY).refusal is None, a


# ---- ADR-331: every roll is measured from the market (issue 708) ---------------------------------------------------

def _pct(value: str):
    return replace(CFG, roll_basis=replace(CFG.roll_basis, code="market_percent"),
                   roll_percent_from_market={"weekly": D(value), "monthly": D(value)})


def test_percent_basis_places_the_short_that_far_from_the_market_and_keeps_the_width():
    """Spot 23,380-ish scenario ADJ-02: 1 % from the market, rounded AWAY from it to a listed strike."""
    position, chain, spot = adj02()
    built = build_approach(position, chain, spot, "A-05", _pct("1"))
    assert built.refusal is None, built.refusal
    short, wing = _ce(built.after, "SELL").strike, _ce(built.after, "BUY").strike
    listed = sorted(r.strike for r in chain if r.expiry == N9 and r.type == "CE" and r.listed)
    assert short == next(k for k in listed if k >= spot * D("1.01")) and wing - short == D("200")
    assert (built.step_basis, built.step_value) == ("market_percent", D("1"))


def test_percent_basis_never_moves_the_short_toward_the_market():
    """Issue 708: a setting that points nearer than where the short is now is refused naming it, never a roll in."""
    position, chain, spot = adj02()
    built = build_approach(position, chain, spot, "A-05", _pct("0.1"))
    assert built.refusal is not None and "not farther from the market" in built.refusal and built.trades == ()


def test_percent_basis_with_no_listed_strike_that_far_is_refused():
    position, chain, spot = adj02()
    built = build_approach(position, chain, spot, "A-05", _pct("50"))
    assert built.refusal is not None and built.refusal.startswith("No listed strike is far enough")


def test_a06_is_no_longer_an_approach():
    """ADR-331 (4): Shift by N strikes is removed; asking for it is an unknown approach, never a silent build."""
    position, chain, spot = adj02()
    with pytest.raises(ValueError, match="unknown approach"):
        build_approach(position, chain, spot, "A-06", CFG)


# ---- ADR-331 (5): the roll clears the user's own alerts -------------------------------------------------------------

def test_expiry_day_roll_clears_the_users_alert_adj08():
    """ADJ-08: expiry day, spot 23,400, sold 23,450 CE, alert 0.3 %. Target delta 0.30 names 23,450 itself; the roll
    goes to 23,500, the first strike outside the alert, and says so."""
    position, chain, spot = inputs(load("ADJ-08"))
    lines = {x.expiry: AlertLines(percent=D("0.3")) for x in position.legs}
    bare = build_approach(position, chain, spot, "A-05", CFG)
    assert bare.refusal is not None and "not farther" in bare.refusal
    built = build_approach(position, chain, spot, "A-05", replace(CFG, alerts=lines))
    assert built.refusal is None, built.refusal
    assert _ce(built.after, "SELL").strike == D("23500")
    [warning] = built.warnings  # names the alert that moved the roll, with its level
    assert "your alert for spot within 0.3% of a sold strike" in warning
    wider = {e: AlertLines(percent=D("0.5")) for e in lines}
    assert _ce(build_approach(position, chain, spot, "A-05", replace(CFG, alerts=wider)).after, "SELL").strike == D("23550")


def test_the_alert_fires_at_its_own_value_so_a_strike_exactly_on_it_is_not_clear():
    lines = AlertLines(percent=D("0.5"), delta=D("0.30"))
    assert not lines.clear_distance(D("20100"), D("20000")) and lines.clear_distance(D("20101"), D("20000"))
    assert not lines.clear_delta(D("0.30")) and lines.clear_delta(D("-0.29")) and lines.clear_delta(None)


# ---- ADR-360 (6): the new leg's own expiry picks the weekly or monthly setting (A-04 into a monthly expiry) --------

def _split_cfg(code: str, weekly: str, monthly: str):
    field = "roll_percent_from_market" if code == "market_percent" else "target_short_delta"
    return replace(CFG, roll_basis=replace(CFG.roll_basis, code=code),
                   **{field: {"weekly": D(weekly), "monthly": D(monthly)}})


def _opened(built):
    return {(t.action, t.strike) for t in built.trades if t.expiry == N17}


@pytest.mark.parametrize(("code", "weekly", "monthly"), [("market_percent", "0.5", "2"),
                                                         ("target_delta", "0.40", "0.25")])
def test_a04_into_a_monthly_expiry_reads_the_monthly_setting(code, weekly, monthly):
    """A weekly condor rolled into a monthly expiry: the strike is the monthly number's, never the weekly one's."""
    position, chain, spot = adj02()
    position = replace(position, expiry_kind="weekly", expiry_kinds={N9: "weekly", N17: "monthly"})
    built = build_approach(position, chain, spot, "A-04", _split_cfg(code, weekly, monthly))
    assert built.refusal is None, built.refusal
    assert built.step_value == D(monthly)
    assert _opened(built) == _opened(build_approach(position, chain, spot, "A-04", _split_cfg(code, monthly, monthly)))
    assert _opened(built) != _opened(build_approach(position, chain, spot, "A-04", _split_cfg(code, weekly, weekly)))
    # a roll inside the weekly expiry still reads the weekly number
    assert build_approach(position, chain, spot, "A-05", _split_cfg(code, weekly, monthly)).step_value in (D(weekly), None)


@pytest.mark.parametrize("code", ["market_percent", "target_delta"])
@pytest.mark.parametrize("stated", [{N9: "weekly"}, {N9: "weekly", N17: ""}])
def test_a04_into_an_expiry_of_unknown_kind_is_refused_never_the_weekly_number(code, stated):
    position, chain, spot = adj02()
    position = replace(position, expiry_kind="weekly", expiry_kinds=stated)
    built = build_approach(position, chain, spot, "A-04", _split_cfg(code, "0.30", "0.30"))
    assert built.refusal is not None and "cannot be rolled" in built.refusal
    assert built.trades == ()
