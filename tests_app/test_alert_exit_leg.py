"""A reached LEG stop's alert offers an exit for that leg only, and none once the leg is closed (ADR-330 (3), (73))."""
from __future__ import annotations

from http import HTTPStatus

from ofo_app import actionable_alerts as aa
from test_held_stop_set_again_330_70 import MINUTE, _position, _tick
from test_paper_triggers_routes import notified  # noqa: F401 - fixture
from test_real_held_condor_1222 import (  # noqa: F401 - fixture
    INDEX,
    _index_stop,
    _leg_stop,
    _order,
    _post_orders,
    _watch,
    broker,
)
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client


async def _offers(app, conn, stored):
    """rule id -> (answer codes, exit_leg, exit_leg_closed) of the strategy's open alerts, as the screen gets them."""
    rules = {a.id: a.rule_id for a in await aa.unanswered(conn, stored.user_ref) if a.strategy_id == stored.id}
    async with _client(app) as c:
        body = (await c.get("/api/alerts/active")).json()
    return {rules[a["id"]]: ([x["code"] for x in a["answers"]], a["exit_leg"], a["exit_leg_closed"])
            for a in body["alerts"] if a["id"] in rules}


async def test_a_leg_stops_alert_names_its_leg_and_offers_no_exit_once_it_is_closed(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    rule = f"stop.{first}"
    assert await _offers(app, db, stored) == {rule: (["exit", "continue"], ids[0], False)}
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])  # closed from Positions, not the alert
    assert await _offers(app, db, stored) == {rule: (["continue"], ids[0], True)}


async def test_an_index_exits_alert_still_offers_the_whole_position(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    index = await _index_stop(app, stored.id)
    market, keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19000.00")
    market.tick(keys[0], "90.00")
    market.tick(keys[1], "90.00")
    await monitor.step()
    offered = await _offers(app, db, stored)
    assert offered[f"stop.{index}"] == (["exit", "continue"], None, False)


async def _rows(app, sid):
    async with _client(app) as c:
        return (await c.get(f"/paper/strategies/{sid}/triggers")).json()["triggers"]


async def _armed_watch_keys(app, sid):
    async with _client(app) as c:
        lines = (await c.get(f"/api/strategies/{sid}/plan-watch")).json()["lines"]
    return [line["key"] for line in lines if line["section"] == "armed"]


async def test_a_stop_set_again_keeps_its_stored_line_and_the_old_row_leaves_plan_watch(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    (row,) = [r for r in await _rows(app, stored.id) if r["waiting"]]
    assert row["waiting_continued"] is False  # not answered yet
    async with _client(app) as c:
        (alert,) = [a for a in await aa.unanswered(db, stored.user_ref) if a.rule_id == f"stop.{first}"]
        assert (await c.post(f"/api/alerts/{alert.id}/answer", json={"answer": "continue"})).status_code == HTTPStatus.OK
    (row,) = [r for r in await _rows(app, stored.id) if r["waiting"]]
    assert row["waiting_continued"] is True  # only the price is waited for now
    await _tick(market, monitor, keys[0], "100.00", market.at + MINUTE)
    (armed,) = [r for r in await _rows(app, stored.id) if r["state"] == "armed"]
    assert armed["id"] != first
    assert armed["record"]["action"] == "stop"
    assert await _armed_watch_keys(app, stored.id) == [f"trigger-{armed['id']}"]


async def test_plan_watch_drops_the_reached_stop_of_a_closed_leg(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    assert await _armed_watch_keys(app, stored.id) == [f"trigger-{first}"]  # reached, leg still open
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    assert await _armed_watch_keys(app, stored.id) == []
