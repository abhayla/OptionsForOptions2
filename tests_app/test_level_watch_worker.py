"""GC-IC1 step 4c core (A-37, ADR-242): a user's watched index level, stored per strategy, makes the REAL background
Worker open ONE adjustment record per crossing episode, through the alert gate (the one writer, ADR-237 (6)).

Scenario ADJ-02 seeded through the app's stores, intraday-pinned (1-minute candles), the Worker on a pinned clock,
records counted by SQL. The scenario settles at spot 23000 with T-01 clear; the watch is set at 23200 ("above"), so
every spot below stays outside T-01's band (it starts near 23383) and only the watch can open a record. The brief's
example (watch 23,800; 23,790 / 23,805 / 23,780 / 23,810) is the same set of offsets around this scenario's level.
"""
from __future__ import annotations

import dataclasses
import datetime
from decimal import Decimal

import pytest
from ofo.timeutil import IST
from ofo_app import background, strategy_alert_style_store, strategy_level_watch_store
from sqlalchemy import text
from test_background_worker import (  # noqa: F401 - the shared fixture
    _advance,
    _last_id,
    _push_spot,
    _ready,
    app_db_url,
)

LEVEL = "23200"
ABOVE_ID = "watch.level.above"
EPISODES = 2
WAIT_S = 130  # past the next 1-minute candle close, with room
NEW_LEVEL = "23300"


@pytest.fixture
async def cleared(app_db_url):  # noqa: F811
    """The seed reuses one strategy per scenario: a watch left behind would fire in the next test, so every test ends
    with every watch cleared."""
    yield
    async with app_db_url.connect() as conn:
        sids = (await conn.exec_driver_sql("SELECT DISTINCT strategy_id FROM public.strategy_level_watch")).all()
        for (sid,) in sids:
            for w in await strategy_level_watch_store.watches_of(conn, "owner", sid):
                await strategy_level_watch_store.clear_watch(conn, "owner", sid, w.direction)
        await conn.commit()


async def _watch_rows(engine, sid: int, since: int) -> list[tuple]:
    async with engine.connect() as conn:
        rows = (await conn.execute(text("SELECT id, outcome, timeline->0->>'label' FROM public.adjustment_suggestions "
                                        "WHERE strategy_id = :s AND rule_id = :r AND id > :i ORDER BY id"),
                                   {"s": sid, "r": ABOVE_ID, "i": since})).all()
    return [tuple(r) for r in rows]


async def _move(worker, scn, now, spot: str, seconds: int = WAIT_S) -> None:
    now[0] += datetime.timedelta(seconds=5)
    _push_spot(scn, spot, now[0])
    await _advance(worker, now, seconds)


async def test_core_a_watched_level_opens_one_record_per_crossing_episode(app_db_url, monkeypatch, cleared):  # noqa: F811
    sid, scn, now, worker = await _ready(app_db_url, monkeypatch)
    async with app_db_url.connect() as conn:
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await conn.commit()
    await worker.rebuild()  # the rebuild task reads the watch with the gate load (never per check)
    assert worker._gate_load[sid].watches
    base = await _last_id(app_db_url, sid)
    await _move(worker, scn, now, "23190")
    assert await _watch_rows(app_db_url, sid, base) == []  # 10 points under: nothing
    await _move(worker, scn, now, "23205")
    rows = await _watch_rows(app_db_url, sid, base)
    assert len(rows) == 1, rows  # reached at the next close: one record, with its words
    assert rows[0][1] == "open" and rows[0][2] == "Watched level reached (at or above)", rows
    for spot in ("23230", "23260", "23215"):  # further ticks above: the same episode
        await _move(worker, scn, now, spot, 70)
    assert len(await _watch_rows(app_db_url, sid, base)) == 1
    await _move(worker, scn, now, "23180")  # back below at a close: the gate re-arms (ADR-237 (1))
    await _move(worker, scn, now, "23210")
    rows = await _watch_rows(app_db_url, sid, base)
    assert len(rows) == EPISODES, rows  # a new episode: a second record
    assert worker.errors == [] and worker.status[sid] is background.MonitoringStatus.ACTIVE


async def test_a_cleared_watch_opens_nothing(
        app_db_url, monkeypatch, cleared):  # noqa: F811
    sid, scn, now, worker = await _ready(app_db_url, monkeypatch)
    async with app_db_url.connect() as conn:
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await strategy_level_watch_store.clear_watch(conn, "owner", sid, "above")
        await conn.commit()
    await worker.rebuild()
    assert worker._gate_load[sid].watches == ()
    base = await _last_id(app_db_url, sid)
    await _move(worker, scn, now, "23250")
    assert await _watch_rows(app_db_url, sid, base) == []


# ---- issue 1013: a watch moved or removed while the worker runs never alerts on the old level ---------------------
CANDLE_MIN = {"intraday": 1, "monthly": 15}


