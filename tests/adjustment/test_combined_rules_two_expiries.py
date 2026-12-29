"""ADR-360 (8), PR 1011 review of 9baf9ca6f (M1, M2): a rule that combines several triggers, on a trade whose sold legs
have one or two expiries. Two questions of one rule were asked under ONE id, and the gate keeps one reading per id, so
the time exit's "true" was replaced by another trigger's "not true" (or the other way round) and nobody was warned.

EVERY trigger of the catalogue is paired with every other, any_of and all_of, in both orders. What a rule must answer is
taken from its triggers asked alone on the same trade at the same check, never from the code that splits a rule. Real
gate, moving inputs. Pure: no DB, no clock read."""
from __future__ import annotations

import dataclasses
import datetime
import itertools
from collections import Counter
from collections.abc import Iterable
from decimal import Decimal as D

import pytest
from ofo.adjustment import alert_gate, gate_readings, level_watch
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import stop_lines as sl
from ofo.engine.model import Greeks
from ofo.timeutil import IST

from tests.adjustment.test_day_rules import _ic

TODAY = datetime.date(2026, 11, 3)
LATER = datetime.date(2026, 11, 24)
MIN5 = datetime.timedelta(minutes=5)
GAP = "23:59"  # the gap trigger is read at every check of these walks
PUT, CALL = "PE", "CE"
EXIT = "T-10b"
CATALOGUE = tuple(_ic()["triggers"])
LEG = ("T-01", "T-01b", "T-03", "T-08", "T-09")
UNREADABLE = "T-21"  # inside a rule with another trigger it is never answered; alone it is false while prices are fresh
#: (trigger, the sold leg it comes true for; None = the whole trade). The time exit follows the clock, not a switch.
SWITCHES = tuple((t, leg) for t in CATALOGUE if t not in (EXIT, UNREADABLE)
                 for leg in ((PUT, CALL) if t in LEG else (None,)))
LIMITS = {"T-01": "0.3", "T-01b": "70", "T-03": "0.40", "T-04": "0.15", "T-05": "3", "T-06b": "0.3", "T-07": "50",
          "T-08": "2", "T-09": "3", "T-11": "3", "T-11b": "10", "T-11c": "80", "T-12": "1", "T-13": "1", "T-14": "3",
          "T-14t": "5", "T-14v": "10", "T-15": "80", "T-19": "1", "T-20b": "25", EXIT: "14:30"}
UNDATED, DATED = "14:30", {"at": "14:30", "on": TODAY.isoformat()}
#: no day's limit: with it the first four alerts of a walk would hold the rest back
PRESET = dataclasses.replace(alert_gate.WEEKLY, daily_cap=10**6)


def body_of(rules: Iterable[dict], time_exit: object) -> dict:
    body = _ic()
    for tid, trig in body["triggers"].items():
        trig.update(on=True, data="ok")
        trig.pop("greyed", None)
        if tid in LIMITS:
            trig.update({kind: [LIMITS[tid]] * len(body["stages"][kind]) for kind in ("weekly", "monthly")})
    body |= {"rules": list(rules), "tightened": [], "situations": [], "day_rules": []}
    body["guards"]["time_exit"] = time_exit
    return body


def pairs(x: str, others: Iterable[str] = CATALOGUE) -> list[dict]:
    return [{"id": f"{kind[:3]}_{a}_{b}", kind: [a, b]} for y in others if y != x
            for kind in ("any_of", "all_of") for a, b in ((x, y), (y, x))]


ALONE = [{"id": t, "any_of": [t]} for t in CATALOGUE]


