"""ADR-360 (8): each sold leg is watched and warned about alone. The check at gate level: the alerts of one leg of a
two-expiry trade, over a moving index, are EXACTLY the alerts of a trade holding only that leg, whatever the other leg
did (true at the start, alert open, alert dismissed, alert limit used, no price). Pure: no DB, no clock read."""
from __future__ import annotations

import dataclasses
import datetime
import itertools
from decimal import Decimal as D

import pytest
from ofo.adjustment import alert_gate, gate_readings
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import ExpiryMode
from ofo.adjustment.gate_rows import GateRow, GateRows
from ofo.adjustment.stop_lines import plan_exit_rule_ids
from ofo.timeutil import IST

from tests.adjustment.test_day_rules import GAP, _ic

TODAY = datetime.date(2026, 11, 3)
LATER = datetime.date(2026, 11, 24)
OPEN = datetime.datetime(2026, 11, 3, 9, 32, tzinfo=IST)
MIN5 = datetime.timedelta(minutes=5)
DAILY_CAP, STORED_ID_MAX = alert_gate.WEEKLY.daily_cap, 40
TRIGGERS = ("T-01", "T-01b", "T-03", "T-08", "T-09")
#: trigger -> (cmp, the weekly numbers per stage, the monthly numbers: the wider ones, so the later leg is often inside)
LIMITS = {"T-01": ("le", "0.3", "1.5"), "T-01b": ("le", "70", "350"), "T-03": ("ge", "0.40", "0.25"),
          "T-08": ("ge", "2", "1.2"), "T-09": ("le", "3", "20")}


@dataclasses.dataclass(frozen=True)
class Leg:
    kind: str
    strike: int
    expiry: datetime.date

    def _in(self, spot: int) -> int:
        return spot - self.strike if self.kind == "CE" else self.strike - spot

    def short(self, spot: int) -> pe.ShortLeg:
        delta = min(max(D("0.5") + D(self._in(spot)) / 250, D(0)), D(1))
        return pe.ShortLeg(D(self.strike), delta, self.ltp(spot), self.kind, self.expiry,
                           expiry_kind="weekly" if self.expiry == TODAY else "monthly")

    def ltp(self, spot: int) -> D:
        return max(D(60) + D(self._in(spot)) * D("0.6"), D(1))

    def open(self, spot: int) -> pe.OpenLeg:
        return pe.OpenLeg(self.kind, "SELL", D(self.strike), 1, D(25), self.ltp(spot), self.expiry)


def body_of(*tids: str, close_at: str | None = None) -> dict:
    body = _ic()
    for tid in tids:
        cmp, weekly, monthly = LIMITS[tid]
        body["triggers"][tid] |= {"on": True, "cmp": cmp, "data": "ok",
                                  "weekly": [weekly] * len(body["stages"]["weekly"]),
                                  "monthly": [monthly] * len(body["stages"]["monthly"])}
        body["triggers"][tid].pop("greyed", None)
    body["rules"] = [{"id": t, "any_of": [t]} for t in tids]
    body["tightened"] = []
    body["situations"] = []
    body["day_rules"] = [] if close_at is None else [
        {"on": True, "when": "expiry", "at": close_at, "action": 5, "close_if_short_within_pct": "0.3"}]
    return body


def state_of(legs: tuple[Leg, ...], spot: int, now: datetime.datetime, **kw) -> pe.StrategyState:
    first = min(x.expiry for x in legs)
    return pe.StrategyState(stops=None, expiry_kind="weekly" if first == TODAY else "monthly",
                            days_left=(first - now.date()).days, hhmm=f"{now:%H:%M}", spot=D(spot),
                            shorts=tuple(x.short(spot) for x in legs), open_legs=tuple(x.open(spot) for x in legs),
                            lot_size=65, prices_fresh=True, today=now.date(), expiry=first, first_expiry=first, **kw)


