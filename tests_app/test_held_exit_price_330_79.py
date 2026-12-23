# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-330 (79): a held position's exit (and the exit half of a roll) books the price the user typed, through the one
order door. It mirrors the held ENTRY door: market hours only (ADR-292 (2)), no live leg price read. Paper exits keep
the server's price. Real PostgreSQL, rolled back."""
from __future__ import annotations

import datetime
import uuid
from decimal import Decimal as D
from http import HTTPStatus

import pytest
from ofo_app.routes import tracking as tracking_routes
from ofo_app.routes.outcome import get_answer_clock
from sqlalchemy import text
from test_held_entry import ENTERED, _held_body, _post, db  # noqa: F401 - fixture
from test_strategy_tracking import _paper_body, _setup

_LAST_ORDER = text("SELECT price, kind FROM public.paper_orders WHERE strategy_id = :i ORDER BY id DESC LIMIT 1")
_COUNTS = text("SELECT (SELECT count(*) FROM public.paper_orders WHERE strategy_id = :i), "
               "(SELECT count(*) FROM public.real_action_records WHERE strategy_id = :i)")


async def _held(db):
    app, stored, *_ = await _setup(db)
    reply = await _post(app, stored, _held_body(stored, {"entry_at": ENTERED.isoformat(), "broker": "Upstox"}))
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    return app, stored


def _exit(stored, price, leg=0, **extra):
    """An exit of the whole of one leg (leg 0 is the sold call: bought back)."""
    saved = stored.saved.definition.legs[leg]
    side = "BUY" if saved.action.value == "SELL" else "SELL"
    return {"orders": [{"contract_id": stored.saved.contract_ids[leg], "side": side, "quantity": saved.quantity,
                        "price": price, "kind": "exit"}], **extra}


async def _counts(db, stored):
    return tuple((await db.execute(_COUNTS, {"i": stored.id})).one())


def _no_live_leg_price(monkeypatch):
    async def down(*_a, **_k):
        raise RuntimeError("no live leg price")
    monkeypatch.setattr(tracking_routes, "exit_snapshot", down)


async def test_core_a_held_exit_books_the_typed_price_not_the_servers(db):
    app, stored = await _held(db)
    reply = await _post(app, stored, _exit(stored, "41.00"))  # the app's own price of this leg is 39.15
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert tuple((await db.execute(_LAST_ORDER, {"i": stored.id})).one()) == (D("41.00"), "exit")
    body = reply.json()
    assert body["orders"][-1]["price"] == "41.00"
    assert body["record"]["action"] == "exit" and body["record"]["price"] == "41.00"
    assert "41.00" in body["record"]["text"] and body["stored_not_sent"] is True
    closed = next(c for c in body["closed"] if c["contract_id"] == stored.saved.contract_ids[0])
    assert D(closed["booked"]) == (D("39.15") - D("41.00")) * 65  # sold at 39.15, bought back at 41.00


async def test_a_held_exit_needs_no_live_leg_price_and_a_paper_exit_still_does(db, monkeypatch):
    app, stored = await _held(db)
    paper_app, paper, *_ = await _setup(db)
    assert (await _post(paper_app, paper, _paper_body(paper))).status_code == HTTPStatus.CREATED
    _no_live_leg_price(monkeypatch)
    reply = await _post(app, stored, _exit(stored, "41.00"))
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    refused = await _post(paper_app, paper, _exit(paper, "41.00"))
    assert refused.status_code == HTTPStatus.CONFLICT, refused.text
    assert await _counts(db, paper) == (4, 0)


async def test_a_paper_exit_keeps_the_servers_price(db):
    app, paper, *_ = await _setup(db)
    assert (await _post(app, paper, _paper_body(paper))).status_code == HTTPStatus.CREATED
    reply = await _post(app, paper, _exit(paper, "41.00"))
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert tuple((await db.execute(_LAST_ORDER, {"i": paper.id})).one()) == (D("39.15"), "exit")


@pytest.mark.parametrize("price", ["0", "0.00", "-41.00", "41.023", "41.001"])
async def test_a_held_exit_with_no_usable_typed_price_is_refused_and_nothing_is_stored(db, price):
    app, stored = await _held(db)
    before = await _counts(db, stored)
    reply = await _post(app, stored, _exit(stored, price))
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert await _counts(db, stored) == before


async def test_a_held_exit_without_a_price_field_is_refused(db):
    app, stored = await _held(db)
    before = await _counts(db, stored)
    body = _exit(stored, "41.00")
    del body["orders"][0]["price"]
    assert (await _post(app, stored, body)).status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert await _counts(db, stored) == before


async def test_a_held_exit_is_refused_when_the_market_is_closed_like_the_held_entry(db):
    app, stored = await _held(db)
    sunday = datetime.datetime(2026, 10, 11, 5, 0, tzinfo=datetime.UTC)
    app.dependency_overrides[get_answer_clock] = lambda: lambda: sunday
    before = await _counts(db, stored)
    reply = await _post(app, stored, _exit(stored, "41.00"))
    assert reply.status_code == HTTPStatus.CONFLICT, reply.text
    assert await _counts(db, stored) == before


async def test_the_exit_half_of_a_held_roll_books_the_typed_price_and_the_add_its_own(db, monkeypatch):
    app, stored = await _held(db)
    _no_live_leg_price(monkeypatch)
    body = _exit(stored, "41.00")
    saved = stored.saved.definition.legs[0]
    body["orders"].append({"contract_id": stored.saved.contract_ids[0], "side": saved.action.value,
                           "quantity": saved.quantity, "price": "44.50", "kind": "add"})
    reply = await _post(app, stored, body)
    assert reply.status_code == HTTPStatus.CREATED, reply.text
    assert [(o["kind"], o["price"]) for o in reply.json()["orders"][-2:]] == [("exit", "41.00"), ("add", "44.50")]


async def test_a_repeat_of_the_same_request_id_stores_one_exit_at_the_typed_price(db):
    app, stored = await _held(db)
    body = _exit(stored, "41.00", client_request_id=str(uuid.uuid4()))
    first, second = await _post(app, stored, body), await _post(app, stored, body)
    assert (first.status_code, second.status_code) == (HTTPStatus.CREATED, HTTPStatus.CREATED), second.text
    assert await _counts(db, stored) == (5, 1)  # four legs + one exit; one record (the entry writes none)
    assert second.json()["record"] == first.json()["record"]
    assert second.json()["record"]["price"] == "41.00"
