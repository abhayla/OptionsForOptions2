"""ADR-336 (proposed): on a typed-in position a reached stop takes nothing off the book, so every other stop the user
set keeps watching; and each open alert shows only its own record line."""
from __future__ import annotations

from decimal import Decimal

from ofo_app import actionable_alerts as aa
from test_held_stop_set_again_330_70 import MINUTE, _position, _stops, _tick
from test_paper_triggers_routes import notified  # noqa: F401 - fixture
from test_real_held_condor_1222 import _leg_stop, _order, _post_orders, _watch, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client


async def _two_stops(conn):
    app, stored, ids = await _position(conn, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(conn, ids)
    market.tick(keys[0], "125.00")
    assert await monitor.step() == 1
    return app, stored, ids, market, keys, monitor


async def test_a_jump_past_the_second_stop_alerts_while_the_first_is_unanswered(db, notified, broker):  # noqa: F811
    _app, stored, _ids, market, keys, monitor = await _two_stops(db)
    assert [r.trigger.level for r in await _stops(db, stored.id)] == [Decimal("150.00")]
    assert await _tick(market, monitor, keys[0], "155.00", market.at + MINUTE) == 1
    mine = [a.rule_id for a in await aa.unanswered(db, stored.user_ref) if a.strategy_id == stored.id]
    assert len(set(mine)) == len(mine) > 1


async def test_each_open_alert_shows_only_its_own_record_line(db, notified, broker):  # noqa: F811
    app, stored, ids, market, keys, monitor = await _two_stops(db)
    await _tick(market, monitor, keys[0], "155.00", market.at + MINUTE)
    await _post_orders(app, stored.id, [_order(stored, ids, 2, "add")])  # a newer record than either reached stop
    async with _client(app) as c:
        rows = (await c.get("/api/alerts/active")).json()["alerts"]
    mine = sorted((a for a in rows if a["strategy_id"] == stored.id), key=lambda a: a["id"])
    assert [(a["record"]["action"], a["record"]["price"]) for a in mine] == [
        ("stop_fired", "125.00"), ("stop_fired", "155.00")]


async def test_one_jump_over_both_levels_gives_two_alerts(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "155.00")
    assert await monitor.step() > 1
    mine = [a for a in await aa.unanswered(db, stored.user_ref) if a.strategy_id == stored.id]
    assert len({a.rule_id for a in mine}) == len(mine) > 1
