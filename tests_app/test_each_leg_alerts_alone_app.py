"""ADR-360 (8) in the app: the real worker step, the stored rows and every screen's words keep one sold leg's rule apart
from the other's. The worker chain has no database; the store tests use the real one and roll back."""
from __future__ import annotations

import dataclasses
import datetime
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.adjustment import alert_gate, exits_now
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import EntryFacts
from ofo.adjustment.gate_rows import GateRow, GateRows
from ofo.marketdata.spot_source import SpotAnswer
from ofo_app import adjustment_check as check
from ofo_app import background
from ofo_app import playbook_store as pb
from ofo_app.entry_facts_store import BasketFacts
from ofo_app.routes import plan_watch
from ofo_app.routes.adjustment import Tracked
from ofo_app.routes.adjustment_check import result_out, shown_results, watched_out
from ofo_app.routes.adjustment_opportunities import condition_text
from test_background_cycle import DEFAULTS, PREFS, Calls, _worker
from test_stage_of_sold_leg import CONFIG, MONTH, TODAY, _market, _position
from test_strategy_store import _user, _with_draft

from tests.adjustment.test_day_rules import _ic

PUT, CALL = ("SELL", "PE", 23300, TODAY), ("SELL", "CE", 23700, MONTH)
PUTS, CALLS = "T-01.x261103", "T-01.x261124"
SID = 100
START = datetime.datetime(2026, 11, 3, 10, 2, tzinfo=check.IST)


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


def _body() -> dict:
    body = _ic()
    body["triggers"]["T-01"] |= {"on": True, "cmp": "le", "weekly": ["0.3"] * 3,
                                 "monthly": ["1.5"] * len(body["stages"]["monthly"])}
    body["rules"], body["day_rules"], body["situations"] = [{"id": "T-01", "any_of": ["T-01"]}], [], []
    return body


class Bench:
    """The real ``Worker._evaluate_and_gate`` over a moving index, with no database behind it."""

    def __init__(self, *legs, rows: GateRows | None = None, memory: dict | None = None) -> None:
        self.now, self.position = [START], _position(*legs)
        facts = EntryFacts(D(23480), None, None, None, at=START)
        self.w = background.Watched("owner", SID, Tracked(self.position, D(0), None, adjustments_used=0), _body(), True,
                                    "owner", None, facts, resolved=None)
        self.worker = _worker(None, [self.w], self.now, Calls())
        self.worker._settings_safely(START)
        self.worker._gate_load[SID] = background.GateLoad(rows or GateRows((), 0), rule_memory=memory or {})

    async def see(self, spot: int) -> list:
        state = check.state_of(self.w.tracked, dataclasses.replace(
            _market(expiry_kinds={TODAY: "weekly", MONTH: "monthly"}), now=self.now[0],
            expiry_kind="weekly" if min(x.expiry for x in self.position.legs) == TODAY else "monthly"),
            SpotAnswer(D(spot), None, None), None, None, True, self.w.body, config=CONFIG, user_values=None,
            strategy_layer=None, entry_facts=self.w.entry_facts, resolved=None)
        self.worker._gate_events.clear()
        assert await self.worker._evaluate_and_gate(self.w, self.now[0], state, PREFS, (None, DEFAULTS))
        self.now[0] += datetime.timedelta(minutes=5)
        return [e for b in self.worker._gate_events.get(SID, ()) for e in b.events]

    async def walk(self, *path: int) -> list:
        return [(type(e).__name__, e.rule_id) for spot in path for e in await self.see(spot)]


DOWN = range(23480, 23180, -20)


@pytest.mark.parametrize("legs", [(PUT, CALL), (CALL, PUT)])
async def test_the_worker_warns_about_todays_put_while_the_later_call_is_true_from_the_start(legs):
    bench = Bench(*legs)
    assert await bench.walk(*DOWN) == [("Opened", PUTS)]
    held = {k: m["held_at_entry"] for k, m in bench.worker._gate_ctx[SID].evaluation.memory.items()}
    assert held == {PUTS: False, CALLS: True}


async def test_the_worker_restores_the_later_legs_dismissed_alert_as_that_legs_alone():
    row = GateRow(CALLS, START, D("1.5"), True, False, 7)
    bench = Bench(PUT, CALL, rows=GateRows((row,), 0))
    assert await bench.walk(*DOWN) == [("Opened", PUTS)]