class Watcher:
    """The worker's own chain: evaluate with the kept memory, the gate's readings, one gate step per check."""

    def __init__(self, body: dict, legs: tuple[Leg, ...], start: int, now: datetime.datetime = OPEN) -> None:
        self.body, self.legs, self.now, self.gate = body, legs, now, alert_gate.initial_state()
        self.entry, self.memory, self.log = state_of(legs, start, now), {}, []
        self.last = None

    def check(self, spot: int, **kw) -> list:
        state = dataclasses.replace(state_of(self.legs, spot, self.now), **kw)
        self.last = pe.evaluate(self.body, state, self.memory, self.entry, gap_until=GAP)
        self.memory = self.last.memory
        self.gate, events = alert_gate.step(
            self.gate, now=self.now, preset=alert_gate.WEEKLY,
            readings=gate_readings.readings(self.last, stops=plan_exit_rule_ids(self.body)))
        self.log.extend(events)
        self.now += MIN5
        return events

    def walk(self, path, then=None) -> Watcher:
        for spot in path:
            for e in self.check(spot):
                if then is not None:
                    then(self, e)
        return self

    def of(self, leg: Leg) -> list[tuple]:
        """The events of one leg, without the rule id's own leg part."""
        return [_plain(e) for e in self.log if _names(e, leg)]


def _names(e, leg: Leg) -> bool:
    return e.rule_id.endswith(f".x{leg.expiry:%y%m%d}")


def _plain(e) -> tuple:
    rule = e.rule_id.partition(".x")[0]
    return (type(e).__name__, rule, *(getattr(e, f.name) for f in dataclasses.fields(e)
                                      if f.name not in ("rule_id", "sample")))


def alone(body: dict, leg: Leg, path, now=OPEN) -> list[tuple]:
    return [_plain(e) for e in Watcher(body, (leg,), path[0], now).walk(path).log]


DOWN_UP = [*range(23480, 23180, -20), *range(23200, 23820, 20), *range(23800, 23460, -20)]
UP_DOWN = [*range(23480, 23820, 20), *range(23800, 23180, -20), *range(23200, 23500, 20)]
PAIRS = list(itertools.product(("PE", "CE"), repeat=2))


def pair_of(kinds, low_today: bool, swapped: bool) -> tuple[Leg, ...]:
    low = Leg(kinds[0], 23300, TODAY if low_today else LATER)
    high = Leg(kinds[1], 23700, LATER if low_today else TODAY)
    return (high, low) if swapped else (low, high)


@pytest.mark.parametrize("path", [DOWN_UP, UP_DOWN], ids=["down_first", "up_first"])
@pytest.mark.parametrize("swapped", [False, True], ids=["low_high", "high_low"])
@pytest.mark.parametrize("low_today", [True, False], ids=["low_today", "high_today"])
@pytest.mark.parametrize("kinds", PAIRS, ids="/".join)
@pytest.mark.parametrize("tid", [*TRIGGERS, "close"])
def test_each_legs_alerts_are_those_of_a_trade_with_only_that_leg(tid, kinds, low_today, swapped, path):
    body = body_of(close_at="09:40") if tid == "close" else body_of(tid)
    legs = pair_of(kinds, low_today, swapped)
    seen = Watcher(body, legs, path[0]).walk(path)
    for leg in legs:
        assert seen.of(leg) == alone(body, leg, path), leg
    assert len(seen.log) == sum(len(seen.of(x)) for x in legs)  # no alert that names no leg
    assert any(e[0] == "Opened" for x in legs for e in seen.of(x))


PUT, CALL = Leg("PE", 23300, TODAY), Leg("CE", 23700, LATER)


