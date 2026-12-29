"""#731: an exit prepared from a screen that showed another open quantity is refused; nothing is stored."""
from __future__ import annotations

import datetime
import json
import uuid
from decimal import Decimal
from http import HTTPStatus

from ofo_app import real_action_store
from test_partial_exit_refused import _legs, _paper, _post_count, _send_body
from test_real_held_condor_1222 import (  # noqa: F401 - broker is a fixture
    _armed,
    _leg_stop,
    _order,
    _position,
    _post_orders,
    broker,
)
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client


async def _two_lots(app, stored, ids):
    """One more lot on the sold leg; returns (leg index, units of one lot)."""
    sold, _ = _legs(stored)
    order = _order(stored, ids, sold, "add")
    await _post_orders(app, stored.id, [order])
    return sold, order["quantity"]


def _part_exit(stored, ids, leg, shown):
    return {"orders": [{**_order(stored, ids, leg, "exit"), "open_units": -shown}],
            "client_request_id": str(uuid.uuid4())}


async def test_the_second_tab_cannot_record_the_same_lot_again(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    leg, lot = await _two_lots(app, stored, ids)
    first = _part_exit(stored, ids, leg, 2 * lot)
    assert (await _send_body(app, stored.id, first)).status_code == HTTPStatus.CREATED
    before = await _post_count(app, stored.id)
    reply = await _send_body(app, stored.id, _part_exit(stored, ids, leg, 2 * lot))
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert f"now has {lot} units open; the screen you exited from showed {2 * lot}" in reply.text
    assert await _post_count(app, stored.id) == before
    # trying again with what is open now is stored
    assert (await _send_body(app, stored.id, _part_exit(stored, ids, leg, lot))).status_code == HTTPStatus.CREATED


async def test_a_resend_of_the_stored_exit_is_answered_not_refused(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    leg, lot = await _two_lots(app, stored, ids)
    body = _part_exit(stored, ids, leg, 2 * lot)
    assert (await _send_body(app, stored.id, body)).status_code == HTTPStatus.CREATED
    again = await _send_body(app, stored.id, body)
    assert again.status_code == HTTPStatus.CREATED, again.text[:400]


async def test_a_typed_in_position_is_checked_too(db, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    leg, lot = await _two_lots(app, stored, ids)
    assert (await _send_body(app, stored.id, _part_exit(stored, ids, leg, 2 * lot))).status_code == HTTPStatus.CREATED
    reply = await _send_body(app, stored.id, _part_exit(stored, ids, leg, 2 * lot))
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]


async def test_a_contract_now_on_the_other_side_is_said_so(db, broker):  # noqa: F811
    app, stored, ids = await _paper(db)
    sold, _ = _legs(stored)
    lot = _order(stored, ids, sold, "exit")["quantity"]
    body = _part_exit(stored, ids, sold, lot)
    body["orders"][0]["open_units"] = lot  # the screen showed it bought; the book holds it sold
    reply = await _send_body(app, stored.id, body)
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert "opposite side" in reply.text


async def test_a_sent_position_cannot_record_the_same_part_exit_twice(db, broker):  # noqa: F811
    """No paper book: what is open is the plan's legs less the user's records; the stop on the rest must stay."""
    app, stored, ids = await _position(db, "sent")
    sold, _ = _legs(stored)
    order = _order(stored, ids, sold, "exit")
    lot, cid = order["quantity"], order["contract_id"]
    await _post_orders(app, stored.id, [{**order, "kind": "add"}])
    async with _client(app) as c:
        legs = (await c.get(f"/paper/strategies/{stored.id}/open-units")).json()["legs"]
    shown = next(x["units"] for x in legs if int(x["contract_id"]) == cid)
    assert shown == -2 * lot
    stop = await _leg_stop(app, stored.id, cid, "200.00")
    assert (await _send_body(app, stored.id, _part_exit(stored, ids, sold, 2 * lot))).status_code == HTTPStatus.CREATED
    reply = await _send_body(app, stored.id, _part_exit(stored, ids, sold, 2 * lot))
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text[:400]
    assert f"now has {lot} units open; the screen you exited from showed {2 * lot}" in reply.text
    assert stop in await _armed(db, stored.id)


async def test_a_sent_exit_of_more_than_is_open_is_kept_but_the_leg_and_its_stop_stay(db, broker):  # noqa: F811
    """Issue 1049: nothing the user says happened is lost, and the stop of lots the records still hold stays armed."""
    app, stored, ids = await _position(db, "sent")
    sold, _ = _legs(stored)
    order = _order(stored, ids, sold, "exit")
    lot, cid = order["quantity"], order["contract_id"]
    stop = await _leg_stop(app, stored.id, cid, "200.00")
    three = {"orders": [{**order, "quantity": 3 * lot, "open_units": -lot}], "client_request_id": str(uuid.uuid4())}
    async with _client(app) as c:
        url = f"/paper/strategies/{stored.id}/exit-risk"
        warned = (await c.get(url, params={"orders": json.dumps(three["orders"])})).json()
    assert warned["state"] == "yes", warned
    assert f"more than your records show open ({lot} units)" in warned["warning_text"]
    reply = await _send_body(app, stored.id, three)
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    assert reply.json()["cancelled_stops"] == []
    assert stop in await _armed(db, stored.id)
    # an exit of what is open then closes the leg and its stop
    assert (await _send_body(app, stored.id, _part_exit(stored, ids, sold, lot))).status_code == HTTPStatus.CREATED
    assert stop not in await _armed(db, stored.id)


async def test_a_reached_stop_does_not_make_a_full_exit_look_too_big(db, broker):  # noqa: F811
    """The user kept the trade after a reached stop, added a lot and exits both: the new stop must go with them."""
    app, stored, ids = await _position(db, "sent")
    sold, _ = _legs(stored)
    order = _order(stored, ids, sold, "exit")
    lot, cid = order["quantity"], order["contract_id"]
    reached = await _leg_stop(app, stored.id, cid, "120.00")
    await real_action_store.record(
        db, user_ref=stored.user_ref, strategy_id=stored.id, action="stop_fired", trigger_id=reached,
        stored_at=datetime.datetime.now(datetime.UTC),
        legs=[real_action_store.Leg(cid, order["side"], lot, Decimal("120"))])
    await _post_orders(app, stored.id, [{**order, "kind": "add"}])
    stop = await _leg_stop(app, stored.id, cid, "200.00")
    both = _part_exit(stored, ids, sold, 2 * lot)
    both["orders"][0]["quantity"] = 2 * lot
    reply = await _send_body(app, stored.id, both)
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:400]
    assert stop not in await _armed(db, stored.id)
