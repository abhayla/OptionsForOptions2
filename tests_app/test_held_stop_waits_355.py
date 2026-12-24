"""ADR-355 (proposed): on a typed-in position an answer on one reached stop ends only that stop's wait to be set again,
and a save ends only the wait of the stop at that same level. Numbers: stops above 120.00 and 150.00."""
from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal
from http import HTTPStatus

from ofo_app import actionable_alerts
from ofo_app import actionable_alerts as aa
from ofo_app import paper_monitor
from ofo_app import paper_trigger_store as triggers
from ofo_app import real_action_store
from ofo_app.routes import paper as paper_routes
from test_held_stop_set_again_330_70 import MINUTE, _position, _stops, _tick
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


SLOW_SECONDS = 6  # longer than the old 5 second window, shorter than a fire's own time limit


async def _waiting(conn, sid):
    return sorted((w.armed.trigger.contract_id or 0, str(w.armed.trigger.level), w.armed.trigger.kind)
                  for w in await real_action_store.waiting(conn, sid))


async def _exit_on_alert(app, conn, on, leg, rule):
    """The user's "Exit" on one alert: the exit order for ``leg``, naming that alert. ``on``: (strategy, ids)."""
    stored, ids = on
    (asked,) = [a for a in await aa.unanswered(conn, stored.user_ref)
                if a.strategy_id == stored.id and a.rule_id == f"stop.{rule}"]
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={
            "orders": [_order(stored, ids, leg, "exit")], "exit_alert_id": asked.id})
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]


async def _two_on_one_leg(conn):
    app, stored, ids = await _position(conn, "held")
    low = await _leg_stop(app, stored.id, ids[0])
    high = await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(conn, ids)
    market.tick(keys[0], "155.00")
    assert await monitor.step() > 1
    return app, stored, ids, low, high, market, keys, monitor


async def _save(app, sid, contract_id, level):
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{sid}/triggers", json={
            "kind": "leg_stop", "contract_id": contract_id, "direction": "above", "level": level})
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]


async def test_exit_on_one_leg_keeps_the_other_legs_reached_stop_waiting(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[1])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    market.tick(keys[1], "121.00")
    assert await monitor.step() > 1
    await _exit_on_alert(app, db, (stored, ids), 0, first)
    assert await _waiting(db, stored.id) == [(ids[1], "120.00", "leg_stop")]
    await _tick(market, monitor, keys[1], "100.00", market.at + 6 * MINUTE)
    assert [(r.trigger.contract_id, r.trigger.level) for r in await _stops(db, stored.id)] == [
        (ids[1], Decimal("120.00"))]


async def test_exit_of_part_of_a_leg_keeps_the_stop_on_the_lots_left(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "add")])  # two lots on the leg
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    await _exit_on_alert(app, db, (stored, ids), 0, first)  # one of the two lots
    assert await _waiting(db, stored.id) == [(ids[0], "120.00", "leg_stop")]
    await _tick(market, monitor, keys[0], "100.00", market.at + MINUTE)  # answered: no 5 minute wait
    assert [r.trigger.level for r in await _stops(db, stored.id)] == [Decimal("120.00")]


async def test_the_reply_to_a_closing_order_names_the_waiting_stop_it_ended(db, notified, broker):  # noqa: F811
    app, stored, ids, _first, _market, _keys, _monitor = await _reached(db)
    reply = await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    assert [s["level"] for s in reply["cancelled_stops"]] == ["120.00"]
    assert await _waiting(db, stored.id) == []


async def test_saving_one_level_again_keeps_the_other_levels_wait(db, notified, broker):  # noqa: F811
    app, stored, ids, _low, _high, market, keys, _monitor = await _two_on_one_leg(db)
    market.tick(keys[0], "100.00")
    await _save(app, stored.id, ids[0], "120.00")
    assert await _waiting(db, stored.id) == [(ids[0], "150.00", "leg_stop")]


async def test_saving_a_new_level_drops_no_wait(db, notified, broker):  # noqa: F811
    app, stored, ids, _low, _high, market, keys, _monitor = await _two_on_one_leg(db)
    market.tick(keys[0], "100.00")
    await _save(app, stored.id, ids[0], "140.00")
    assert [x[1] for x in await _waiting(db, stored.id)] == ["120.00", "150.00"]


async def test_exit_on_an_index_alert_keeps_the_stops_of_legs_still_open(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    index = await _index_stop(app, stored.id)
    await _leg_stop(app, stored.id, ids[1])
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    await _exit_on_alert(app, db, (stored, ids), 0, index)  # one leg only: the others are still open
    # the leg stop it switched off, and the index exit itself (ADR-317 (4): it stands while any leg is open)
    assert [x[2] for x in await _waiting(db, stored.id)] == ["conditional_exit", "leg_stop"]


async def test_a_stop_an_earlier_version_disarmed_still_comes_back(db, notified, broker):  # noqa: F811
    """Upgrade: before ADR-336 a reached leg stop disarmed the others on its leg, and nothing else marks them."""
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    other = await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "125.00")
    assert await monitor.step() == 1
    await triggers.cancel(db, stored.id, other)  # what the earlier version stored at the same moment
    assert [x[1] for x in await _waiting(db, stored.id)] == ["120.00", "150.00"]


