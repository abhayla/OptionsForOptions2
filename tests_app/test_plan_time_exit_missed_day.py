"""A dated time exit whose day passed before any check saw it (the app or worker was off then, the day was a holiday,
or the time was after the close): the worker process raises exactly ONE alert at the first check on the next trading
day, saying the date has passed and the trade is still open (never for an exited trade); a restart, a later frame or
an answer never adds a second; a record of an earlier
time exit does not silence a newer saved date. The screen check and the plan watch say the same. Chain as
``test_plan_stop_worker_chain.py`` (g): PATH-93, one-minute frames from 11:40 on Fri 6 Nov 2026.

Spec basis: ADR-351; ADR-330 (3), (7).
"""
from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal

import _worker_chain as wc
import pytest
from ofo.adjustment import plan_diff
from ofo.timeutil import IST
from ofo_app import actionable_alerts as aa
from ofo_app import paper_store
from ofo_app.db import get_sessionmaker
from sqlalchemy import text
from test_adjustment_opportunities import _call
from test_plan_stop_worker_chain import chain_for  # noqa: F401 - the fixture is used by name

pytestmark = pytest.mark.real_preferences
OK = 200
LAST_FRAME = 9
TWO_RECORDS = 2  # the earlier time exit's and the new one
TODAY, EXPIRY = datetime.date(2026, 11, 25), datetime.date(2026, 12, 1)
AT = "14:30"
MIX_PERCENT = "5"  # PATH-90: crossed at 11:42, not before
PASSED = ("Time exit date has passed: your plan's time exit was 11:43 on 05 Nov 2026. "
          "The trade is still open.")


async def _start(make, monkeypatch, *, at="11:43", on="2026-11-05", before=None):
    c = await make("PATH-93")
    await c.seed(monkeypatch, plan=False)
    await c.type_plan(guards={}, time_exit=at, time_exit_on=on, keep=("T-10b",))
    if before is not None:
        await before(c)
    c.start_worker()
    return c


async def _time_alerts(c) -> list[dict]:
    return await c.alerts("plan_time_exit")


async def _words(c) -> list[str]:
    status, active = await _call("GET", "/api/alerts/active")
    assert status == OK
    return [a["text"] for a in active["alerts"] if a["strategy_id"] == c.sid and a["kind"] == "plan_time_exit"]


async def _line(c) -> dict:
    status, watch = await _call("GET", f"/api/strategies/{c.sid}/plan-watch")
    assert status == OK
    [line] = [x for x in watch["lines"] if x["key"] == "T-10b"]
    return line


async def _screen(c) -> list[dict]:
    status, check = await _call("GET", f"/api/strategies/{c.sid}/adjustment-check")
    assert status == OK
    return [r for r in check["results"] if r["rule_id"] == "T-10b"]


async def _typed_in(c) -> None:
    async with c.engine.begin() as conn:
        await conn.execute(text("INSERT INTO public.strategy_held_entries (strategy_id, entry_at, broker_text) "
                                "VALUES (:s, :at, 'Zerodha')"),
                           {"s": c.sid, "at": datetime.datetime(2026, 11, 4, 10, 0, tzinfo=IST)})


def _earlier_record(day: datetime.date, *, answered: bool = True):
    """A time-exit alert raised on ``day`` at 11:43 (and answered), as the worker of that day left it."""
    async def make(c):
        at = datetime.datetime.combine(day, datetime.time(11, 43, 2), IST)
        async with c.engine.begin() as conn:
            alert = await aa.raise_actionable(conn, "owner", c.sid, "T-10b", "plan_time_exit", at=at, value=None,
                                              threshold=None, trigger_id="T-10b", label="Time exit reached")
            if answered:
                await aa.answer(conn, "owner", alert.id, "continue", at)
    return make


async def _restart(c, frame: int) -> None:
    c.stop_worker()
    c.start_worker()
    await c.go_to(frame)


