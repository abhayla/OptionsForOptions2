"""A reached LEG stop's alert offers an exit for that leg only, and none once the leg is closed (ADR-330 (3), (73))."""
from __future__ import annotations

from http import HTTPStatus

import pytest
from ofo.errors.explanations import restore_explanation
from ofo_app import actionable_alerts as aa
from ofo_app import paper_trigger_store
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
    assert await _offers(app, db, stored) == {}  # ADR-359: the closed leg's alert closed by itself
    assert await _closed_lines(app) == ["Closed by system: the leg was closed at"]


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
        answered = await c.post(f"/api/alerts/{alert.id}/answer", json={"answer": "continue"})
        assert answered.status_code == HTTPStatus.OK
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


async def test_a_sent_baskets_reached_stop_still_offers_the_exit_of_its_leg(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "sent")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    assert await _offers(app, db, stored) == {f"stop.{first}": (["exit", "continue"], ids[0], False)}


async def test_an_exit_of_another_leg_does_not_answer_the_legs_alert(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    (alert,) = [a for a in await aa.unanswered(db, stored.user_ref) if a.rule_id == f"stop.{first}"]
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={
            "orders": [_order(stored, ids, 1, "exit")], "exit_alert_id": alert.id})
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    assert await _offers(app, db, stored) == {f"stop.{first}": (["exit", "continue"], ids[0], False)}


@pytest.mark.parametrize("set_again", [False, True])
async def test_plan_watch_keeps_no_line_of_a_cancelled_reached_stop(db, notified, broker, set_again):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    if set_again:
        (alert,) = [a for a in await aa.unanswered(db, stored.user_ref) if a.rule_id == f"stop.{first}"]
        async with _client(app) as c:
            await c.post(f"/api/alerts/{alert.id}/answer", json={"answer": "continue"})
        await _tick(market, monitor, keys[0], "100.00", market.at + MINUTE)
    (live,) = [r for r in await _rows(app, stored.id) if r["waiting"] or r["state"] == "armed"]
    async with _client(app) as c:
        assert (await c.delete(f"/paper/strategies/{stored.id}/triggers/{live['id']}")).status_code == HTTPStatus.OK
    assert await _armed_watch_keys(app, stored.id) == []
    assert [r["state"] for r in await _rows(app, stored.id) if r["state"] == "cancelled"] == (
        ["cancelled"] if set_again else [])


def test_a_reached_stop_alert_stored_in_the_earlier_words_is_still_read():
    old = "Price above 120; exit stored at 130.00. Not sent to Zerodha. Place it in Kite."
    assert restore_explanation("real_alert_body_one", old) == old


async def test_a_cancelled_stop_no_longer_promises_an_alert(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    async with _client(app) as c:
        reply = (await c.delete(f"/paper/strategies/{stored.id}/triggers/{first}")).json()
    assert [(r["state"], r["record"]) for r in reply["triggers"]] == [("cancelled", None)]
    assert reply["record"] is None


async def _closed_lines(app):
    """The "closed by system" lines of History, without their time."""
    async with _client(app) as c:
        rows = (await c.get("/api/alerts/answered")).json()["items"]
    return [r["closed_reason"].rsplit(" ", 1)[0] for r in rows if r.get("closed_reason")]


@pytest.mark.parametrize("kind", ["held", "sent"])
async def test_closing_a_leg_closes_its_other_stop_alerts_and_no_other_legs(db, notified, broker, kind):  # noqa: F811
    app, stored, ids = await _position(db, kind)
    low = await _leg_stop(app, stored.id, ids[0])
    high = await _leg_stop(app, stored.id, ids[0], "150.00")
    other = await _leg_stop(app, stored.id, ids[1])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "155.00")
    market.tick(keys[1], "121.00")
    assert await monitor.step() > 1
    (asked,) = [a for a in await aa.unanswered(db, stored.user_ref) if a.rule_id == f"stop.{low}"]
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={
            "orders": [_order(stored, ids, 0, "exit")], "exit_alert_id": asked.id})
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    open_rules = [a.rule_id for a in await aa.unanswered(db, stored.user_ref) if a.strategy_id == stored.id]
    assert open_rules == [f"stop.{other}"]
    history = {a.rule_id: a.answer for a in await aa.history(db, stored.user_ref) if a.strategy_id == stored.id}
    # a sent basket's first reached stop takes the leg off its books, so its second level never fires an alert
    assert (history.get(f"stop.{low}"), history.get(f"stop.{high}")) == (
        "exit", "closed_by_system" if kind == "held" else None)


async def test_a_part_exit_closes_no_alert(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "add")])
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    assert await _offers(app, db, stored) == {f"stop.{first}": (["exit", "continue"], ids[0], False)}


@pytest.mark.parametrize("kind", ["held", "sent"])
async def test_the_index_alert_closes_once_the_last_leg_is_closed(db, notified, broker, kind):  # noqa: F811
    app, stored, ids = await _position(db, kind)
    index = await _index_stop(app, stored.id)
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    exits = [_order(stored, ids, i, "exit") for i in range(len(ids))]
    await _post_orders(app, stored.id, exits[:2])
    assert list(await _offers(app, db, stored)) == [f"stop.{index}"]  # two legs still open
    await _post_orders(app, stored.id, exits[2:])
    assert await _offers(app, db, stored) == {}


async def test_a_sent_baskets_index_alert_offers_only_the_open_legs(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "sent")
    await _index_stop(app, stored.id)
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    async with _client(app) as c:
        (alert,) = [a for a in (await c.get("/api/alerts/active")).json()["alerts"] if a["strategy_id"] == stored.id]
    assert alert["exit_open_legs"] == sorted(ids[1:]), alert


async def test_an_unreadable_stop_list_never_fails_the_alerts_list(db, notified, broker, monkeypatch):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1

    async def broken(*_args):
        raise RuntimeError("not a database error")

    monkeypatch.setattr(paper_trigger_store, "list_for", broken)
    async with _client(app) as c:
        reply = await c.get("/api/alerts/active")
    assert reply.status_code == HTTPStatus.OK, reply.text[:400]
    (alert,) = [a for a in reply.json()["alerts"] if a["strategy_id"] == stored.id]
    assert "exit" not in [x["code"] for x in alert["answers"]]