@pytest.mark.parametrize("legs", [(PUT, CALL), (CALL, PUT)])
@pytest.mark.parametrize("tid", ["T-01", "T-01b", "T-03"])
def test_the_reported_case_todays_put_warns_while_the_later_call_is_true_from_the_start(tid, legs):
    start = 23640 if tid == "T-03" else 23480  # the call is inside its own (wider) limit here, the put is not
    path = list(range(start, 23180, -20))
    seen = Watcher(body_of(tid), legs, start)
    seen.check(start)
    held = [r for r in seen.last.results if isinstance(r, pe.AlreadyTrue)]
    assert len(held) == 1 and held[0].rule_id == f"{tid}.x261124"  # the later leg alone
    seen.walk(path[1:])
    opened = [e for e in seen.log if isinstance(e, alert_gate.Opened)]
    assert [e.rule_id for e in opened] == [f"{tid}.x261103"]
    # the first close inside the put's own limit: 23360 (60 points, 0.2568 %) and 23320 (delta 0.42)
    assert round(opened[0].value, 4) == {"T-01": D("0.2568"), "T-01b": D(60), "T-03": D("0.42")}[tid]
    assert seen.of(PUT) == alone(body_of(tid), PUT, path)


def _on_open(rule_leg: Leg, act):
    def then(w: Watcher, e) -> None:
        if isinstance(e, alert_gate.Opened) and _names(e, rule_leg):
            w.gate = act(w.gate, e.rule_id)
    return then


@pytest.mark.parametrize("act", [lambda g, r: g, alert_gate.dismiss, alert_gate.answered],
                         ids=["open", "dismissed", "answered"])
@pytest.mark.parametrize("tid", TRIGGERS)
@pytest.mark.parametrize("kinds", PAIRS, ids="/".join)
def test_the_later_legs_alert_first_never_quietens_todays(tid, act, kinds):
    today, later = Leg(kinds[0], 23300, TODAY), Leg(kinds[1], 23700, LATER)
    # start where the later leg is outside its own limit, so ITS alert opens first
    start = {"T-09": 23600}.get(tid, 23300) if kinds[1] == "CE" else {"T-09": 23800}.get(tid, 24100)
    path = [start] * 2 + [23700] * 4 + list(range(23680, 23180, -20))
    seen = Watcher(body_of(tid), (later, today), start).walk(path, _on_open(later, act))
    assert seen.of(today) == alone(body_of(tid), today, path)


def test_the_alert_limit_of_a_day_is_counted_for_each_leg_alone():
    body = body_of("T-01", "T-01b", "T-03", "T-08")
    later = Leg("CE", 23700, LATER)
    path = [23300] * 2 + [23680] * 4 + list(range(23660, 23180, -20))
    seen = Watcher(body, (PUT, later), 23300)
    seen.walk(path)
    assert sum(1 for e in seen.of(later) if e[0] == "Opened") == DAILY_CAP  # the later leg used up a whole day's count
    assert seen.of(PUT) == alone(body, PUT, path)
    assert not [e for e in seen.log if isinstance(e, alert_gate.Held)]


def test_a_whole_trade_alert_is_counted_as_with_one_expiry():
    """The day's count a whole-trade rule meets is the fuller leg's, never both added up."""
    state = alert_gate.initial_state()
    rows = GateRows((), 1, legs=((TODAY, 2), (LATER, 2)))
    state = alert_gate.restore(rows, TODAY, {})
    spec = alert_gate.RuleSpec("T-11", "ge", (D(1),))
    now = datetime.datetime(2026, 11, 3, 10, 1, tzinfo=IST)
    state, _ = alert_gate.step(state, now=now, preset=alert_gate.WEEKLY, readings={"T-11": (spec, D(2))})
    state, events = alert_gate.step(state, now=now + MIN5, preset=alert_gate.WEEKLY, readings={})
    assert [type(e) for e in events] == [alert_gate.Opened]
    spec = alert_gate.RuleSpec("T-04", "ge", (D(1),))
    state, _ = alert_gate.step(state, now=now + MIN5, preset=alert_gate.WEEKLY, readings={"T-04": (spec, D(2))})
    state, events = alert_gate.step(state, now=now + 2 * MIN5, preset=alert_gate.WEEKLY, readings={})
    assert [type(e) for e in events] == [alert_gate.Held]  # 2 whole-trade + 2 of a leg = the limit of 4