async def test_a_passed_date_raises_one_alert_saying_so_and_never_a_second(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch)
    await c.go_to(0)  # 11:40, before the old time of day: the date has passed, so it is already due
    await c.alert_at_once("plan_time_exit", next_frame=2)
    assert await _words(c) == [PASSED]
    for frame in (2, 3, 4):
        await c.go_to(frame)
    await _restart(c, 5)
    await c.go_to(6)
    assert [(r["rule_id"], r["outcome"]) for r in await _time_alerts(c)] == [("T-10b", "open")]
    [result] = await _screen(c)
    assert (result["kind"], result["condition"]) == ("flag", PASSED), result
    line = await _line(c)
    assert (line["state"], line["label"]) == ("fired", PASSED), line
    _, active = await _call("GET", "/api/alerts/active")
    [row] = [a for a in active["alerts"] if a["strategy_id"] == c.sid and a["kind"] == "plan_time_exit"]
    assert (await _call("POST", f"/api/alerts/{row['id']}/answer", {"answer": "continue"}))[0] == OK
    await c.go_to(7)
    await _restart(c, 8)
    await c.go_to(LAST_FRAME)
    assert len(await _time_alerts(c)) == 1, await _time_alerts(c)
    assert await c.orders_count() == c.orders_at_start


async def test_a_time_after_the_close_of_its_day_alerts_on_the_next_trading_day(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, at="15:45")
    await c.go_to(0)
    await c.alert_at_once("plan_time_exit", next_frame=2)
    assert await _words(c) == [PASSED.replace("11:43", "15:45")]


async def test_an_alert_already_raised_on_its_day_is_not_raised_again(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, before=_earlier_record(datetime.date(2026, 11, 5)))
    await c.go_to(0)
    await c.go_to(2)
    await _restart(c, 3)
    await c.go_to(5)
    assert len(await _time_alerts(c)) == 1, (await _time_alerts(c), c.log()[-1500:])
    assert await _words(c) == []


async def test_a_newer_saved_date_re_arms_after_an_older_record(chain_for, monkeypatch):  # noqa: F811
    """The record is of the time exit of 4 Nov; the plan now says 5 Nov, which passed unseen: one new alert."""
    c = await _start(chain_for, monkeypatch, before=_earlier_record(datetime.date(2026, 11, 4)))
    await c.go_to(0)
    await c.go_to(2)
    await _restart(c, 3)
    assert len(await _time_alerts(c)) == TWO_RECORDS, (await _time_alerts(c), c.log()[-1500:])
    assert await _words(c) == [PASSED]


async def test_a_typed_in_held_position_is_alerted_the_same(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, before=_typed_in)
    await c.go_to(0)
    await c.alert_at_once("plan_time_exit", next_frame=2)
    _, active = await _call("GET", "/api/alerts/active")
    [row] = [a for a in active["alerts"] if a["strategy_id"] == c.sid and a["kind"] == "plan_time_exit"]
    assert (row["position_kind"], row["text"]) == ("real", PASSED), row


async def _exit_all(c) -> None:
    """What the Exit button's last leg stores (paper orders only, no real order)."""
    legs = await c.legs()
    exits = [paper_store.NewOrder(cid, "SELL" if side == "BUY" else "BUY", qty, Decimal(str(price)), "exit",
                                  wc.scenario_time(c.path_id, 0)) for cid, side, qty, price in legs]
    async with get_sessionmaker()() as db:
        await paper_store.place(db, "owner", c.sid, exits)
        await db.commit()
    async with c.engine.connect() as conn:
        assert await aa.trade_closed(conn, "owner", c.sid)


@pytest.mark.parametrize("typed_in", [False, True], ids=["paper", "typed-in"])
async def test_an_exited_trade_never_gets_this_alert(chain_for, monkeypatch, typed_in):  # noqa: F811
    """The date passed unseen, but every leg was exited before the check: no record, nothing shown."""
    async def exited(c):
        if typed_in:
            await _typed_in(c)
        await _exit_all(c)

    c = await _start(chain_for, monkeypatch, before=exited)
    for frame in (0, 2):
        await c.go_to(frame)
    await _restart(c, 3)
    await c.go_to(5)
    assert await _time_alerts(c) == [], c.log()[-1500:]
    for path in ("/api/alerts/active", "/api/alerts/answered", f"/api/strategies/{c.sid}/plan-watch",
                 f"/api/strategies/{c.sid}/adjustment-check"):
        _, said = await _call("GET", path)
        assert "still open" not in str(said), (path, said)


async def test_the_plan_watch_names_the_planned_time_and_never_reached_before_it(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, at="11:43", on="2026-11-06")
    await c.go_to(0)
    line = await _line(c)
    assert (line["state"], line["label"]) == ("watching", "Time exit at 11:43 on 06 Nov 2026"), line
    assert await _time_alerts(c) == []
    await c.go_to(3)
    await c.alert_at_once("plan_time_exit", next_frame=4)
    line = await _line(c)
    assert (line["state"], line["label"]) == ("fired", "Time exit reached"), line


