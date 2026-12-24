"""#731: an exit prepared from a screen that showed another open quantity is refused; nothing is stored."""
from __future__ import annotations

import uuid
from http import HTTPStatus

from test_partial_exit_refused import _legs, _paper, _post_count, _send_body
from test_real_held_condor_1222 import _order, _position, _post_orders, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture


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
