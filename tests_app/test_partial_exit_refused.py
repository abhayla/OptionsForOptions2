"""ADR-330 (71): on paper, an exit that would leave a sold lot without its bought lot is refused, naming it."""
from __future__ import annotations

from http import HTTPStatus

from test_held_entry import _held_body, _setup
from test_real_held_condor_1222 import _order, _position, _post_orders, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client


async def _paper(db):  # noqa: F811 - the fixture, passed in
    """A paper condor of one lot a leg."""
    app, stored, *_ = await _setup(db)
    reply = await _send_body(app, stored.id, _held_body(stored, None))
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    return app, stored, stored.saved.contract_ids


async def _send_body(app, sid, body):
    async with _client(app) as c:
        return await c.post(f"/paper/strategies/{sid}/orders", json=body)


def _legs(stored):
    """(sold leg index, the bought leg of the same option type) for the put side of the condor."""
    legs = stored.saved.definition.legs
    sold = next(i for i, x in enumerate(legs) if x.action.value == "SELL")
    bought = next(i for i, x in enumerate(legs) if x.action.value == "BUY" and x.instrument == legs[sold].instrument)
    return sold, bought


async def _send(app, sid, orders):
    return await _send_body(app, sid, {"orders": orders})


async def test_exit_of_a_bought_leg_alone_is_refused_and_names_the_sold_leg(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    _, bought = _legs(stored)
    before = await _post_count(app, stored.id)
    reply = await _send(app, stored.id, [_order(stored, ids, bought, "exit")])
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert "without a bought option protecting them: NIFTY" in reply.text
    assert await _post_count(app, stored.id) == before


async def _post_count(app, sid):
    async with _client(app) as c:
        return (await c.get(f"/paper/strategies/{sid}")).json()["positions"]


async def test_exit_of_the_sold_leg_first_or_both_together_is_stored(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    sold, bought = _legs(stored)
    await _post_orders(app, stored.id, [_order(stored, ids, sold, "exit"), _order(stored, ids, bought, "exit")])


async def test_a_typed_in_position_records_the_exit_it_is_given(db, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    _, bought = _legs(stored)
    await _post_orders(app, stored.id, [_order(stored, ids, bought, "exit")])


async def test_the_tracking_exit_of_a_bought_leg_alone_is_refused(db, broker):  # noqa: F811
    app, stored, _ids = await _paper(db)
    _, bought = _legs(stored)
    async with _client(app) as c:
        reply = await c.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [bought]})
    assert "without a bought option protecting them" in reply.text, reply.text[:400]
