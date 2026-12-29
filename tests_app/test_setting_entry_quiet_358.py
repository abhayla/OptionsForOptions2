"""ADR-358, ADR-326 (5), ADR-330 (47): the quiet minutes after entry are each user's own setting. The default is the 5
minutes of before; a loss stop never waits longer for it. Real routes and the real preference store (rolled back)."""
from __future__ import annotations

import asyncio
import collections
import datetime as dt
from decimal import Decimal
from http import HTTPStatus
from types import SimpleNamespace

import pytest
from ofo.adjustment import alert_gate
from ofo.adjustment import stop_lines as sl
from ofo_app import background, held_entry_store, playbook_store
from ofo_app import user_preferences_store as store
from ofo_app.routes import adjustment_opportunities as route
from test_popup_quiet_d67 import ENTRY, _records, _row
from test_strategy_store import _client
from test_strategy_tracking import _setup
from test_user_preferences import PREFS, db  # noqa: F401

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.entry_quiet_minutes"
D = Decimal


async def _due(db, monkeypatch, value: str | None, minute: int,  # noqa: F811
               second: tuple[str, str] = ("T-06", "T-06")) -> dict[int, bool]:
    """popup_due of a gamma record and a loss stop record, ``minute`` minutes after entry, from the real route."""
    app, *_ = await _setup(db)
    rows = [_row((166, 1, "R-gamma", "T-02"), ("2.95", "2.00"), ENTRY + dt.timedelta(minutes=1)),
            _row((166, 2, *second), ("60", "50"), ENTRY + dt.timedelta(minutes=1))]

    async def inbox(_db, _user):
        return rows

    async def facts(_db, _user, _ids):
        return {166: ENTRY}, {(166, "R-gamma"): False, (166, second[0]): False}

    async def nothing(*_a):
        return []

    monkeypatch.setattr(playbook_store, "inbox", inbox)
    monkeypatch.setattr(playbook_store, "popup_facts", facts)
    monkeypatch.setattr(playbook_store, "held_inbox", nothing)
    monkeypatch.setattr(held_entry_store, "read_many", nothing)

    async def read(_now):
        return {}

    app.dependency_overrides[route.get_answer_clock] = lambda: lambda: ENTRY + dt.timedelta(minutes=minute)
    app.dependency_overrides[route.get_rule_reader] = lambda: read
    async with _client(app) as c:
        if value is not None:
            assert (await c.post(f"{PREFS}/{KEY}", json={"value": value})).status_code == HTTPStatus.OK
        reply = await c.get("/api/adjustment-opportunities")
    assert reply.status_code == HTTPStatus.OK, reply.text
    return {i: r["popup_due"] for i, r in _records(reply.json()).items()}


async def test_the_default_is_the_five_minutes_of_before(db, monkeypatch):  # noqa: F811
    assert await _due(db, monkeypatch, None, 4) == {1: False, 2: False}
    assert await _due(db, monkeypatch, None, 5) == {1: True, 2: True}


async def test_a_users_longer_value_holds_the_rule_but_never_the_loss_stop_longer(db, monkeypatch):  # noqa: F811
    assert await _due(db, monkeypatch, "15", 5) == {1: False, 2: True}
    assert await _due(db, monkeypatch, "15", 15) == {1: True, 2: True}


async def test_a_users_zero_pops_up_at_once(db, monkeypatch):  # noqa: F811
    assert await _due(db, monkeypatch, "0", 1) == {1: True, 2: True}


async def test_an_unreadable_value_behaves_as_the_default(db, monkeypatch):  # noqa: F811
    async def broken(*_a, **_k):
        raise RuntimeError("database")
    monkeypatch.setattr(store, "values_for", broken)
    assert await store.value_or_default(db, "someone", KEY) == D(5)