async def test_the_leg_left_later_never_takes_up_the_plain_record_of_the_time_before():
    """Two adjustments later one leg is left: the rule's plain id still holds the gone put's dismissed alert."""
    plain = GateRow("T-01", START, D("0.3"), True, False, 7)
    memory = {0: {"T-01": (False, True)}, 1: {PUTS: (False, True), CALLS: (False, False)}}
    bench = Bench(CALL, rows=GateRows((plain,), 0), memory=memory)
    bench.w = dataclasses.replace(bench.w, tracked=dataclasses.replace(bench.w.tracked, adjustments_used=2))
    assert await bench.walk(*[23480] * 5) == [("Opened", CALLS)]


#: trigger -> (comparison, a limit the call is inside at 23600: 0.42 %, 100 points, delta about 0.4, price 10)
LEG_LIMITS = {"T-01": ("le", "1.5"), "T-01b": ("le", "350"), "T-03": ("ge", "0.25"), "T-09": ("le", "20")}
BEFORE = {0: {}, 1: {"%s.x261103": (False, True), "%s.x261124": (False, False)}}


def _one_leg_left(tid: str, basket_spot: int, memory: dict) -> Bench:
    """Two adjustments made, the later call alone is left; the second one was filled at ``basket_spot``."""
    bench = Bench(CALL, memory={n: {k % tid: v for k, v in m.items()} for n, m in memory.items()})
    cmp, limit = LEG_LIMITS[tid]
    body = _body()
    body["triggers"][tid] |= {"on": True, "cmp": cmp, "data": "ok", "monthly": [limit] * len(body["stages"]["monthly"])}
    body["triggers"][tid].pop("greyed", None)
    body["rules"] = [{"id": tid, "any_of": [tid]}]
    prices = {(x.type, x.strike, x.expiry, x.side): D(10) for x in bench.position.legs}
    bench.w = dataclasses.replace(bench.w, body=body, tracked=dataclasses.replace(bench.w.tracked, adjustments_used=2),
                                  basket_facts={2: BasketFacts(START, D(basket_spot), D("0.12"), prices)})
    return bench


@pytest.mark.parametrize("tid", list(LEG_LIMITS))
async def test_a_leg_left_alone_that_was_true_at_the_last_adjustment_is_already_true(tid):
    """ADR-360 (8), F-71: as on a trade that always had one expiry, only under the leg's own id."""
    for memory, rule_id in ((BEFORE, f"{tid}.x261124"), ({}, tid)):
        bench = _one_leg_left(tid, 23600, memory)
        assert await bench.walk(*[23600] * 4) == []
        assert bench.worker._gate_ctx[SID].evaluation.memory[rule_id]["held_at_entry"] is True


async def test_a_leg_left_alone_that_was_not_true_at_the_last_adjustment_warns():
    assert await _one_leg_left("T-01", 23000, BEFORE).walk(*[23600] * 4) == [("Opened", CALLS)]


async def test_the_trade_page_reads_the_same_starting_point_as_the_worker(monkeypatch):
    bench = _one_leg_left("T-01", 23600, BEFORE)

    async def answer(value):
        return value

    stored = bench.worker._gate_load[SID].rule_memory
    monkeypatch.setattr(pb, "rule_states", lambda *a: answer(stored))
    monkeypatch.setattr("ofo_app.adjustment_readers.entry_facts_in", lambda *a: answer(None))
    monkeypatch.setattr("ofo_app.entry_facts_store.read_basket", lambda *a: answer(bench.w.basket_facts[2]))
    market = dataclasses.replace(_market(expiry_kinds={MONTH: "monthly"}), expiry_kind="monthly")
    state = check.state_of(bench.w.tracked, market, SpotAnswer(D(23600), None, None),
                           None, None, True, bench.w.body, config=CONFIG, user_values=None, strategy_layer=None,
                           entry_facts=None, resolved=None)
    ev, _ = await check.evaluate_stored(None, "owner", SID, bench.w.body, state, None, bench.position,
                                        gap_until="09:30")
    assert [(type(r), r.rule_id) for r in ev.results] == [(pe.AlreadyTrue, CALLS)]


async def test_the_record_says_which_sold_leg_it_is_about():
    bench = Bench(PUT, CALL)
    (event,) = [e for spot in DOWN for e in await bench.see(spot)]
    f = background.record_fields(event)
    assert (f.trigger, f.stage) == ("T-01", "Last day")


