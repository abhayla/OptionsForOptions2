"""ADR-330 (70) / ADR-333 (proposed): a reached stop on a held position is set again, once the waiting time is over
(5 minutes, or the user's "continue") and the price is back on the safe side. Numbers: a sold leg, stop above 120.00,
reached at 121.00."""
from __future__ import annotations

import datetime
from decimal import Decimal
from http import HTTPStatus

import pytest
from ofo_app import actionable_alerts as aa
from ofo_app import paper_trigger_store as triggers
from ofo_app import real_action_store
from test_paper_triggers_routes import _after_the_close, notified  # noqa: F401 - fixture
from test_real_held_condor_1222 import (  # noqa: F401 - fixture
    INDEX,
    _index_stop,
    _leg_stop,
    _order,
    _position,
    _post_orders,
    _set_stop,
    _watch,
    broker,
)
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client

MINUTE = datetime.timedelta(minutes=1)


async def _fired(conn):
    app, stored, ids = await _position(conn, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(conn, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    return app, stored, ids, first, market, keys, monitor


async def _stops(conn, sid):
    return [r for r in await triggers.list_for(conn, sid) if r.fired_at is None and r.cancelled_at is None]


async def _answer(conn, stored, answer, at):
    (asked,) = [a for a in await aa.unanswered(conn, stored.user_ref) if a.strategy_id == stored.id]
    await aa.answer(conn, stored.user_ref, asked.id, answer, at)


async def _tick(market, monitor, key, price, at):
    market.at = at
    market.tick(key, price)
    fires = await monitor.step()
    return fires + await monitor.step()


async def test_continue_sets_the_same_stop_again_only_when_the_price_is_back(db, notified, broker):  # noqa: F811
    _app, stored, ids, first, market, keys, monitor = await _fired(db)
    start = market.at
    await _answer(db, stored, "continue", start)
    assert await _tick(market, monitor, keys[0], "121.50", start + MINUTE) == 0
    assert await _stops(db, stored.id) == []  # still past the level: not set, so no repeat alert
    async with _client(_app) as c:
        shown = (await c.get(f"/paper/strategies/{stored.id}/triggers")).json()["triggers"]
    assert [(r["id"], r["state"], r["waiting"]) for r in shown] == [(first, "fired", True)]
    assert await _tick(market, monitor, keys[0], "119.00", start + 2 * MINUTE) == 0
    (again,) = await _stops(db, stored.id)
    assert (again.trigger.id != first, again.trigger.contract_id, again.trigger.direction, again.trigger.level) == (
        True, ids[0], "above", Decimal("120.00"))
    assert await _tick(market, monitor, keys[0], "121.00", start + 3 * MINUTE) == 1  # it watches again
    assert broker.sends == []


async def test_unanswered_it_waits_five_minutes(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _fired(db)
    start = market.at
    await _tick(market, monitor, keys[0], "119.00", start + 4 * MINUTE)
    assert await _stops(db, stored.id) == []
    await _tick(market, monitor, keys[0], "119.00", start + 6 * MINUTE)
    assert len(await _stops(db, stored.id)) == 1


async def test_an_exit_answer_with_the_leg_still_open_sets_the_stop_again(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _fired(db)
    start = market.at
    await _answer(db, stored, "exit", start)  # no order closed anything (ADR-355: the open lots stay protected)
    await _tick(market, monitor, keys[0], "119.00", start + MINUTE)
    assert [r.trigger.level for r in await _stops(db, stored.id)] == [Decimal("120.00")]


async def test_a_stop_the_user_sets_at_another_level_drops_no_waiting_one(db, notified, broker):  # noqa: F811
    app, stored, ids, _first, market, keys, monitor = await _fired(db)
    start = market.at
    mine = await _leg_stop(app, stored.id, ids[0], "150.00")  # ADR-355: 120 was neither changed nor removed
    await _tick(market, monitor, keys[0], "119.00", start + 10 * MINUTE)
    stands = {(r.trigger.id == mine, r.trigger.level) for r in await _stops(db, stored.id)}
    assert stands == {(True, Decimal("150.00")), (False, Decimal("120.00"))}


async def test_a_leg_closed_while_waiting_gets_no_stop(db, notified, broker):  # noqa: F811
    app, stored, ids, _first, market, keys, monitor = await _fired(db)
    start = market.at
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    await _tick(market, monitor, keys[0], "119.00", start + 10 * MINUTE)
    assert await _stops(db, stored.id) == []




async def test_a_reached_index_exit_brings_back_the_leg_stops_it_disarmed(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    leg = await _leg_stop(app, stored.id, ids[0])
    await _index_stop(app, stored.id)
    market, _keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    start = market.at
    assert await _stops(db, stored.id) == []
    await _answer(db, stored, "continue", start)
    market.at = start + MINUTE
    market.tick(INDEX, "23000.00")
    for key in _keys:
        market.tick(key, "100.00")
    await monitor.step()
    await monitor.step()
    back = {(r.trigger.kind, r.trigger.contract_id) for r in await _stops(db, stored.id)}
    assert back == {("conditional_exit", None), ("leg_stop", ids[0])} and leg not in {
        r.trigger.id for r in await _stops(db, stored.id)}


async def test_an_above_and_below_index_pair_both_come_back(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _set_stop(app, stored.id, {"kind": "conditional_exit", "above": "24000.00", "below": "20000.00"})
    market, keys, monitor = await _watch(db, ids)
    market.tick(INDEX, "24100.00")
    assert await monitor.step() == 1
    start = market.at
    await _answer(db, stored, "continue", start)
    for key in keys:
        market.tick(key, "100.00")
    assert await _tick(market, monitor, INDEX, "23000.00", start + MINUTE) == 0
    assert await _tick(market, monitor, INDEX, "23000.00", start + 2 * MINUTE) == 0
    assert {(r.trigger.direction, r.trigger.level) for r in await _stops(db, stored.id)} == {
        ("above", Decimal("24000.00")), ("below", Decimal("20000.00"))}


async def test_two_stops_on_one_leg_both_come_back(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    start = market.at
    await _answer(db, stored, "continue", start)
    await _tick(market, monitor, keys[0], "119.00", start + MINUTE)
    await _tick(market, monitor, keys[0], "119.00", start + 2 * MINUTE)
    assert sorted(r.trigger.level for r in await _stops(db, stored.id)) == [Decimal("120.00"), Decimal("150.00")]


async def test_a_closed_leg_waits_for_nothing(db, notified, broker):  # noqa: F811
    app, stored, ids, *_ = await _fired(db)
    assert [w.armed.trigger.strategy_id for w in await real_action_store.waiting(db)] == [stored.id]
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    assert await real_action_store.waiting(db) == []


async def test_an_exit_answer_on_a_later_alert_ends_no_wait(db, notified, broker):  # noqa: F811
    app, stored, ids, _first, market, keys, monitor = await _fired(db)
    start = market.at
    second = await _leg_stop(app, stored.id, ids[2])
    market.at = start + MINUTE
    await monitor.reload()
    market.tick(keys[2], "121.00")
    assert await monitor.step() == 1
    newest = max(await aa.unanswered(db, stored.user_ref), key=lambda a: a.id)
    await aa.answer(db, stored.user_ref, newest.id, "exit", market.at)
    left = sorted(w.armed.trigger.contract_id for w in await real_action_store.waiting(db))
    assert left == sorted([ids[0], ids[2]]), second  # ADR-355: no leg was closed, both stay protected


async def test_a_waiting_stop_can_be_cancelled_like_an_armed_one(db, notified, broker):  # noqa: F811
    app, stored, _ids, first, market, keys, monitor = await _fired(db)
    start = market.at
    async with _client(app) as c:
        answer = await c.delete(f"/paper/strategies/{stored.id}/triggers/{first}")
    assert answer.status_code == HTTPStatus.OK, answer.text
    assert not any(r["waiting"] for r in answer.json()["triggers"])
    await _tick(market, monitor, keys[0], "119.00", start + 10 * MINUTE)
    assert await _stops(db, stored.id) == []


async def test_cancelling_one_waiting_stop_keeps_the_other_on_the_same_leg(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    higher = await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    start = market.at
    async with _client(app) as c:  # a disarmed sibling, not the one that was reached
        answer = await c.delete(f"/paper/strategies/{stored.id}/triggers/{higher}")
    assert answer.status_code == HTTPStatus.OK, answer.text
    await _answer(db, stored, "continue", start)
    await _tick(market, monitor, keys[0], "119.00", start + MINUTE)
    await _tick(market, monitor, keys[0], "119.00", start + 2 * MINUTE)
    assert [r.trigger.level for r in await _stops(db, stored.id)] == [Decimal("120.00")]


async def _two_fired_one_after_the_other(conn):
    """Stops at 120 and 150 on one leg: 121 reaches the first, "continue" sets 150 again, 151 reaches it too."""
    app, stored, ids = await _position(conn, "held")
    low = await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(conn, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    start = market.at
    await _answer(conn, stored, "continue", start)
    await _tick(market, monitor, keys[0], "125.00", start + MINUTE)
    await _tick(market, monitor, keys[0], "125.00", start + 2 * MINUTE)
    assert await _tick(market, monitor, keys[0], "151.00", start + 3 * MINUTE) == 1
    return app, stored, ids, low, market, keys, monitor, start


async def test_stops_reached_one_after_the_other_both_come_back(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _low, market, keys, monitor, start = await _two_fired_one_after_the_other(db)
    await _tick(market, monitor, keys[0], "119.00", start + 10 * MINUTE)
    await _tick(market, monitor, keys[0], "119.00", start + 11 * MINUTE)
    assert sorted(r.trigger.level for r in await _stops(db, stored.id)) == [Decimal("120.00"), Decimal("150.00")]


async def test_cancelling_the_first_of_two_fires_keeps_the_second_waiting(db, notified, broker):  # noqa: F811
    app, stored, _ids, low, *_ = await _two_fired_one_after_the_other(db)
    async with _client(app) as c:
        assert (await c.delete(f"/paper/strategies/{stored.id}/triggers/{low}")).status_code == HTTPStatus.OK
    assert [w.armed.trigger.level for w in await real_action_store.waiting(db)] == [Decimal("150.00")]


async def test_saving_the_other_armed_stop_again_keeps_the_reached_one_waiting(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[0], "150.00")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    async with _client(app) as c:  # ADR-336: 150 never stopped watching, so this is "already set", not a new stop
        again = await c.post(f"/paper/strategies/{stored.id}/triggers", json={
            "kind": "leg_stop", "contract_id": ids[0], "direction": "above", "level": "150.00"})
    assert again.json()["already_set"] is True
    assert [w.armed.trigger.level for w in await real_action_store.waiting(db)] == [Decimal("120.00")]


async def test_a_stop_cancelled_just_after_another_fires_stays_cancelled(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    other = await _leg_stop(app, stored.id, ids[2])
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    async with _client(app) as c:
        answer = await c.delete(f"/paper/strategies/{stored.id}/triggers/{other}")
    assert answer.status_code == HTTPStatus.OK
    assert other not in [r["id"] for r in answer.json()["triggers"] if r["waiting"]]
    assert [w.armed.trigger.contract_id for w in await real_action_store.waiting(db)] == [ids[0]]


async def test_closing_the_leg_ends_the_wait_for_good(db, notified, broker):  # noqa: F811
    app, stored, ids, _first, market, _keys, _monitor = await _fired(db)
    start = market.at
    await _answer(db, stored, "continue", start)
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit")])
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "add")])
    assert await real_action_store.waiting(db) == []


async def test_cancel_from_an_out_of_date_panel_cancels_the_live_copy(db, notified, broker):  # noqa: F811
    app, stored, _ids, first, market, keys, monitor = await _fired(db)
    start = market.at
    await _answer(db, stored, "continue", start)
    await _tick(market, monitor, keys[0], "119.00", start + MINUTE)
    assert len(await _stops(db, stored.id)) == 1
    async with _client(app) as c:
        assert (await c.delete(f"/paper/strategies/{stored.id}/triggers/{first}")).status_code == HTTPStatus.OK
    assert await _stops(db, stored.id) == []


async def test_a_held_position_is_warned_in_its_own_words_after_hours(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    _after_the_close(app)
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/triggers",
                             json={"kind": "leg_stop", "contract_id": ids[0], "direction": "above", "level": "1.00"})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert reply.json()["last_close_warning_text"] == (
        "The last close is already past this level, so this stop may be reached at the open.")


@pytest.mark.parametrize(("leg", "direction", "level", "said"), [
    (0, "below", "1.00", "This stop is on the profit side of a sold leg: it is reached when the price falls to 1.00. "
                         "It does not limit a loss."),
    (1, "above", "900.00", "This stop is on the profit side of a bought leg: it is reached when the price rises to "
                           "900.00. It does not limit a loss."),
], ids=["sold", "bought"])
async def test_840_a_held_position_is_warned_of_a_profit_side_stop(db, notified, broker, leg, direction, level,  # noqa: F811, PLR0913
                                                                   said):
    app, stored, ids = await _position(db, "held")
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/triggers",
                             json={"kind": "leg_stop", "contract_id": ids[leg], "direction": direction,
                                   "level": level})
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert reply.json()["profit_side_warning_text"] == said
