# ruff: noqa: F811 - the imported fixtures are used as test arguments
"""Lane R1, the independent review's three blockers (28-29 Nov 2026; ADR-330 (73), ADR-016 to ADR-019): ONE "still open"
rule for a REAL position, used by the order door AND the worker: the plan's legs (or a held position's own recorded
paper legs) minus every exit record and every ``stop_fired`` record, by QUANTITY, plus every add and open record.
A stop whose leg is closed by that rule is disarmed; a stop never fires for a leg that is not open; a fired stop leaves
nothing armed that no longer applies. Nothing is sent to a broker; no paper order is written.
Spec basis: ADR-330 (73), (58). Real PostgreSQL on the recorded replay, rolled back.
Answer states: exit in one press, in two presses, a part of a leg, a stop fired then another crossed, no leg open."""
from __future__ import annotations

import datetime
from decimal import Decimal
from http import HTTPStatus

from ofo_app import paper_trigger_store as triggers
from ofo_app import real_action_store, tracked_contracts
from sqlalchemy import text
from test_exit_door_real_fd3 import _sent_basket
from test_paper_armed_exits import _order
from test_paper_monitor import INDEX, Market, _alerts, _exit_below, _monitor
from test_paper_routes import _new
from test_paper_triggers_routes import notified  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client

D = Decimal
AT = datetime.datetime(2026, 10, 8, 4, 0, tzinfo=datetime.UTC)
_RECORDS = text("SELECT action, trigger_id FROM public.real_action_records WHERE strategy_id = :s ORDER BY id")


async def _armed(db, sid: int) -> set[int]:
    return {r.trigger.id for r in await triggers.list_for(db, sid) if r.cancelled_at is None and r.fired_at is None}


async def _fired(db, sid: int) -> list[tuple]:
    return [tuple(r) for r in (await db.execute(_RECORDS, {"s": sid})).all() if r[0] == "stop_fired"]


async def _exit_press(app, stored, ids, which):
    """One press of Exit for the legs ``which`` (plan indexes), each for its whole quantity."""
    legs = stored.saved.definition.legs
    orders = [_new(ids[i], "BUY" if legs[i].action.value == "SELL" else "SELL", legs[i].quantity, "30", "exit")
              for i in which]
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_order(o) for o in orders]})
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:300]
    return reply.json()


async def _record_exit(db, stored, ids, which, quantity=None):
    """An exit record written straight to the store (what a press stores), for a state the monitor must respect."""
    legs = stored.saved.definition.legs
    await real_action_store.record(
        db, user_ref=stored.user_ref, strategy_id=stored.id, action="exit", stored_at=AT,
        legs=[real_action_store.Leg(ids[i], real_action_store.closing_side(legs[i].action.value),
                                    legs[i].quantity if quantity is None else quantity, D("30")) for i in which])


async def _watch(db, stored, ids):
    market = Market()
    keys = [c.feed_key for c in await tracked_contracts.resolve(db, ids)]
    market.tick(INDEX, "22900.00")
    for key in keys:
        market.tick(key, "40.00")
    monitor = _monitor(db, market)
    await monitor.step()
    return market, keys, monitor


# ---- (a) the order door: exit in two presses leaves no stop armed ---------------------------------------------------

async def test_a_exit_in_two_presses_leaves_no_stop_armed_and_one_press_leaves_the_others(db, notified):
    app, stored, ids = await _sent_basket(db)
    leg_a = await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", D("120.00"), contract_id=ids[0]))
    leg_b = await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", D("40.00"), contract_id=ids[1]))
    index = await _exit_below(db, stored.id)
    assert await _armed(db, stored.id) == {leg_a, leg_b, index}
    first = await _exit_press(app, stored, ids, [0, 1])  # legs A and B only: the two other legs are still open
    assert sorted(c["contract"] for c in first["cancelled_stops"]) == sorted([ids[0], ids[1]])
    assert await _armed(db, stored.id) == {index}  # the index stop still covers the two open legs
    second = await _exit_press(app, stored, ids, [2, 3])
    assert second["cancelled_stops"] == []  # no leg stop left to cancel
    assert await _armed(db, stored.id) == set()  # every leg is closed: the index stop goes too


# ---- (d) a part of a leg: its stop stays armed until the leg is fully closed ----------------------------------------

async def test_d_exit_of_half_a_leg_keeps_its_stop_and_the_rest_closes_it(db, notified):
    from ofo_app.routes import paper as route  # noqa: PLC0415
    _app, stored, ids = await _sent_basket(db)
    leg_a = await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", D("120.00"), contract_id=ids[0]))
    half = stored.saved.definition.legs[0].quantity // 2
    await _record_exit(db, stored, ids, [0], quantity=half)
    assert await route._cancel_covered_stops(db, stored.id, stored) == []
    assert await _armed(db, stored.id) == {leg_a}, "a part of the leg is still open: its stop stays armed"
    await _record_exit(db, stored, ids, [0], quantity=stored.saved.definition.legs[0].quantity - half)
    assert [t.id for t in await route._cancel_covered_stops(db, stored.id, stored)] == [leg_a]
    assert await _armed(db, stored.id) == set()