def _raised_at(values: dict, user: str, rule: str, minutes: range, *,  # noqa: PLR0913
               entered: dt.datetime = dt.datetime(2026, 11, 27, 11, 0, tzinfo=alert_gate.IST),
               body: dict | None = None) -> int | None:
    """The first minute after entry at which the real worker gate step raises ``rule`` (past its level since entry)."""
    w = background.Worker.__new__(background.Worker)
    w._gate, w._gate_body, w._paused_at, w._gate_events = {}, {}, {}, {}
    w._gate_load, w._gate_limits, w._prefs_of, w._values = {}, {}, {}, None  # no watch, setting or preference read
    w._write_wake = SimpleNamespace(set=lambda: None)
    w._restored = lambda sid, now, readings: alert_gate.initial_state()
    w._user_values = values
    watched = SimpleNamespace(strategy_id=1, user_ref=user, body=body or {},
                              tracked=SimpleNamespace(entered_at=entered))
    plan_exit = sl.is_plan_exit(rule, sl.plan_exit_rule_ids(body or {}))  # as gate_readings.readings marks it
    spec = alert_gate.RuleSpec(rule, "ge", (D(80),), plan_exit=plan_exit)
    for minute in minutes:
        asyncio.run(w._gate_step(watched, entered + dt.timedelta(minutes=minute), alert_gate.WEEKLY,
                                 {rule: (spec, D(199))}))
        if w._gate_events.get(1, collections.deque()):
            return minute
    return None


async def test_the_worker_holds_each_owner_for_his_own_minutes(db):  # noqa: F811
    async with db.begin_nested():
        await store.set_preference(db, "quiet-long", KEY, "20")
        await store.set_preference(db, "quiet-none", KEY, "0")
    values = {u: await store.values_for(db, u) for u in ("quiet-long", "quiet-none", "quiet-default")}
    values["quiet-bad"] = {KEY: "x"}
    profit, stop, minutes = sl.RUPEE_PROFIT_RULE, sl.RUPEE_LOSS_RULE, range(1, 30)

    def got(rule: str) -> dict:
        return {u: _raised_at(values, u, rule, minutes) for u in (*values, "quiet-unread")}

    assert await asyncio.to_thread(got, profit) == {"quiet-long": 5, "quiet-none": 1, "quiet-default": 5,
                                                    "quiet-bad": 5, "quiet-unread": 5}
    assert await asyncio.to_thread(got, stop) == {"quiet-long": 5, "quiet-none": 1, "quiet-default": 5,
                                                  "quiet-bad": 5, "quiet-unread": 5}




#: a combined rule of the user's own that carries the time exit: a plan exit by its members, not by its id
MIXED = {"rules": [{"id": "MINE", "any_of": ["T-10b", "T-02"]}]}


@pytest.mark.parametrize("quiet", ["60", "120", "375"])
@pytest.mark.parametrize("rule", [sl.TRIGGER_TIME_EXIT, sl.TRIGGER_PROFIT_PCT, sl.RUPEE_PROFIT_RULE,
                                  sl.TRIGGER_MAX_LOSS, "MINE"])
def test_after_a_gate_reset_no_plan_exit_waits_longer_than_five_minutes(quiet, rule):
    """Entry 14:30, the gate restored (empty memory) at 15:16, past the 15:15 time exit: it is raised at once."""
    entered = dt.datetime(2026, 11, 27, 14, 30, tzinfo=alert_gate.IST)
    first_check = 46
    got = _raised_at({"u": {KEY: D(quiet)}}, "u", rule, range(first_check, 60), entered=entered, body=MIXED)
    assert got == first_check


@pytest.mark.parametrize(("rule", "trigger"), [(sl.TRIGGER_TIME_EXIT,) * 2, (sl.TRIGGER_PROFIT_PCT,) * 2,
                                               (sl.RUPEE_PROFIT_RULE,) * 2, ("MINE", "T-02")])
async def test_a_plan_exit_pop_up_never_waits_longer_than_five_minutes(db, monkeypatch, rule, trigger):  # noqa: F811
    async def plan(_db, _user, _sid):
        return SimpleNamespace(body=MIXED)

    monkeypatch.setattr(playbook_store, "plan_for", plan)
    assert await _due(db, monkeypatch, "120", 4, (rule, trigger)) == {1: False, 2: False}
    assert await _due(db, monkeypatch, "120", 5, (rule, trigger)) == {1: False, 2: True}