async def test_each_leg_has_its_own_stored_alert_memory_and_count(db):
    user = _user()
    _, stored = await _with_draft(db, user)
    sid = stored.id
    ids = {}
    for rid, value in ((CALLS, "0.9"), (PUTS, "0.2"), ("T-11", "3")):
        rec = await pb.open_suggestion(db, user, sid, rid, trigger_id=rid[:4], stage="Early", value=D(value),
                                       threshold=D("1"))
        ids[rid] = rec.id
        await pb.put_rule_state(db, user, sid, rid, held_at_entry=rid == CALLS, seen_clear=rid == PUTS)
    await pb.dismiss(db, user, ids[CALLS])
    assert {r.rule_id for r in await pb.open_suggestions(db, user, sid)} == {PUTS, "T-11"}
    assert set(await pb.dismissed_holding(db, user, sid)) == {CALLS}
    today = (await pb.open_suggestions(db, user, sid))[0].shown_at.astimezone(check.IST).date()
    rows = await pb.gate_rows(db, user, sid, today, stops=frozenset())
    assert {r.rule_id: (r.open, r.dismissed) for r in rows.last} == {
        CALLS: (False, True), PUTS: (True, False), "T-11": (True, False)}
    assert (rows.opened_today, rows.legs) == (1, ((TODAY, 1), (MONTH, 1)))
    assert await pb.rule_state(db, user, sid) == {
        CALLS: (True, False), PUTS: (False, True), "T-11": (False, False)}
    _, clear = await pb.popup_facts(db, user, [sid])
    assert clear == {(sid, CALLS): False, (sid, PUTS): True, (sid, "T-11"): False}


async def test_the_longest_user_rule_id_is_stored_for_a_leg(db):
    user = _user()
    _, stored = await _with_draft(db, user)
    body = _body()
    body["rules"] = [{"id": "r" * 40, "any_of": ["T-01"]}]
    state = check.state_of(Tracked(_position(PUT, CALL), D(0), None), _market(), SpotAnswer(D(23310), None, None), None,
                           None, True, body, config=CONFIG, user_values=None, strategy_layer=None, entry_facts=None,
                           resolved=None)
    ev = pe.evaluate(body, state, gap_until="09:30")
    assert len(ev.memory) == len(state.shorts)  # one for each sold leg
    for rid in ev.memory:
        await pb.put_rule_state(db, user, stored.id, rid, held_at_entry=False, seen_clear=False)
        await pb.open_suggestion(db, user, stored.id, rid, trigger_id="T-01", stage=None, value=D(1), threshold=D(1))
        await pb.record_held(db, user, stored.id, rid, trigger_id="T-01", stage=None, value=D(1), threshold=D(1),
                             reason="daily_limit")
    assert {r.rule_id for r in await pb.open_suggestions(db, user, stored.id)} == set(ev.memory)


def test_a_users_rule_never_takes_a_legs_id():
    body = _body()
    pb.check_body(body, "ic")
    body["rules"][0]["id"] = PUTS
    with pytest.raises(pb.PlaybookStoreError):
        pb.check_body(body, "ic")


# ---- the words -------------------------------------------------------------------------------------------------------
SAYS = {PUTS: "(sold leg expiring 03 Nov 2026)", CALLS: "(sold leg expiring 24 Nov 2026)", "T-01": None}


def _evaluated(spot: int) -> pe.Evaluation:
    state = check.state_of(Tracked(_position(PUT, CALL), D(0), None),
                           _market(expiry_kinds={TODAY: "weekly", MONTH: "monthly"}), SpotAnswer(D(spot), None, None),
                           None, None, True, _body(), config=CONFIG, user_values=None, strategy_layer=None,
                           entry_facts=None, resolved=None)
    return pe.evaluate(_body(), state, gap_until="09:30")


def _says(text: object, rule_id: str) -> None:
    said = SAYS[rule_id]
    assert rule_id not in str(text) or rule_id == "T-01"
    assert ("sold leg expiring" not in str(text)) if said is None else str(text).endswith(said), text


@pytest.mark.parametrize("rule_id", list(SAYS))
def test_every_line_of_the_check_says_which_sold_leg(rule_id):
    hit = pe.Hit("T-01", D("0.2"), D("0.3"), "le", True, None, "PE")
    for r in (pe.Flag(rule_id, "T-01", "Early", D("0.2"), D("0.3"), "le", (hit,)),
              pe.AlreadyTrue(rule_id, "T-01", D("0.2"), D("0.3"), cmp="le"),
              pe.NotChecked(rule_id, "T-01", f"{pe.P}missing_spot")):
        _says(result_out(r, None, body=_body())["condition"], rule_id)


def test_the_watched_lines_name_each_leg():
    ev = _evaluated(23340)  # the put is 0.17 % away (fired); the call is 1.54 % away: watched, not met
    lines = watched_out(ev, ev.results, _body(), None)
    assert [x["rule_id"] for x in lines] == [CALLS]
    _says(lines[0]["conditions"][0], CALLS)