def test_the_still_open_arithmetic_is_by_quantity_and_counts_adds_and_fired_stops():
    base = {1: ("BUY", 100), 2: ("SELL", 50)}

    def rec(action, cid, qty):
        return real_action_store.StoredRecord(0, 1, action, (real_action_store.Leg(cid, "BUY", qty, D("1")),), None,
                                              None, AT)
    got = real_action_store.open_quantities(base, [rec("exit", 1, 30), rec("add", 1, 10), rec("stop", 2, 50)])
    assert got == {1: ("BUY", 80), 2: ("SELL", 50)}  # an armed stop record changes nothing
    got = real_action_store.open_quantities(base, [rec("stop_fired", 2, 50), rec("exit", 1, 100)])
    assert got == {}  # both legs closed
    # issue 1049: more than is open does not match the records, so it takes nothing off: the leg and its stop stay
    got = real_action_store.open_quantities(base, [rec("exit", 1, 500)])
    assert got == base
    got = real_action_store.open_quantities(base, [rec("exit", 1, 500), rec("exit", 1, 100)])
    assert got == {2: ("SELL", 50)}  # recording what is open closes it
    # a reached stop takes nothing from the USER's count, so "more than open" is judged without it (issue 1049)
    after_fired = [rec("stop_fired", 1, 100), rec("add", 1, 100), rec("exit", 1, 200)]
    assert real_action_store.open_quantities(base, after_fired) == {2: ("SELL", 50)}
    # two exit rows of one contract in one request are one exit
    two = real_action_store.StoredRecord(0, 1, "exit", (real_action_store.Leg(1, "BUY", 40, D("1")),
                                                        real_action_store.Leg(1, "BUY", 80, D("1"))), None, None, AT)
    assert real_action_store.open_quantities(base, [two]) == base


# ---- (b) the worker: an index crossing after every leg has an exit record stores nothing ----------------------------

async def test_b_an_index_crossing_after_both_exits_stores_no_stop_fired_and_raises_no_alert(db):
    _app, stored, ids = await _sent_basket(db)
    index = await _exit_below(db, stored.id)  # armed BEFORE the exits and left armed by them (as an old row would be)
    market, _keys, monitor = await _watch(db, stored, ids)
    await _record_exit(db, stored, ids, [0, 1])
    await _record_exit(db, stored, ids, [2, 3])  # every leg now has an exit record, in two presses
    market.tick(INDEX, "22800.00")  # below the level: the crossing
    fired = await monitor.step() + await monitor.step()
    assert fired == 0
    assert await _fired(db, stored.id) == [] and await _alerts(db, stored.id) == []
    assert await _armed(db, stored.id) == set(), "the stop that no longer applies is disarmed, not left armed"
    assert index not in await _armed(db, stored.id)


# ---- (c) a fired stop disarms what it closed: no second record or alert --------------------------------------------

async def test_c_an_index_stop_fires_then_the_leg_crosses_one_record_one_alert(db):
    _app, stored, ids = await _sent_basket(db)
    leg_a = await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", D("120.00"), contract_id=ids[0]))
    index = await _exit_below(db, stored.id)
    market, keys, monitor = await _watch(db, stored, ids)
    market.tick(INDEX, "22800.00")
    assert await monitor.step() == 1
    assert [t for _a, t in await _fired(db, stored.id)] == [index]
    assert len(await _alerts(db, stored.id)) == 1
    assert leg_a not in await _armed(db, stored.id), "the index fire closed every leg: the leg stop is disarmed"
    market.tick(keys[0], "130.00")  # the leg now crosses its own level
    assert await monitor.step() == 0
    assert len(await _fired(db, stored.id)) == 1 and len(await _alerts(db, stored.id)) == 1


async def test_c_the_reverse_a_leg_stop_on_the_last_open_leg_fires_then_the_index_crosses_nothing_more(db):
    _app, stored, ids = await _sent_basket(db)
    await _record_exit(db, stored, ids, [1, 2, 3])  # only leg A is still open
    leg_a = await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", D("120.00"), contract_id=ids[0]))
    index = await _exit_below(db, stored.id)
    market, keys, monitor = await _watch(db, stored, ids)
    market.tick(keys[0], "130.00")
    assert await monitor.step() == 1
    assert [t for _a, t in await _fired(db, stored.id)] == [leg_a]
    assert index not in await _armed(db, stored.id), "no leg is open: the index stop is disarmed"
    market.tick(INDEX, "22800.00")
    assert await monitor.step() == 0
    assert len(await _fired(db, stored.id)) == 1 and len(await _alerts(db, stored.id)) == 1


async def test_c_a_leg_stop_fires_first_then_the_index_stop_covers_only_the_legs_still_open(db):
    """As paper does: the leg stop closes its own leg; the index stop later closes what is left, never leg A again."""
    _app, stored, ids = await _sent_basket(db)
    leg_a = await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", D("120.00"), contract_id=ids[0]))
    index = await _exit_below(db, stored.id)
    market, keys, monitor = await _watch(db, stored, ids)
    market.tick(keys[0], "130.00")
    assert await monitor.step() == 1
    assert await _armed(db, stored.id) == {index}, "leg A is closed; the index stop still covers the other three"
    market.tick(INDEX, "22800.00")
    assert await monitor.step() == 1
    rows = (await db.execute(text("SELECT action, trigger_id, legs FROM public.real_action_records "
                                  "WHERE strategy_id = :s AND action = 'stop_fired' ORDER BY id"),
                             {"s": stored.id})).all()
    assert [r[1] for r in rows] == [leg_a, index]
    assert sorted(leg["contract_id"] for leg in rows[1][2]) == sorted(ids[1:]), "never the leg that already closed"