async def _mid_candle(app_db_url, monkeypatch, style: str):  # noqa: F811 - the shared fixture's value
    """A worker of ``style`` with the watch at LEVEL, spot past it and sampled, the candle still running."""
    sid, scn, now, worker = await _ready(app_db_url, monkeypatch)
    async with app_db_url.connect() as conn:
        await strategy_alert_style_store.set_pin(conn, "owner", sid, style)
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await conn.commit()
    try:
        await worker.rebuild()
        base = await _last_id(app_db_url, sid)
        minutes = CANDLE_MIN[style]
        anchor = now[0].astimezone(IST).replace(hour=9, minute=15, second=0, microsecond=0)
        start = anchor + datetime.timedelta(minutes=minutes) * ((now[0] - anchor) // datetime.timedelta(
            minutes=minutes) + 1)
        _push_spot(scn, "23000", now[0])
        await _advance(worker, now, int((start - now[0]).total_seconds()) + 2)
        _push_spot(scn, "23210", now[0])
        for _ in range(minutes * 60 - 10):
            await _advance(worker, now, 1)
            pending = worker._gate[sid].rule(ABOVE_ID).pending
            if pending is not None and pending.value is True:
                break
        assert pending is not None and pending.value is True, pending
        assert await _watch_rows(app_db_url, sid, base) == []
    except BaseException:
        await _unpin(app_db_url, sid)
        raise
    return sid, scn, now, worker, base, pending.end


async def _unpin(engine, sid: int) -> None:
    async with engine.connect() as conn:  # the seeded strategy is reused: the other tests expect intraday
        await strategy_alert_style_store.set_pin(conn, "owner", sid, "intraday")
        await conn.commit()


async def _change(engine, sid: int, level: str | None) -> None:
    async with engine.connect() as conn:
        if level is None:
            await strategy_level_watch_store.clear_watch(conn, "owner", sid, "above")
        else:
            await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", level)
        await conn.commit()


async def _thresholds(engine, sid: int, since: int) -> list:
    async with engine.connect() as conn:
        rows = (await conn.execute(text("SELECT threshold FROM public.adjustment_suggestions WHERE strategy_id = :s "
                                        "AND rule_id = :r AND id > :i ORDER BY id"),
                                   {"s": sid, "r": ABOVE_ID, "i": since})).all()
    return [r[0] for r in rows]


@pytest.mark.parametrize("style", ["intraday", "monthly"])
@pytest.mark.parametrize("new_level", [NEW_LEVEL, None], ids=["moved", "removed"])
@pytest.mark.parametrize("reread", [True, False], ids=["re-read", "not-yet-re-read"])
async def test_a_moved_or_removed_watch_never_alerts_on_the_old_level(  # noqa: PLR0913
        app_db_url, monkeypatch, cleared, style, new_level, reread):  # noqa: F811 - the fixtures
    sid, scn, now, worker, base, end = await _mid_candle(app_db_url, monkeypatch, style)
    try:
        await _change(app_db_url, sid, new_level)
        if reread:
            await worker.rebuild()
        await _advance(worker, now, int((end - now[0]).total_seconds()) + 15)
        assert await _watch_rows(app_db_url, sid, base) == []
        await worker.rebuild()
        _push_spot(scn, "23250", now[0] + datetime.timedelta(seconds=1))  # past the old level, short of the new
        await _advance(worker, now, CANDLE_MIN[style] * 60 * 2)
        assert await _watch_rows(app_db_url, sid, base) == []
        if new_level is not None:  # the new level still alerts, at a candle close, with its own figure
            _push_spot(scn, "23310", now[0] + datetime.timedelta(seconds=1))
            await _advance(worker, now, CANDLE_MIN[style] * 60 * 2)
            assert await _thresholds(app_db_url, sid, base) == [Decimal(new_level)]
        assert worker.errors == [], worker.errors
    finally:
        await _unpin(app_db_url, sid)


async def test_a_watch_moved_below_an_unmoving_price_alerts_with_no_new_tick(
        app_db_url, monkeypatch, cleared):  # noqa: F811
    """The move itself is a reason to check: the new level is judged although no price changed after it."""
    sid, _scn, now, worker, base, _end = await _mid_candle(app_db_url, monkeypatch, "intraday")
    await _change(app_db_url, sid, "23205")
    await worker.rebuild()
    await _advance(worker, now, WAIT_S)
    assert await _thresholds(app_db_url, sid, base) == [Decimal("23205")]


@pytest.mark.parametrize("changed", ["plan", "gap_time"])
async def test_a_close_is_never_confirmed_after_the_plan_or_a_limit_outside_it_changed(
        app_db_url, monkeypatch, cleared, changed):  # noqa: F811
    """The plan re-read window (a check restored the gate on the old body) and a limit held outside the body: the
    sample taken before the change is dropped, so its candle close raises nothing."""
    sid, _scn, _now, worker, base, end = await _mid_candle(app_db_url, monkeypatch, "intraday")
    watched = next(w for w in worker.monitors if w.strategy_id == sid)
    if changed == "plan":
        watched = dataclasses.replace(watched, body={**watched.body, "edited": True})
    else:
        worker._prefs_of[watched.user_ref] = dataclasses.replace(worker._prefs_of[watched.user_ref],
                                                                 gap_until="23:59")
    await worker._gate_step(watched, end + datetime.timedelta(seconds=1), worker._preset[sid], {})
    await worker.drain_writes()
    assert await _watch_rows(app_db_url, sid, base) == []