def state_of(now: datetime.datetime, on: Iterable[tuple[str, str | None]] = (), two: bool = True) -> pe.StrategyState:
    """The trade (a sold 23300 put expiring today, a sold 23700 call expiring 24 Nov or today) with the inputs of each
    trigger in ``on`` past its limit and every other one inside it."""
    on = frozenset(on)

    def leg(tid: str, kind: str) -> bool:
        return (tid, kind) in on

    def pick(tid: str, true: str, false: str) -> D:
        return D(true if (tid, None) in on else false)

    spot = D(23500)
    for tid, gap in (("T-01b", 65), ("T-01", 20)):
        spot = D(23300 + gap) if leg(tid, PUT) else D(23700 - gap) if leg(tid, CALL) else spot
    days = {PUT: TODAY, CALL: LATER if two else TODAY}
    strikes = {PUT: D(23300), CALL: D(23700)}
    ltp = {k: D(210) if leg("T-08", k) else D(2) if leg("T-09", k) else D(40) for k in days}
    if ("T-05", None) in on:
        ltp = {PUT: D(40), CALL: D(130)}
    pnl = next((D(v) for t, v in (("T-06", -6000), ("T-16", -4500), ("T-06b", -4200), ("T-07", 6000))
                if (t, None) in on), D(0))
    greeks = Greeks(delta=pick("T-04", "0.3", "0.01"), gamma=D(0), theta=pick("T-14t", "-0.1", "-9"),
                    vega=pick("T-14v", "20", "1"))
    lines = tuple(sl.StopInForce(k, True, D(f), None, None, None)
                  for k, f in ((sl.LINE_OF_TRIGGER["T-06"], 50), (sl.LINE_OF_TRIGGER["T-16"], 4)))
    return pe.StrategyState(
        stops=sl.StopsInForce(lines, None, None), expiry_kind="weekly", days_left=0, hhmm=f"{now:%H:%M}", spot=spot,
        shorts=tuple(pe.ShortLeg(strikes[k], D("0.45") if leg("T-03", k) else D("0.1"), ltp[k], k, days[k],
                                 expiry_kind="weekly" if days[k] == TODAY else "monthly") for k in days),
        open_legs=tuple(pe.OpenLeg(k, "SELL", strikes[k], 1, D(100), ltp[k], days[k], lot=65) for k in days),
        held=(pe.HeldLeg(greeks, "SELL", 1, lot=65),), underlying="NIFTY", pnl=pnl, max_profit=D(10000),
        max_loss=D(10000), stop_max_loss=D(10000), margin=D(100000), available_margin=pick("T-15", "10000", "900000"),
        premium_left=D(10000), adjustment_cost=pick("T-19", "20000", "100"), atm_iv=pick("T-11", "0.20", "0.15"),
        entry_atm_iv=D("0.15"), day_open=pick("T-13", "24000", "23500"), prev_close=D(23500),
        adjustments_used=2 if ("T-18", None) in on else 0, expiry_pnl_at_spot=pick("T-02", "-100", "100"),
        gamma=pe.GammaFigures(D(0), pick("T-14", "-5000", "-10")), entry_spot=spot + pick("T-12", "2500", "0"),
        entry_day=datetime.date(2026, 10, 27), vix=pick("T-11b", "15", "12"), vix_prev_close=D(12),
        vix_percentile=pick("T-11c", "90", "40"), adx=pick("T-20b", "30", "10"),
        watches=(level_watch.LevelWatch("above", spot + pick("T-20", "-10", "5000")),),
        prices_fresh=True, today=now.date(), expiry=TODAY, first_expiry=TODAY)


class Walk:
    """The worker's own chain: evaluate with the kept memory, the gate's readings, one gate step per check."""

    def __init__(self, body: dict, now: datetime.datetime, two: bool = True, entry_on=()) -> None:
        self.body, self.now, self.two, self.gate = body, now, two, alert_gate.initial_state()
        self.entry, self.memory, self.log = state_of(now, entry_on, two), {}, []

    def check(self, on=()) -> pe.Evaluation:
        ev = pe.evaluate(self.body, state_of(self.now, on, self.two), self.memory, self.entry, gap_until=GAP)
        self.memory, self.last = ev.memory, ev
        self.gate, events = alert_gate.step(
            self.gate, now=self.now, preset=PRESET,
            readings=gate_readings.readings(ev, stops=sl.plan_exit_rule_ids(self.body)))
        self.log += events
        self.now += MIN5
        return ev

    def opened(self) -> dict[str, datetime.datetime]:
        """The body rule's id -> its first alert, whichever leg's it is."""
        first: dict[str, datetime.datetime] = {}
        for e in self.log:
            if isinstance(e, alert_gate.Opened):
                first.setdefault(e.rule_id.partition(".x")[0], e.at)
        return first


def at(hhmm: str) -> datetime.datetime:
    return datetime.datetime.combine(TODAY, datetime.time.fromisoformat(hhmm), IST)


def repeated_ids(ev: pe.Evaluation) -> list[str]:
    asked = Counter([*(r.rule_id for r in ev.results), *ev.clear])
    return [i for i, n in asked.items() if n > 1]


def true_ids(ev: pe.Evaluation) -> set[str]:
    """The ids the GATE reads as past their line."""
    got = gate_readings.readings(ev, stops=frozenset())
    return {i for i, (spec, v) in got.items() if v is not None and alert_gate.level_of(spec, v) >= 0}


def legs_true(ids: set[str], rule_id: str) -> set[str]:
    return {i.partition(".x")[2] for i in ids if i.partition(".x")[0] == rule_id}