async def _rows(c) -> list[dict]:
    sql = ("SELECT id, outcome, shown_at, escalated_at FROM public.adjustment_suggestions "
           "WHERE strategy_id = :s AND kind = 'plan_time_exit' ORDER BY id")
    async with c.engine.connect() as conn:
        return [dict(r) for r in (await conn.execute(text(sql), {"s": c.sid})).mappings().all()]


async def _run(c) -> None:
    await c.go_to(0)
    await c.go_to(2)
    await _restart(c, 3)
    await c.go_to(5)


async def test_a_new_missed_date_over_an_unanswered_alert_tells_once_in_the_same_row(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, before=_earlier_record(datetime.date(2026, 11, 4), answered=False))
    await c.go_to(0)
    await c.go_to(2)
    [first] = await _rows(c)
    assert first["escalated_at"] is not None, c.log()[-1500:]  # the announcer pops once per (id, escalated_at)
    assert await _words(c) == [PASSED]
    await _restart(c, 3)
    await c.go_to(5)
    assert await _rows(c) == [first]
    assert await _words(c) == [PASSED]


async def test_an_unanswered_alert_of_yesterday_says_the_date_passed_with_no_second_push(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, before=_earlier_record(datetime.date(2026, 11, 5), answered=False))
    await _run(c)
    [row] = await _rows(c)
    assert (row["outcome"], row["escalated_at"]) == ("open", None), row
    assert await _words(c) == [PASSED]
    [result] = await _screen(c)
    assert (result["condition"], (await _line(c))["label"]) == (PASSED, PASSED)


async def test_a_date_moved_earlier_after_an_answered_alert_is_told(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, on="2026-11-04", before=_earlier_record(datetime.date(2026, 11, 5)))
    await _run(c)
    assert len(await _rows(c)) == TWO_RECORDS, c.log()[-1500:]
    assert await _words(c) == [PASSED.replace("05 Nov", "04 Nov")]


async def _save(c, on: str) -> None:
    await c.type_plan(guards={}, time_exit="11:43", time_exit_on=on, keep=("T-10b",))


@pytest.mark.parametrize("answered", [True, False], ids=["answered", "open"])
async def test_the_same_date_saved_again_gives_nothing(chain_for, monkeypatch, answered):  # noqa: F811
    c = await _start(chain_for, monkeypatch)
    await c.go_to(0)
    await c.alert_at_once("plan_time_exit", next_frame=2)
    if answered:
        [row] = await _rows(c)
        assert (await _call("POST", f"/api/alerts/{row['id']}/answer", {"answer": "continue"}))[0] == OK
    before = await _rows(c)
    await _save(c, "2026-11-05")
    await c.go_to(3)
    await _save(c, "2026-11-10")  # a future date in between
    await c.go_to(4)
    await _save(c, "2026-11-05")
    await c.go_to(5)
    await _restart(c, 6)
    await c.go_to(7)
    assert await _rows(c) == before, c.log()[-1500:]


async def test_two_ticks_at_once_raise_one_alert_per_date_time(chain_for, monkeypatch):  # noqa: F811
    c = await chain_for("PATH-93")
    await c.seed(monkeypatch, plan=False)
    since = datetime.datetime(2026, 11, 5, 11, 43, tzinfo=IST)
    at = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=IST)

    async def tick(answer: bool) -> None:
        async with c.engine.begin() as conn:
            alert = await aa.raise_time_exit(conn, "owner", c.sid, "T-10b", since=since, words=PASSED, at=at,
                                             value=None, threshold=None, trigger_id="T-10b", label=PASSED)
            if answer:
                await aa.answer(conn, "owner", alert.id, "continue", at)

    await asyncio.gather(tick(False), tick(False))
    assert [r["escalated_at"] for r in await _rows(c)] == [None]
    async with c.engine.begin() as conn:
        await aa.answer(conn, "owner", (await _rows(c))[0]["id"], "continue", at)
    await asyncio.gather(tick(False), tick(False))
    assert len(await _rows(c)) == 1


