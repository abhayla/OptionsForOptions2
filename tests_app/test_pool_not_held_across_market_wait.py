"""Lane R live day 27 Nov: no request holds a pooled DB connection while it waits on the live feed or the broker.

RCA: the API pool is small (DB_POOL_SIZE, 4 on the PC, no overflow). A paper read kept its session's connection while
``_hold_until_ready`` waited up to FORWARD_WAIT_S for the feed, so as many stalled reads as the pool is big starved
/health and every other DB route (pool timeout 30 s).

The real ``create_app`` on a real pool (size 4, overflow 0), scenario ADJ-01 (a paper iron condor with open legs); the
market wait is stubbed to sleep 3 s (and the stub's call is asserted, so the hold path is really taken). While the
requests are stalled the test reads the engine's ``pool.checkedout()`` and times GET /health.

Measured numbers: see MEASURED at the foot of this docstring (filled from the runs of the lane).
"""
from __future__ import annotations

import asyncio
import time
from decimal import Decimal
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from ofo_app import db as app_db
from ofo_app import paper_trigger_store
from ofo_app.routes import paper
from ofo_app.routes.planned_entry import get_live_feed
from test_adjustment_check import (
    _reset_engine,
    _seeded,
    app_db_url,  # noqa: F401 - the fixture of the check tests
)

STALL_S = 3.0
POOL = 4
HEALTH_LIMIT_S = 0.5


@pytest.fixture
async def world(app_db_url, monkeypatch):  # noqa: F811
    """(app, strategy id, calls): the pool of the PC (4, no overflow), the paper hold stubbed to stall."""
    monkeypatch.setenv("DB_POOL_SIZE", str(POOL))
    monkeypatch.setenv("DB_MAX_OVERFLOW", "0")
    _reset_engine()
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    app = create_app()
    app.dependency_overrides[get_live_feed] = lambda: SimpleNamespace(fanout=None)
    calls: list[str] = []

    async def stalled(feed, ctx, underlying, ids, snapshot):
        calls.append(underlying)
        await asyncio.sleep(STALL_S)
        return snapshot

    # FD3 item 6: the scenario's frame is a USABLE feed tick, and a usable feed answers the spot with no REST call
    # (``index_spot_of`` (1), ADR-330 (39)), so the plan-watch tests below never reached their REST reader (test out of
    # step, not a defect). The feed has no usable tick on ``index_spot_of``'s first pass here: the REST reader is read.
    from ofo.marketdata.spot_source import SourceReading, SourceState  # noqa: PLC0415
    from ofo_app.routes import outcome  # noqa: PLC0415
    real_resolve = outcome.resolve_spot

    def feed_has_no_tick_first(feed, rest, last_close, **kwargs):
        if rest is None and last_close is None:
            feed = SourceReading(SourceState.ABSENT)
        return real_resolve(feed, rest, last_close, **kwargs)
    monkeypatch.setattr(outcome, "resolve_spot", feed_has_no_tick_first)
    monkeypatch.setattr(paper, "_hold_until_ready", stalled)
    monkeypatch.setattr(paper, "_read_ready", lambda _snapshot, _ids: False)  # an unready read: the hold is taken
    return app, sid, calls


async def _arm_index_exit(engine, sid: int) -> None:
    async with engine.begin() as conn:
        await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
            "conditional_exit", "above", Decimal("23400"), underlying="NIFTY"))


REACH_LIMIT_S = 20.0  # most a request may take to REACH its stalled reader (its database phase)


async def _until_reached(reached, what: str) -> None:
    """RCA (Lane RA 28 Nov): a fixed sleep measured the pool and /health while the requests were still in their own
    database phase (about 25 queries, 150-335 ms here, longer on a slow or cold machine), where held connections are
    short and expected; the 0.5 s bound then failed by machine speed, not by a hold across the wait. The measurement
    starts only once every stalled reader has been reached (the state the test is about); the bound stays 0.5 s."""
    deadline = time.monotonic() + REACH_LIMIT_S
    while not reached():
        assert time.monotonic() < deadline, f"{what}: the stalled reader was not reached in {REACH_LIMIT_S:.0f} s"
        await asyncio.sleep(0.01)