@pytest.mark.parametrize("two", [True, False], ids=["two_expiries", "one_expiry"])
def test_every_trigger_of_the_catalogue_really_comes_true_and_goes_false_here(two):
    body = body_of(ALONE, UNDATED)
    assert not true_ids(pe.evaluate(body, state_of(at("10:00"), (), two), gap_until=GAP))
    for tid, leg in SWITCHES:
        got = true_ids(pe.evaluate(body, state_of(at("10:00"), [(tid, leg)], two), gap_until=GAP))
        want = {PUT: ".x261103", CALL: ".x261124"}.get(leg, "") if two else ""
        assert tid + want in got, (tid, leg)
    got = true_ids(pe.evaluate(body, state_of(at("14:30"), (), two), gap_until=GAP))
    assert legs_true(got, EXIT) == {"261103" if two else ""}


#: triggers that need opposite inputs: a loss and a profit, a high and a low price, two sides equal and unequal
LOSS, PRICE = ("T-06", "T-06b", "T-16"), ("T-05", "T-08", "T-09")
NEVER_TOGETHER = {frozenset(p) for p in (*((t, "T-07") for t in LOSS), *itertools.combinations(PRICE, 2))}


def _checks():
    """No switch; for each bit of their numbers the switches with it and those without, so of any two each is on without
    the other; then everything that can be true together."""
    numbered = list(enumerate(SWITCHES))
    bits = [tuple(s for n, s in numbered if (n >> bit) & 1 == want)
            for bit in range(len(SWITCHES).bit_length()) for want in (0, 1)]
    together = [tuple(s for s in SWITCHES if s[0] not in out and (s[0] not in PRICE or s[0] == price))
                for out in (LOSS, ("T-07",)) for price in PRICE]
    return [(), *bits, *together]


#: (two expiries, time exit, the time)
CASES = [pytest.param(two, time_exit, first,
                      id=f"{'two' if two else 'one'}_{'dated' if time_exit is DATED else 'undated'}_{first}")
         for two, time_exit in ((True, UNDATED), (True, DATED), (False, UNDATED), (False, DATED))
         for first in ("others", EXIT)]


@pytest.mark.parametrize(("two", "time_exit", "first"), CASES)
def test_every_pair_of_triggers_answers_as_its_triggers_alone_and_no_two_questions_share_an_id(two, time_exit, first):
    rules = {r["id"]: r for i, x in enumerate(CATALOGUE) for r in pairs(x, CATALOGUE[i + 1:])}
    body, alone = body_of(rules.values(), time_exit), body_of(ALONE, time_exit)
    seen: set[str] = set()
    for on in _checks():
        state = state_of(at("14:30" if first == EXIT else "10:00"), on, two)
        ev, single = (pe.evaluate(b, state, gap_until=GAP) for b in (body, alone))
        assert not repeated_ids(ev) and not repeated_ids(single), on
        got, one = true_ids(ev), true_ids(single)
        for rule_id, rule in rules.items():
            a, b = rule.get("any_of") or rule["all_of"]
            both = [legs_true(one, m) for m in (a, b)]
            if "any_of" in rule:
                want = bool(both[0] or both[1])
            else:  # judged on one leg's own readings: a whole-trade trigger (the time exit too) goes with each leg
                legs = [s for m, s in zip((a, b), both, strict=True) if m in LEG]
                want = all(both) and (len(legs) < len(both) or bool(legs[0] & legs[1]))
            assert bool(legs_true(got, rule_id)) is want, (rule_id, on, sorted(one))
            seen |= {rule_id} if want else set()
    # every rule was seen true, but for those that cannot be here
    waiting = {f"any_{a}_{b}" for a, b in ((EXIT, UNREADABLE), (UNREADABLE, EXIT))} if first != EXIT else set()
    assert all("all_of" in rules[i] for i in rules.keys() - seen - waiting)
    unmet = {frozenset(rules[i]["all_of"]) for i in rules.keys() - seen if i not in waiting}
    timed = {frozenset((t, EXIT)) for t in CATALOGUE} if first != EXIT else set()
    assert unmet <= NEVER_TOGETHER | timed | {frozenset((t, UNREADABLE)) for t in CATALOGUE}


@pytest.mark.parametrize(("two", "time_exit", "first"), CASES)
@pytest.mark.parametrize("x", CATALOGUE)
def test_a_combined_rule_alerts_no_later_than_the_first_of_its_triggers_alone(x, two, time_exit, first):
    """Over a walk in which every trigger comes true and goes false again, ``x`` last: at the real gate."""
    rules = [r for r in pairs(x) if "any_of" in r]
    walk, single = (Walk(body_of(r, time_exit), at("14:17" if first == EXIT else "09:32"), two) for r in (rules, ALONE))
    order = sorted(SWITCHES, key=lambda s: s[0] == x)
    if first == EXIT:  # the time exit has come first; then ``x`` first
        order = [(), (), (), *reversed(order)]
    for s in [(), (), *order, (), ()]:
        for w in (walk, single):  # one candle each
            assert not repeated_ids(w.check([s] if s else []))
    if first != EXIT:
        for w in (walk, single):  # and the time exit last
            w.now = at("14:31")
            w.check()
    got, one = walk.opened(), single.opened()
    assert set(one) >= {t for t, _leg in SWITCHES}
    for r in rules:
        firsts = [one[m] for m in r["any_of"] if m in one]
        assert firsts and got[r["id"]] <= min(firsts), (r["id"], got.get(r["id"]), firsts)


