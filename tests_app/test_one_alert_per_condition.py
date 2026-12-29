"""ADR-371: each condition of an "or" rule has its own alert; the same condition has one; an alert stored before this
change covers its own rule until answered and hides no other condition's warning. Real worker process, PATH-97 (time
exit 11:39 on Fri 6 Nov 2026; loss from 11:42, none from 11:46, loss again from 12:01).

Spec basis: ADR-371; ADR-330 (3); ADR-351; REQ-112 AC-7.
"""
from __future__ import annotations

import datetime

import pytest
from ofo.adjustment import plan_diff
from ofo.timeutil import IST
from ofo_app import actionable_alerts as aa
from ofo_app import playbook_store
from test_adjustment_opportunities import _call
from test_plan_stop_worker_chain import chain_for  # noqa: F401 - the fixture is used by name

pytestmark = pytest.mark.real_preferences
OK = 200
FIRST_LOSS, SECOND_LOSS = 2, 8
MIX = {"id": "MIX", "any_of": ["T-10b", "T-06"]}
LOSS, TIME = "plan_loss_stop", "plan_time_exit"


async def _setup(chain_for, monkeypatch, rules, on="2026-11-06"):  # noqa: F811
    c = await chain_for("PATH-97")
    await c.seed(monkeypatch, plan=False)
    monkeypatch.setattr(plan_diff, "added", lambda *_: [])  # a combined rule comes from an own playbook
    await c.type_plan(guards={}, t06_percent="5", time_exit="11:39", time_exit_on=on, keep=("T-06",),
                      rules=rules)
    return c


async def _rows(c) -> list[tuple[str, str]]:
    """The plan's own exit alerts (the situation and stop-line records of the path are not this file's subject)."""
    return sorted((r["rule_id"], r["kind"]) for r in await c.alerts()
                  if r["kind"] in (LOSS, TIME) and r["rule_id"] != "stop.credit_x")


async def _answer_all(c) -> None:
    status, active = await _call("GET", "/api/alerts/active")
    assert status == OK, active
    for row in active["alerts"]:
        if row["strategy_id"] == c.sid:
            status, reply = await _call("POST", f"/api/alerts/{row['id']}/answer", {"answer": "continue"})
            assert status == OK, reply


async def _run(c, first: int, last: int) -> None:
    for frame in range(first, last + 1):
        await c.go_to(frame)


async def test_the_loss_alert_follows_the_time_exit_alert_on_the_same_day(chain_for, monkeypatch):  # noqa: F811
    c = await _setup(chain_for, monkeypatch, [MIX])
    c.start_worker()
    await _run(c, 0, 0)
    assert await _rows(c) == [("plan.time_exit", TIME)], (await c.alerts(), c.log()[-1500:])
    await _run(c, FIRST_LOSS, FIRST_LOSS + 1)
    assert await _rows(c) == [("cond.T-06", LOSS), ("plan.time_exit", TIME)], (await c.alerts(), c.log()[-1500:])


async def test_the_same_condition_in_two_rules_and_alone_gives_one_alert(chain_for, monkeypatch):  # noqa: F811
    rules = [MIX, {"id": "OTHER", "any_of": ["T-06", "T-10b"]}, {"id": "T-06", "any_of": ["T-06"]}]
    c = await _setup(chain_for, monkeypatch, rules)
    c.start_worker()
    await _run(c, 0, FIRST_LOSS + 1)
    assert await _rows(c) == [("T-06", LOSS), ("plan.time_exit", TIME)], (await c.alerts(), c.log()[-1500:])