async def _during_stall(app, paths: list[str], reached=None) -> tuple[int, float, list[int]]:
    """Fire every path together, wait until ``reached()`` (default: 0.3 s), read the pool, time /health, then let the
    stalled ones finish."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        tasks = [asyncio.create_task(ac.get(p)) for p in paths]
        if reached is None:
            await asyncio.sleep(0.3)
        else:
            await _until_reached(reached, "pool test")
        out = app_db.get_engine().pool.checkedout()
        began = time.monotonic()
        health = await asyncio.wait_for(ac.get("/health"), HEALTH_LIMIT_S)  # slower than the limit: TimeoutError
        took = time.monotonic() - began  # printed only
        assert health.status_code == 200, health.text  # noqa: PLR2004
        replies = await asyncio.gather(*tasks)
    return out, took, [r.status_code for r in replies]


async def test_paper_reads_do_not_hold_the_pool_while_the_feed_wait_stalls(world):
    app, sid, calls = world
    paths = [f"/paper/strategies/{sid}"] * 2 + ["/paper/strategies"] * 2
    out, took, statuses = await _during_stall(app, paths, lambda: len(calls) >= len(paths))
    print(f"POOLMEASURE paper mix: checkedout={out} health={took:.2f}s statuses={statuses}")
    assert calls, "the hold path was not taken: the test proves nothing"
    assert statuses == [200] * len(paths)
    assert out == 0


@pytest.mark.parametrize("path", ["/paper/strategies/{sid}", "/paper/strategies"])
async def test_one_paper_read_holds_no_connection_while_it_waits(world, path):
    app, sid, calls = world
    out, took, statuses = await _during_stall(app, [path.format(sid=sid)], lambda: bool(calls))
    print(f"POOLMEASURE {path}: checkedout={out} health={took:.2f}s")
    assert calls and statuses == [200]
    assert out == 0


async def test_plan_watch_connections_held_while_the_rest_reader_stalls(world, app_db_url):  # noqa: F811
    """Measured only (plan-watch is Lane J's): how many connections the route holds while its REST reader waits."""
    app, sid, _calls = world
    await _arm_index_exit(app_db_url, sid)  # plan-watch reads the index value only for an armed trigger
    from ofo_app import adjustment_readers  # noqa: PLC0415
    orig = adjustment_readers.read_rest_spot

    reads: list[str] = []

    async def slow(name):
        reads.append(name)
        await asyncio.sleep(STALL_S)
        return await orig(name)

    from ofo_app.routes.adjustment import get_rest_spot_reader  # noqa: PLC0415
    app.dependency_overrides[get_rest_spot_reader] = lambda: slow
    paths = [f"/api/strategies/{sid}/plan-watch"] * POOL
    out, took, statuses = await _during_stall(app, paths, lambda: len(reads) >= POOL)
    print(f"POOLMEASURE plan-watch x{POOL}: checkedout={out} health={took:.2f}s statuses={statuses} reads={len(reads)}")
    assert statuses == [200] * POOL
    assert len(reads) == POOL, "the REST reader was not reached: the measurement proves nothing"


async def test_thread_executor_stalled_by_broker_reads_does_not_slow_health_or_the_paper_read(
        world, monkeypatch, app_db_url):  # noqa: F811
    """Measured (not a gate on plan-watch): 20 plan-watch requests whose REST read sits in ``asyncio.to_thread`` (the
    Kite urllib read's shape) until the test lets go. Reports whether /health and the paper GET slow down while EVERY
    thread of the default executor is busy with one. Neither uses a thread, so both are asserted to answer.

    The threads are held by an event, not by a fixed sleep (24 Dec): a 4 s sleep equalled the price budget, and plan
    watch's own earlier thread reads queue behind the sleepers, so the measurement began just as every sleep and budget
    ran out and timed 20 requests finishing together (main red on GitHub, and locally the reader was never reached)."""
    import os  # noqa: PLC0415
    import threading  # noqa: PLC0415
    import time as _time  # noqa: PLC0415
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415

    app, sid, _calls = world
    await _arm_index_exit(app_db_url, sid)
    from ofo.marketdata.spot_source import SourceReading, SourceState  # noqa: PLC0415 - NOT_FOUND: no reading
    from ofo_app import price_budget  # noqa: PLC0415
    from ofo_app.routes.adjustment import get_rest_spot_reader  # noqa: PLC0415

    monkeypatch.setattr(price_budget, "PRICE_BUDGET_S", 120.0)  # no request is cut, and finishes, mid-measurement
    workers, many = 8, 20
    pool = ThreadPoolExecutor(workers)  # the same size on any machine
    loop = asyncio.get_running_loop()
    before = loop._default_executor
    loop.set_default_executor(pool)  # the loop is the whole session's: put back below
    release = threading.Event()
    holding: list[str] = []

    def broker_read(name):
        holding.append(name)
        release.wait(60)

    async def threaded(name):
        await asyncio.to_thread(broker_read, name)
        return SourceReading(SourceState.NOT_FOUND)

    app.dependency_overrides[get_rest_spot_reader] = lambda: threaded
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        tasks = [asyncio.create_task(ac.get(f"/api/strategies/{sid}/plan-watch")) for _ in range(many)]
        try:
            # every thread is inside a broker read (each request gave its connection back first, D-36 (c)) and every
            # other request waits for a thread, so nothing but the measured call is on the event loop
            await _until_reached(lambda: len(holding) >= workers and pool._work_queue.qsize() >= many - workers,
                                 "executor test")
            began = _time.monotonic()
            health = await asyncio.wait_for(ac.get("/health"), HEALTH_LIMIT_S)
            h_took = _time.monotonic() - began
            began = _time.monotonic()
            book = await asyncio.wait_for(ac.get(f"/paper/strategies/{sid}"), REACH_LIMIT_S)
            p_took = _time.monotonic() - began
            assert not release.is_set() and len(holding) == workers  # the threads stayed busy throughout
        finally:
            release.set()
            replies = await asyncio.gather(*tasks, return_exceptions=True)
            loop._default_executor = before
            pool.shutdown()
    assert not [r for r in replies if isinstance(r, BaseException)], replies
    print(f"POOLMEASURE executor cpus={os.cpu_count()} plan-watch x{many}, {workers} held: health={h_took:.2f}s "
          f"paper_get={p_took:.2f}s plan_watch_statuses={sorted({r.status_code for r in replies})}")
    assert health.status_code == 200 and book.status_code == 200  # noqa: PLR2004
