"""TR-006 (live paper test, 2 Dec): after the last leg of trade 227 was exited at 10:09, two NEW alerts were raised for
it at 10:10 (the worker still held the trade in its list until its next re-read) and sat in Active until closed by the
system. No alert, watch record or held row is written for a closed trade, through any of the gate's writes.
Spec basis: ADR-330 (3) (an alert is about a position; a gone position is closed by the system), REQ-112 AC-2.
Real database, as the limited ofo_app role.
"""
from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal as D

from ofo.adjustment import alert_gate
from ofo_app import actionable_alerts, background, paper_store
from sqlalchemy import text
from test_background_worker import (  # noqa: F401 - the fixture is used by name
    _db_now,
    _watched_and_fresh_t03,
    app_db_url,
)
from test_last_leg_closes_alerts import _exit


async def _open_rows(engine, sid: int) -> list[str]:
    async with engine.connect() as conn:
        return [r[0] for r in (await conn.execute(text(
            "SELECT rule_id FROM public.adjustment_suggestions WHERE strategy_id = :s AND outcome = 'open'"),
            {"s": sid})).all()]


async def _count(engine, table: str, sid: int) -> int:
    async with engine.connect() as conn:
        return (await conn.execute(text(f"SELECT count(*) FROM public.{table} WHERE strategy_id = :s"),  # noqa: S608
                                   {"s": sid})).scalar_one()


async def test_the_workers_stale_list_raises_nothing_on_a_closed_trade(app_db_url, monkeypatch):  # noqa: F811
    w, _ = await _watched_and_fresh_t03(app_db_url, monkeypatch)
    at = await _db_now(app_db_url) - datetime.timedelta(seconds=5)
    await _exit(app_db_url, w, at, only=None)
    before = (await _count(app_db_url, "adjustment_suggestions", w.strategy_id),
              await _count(app_db_url, "adjustment_held_crossings", w.strategy_id))
    later = at + datetime.timedelta(seconds=60)
    opened = await background.DbGateStore().apply(w, [  # ``w`` is the pre-exit reading the worker still holds
        alert_gate.Opened("T-06", later, 0, D("15.4000"), D("15.5750")),
        alert_gate.Held("T-03", later, "daily_limit", D("0.40"), 0)])
    assert opened == {}
    assert await _open_rows(app_db_url, w.strategy_id) == []
    assert (await _count(app_db_url, "adjustment_suggestions", w.strategy_id),
            await _count(app_db_url, "adjustment_held_crossings", w.strategy_id)) == before


async def test_the_one_raise_door_refuses_a_closed_trade(app_db_url, monkeypatch):  # noqa: F811
    w, _ = await _watched_and_fresh_t03(app_db_url, monkeypatch)
    at = await _db_now(app_db_url) - datetime.timedelta(seconds=5)
    await _exit(app_db_url, w, at, only=None)
    async with app_db_url.begin() as conn:
        got = await actionable_alerts.raise_actionable(
            conn, w.user_ref, w.strategy_id, "T-06", "adjustment_rule", at=at, value=D("1"), threshold=D("1"))
    assert got is None
    assert await _open_rows(app_db_url, w.strategy_id) == []


async def test_a_raise_racing_the_last_exit_waits_for_it_and_leaves_nothing_open(app_db_url, monkeypatch):  # noqa: F811
    """The exit is written but not committed when the worker raises: without a row lock the worker reads the old
    status, inserts after the exit's own closing pass, and the alert stays Active."""
    w, _ = await _watched_and_fresh_t03(app_db_url, monkeypatch)
    at = await _db_now(app_db_url) - datetime.timedelta(seconds=5)
    async with app_db_url.connect() as exiting:
        tx = await exiting.begin()
        await exiting.execute(paper_store._CLOSE, {"id": w.strategy_id})  # the exit's own write
        await actionable_alerts.close_by_system(exiting, w.user_ref, w.strategy_id, "strategy_closed", at=at)

        async def raise_now():
            async with app_db_url.begin() as conn:
                return await actionable_alerts.raise_actionable(
                    conn, w.user_ref, w.strategy_id, "T-06", "adjustment_rule", at=at, value=D("1"),
                    threshold=D("1"))
        racing = asyncio.create_task(raise_now())
        await asyncio.sleep(1)
        await tx.commit()
        assert await racing is None
    assert await _open_rows(app_db_url, w.strategy_id) == []