@pytest.mark.parametrize("rule_id", list(SAYS))
def test_the_alert_list_the_history_and_the_plan_rows_name_the_leg(rule_id):
    rec = pb.Suggestion(1, 2, rule_id, "T-01", "Early", D("0.2"), D("0.3"), START, "open", None,
                        [{"cmp": "le", "label": "Spot near a short", "unit": "%"}])
    _says(condition_text(rec), rule_id)
    _says(plan_watch._rule_label(SimpleNamespace(body=_body()), "T-01", False, rule_id), rule_id)


@pytest.mark.parametrize("rule_id", ["T-01", "T-01.x261103"])
def test_an_unanswered_alert_kept_under_another_id_of_the_rule_stays_on_the_trade_page(rule_id):
    """From before the trade had two expiries, or of the sold leg that is gone: Active lists it, so the page does."""
    rec = pb.Suggestion(1, 2, rule_id, "T-01", "Early", D("0.2"), D("0.3"), START, "open", None,
                        [{"cmp": "le", "label": "Spot near a short", "unit": "%"}])
    legs = (PUT, CALL) if rule_id == "T-01" else (CALL,)
    state = check.state_of(Tracked(_position(*legs), D(0), None), _market(), SpotAnswer(D(23500), None, None), None,
                           None, True, _body(), config=CONFIG, user_values=None, strategy_layer=None, entry_facts=None,
                           resolved=None)
    ev = pe.evaluate(_body(), state, gap_until="09:30", legs_apart=True)
    assert [r.rule_id for r in shown_results(ev, [rec]) if isinstance(r, pe.Flag)] == [rule_id]
    other = dataclasses.replace(rec, rule_id="T-99")  # a rule the plan no longer asks at all: as before, not shown
    assert not [r for r in shown_results(ev, [other]) if isinstance(r, pe.Flag)]


def test_an_old_alert_of_a_rule_with_a_long_name_stays_on_the_trade_page():
    body, long_id = _body(), "my-own-rule-with-a-name-of-forty-letters"
    body["rules"] = [{"id": long_id, "any_of": ["T-01"]}]
    rec = pb.Suggestion(1, 2, long_id, "T-01", "Early", D("0.2"), D("0.3"), START, "open", None,
                        [{"cmp": "le", "label": "Spot near a short", "unit": "%"}])
    state = check.state_of(Tracked(_position(PUT, CALL), D(0), None), _market(), SpotAnswer(D(23500), None, None), None,
                           None, True, body, config=CONFIG, user_values=None, strategy_layer=None, entry_facts=None,
                           resolved=None)
    ev = pe.evaluate(body, state, gap_until="09:30")
    assert long_id in [r.rule_id for r in shown_results(ev, [rec])]


def test_a_legs_day_rule_reads_as_the_day_rule():
    plain, leg = "day.expiry.1430.5", "day.expiry.1430.5.x261124"
    assert check.day_rule_words(leg) == check.day_rule_words(plain) != check.DAY_RULE_GENERIC_TEXT
    assert check.rule_id_words(leg) == check.rule_id_words(plain) and check.quiet_key(leg) == check.quiet_key(plain)
    assert check.neutral_rule_words(_ic(), leg, plain) == check.neutral_rule_words(_ic(), plain, plain)
    assert pe.day_rule_action(_ic(), leg) == pe.day_rule_action(_ic(), plain) == pe.DAY_ACTION_PREPARE_EXIT


def test_an_exit_of_one_leg_counts_as_an_exit_that_can_run():
    """A plan whose only checkable exit is the time exit, kept for one leg's expiry day, is not shown as paused."""
    worker = _worker(None, [], [START], Calls())
    w = SimpleNamespace(strategy_id=SID, body=_body())
    spec = alert_gate.RuleSpec("T-10b.x261103", "bool", ())
    worker.status[SID] = background.MonitoringStatus.ACTIVE
    hit = pe.Hit("T-10b", "14:00", "14:30", "ge", False)
    value = pe.RuleValue("T-10b.x261103", "T-10b", hit.value, hit.threshold, "ge", False, 1, hits=(hit,))
    ev = pe.Evaluation(None, None, (), {}, (), None, values=(value,))
    worker._note_rules(w, SimpleNamespace(days_left=None, waiting_settlement=False), {"T-10b.x261103": (spec, False)},
                       exits_now.exits_now(w.body, ev, TODAY))
    assert worker.status[SID] is background.MonitoringStatus.ACTIVE