@pytest.mark.parametrize("missing", ["ltp", "abs_delta", "kind"])
@pytest.mark.parametrize("tid", ["T-03", "T-08", "T-09"])
def test_a_later_leg_that_cannot_be_read_never_quietens_todays(tid, missing):
    body = body_of(tid)
    path = list(range(23600, 23180, -20))
    seen = Watcher(body, (PUT, CALL), path[0])
    for spot in path:
        state = state_of((PUT, CALL), spot, seen.now)
        put, call = state.shorts
        call = dataclasses.replace(call, **({"expiry_kind": ""} if missing == "kind" else {missing: None}))
        legs = state.open_legs if missing != "ltp" else (state.open_legs[0],
                                                          dataclasses.replace(state.open_legs[1], ltp=None))
        seen.check(spot, shorts=(put, call), open_legs=legs)
    assert seen.of(PUT) == alone(body, PUT, path)


@pytest.mark.parametrize("tid", TRIGGERS)
def test_a_restart_keeps_each_legs_own_record(tid):
    """The later leg's dismissed record is restored as the later leg's: today's leg opens as if alone."""
    seen = Watcher(body_of(tid), (PUT, CALL), 23480)
    seen.gate = alert_gate.restore(GateRows((GateRow(f"{tid}.x261124", OPEN, D("0.1"), True, False, 7),), 0), TODAY, {})
    path = list(range(23480, 23180, -20))
    seen.walk(path)
    assert seen.of(PUT) == alone(body_of(tid), PUT, path)


def test_the_close_rule_warns_again_on_the_later_legs_own_expiry_day():
    body = body_of(close_at="14:30")
    first, second = Leg("PE", 23300, TODAY), Leg("CE", 23700, LATER)
    day1 = datetime.datetime(2026, 11, 3, 14, 27, tzinfo=IST)
    seen = Watcher(body, (first, second), 23500, day1)
    seen.walk([23320] * 4, lambda w, e: setattr(w, "gate", alert_gate.dismiss(w.gate, e.rule_id)))
    assert [e.rule_id for e in seen.log] == ["day.expiry.1430.5.x261103"]
    seen.legs, seen.now, seen.log = (second,), datetime.datetime(2026, 11, 24, 14, 31, tzinfo=IST), []
    seen.walk([23690] * 3)
    assert [(type(e).__name__, e.rule_id) for e in seen.log] == [("Opened", "day.expiry.1430.5.x261124")]


def test_the_time_exit_warns_again_on_the_later_legs_own_expiry_day():
    body = body_of()
    body["triggers"]["T-10b"] |= {"on": True, "weekly": ["14:30"] * 3,
                                  "monthly": ["14:30"] * len(body["stages"]["monthly"])}
    body["rules"] = [{"id": "T-10b", "any_of": ["T-10b"]}]
    body["guards"].pop("time_exit", None)
    seen = Watcher(body, (PUT, CALL), 23500, datetime.datetime(2026, 11, 3, 14, 31, tzinfo=IST))
    seen.walk([23500] * 2, lambda w, e: setattr(w, "gate", alert_gate.dismiss(w.gate, e.rule_id)))
    assert [e.rule_id for e in seen.log] == ["T-10b.x261103"]
    seen.legs, seen.now, seen.log = (CALL,), datetime.datetime(2026, 11, 24, 14, 31, tzinfo=IST), []
    seen.walk([23500])  # at once: a plan exit waits for no candle, on both days
    assert [(type(e).__name__, e.rule_id) for e in seen.log] == [("Opened", "T-10b.x261124")]


def test_the_leg_left_after_the_first_expiry_keeps_its_own_memory_and_record():
    """Its dismissed alert does not come back under another name the day after, and stays the later leg's."""
    path = [23300] * 2 + [23600] * 4
    seen = Watcher(body_of("T-01"), (PUT, CALL), 23300).walk(path, _on_open(CALL, alert_gate.dismiss))
    assert [e[0] for e in seen.of(CALL)] == ["Opened"]
    seen.legs, seen.now, seen.log = (CALL,), datetime.datetime(2026, 11, 4, 10, 2, tzinfo=IST), []
    seen.walk([23600] * 4)
    assert not seen.log and "T-01" not in seen.memory