async def test_a_stop_the_user_cancels_just_after_a_fire_stays_cancelled(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    other = await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "125.00")
    assert await monitor.step() == 1
    async with _client(app) as c:
        assert (await c.delete(f"/paper/strategies/{stored.id}/triggers/{other}")).status_code == HTTPStatus.OK
    assert [x[1] for x in await _waiting(db, stored.id)] == ["120.00"]


async def test_saving_a_level_after_an_index_exit_keeps_the_other_disarmed_level(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    await _index_stop(app, stored.id)
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    await _save(app, stored.id, ids[0], "120.00")
    assert "150.00" in [x[1] for x in await _waiting(db, stored.id)]


async def test_a_stop_disarmed_by_a_slow_fire_still_comes_back(db, notified, broker, monkeypatch):  # noqa: F811
    """The fire may take up to the monitor's time limit between claiming the stop and disarming the others."""
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _index_stop(app, stored.id)
    market, _keys, monitor = await _watch(db, ids)
    raised = actionable_alerts.raise_stop_reached

    async def slow(*args, **kwargs):
        await asyncio.sleep(SLOW_SECONDS)
        return await raised(*args, **kwargs)

    monkeypatch.setattr(actionable_alerts, "raise_stop_reached", slow)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    assert "leg_stop" in [x[2] for x in await _waiting(db, stored.id)]


async def _cancel(app, sid, trigger_id):
    async with _client(app) as c:
        return await c.delete(f"/paper/strategies/{sid}/triggers/{trigger_id}")


async def _reached(conn):
    app, stored, ids = await _position(conn, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(conn, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    return app, stored, ids, first, market, keys, monitor


async def test_cancel_from_an_old_panel_reaches_a_stop_reached_a_second_time(db, notified, broker):  # noqa: F811
    app, stored, _ids, first, market, keys, monitor = await _reached(db)
    await _tick(market, monitor, keys[0], "100.00", market.at + 6 * MINUTE)
    assert await _tick(market, monitor, keys[0], "121.00", market.at + MINUTE) == 1  # reached again
    assert (await _cancel(app, stored.id, first)).status_code == HTTPStatus.OK
    assert await _waiting(db, stored.id) == []


async def test_a_late_second_cancel_leaves_the_stop_saved_since(db, notified, broker):  # noqa: F811
    app, stored, ids, first, market, keys, _monitor = await _reached(db)
    assert (await _cancel(app, stored.id, first)).status_code == HTTPStatus.OK
    market.tick(keys[0], "100.00")
    await _save(app, stored.id, ids[0], "120.00")
    await _cancel(app, stored.id, first)
    assert [r.trigger.level for r in await _stops(db, stored.id)] == [Decimal("120.00")]


async def test_the_workers_price_sets_a_waiting_stop_again(db, notified, broker, monkeypatch):  # noqa: F811
    _app, stored, _ids, _first, market, _keys, monitor = await _reached(db)
    seen = []

    at = [market.at - MINUTE]  # first a price from before the stop was reached

    async def reading(feed, key, now, readings):
        seen.append(readings)
        return paper_monitor._Reading(Decimal("100.00"), at[-1], "rest") if readings is not None else None

    async def read(client, now):
        return "worker"

    monkeypatch.setattr(paper_monitor, "_bus_client", object)
    monkeypatch.setattr(paper_monitor.monitoring_state, "read_readings", read)
    monkeypatch.setattr(monitor, "_leg_reading", reading)
    market.at += 6 * MINUTE
    await monitor.step()
    assert seen and await _stops(db, stored.id) == []  # an older price sets nothing
    at.append(market.at)
    await monitor.step()
    assert [r.trigger.level for r in await _stops(db, stored.id)] == [Decimal("120.00")]


async def test_a_quote_right_after_the_stop_is_set_again_is_judged(db, notified, broker):  # noqa: F811
    _app, _stored, _ids, _first, market, keys, monitor = await _reached(db)
    market.at += 6 * MINUTE
    assert await monitor.step() == 0  # the waiting stop is loaded; 121.00 is still past the level
    fired = 0
    for price in ("119.00", "125.00"):  # two quotes of one batch: no pass between them
        market.tick(keys[0], price)
        for quote in monitor._feed.fanout.drain(monitor._handle):
            fired += await monitor.on_quote(quote)
    assert fired == 1


async def test_a_leg_fire_and_an_index_exit_leave_one_waiting_row_per_stop(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    await _leg_stop(app, stored.id, ids[1])
    await _index_stop(app, stored.id)
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "125.00")
    assert await monitor.step() == 1
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    found = [w.armed.trigger.id for w in await real_action_store.waiting(db, stored.id)]
    assert len(found) == len(set(found))
    assert (ids[1], "120.00", "leg_stop") in await _waiting(db, stored.id)


def test_only_the_closing_days_figure_is_called_the_last_close(monkeypatch):
    seen = {}
    monkeypatch.setattr(paper_routes.paper, "display_price", lambda snapshot, key: paper_routes.paper.Price(
        key, paper_routes.paper.LIVE, Decimal("125.00"), seen["at"]))
    n = triggers.NewTrigger("leg_stop", "above", Decimal("120.00"), contract_id=1)
    day = datetime.date(2026, 10, 29)
    for offset, past in ((-1, False), (0, True), (1, False)):  # the day before, the close, the next pre-open
        seen["at"] = datetime.datetime(2026, 10, 29, 6, 0, tzinfo=datetime.UTC) + datetime.timedelta(days=offset)
        assert paper_routes._past_close(None, "NIFTY", n, {1: "key"}, day) is past