async def test_going_back_to_a_date_already_told_over_an_old_row_is_silent(chain_for, monkeypatch):  # noqa: F811
    """The row was written before the date-time was stored; another date is told on it; back again: nothing."""
    c = await chain_for("PATH-93")
    await c.seed(monkeypatch, plan=False)
    await _earlier_record(datetime.date(2026, 11, 5), answered=False)(c)
    at = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=IST)
    pushes = []
    for day in (4, 5, 4):
        since = datetime.datetime(2026, 11, day, 11, 43, tzinfo=IST)
        async with c.engine.begin() as conn:
            alert = await aa.raise_time_exit(conn, "owner", c.sid, "T-10b", since=since,
                                             words=PASSED.replace("05 Nov", f"0{day} Nov"), at=at, value=None,
                                             threshold=None, trigger_id="T-10b")
        pushes.append(alert.escalated_at)
        at += datetime.timedelta(minutes=1)
    assert pushes[0] is not None, pushes
    assert pushes == [pushes[0]] * 3, pushes
    assert len(await _rows(c)) == 1


def test_save_refuses_a_past_date_and_a_non_trading_day():
    """A past date cannot be typed: it only becomes past after the save. A Saturday cannot be typed either."""
    from ofo_app.playbook_store import PlaybookStoreError  # noqa: PLC0415
    from ofo_app.routes import adjustment_plan as route  # noqa: PLC0415

    for day in ("2026-11-24", "2026-11-28"):
        with pytest.raises(PlaybookStoreError):
            route.check_time_exit_day({"at": AT, "on": day}, TODAY, EXPIRY)
    route.check_time_exit_day({"at": AT, "on": "2026-11-25"}, TODAY, EXPIRY)  # today is accepted


async def _mixed_rows(c) -> list[tuple[str, str]]:
    return sorted((r["rule_id"], r["kind"]) for r in await c.alerts() if r["kind"].startswith("plan_"))


async def test_a_passed_time_exit_never_hides_the_loss_stop_of_the_same_rule(chain_for, monkeypatch):  # noqa: F811
    """PATH-90, one rule "loss OR time", the date passed yesterday: the loss stop still alerts when crossed (11:42),
    and the missed exit is told once under its own row."""
    c = await chain_for("PATH-90")
    await c.seed(monkeypatch, plan=False)
    # a combined rule comes from an own playbook; the plan sheet cannot ADD one, so that guard is lifted to store it
    monkeypatch.setattr(plan_diff, "added", lambda *_: [])
    await c.type_plan(guards={}, t06_percent=MIX_PERCENT, time_exit="11:43", time_exit_on="2026-11-05", keep=("T-06",),
                      rules=[{"id": "MIX", "any_of": ["T-06", "T-10b"]}])
    c.start_worker()
    await c.go_to(0)
    await c.go_to(1)
    assert await c.wait_for_alert("plan_time_exit", 20), c.log()[-1500:]
    assert await _mixed_rows(c) == [("plan.time_exit", "plan_time_exit")], c.log()[-1500:]
    await c.go_to(2)
    assert await c.wait_for_alert("plan_loss_stop", 20), (await _mixed_rows(c), c.log()[-1500:])
    await c.go_to(3)
    await _restart(c, 4)
    await c.go_to(5)
    assert await _mixed_rows(c) == [("cond.T-06", "plan_loss_stop"), ("plan.time_exit", "plan_time_exit")]  # ADR-371
    assert await _words(c) == [PASSED]


@pytest.mark.parametrize("first", ["T-10b", "OLD-ID"])
async def test_the_same_date_under_another_rule_id_is_not_told_again(chain_for, monkeypatch, first):  # noqa: F811
    """The identity is the exit's date and time: a rules edit that renames the rule tells nothing new."""
    c = await chain_for("PATH-93")
    await c.seed(monkeypatch, plan=False)
    since = datetime.datetime(2026, 11, 5, 11, 43, tzinfo=IST)
    at = datetime.datetime(2026, 11, 6, 11, 40, tzinfo=IST)
    for rule_id, answer in ((first, True), ("NEW-ID", False)):
        async with c.engine.begin() as conn:
            alert = await aa.raise_time_exit(conn, "owner", c.sid, rule_id, since=since, words=PASSED, at=at,
                                             value=None, threshold=None, trigger_id="T-10b", label=PASSED)
            if answer:
                await aa.answer(conn, "owner", alert.id, "continue", at)
    assert len(await _rows(c)) == 1