def test_a_trade_that_once_had_two_expiries_never_reuses_a_whole_rule_record():
    state = state_of((CALL,), 23600, OPEN)
    ev = pe.evaluate(body_of("T-01"), state, {}, None, gap_until=GAP, legs_apart=True)
    assert [v.rule_id for v in ev.values] == ["T-01.x261124"]


def test_an_open_alert_of_a_leg_that_is_gone_says_no_longer_true():
    path = [23480] * 2 + [23320] * 3
    seen = Watcher(body_of("T-01"), (PUT, Leg("CE", 24500, LATER)), 23480).walk(path)
    assert [e.rule_id for e in seen.log] == ["T-01.x261103"]
    seen.legs, seen.now, seen.log = (Leg("CE", 24500, LATER),), datetime.datetime(2026, 11, 4, 10, 2, tzinfo=IST), []
    seen.walk([23320] * 3)
    assert [(type(e).__name__, e.rule_id) for e in seen.log] == [("Lapsed", "T-01.x261103")]


LONG_ID = "my-own-rule-with-a-name-of-forty-letters"


@pytest.mark.parametrize("rule_id", ["MINE", LONG_ID])
def test_an_old_open_alert_of_any_rule_name_says_no_longer_true(rule_id):
    """The record is from before the trade had two expiries; a long name stands shortened in the legs' ids."""
    body = body_of("T-01")
    body["rules"] = [{"id": rule_id, "any_of": ["T-01"]}]
    far = Leg("CE", 24500, LATER)
    seen = Watcher(body, (PUT, far), 23480)
    seen.gate = alert_gate.restore(GateRows((GateRow(rule_id, OPEN, D("0.3"), False, True, 7),), 0), TODAY, {})
    seen.walk([23480] * 3)
    assert [(type(e).__name__, e.rule_id) for e in seen.log] == [("Lapsed", rule_id)]


def _at(minute: int, day: int = 3) -> datetime.datetime:
    return datetime.datetime(2026, 11, day, 9, minute, tzinfo=IST)


@pytest.mark.parametrize("left", [(CALL,), (Leg("CE", 24500, LATER),), ()], ids=["true_at_start", "clear", "none"])
@pytest.mark.parametrize("checks", [(43, 46), (46,)], ids=["closed_in_the_candle", "first_check_after_it"])
@pytest.mark.parametrize("rule_id", ["T-01", LONG_ID])
def test_a_crossing_of_a_leg_closed_before_the_candle_ends_raises_nothing(rule_id, checks, left):
    body = body_of("T-01")
    body["rules"] = [{"id": rule_id, "any_of": ["T-01"]}]
    seen = Watcher(body, (PUT, *(left or (CALL,))), 23480, _at(36))
    seen.check(23480)
    seen.check(23320)  # 09:41: the put is inside its limit
    seen.legs = left
    for minute in checks:
        seen.now = _at(minute)
        if left:
            seen.check(23320)
        else:  # only bought legs are left
            state = dataclasses.replace(state_of((CALL,), 23320, seen.now), shorts=(), open_legs=())
            ev = pe.evaluate(body, state, seen.memory, seen.entry, gap_until=GAP)
            seen.gate, events = alert_gate.step(seen.gate, now=seen.now, preset=alert_gate.WEEKLY,
                                                readings=gate_readings.readings(ev, stops=frozenset()))
            seen.log.extend(events)
    assert not seen.log


@pytest.mark.parametrize("unread", ["spot", "all"])
def test_a_crossing_of_a_leg_still_held_is_kept_when_a_later_check_cannot_read_it(unread):
    """Not read is not "no longer asked": the candle's close still warns (T-01 and the expiry-day close rule)."""
    body = body_of("T-01", close_at="09:40")
    seen = Watcher(body, (PUT, CALL), 23480, _at(36))
    seen.check(23480)
    seen.check(23320)
    now = _at(46)
    state = dataclasses.replace(state_of((PUT, CALL), 23320, now),
                                **({"spot": None} if unread == "spot" else {"prices_fresh": False}))
    ev = pe.evaluate(body, state, seen.memory, seen.entry, gap_until=GAP)
    _, seen.log = alert_gate.step(seen.gate, now=now, preset=alert_gate.WEEKLY,
                                  readings=gate_readings.readings(ev, stops=plan_exit_rule_ids(body)))
    assert {e.rule_id for e in seen.log} == {"T-01.x261103", "day.expiry.0940.5.x261103"}
    assert all(isinstance(e, alert_gate.Opened) for e in seen.log)


