"""GC-CLEAN review MAJOR (2026-10-30): the outcome route's booked-P&L read (GC-TP R-18, ADR-209) moved off
strategy_store / paper_store onto the order-free leaf ofo_app.paper_book (REQ-073 AC-6). Its owner check is now in
the query (`load_owned`: id + user_ref + deleted_at IS NULL, the filter of strategy_store.load). This file proves it:
the owner's book reads; another user's, a missing and a hidden (deleted) strategy read as no orders.

Real PostgreSQL as the limited application role; every test rolls back (one outer transaction). Strategies come from
the shared test_strategy_store helpers, as in test_paper_store.py.
"""
from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from ofo.strategy import stored_form as sf
from ofo_app import db as app_db
from ofo_app import paper_book, paper_store
from ofo_app import strategy_store as store
from ofo_app.routes import broker as broker_route
from ofo_app.routes import outcome as outcome_route
from test_strategy_store import _user, _with_draft

AT = datetime.datetime(2026, 10, 29, 5, 0, tzinfo=datetime.UTC)
MISSING_ID = 2_000_000_000  # a valid INTEGER no test creates


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


async def _booked_strategy(db, user: str) -> int:
    ids, stored = await _with_draft(db, user)
    c = sorted(ids.values())
    await paper_store.place(db, user, stored.id, [paper_store.NewOrder(c[0], "BUY", 65, Decimal("10.00"), "open", AT)])
    return stored.id


async def test_the_owner_reads_the_same_orders_as_paper_store(db):
    user = _user()
    sid = await _booked_strategy(db, user)
    owned = await paper_book.load_owned(db, user, sid)
    assert len(owned) == 1
    assert owned == await paper_store.load(db, sid)


async def test_another_users_strategy_reads_as_no_orders(db):
    sid = await _booked_strategy(db, _user())
    assert len(await paper_store.load(db, sid)) == 1  # the orders exist: the empty answer below is the owner check
    assert await paper_book.load_owned(db, _user(), sid) == ()


async def test_a_missing_strategy_reads_as_no_orders(db):
    assert await paper_book.load_owned(db, _user(), MISSING_ID) == ()


async def test_a_hidden_strategy_reads_as_no_orders(db):
    user = _user()
    ids, stored = await _with_draft(db, user)
    c = sorted(ids.values())
    revision = (await store.load(db, user, stored.id)).revision
    await store.delete_draft(db, user, stored.id, expected_revision=revision)
    # ADR-271: a strategy with a paper order cannot be deleted, so the row goes in directly while it is hidden
    await db.execute(text("INSERT INTO public.paper_orders (strategy_id, contract_id, side, quantity, price, kind, "
                          "placed_at) VALUES (:s, :c, 'BUY', 65, 10.00, 'open', :at)"),
                     {"s": stored.id, "c": c[0], "at": AT})
    assert len(await paper_store.load(db, stored.id)) == 1
    assert await paper_book.load_owned(db, user, stored.id) == ()


# --- D-15: the plan is read for the "Plan:" line only while the book still holds every plan leg as planned ---

class _Session:
    """The request's session over the test's own connection (everything rolls back)."""

    def __init__(self, conn):
        self._conn = conn

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def execute(self, *args, **kwargs):
        return await self._conn.execute(*args, **kwargs)

    async def connection(self):
        return self._conn


async def _read_plan_after(db, monkeypatch, then, *, resave_without_first=False):
    """A condor placed exactly as planned, then ``then(contract_ids, sides)`` -> further orders."""
    user = _user()
    _, draft = await _with_draft(db, user)
    entry = sf.LegEntry(Decimal("10.00"), AT)
    choices = [sf.LegChoice(cid, x.action, x.quantity, entry)
               for cid, x in zip(draft.saved.contract_ids, draft.saved.definition.legs, strict=True)]
    stored = await store.update(db, user, draft.id, await store.build_definition(db, "NIFTY", choices),
                                expected_revision=draft.revision)
    legs = await paper_book.load_plan_owned(db, user, stored.id)
    cids = [int(x["contract_id"]) for x in legs]
    sides = [str(x["action"]) for x in legs]
    qty = int(legs[0]["quantity"])

    def order(cid, side, kind, quantity=qty):
        return paper_store.NewOrder(cid, side, quantity, Decimal("10.00"), kind, AT)

    await paper_store.place(db, user, stored.id, [order(c, s, "open") for c, s in zip(cids, sides, strict=True)])
    more = [order(*args) for args in then(cids, sides, qty)]
    if more:
        await paper_store.place(db, user, stored.id, more)
    if resave_without_first:  # the definition saved again as the held subset
        current = await store.load(db, user, stored.id)
        await store.update(db, user, stored.id, await store.build_definition(db, "NIFTY", choices[1:]),
                           expected_revision=current.revision)
    monkeypatch.setattr(app_db, "get_sessionmaker", lambda: lambda: _Session(db))
    monkeypatch.setattr(broker_route, "current_user_ref", lambda: user)
    return await outcome_route.read_plan(stored.id)


def _other(side):
    return "BUY" if side == "SELL" else "SELL"


IRON_CONDOR_LEGS = 4


async def test_the_plan_is_read_while_every_leg_is_held_as_planned(db, monkeypatch):
    plan = await _read_plan_after(db, monkeypatch, lambda c, s, q: [])
    assert plan is not None and len(plan) == IRON_CONDOR_LEGS
    assert {price for _, _, price in plan.values()} == {Decimal("10.00")}


@pytest.mark.parametrize(("then", "resave"), [
    pytest.param(lambda c, s, q: [(c[0], _other(s[0]), "exit")], False, id="leg_exited"),
    pytest.param(lambda c, s, q: [(c[0], _other(s[0]), "exit")], True, id="leg_exited_and_definition_resaved"),
    pytest.param(lambda c, s, q: [(c[0], _other(s[0]), "exit", q - 1)], False, id="partial_exit"),
    pytest.param(lambda c, s, q: [(c[0], s[0], "add")], False, id="quantity_added"),
    pytest.param(lambda c, s, q: [(c[0], _other(s[0]), "exit"), (c[0], s[0], "open")], False, id="left_and_re_entered"),
])
async def test_the_plan_is_not_read_once_the_book_no_longer_holds_it_as_planned(db, monkeypatch, then, resave):
    assert await _read_plan_after(db, monkeypatch, then, resave_without_first=resave) is None