@pytest.mark.parametrize("answered", [False, True], ids=["open", "answered"])
async def test_an_old_combined_alert_gives_no_repeat_at_switch_over(chain_for, monkeypatch, answered):  # noqa: F811
    """The row as the code before ADR-371 stored it: rule MIX, only the first true condition named."""
    c = await _setup(chain_for, monkeypatch, [MIX])
    at = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=IST)
    async with c.engine.begin() as conn:
        old = await aa.raise_actionable(conn, "owner", c.sid, "MIX", TIME, at=at, value=None, threshold=None,
                                        trigger_id="T-10b", label="Time exit reached")
        if answered:
            await aa.answer(conn, "owner", old.id, "continue", at)
    c.start_worker()
    await _run(c, 0, FIRST_LOSS + 1)
    assert await _rows(c) == [("MIX", TIME)], (await c.alerts(), c.log()[-1500:])
    if answered:
        return
    await _answer_all(c)
    await _run(c, FIRST_LOSS + 2, FIRST_LOSS + 2)  # the loss is still there: told before, so quiet
    assert await _rows(c) == [("MIX", TIME)], (await c.alerts(), c.log()[-1500:])
    await _run(c, FIRST_LOSS + 3, SECOND_LOSS)  # it recovered, then crossed again: a new crossing of its own
    assert await _rows(c) == [("MIX", TIME), ("cond.T-06", LOSS)], (await c.alerts(), c.log()[-1500:])


OWN = {"id": "T-06", "any_of": ["T-06"]}


async def _stored_mix(c, kind, trigger, at, *, answered: bool) -> None:
    """The row as the code before ADR-371 stored it under rule MIX."""
    async with c.engine.begin() as conn:
        old = await aa.raise_actionable(conn, "owner", c.sid, "MIX", kind, at=at, value=None, threshold=None,
                                        trigger_id=trigger, label="old")
        if answered:
            await aa.answer(conn, "owner", old.id, "continue", at)


@pytest.mark.parametrize(("day", "answered", "frames"), [(6, False, (0, 1, 2, 3)), (5, True, (2, 3))],
                         ids=["open", "answered"])
async def test_an_old_combined_alert_never_hides_the_loss_stops_own_rule(chain_for, monkeypatch, day,  # noqa: F811
                                                                         answered, frames):
    c = await _setup(chain_for, monkeypatch, [MIX, OWN], on=f"2026-11-0{day}")
    await _stored_mix(c, TIME, "T-10b", datetime.datetime(2026, 11, day, 11, 40, tzinfo=IST), answered=answered)
    if frames[0]:
        await c.go_to(frames[0], 0)
    c.start_worker()
    for frame in frames:
        await c.go_to(frame)
    assert ("T-06", LOSS) in await _rows(c), (await c.alerts(), c.log()[-1500:])


async def test_an_answered_loss_alert_never_hides_the_missed_time_exit(chain_for, monkeypatch):  # noqa: F811
    c = await _setup(chain_for, monkeypatch, [MIX], on="2026-11-05")
    await _stored_mix(c, LOSS, "T-06", datetime.datetime(2026, 11, 5, 10, 40, tzinfo=IST), answered=True)
    c.start_worker()
    await _run(c, 0, 1)
    assert ("plan.time_exit", TIME) in await _rows(c), (await c.alerts(), c.log()[-1500:])


async def test_one_or_rule_counts_once_towards_the_daily_limit(chain_for, monkeypatch):  # noqa: F811
    c = await _setup(chain_for, monkeypatch, [{"id": "ADJ", "any_of": ["T-01", "T-03"]}])
    at = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=IST)
    async with c.engine.begin() as conn:
        for rule_id in ("cond.T-01", "cond.T-03"):
            await aa.raise_actionable(conn, "owner", c.sid, rule_id, "adjustment_rule", at=at, value=None,
                                      threshold=None, trigger_id=rule_id.removeprefix("cond."))
    async with c.engine.connect() as conn:
        rows = await playbook_store.gate_rows(conn, "owner", c.sid, at.date(), stops=frozenset(),
                                              groups={"cond.T-01": "ADJ", "cond.T-03": "ADJ"})
    assert rows.opened_today == 1, rows