@pytest.mark.parametrize("two", [True, False], ids=["two_expiries", "one_expiry"])
@pytest.mark.parametrize("order", [0, 1], ids=["trigger_first", "time_exit_first"])
@pytest.mark.parametrize("time_exit", [UNDATED, DATED], ids=["undated", "dated"])
@pytest.mark.parametrize(("tid", "leg"), SWITCHES, ids=str)
def test_with_the_time_exit_either_one_alerts_while_the_other_never_comes_true(tid, leg, time_exit, order, two):
    body = body_of([{"id": "MINE", "any_of": [tid, EXIT] if order == 0 else [EXIT, tid]}], time_exit)
    crossing = Walk(body, at("10:01"), two)
    for on in ([], [], [(tid, leg)], [(tid, leg)]):
        crossing.check(on)
    assert crossing.opened(), "the trigger came true"
    clock = Walk(body, at("14:21"), two)
    for _ in range(3):
        clock.check()
    assert clock.opened() == {"MINE": at("14:31")}, "the time exit came"


def test_m1_todays_sold_put_crosses_its_limit_beside_an_undated_time_exit():
    body = body_of([{"id": "MINE", "any_of": ["T-01", EXIT]}], UNDATED)
    walk = Walk(body, at("10:01"))
    for on in ([], [], [("T-01", PUT)], [("T-01", PUT)]):
        walk.check(on)
    assert [e.rule_id for e in walk.log] == ["MINE.x261103"]


def test_m2_a_dated_time_exit_comes_beside_a_whole_trade_trigger():
    body = body_of([{"id": "MINE", "any_of": [EXIT, "T-18"]}], DATED)
    walk = Walk(body, at("14:21"))
    for _ in range(3):
        walk.check()
    assert [(e.rule_id, e.at) for e in walk.log] == [("MINE", at("14:31"))]


@pytest.mark.parametrize("two", [True, False], ids=["two_expiries", "one_expiry"])
def test_a_rule_of_several_triggers_warns_again_after_any_false_close(two):
    """One value cannot stand for an OR, so a combined rule re-arms at a false close (ADR-237 (1)); a part of it asked
    alone does too, though its own number has not moved back by the re-arm band."""
    body = body_of([{"id": "MINE", "any_of": ["T-03", "T-07"]}], UNDATED)
    walk = Walk(body, at("10:01"), two)

    def put(delta: str) -> None:
        state = state_of(walk.now, (), two)
        shorts = (dataclasses.replace(state.shorts[0], abs_delta=D(delta)), state.shorts[1])
        ev = pe.evaluate(body, dataclasses.replace(state, shorts=shorts), walk.memory, walk.entry, gap_until=GAP)
        walk.memory = ev.memory
        walk.gate, events = alert_gate.step(walk.gate, now=walk.now, preset=PRESET, readings=gate_readings.readings(
            ev, stops=sl.plan_exit_rule_ids(body)))
        for e in events:
            walk.gate = alert_gate.dismiss(walk.gate, e.rule_id) if isinstance(e, alert_gate.Opened) else walk.gate
        walk.log += events
        walk.now += MIN5

    for delta in ["0.30"] * 2 + ["0.41"] * 2 + ["0.39"] * 8 + ["0.41"] * 2:
        put(delta)
    assert [type(e) for e in walk.log] == [alert_gate.Opened] * 2


@pytest.mark.parametrize("two", [True, False], ids=["two_expiries", "one_expiry"])
@pytest.mark.parametrize("kind", ["any_of", "all_of"])
def test_a_passed_time_exit_date_never_holds_a_combined_rule(two, kind):
    """ADR-351 beside ADR-360 (8): a time exit asked apart from the rule's other triggers is still a combined one."""
    passed = {"at": "14:30", "on": "2026-11-02"}
    body = body_of([{"id": "MINE", kind: ["T-18", EXIT]}], passed)
    ev = pe.evaluate(body, state_of(at("10:00"), [("T-18", None)], two), gap_until=GAP)
    mine = {i for i in true_ids(ev) if i.partition(".x")[0] == "MINE"}
    assert mine == ({"MINE"} if kind == "any_of" else set())
    flags = [r for r in ev.results if isinstance(r, pe.Flag) and r.rule_id == "MINE"]
    assert all(h.passed_on is None for r in flags for h in r.members)