def test_an_alert_from_before_the_trade_had_two_expiries_never_quietens_a_leg():
    body, path = body_of("T-01"), [23480] * 2 + [23320] * 3
    seen = Watcher(body, (PUT, CALL), 23480)
    seen.gate = alert_gate.restore(GateRows((GateRow("T-01", OPEN, D("0.3"), False, True, 7),), 0), TODAY, {})
    seen.walk(path)
    assert seen.of(PUT) == alone(body, PUT, path)


def _one(body: dict, legs, spot: int, **kw) -> pe.Evaluation:
    return pe.evaluate(body, dataclasses.replace(state_of(legs, spot, OPEN), **kw), gap_until=GAP)


def test_a_rule_with_any_of_a_legs_trigger_and_a_whole_trade_trigger_is_asked_once_for_each():
    body = body_of("T-01")
    body["rules"] = [{"id": "MINE", "any_of": ["T-01", "T-07"]}]
    body["triggers"]["T-07"]["on"] = True
    ev = _one(body, (PUT, CALL), 23320, pnl=D(99), max_profit=D(100))
    flags = {r.rule_id: r.trigger_id for r in ev.results if isinstance(r, pe.Flag)}
    assert flags == {"MINE.x261103": "T-01", "MINE": "T-07"}  # the target warns once, not once a leg


def test_a_rule_that_needs_all_is_judged_on_one_legs_own_readings():
    body = body_of("T-01b", "T-03")
    body["rules"] = [{"id": "MINE", "all_of": ["T-01b", "T-03"]}]
    ev = _one(body, (PUT, CALL), 23320)  # the put is both near and high; the call is neither
    assert [r.rule_id for r in ev.results if isinstance(r, pe.Flag)] == ["MINE.x261103"]
    assert "MINE.x261124" in ev.clear


@pytest.mark.parametrize("tid", [*TRIGGERS, "close"])
def test_one_expiry_and_the_whole_trade_setting_keep_the_plain_rule(tid):
    body = body_of(close_at="09:30") if tid == "close" else body_of(tid)
    same = (PUT, dataclasses.replace(CALL, expiry=TODAY))
    ids = {r.rule_id for r in _one(body, same, 23320).results} | set(_one(body, same, 23320).memory)
    assert ids == {"day.expiry.0930.5" if tid == "close" else tid}
    whole = _one(body, (PUT, CALL), 23320, expiry_mode=ExpiryMode.FIRST_EXPIRY)
    assert not [i for i in (*whole.memory, *(v.rule_id for v in whole.values)) if ".x" in i]


@pytest.mark.parametrize("length", [1, 32, 33, 40])
def test_a_users_own_long_rule_id_stays_inside_the_stored_length(length):
    body = body_of("T-01")
    body["rules"] = [{"id": "r" * length, "any_of": ["T-01"]}, {"id": "r" * (length - 1) + "z", "any_of": ["T-01b"]}]
    ids = {r.rule_id for r in _one(body, (PUT, CALL), 23320).results} | set(_one(body, (PUT, CALL), 23320).memory)
    assert len(ids) == len(body["rules"]) * 2 and all(len(i) <= STORED_ID_MAX for i in ids)
    exits = {**body, "rules": [{"id": "r" * length, "any_of": ["T-01", "T-07"]}]}
    got = gate_readings.readings(_one(exits, (PUT, CALL), 23320), stops=plan_exit_rule_ids(exits))
    assert all(spec.plan_exit for spec, _ in got.values())  # a plan exit under the user's id stays one, for each leg
