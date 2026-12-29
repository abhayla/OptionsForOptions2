"""REQ-165 AC-6: GET /api/strategies/{id}/adjustment-check shows the background worker's latest check and never its own.

Core proof: the REAL worker process (``python -m ofo_app.background`` on a scenario iron condor, ``_worker_chain``)
writes its check to the bus and the route, in this process, reads it back with its own fingerprint."""
from __future__ import annotations

import asyncio
import time

import _worker_chain as wc
import pytest
import redis.asyncio as aioredis
from httpx import ASGITransport, AsyncClient
from ofo_app import check_results, feed_bus, strategy_level_watch_store
from ofo_app.routes import outcome

pytestmark = pytest.mark.real_preferences  # the true database read, as the worker process reads it

OK = 200
PATH = "PATH-01"
WAIT = 30


@pytest.fixture
def database(app_engine, admin_engine):  # the engines: skip without a database
    app_url, admin_url = wc.make_database()  # sync: it runs its own event loop
    yield app_url
    wc.drop_database(app_url, admin_url)


@pytest.fixture
async def chain(monkeypatch, redis_url, tmp_path, database):
    monkeypatch.setenv("FEED_MODE", "bus")
    monkeypatch.setenv("REDIS_URL", redis_url)
    monkeypatch.setattr(outcome, "_rates_cache", {"until": 0.0, "value": None})  # the real rates, as the worker reads
    bus = aioredis.from_url(redis_url, decode_responses=True)
    await bus.flushdb()
    case = wc.Chain(PATH, database, tmp_path)
    case.bus = bus
    try:
        await case.seed(monkeypatch)
        await case.type_plan(keep=None)
        yield case
    finally:
        await case.close()
        await bus.flushdb()
        await bus.aclose()


async def get(case) -> dict:
    from ofo_app.main import create_app  # noqa: PLC0415 - the env is set by the fixture
    wc.reset_engine()
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{case.sid}/adjustment-check")
    await wc.app_db.close_db()
    assert r.status_code == OK, r.text
    return r.json()


async def until_shown(case) -> dict:
    deadline = time.monotonic() + WAIT
    while True:
        body = await get(case)
        if body["as_of"] is not None:
            return body
        assert time.monotonic() < deadline, f"no result shown: {body}\n{case.log()[-2000:]}"
        await asyncio.sleep(1)


async def test_the_route_shows_the_real_workers_result_and_none_of_it_once_the_worker_is_gone(chain):
    before = await get(chain)  # no worker has ever run
    assert (before["as_of"], before["results"], before["limits"], before["not_checked_text"]) == (None, [], [], None)
    assert before["monitoring"]["reason"] == "workers_down"

    chain.start_worker()
    await chain.go_to(1)
    body = await until_shown(chain)
    assert body["not_checked_text"] is None and body["as_of_text"].startswith("As of ")
    assert body["results"] and body["limits"]
    stored = check_results.decode(await chain.bus.get(check_results.key(chain.sid)))
    assert stored is not None and body["as_of"].startswith(stored.at.isoformat()[:19])

    # a saved plan with unchanged prices (the frame does not move): the worker checks again with the new plan
    await chain.type_plan(guards={"profit_target_pct_of_max_profit": "33"}, keep=None)
    deadline = time.monotonic() + WAIT
    while True:
        again = check_results.decode(await chain.bus.get(check_results.key(chain.sid)))
        if again is not None and again.fingerprint != stored.fingerprint:
            break
        assert time.monotonic() < deadline, chain.log()[-2000:]
        await asyncio.sleep(1)
    assert [x["threshold"] for x in (await until_shown(chain))["limits"] if x["trigger_id"] == "T-07"] == ["33.0000"]

    # a watched level (another input of the verdict, read by the worker's next re-read) with unchanged prices
    async with chain.engine.begin() as conn:
        await strategy_level_watch_store.set_watch(conn, "owner", chain.sid, "above", "100")
    deadline = time.monotonic() + WAIT
    while True:
        watched = [x for x in (await until_shown(chain))["results"] if x["rule_id"] == "watch.level.above"]
        if watched:
            break
        assert time.monotonic() < deadline, chain.log()[-2000:]
        await asyncio.sleep(1)
    assert watched[0]["kind"] == "flag" and watched[0]["condition"] and watched[0]["wording"], watched

    chain.stop_worker()  # killed: its heartbeat then expires (deleted here instead of waiting out the two minutes)
    await chain.bus.delete(feed_bus.heartbeat_key())
    gone = await get(chain)
    assert gone["monitoring"]["reason"] == "workers_down" and gone["monitoring"]["badge_text"] == "Monitoring paused"
    assert (gone["as_of"], gone["as_of_text"], gone["limits"], gone["not_checked_text"]) == (None, None, [], None)
    assert gone["stage"] == {"name": None, "index": None} and gone["withheld"] is None
    assert all(x["value"] is not None and x.get("live_value") is None and x["suggestion_id"] for x in gone["results"])
    assert await chain.bus.get(check_results.key(chain.sid)) is not None  # the old result is there and is not shown


async def plan_watch(case) -> tuple[dict, dict]:
    """(the single route's reply, the batch route's reply for the same trade)."""
    from ofo_app.main import create_app  # noqa: PLC0415 - the env is set by the fixture
    wc.reset_engine()
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://t") as ac:
        one = await ac.get(f"/api/strategies/{case.sid}/plan-watch")
        many = await ac.get(f"/api/plan-watch?strategy_ids={case.sid}")
    await wc.app_db.close_db()
    assert (one.status_code, many.status_code) == (OK, OK), (one.text, many.text)
    item, = many.json()["items"]
    return one.json(), item["watch"]


def _rules(body: dict) -> dict[str, dict]:
    return {x["key"]: x for x in body["lines"] if x["section"] == "plan"}


async def test_plan_watch_shows_the_real_workers_result_and_no_rule_value_once_the_worker_is_gone(chain):
    before, batch = await plan_watch(chain)  # no worker has ever run
    assert before == batch and before["monitoring"]["reason"] == "workers_down"
    assert (before["as_of"], before["as_of_text"], _rules(before), before["not_checked_text"]) == (None, None, {}, None)

    chain.start_worker()
    await chain.go_to(1)
    await until_shown(chain)
    stored = check_results.decode(await chain.bus.get(check_results.key(chain.sid)))
    body, batch = await plan_watch(chain)
    assert body == batch and body["as_of"].startswith(stored.at.isoformat()[:19]) and body["as_of_text"]
    lines = _rules(body)
    assert {"T-07", "T-06", "stop.credit_x"} <= set(lines), sorted(lines)
    assert lines["T-07"]["now"] == f"{stored.figures.pnl:.2f}"  # the worker's own profit figure
    assert {v.rule_id for v in stored.evaluation.values} - set(lines) <= {x.rule_id for x in stored.evaluation.limits}

    chain.stop_worker()
    await chain.bus.delete(feed_bus.heartbeat_key())
    gone, batch = await plan_watch(chain)
    assert gone == batch and gone["monitoring"]["reason"] == "workers_down"
    assert (gone["as_of"], gone["as_of_text"], gone["not_checked_text"]) == (None, None, None)
    assert all(x["state"] == "fired" and x["now"] is None and x["fires_at"] is None for x in _rules(gone).values())
