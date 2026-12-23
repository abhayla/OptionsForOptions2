"""#673, ADR-332 (proposed): a position held at the user's broker takes the broker's average price, like 115.73. A paper
order keeps the 0.05 step."""
from __future__ import annotations

from decimal import Decimal
from http import HTTPStatus

from sqlalchemy import text
from test_held_entry import _held_body, _post
from test_paper_routes import db  # noqa: F401 - db is the rollback fixture
from test_strategy_tracking import ENTRY_PRICES, _paper_body, _setup

_PRICES = text("SELECT price FROM public.paper_orders WHERE strategy_id = :i ORDER BY id")
HELD = {"entry_at": "2026-10-05T04:00:00Z"}


async def test_a_held_entry_takes_an_average_price_to_the_paisa(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    body = _held_body(stored, HELD)
    body["orders"][0]["price"] = "115.73"
    reply = await _post(app, stored, body)
    assert reply.status_code == HTTPStatus.CREATED, reply.text[:300]
    assert (await db.execute(_PRICES, {"i": stored.id})).scalars().first() == Decimal("115.73")


async def test_a_held_entry_refuses_a_third_decimal(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    body = _held_body(stored, HELD)
    body["orders"][0]["price"] = "115.734"
    assert (await _post(app, stored, body)).status_code != HTTPStatus.CREATED
    assert (await db.execute(_PRICES, {"i": stored.id})).scalars().all() == []


async def test_a_paper_order_keeps_the_step(db):  # noqa: F811
    app, stored, *_ = await _setup(db)
    body = _paper_body(stored, ENTRY_PRICES)
    body["orders"][0]["price"] = "115.73"
    assert (await _post(app, stored, body)).status_code != HTTPStatus.CREATED
    assert (await db.execute(_PRICES, {"i": stored.id})).scalars().all() == []
