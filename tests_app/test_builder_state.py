"""REQ-154 (issue 751) and REQ-138 AC-2 (issue 750): the builder state kept per user (migration 0070,
``ofo_app.builder_state_store``, ``routes.builder_state``).

Spec basis: REQ-154 AC-2 ("The unsaved strategy is stored on the server for the signed-in user ... restored on any
browser or device"); AC-3 ("Live prices are never stored"); AC-4 ("If the stored draft cannot be read, the builder opens
empty and says 'Your unsaved strategy could not be restored' with the reason"); REQ-138 AC-2 (settings saved per user);
ADR-339 (PROPOSED). Real PostgreSQL only; every test rolls back.
"""
from __future__ import annotations

import json
from http import HTTPStatus
from itertools import count

import pytest
from _migration_replay import round_trip_sql
from httpx import ASGITransport, AsyncClient
from ofo_app.db import get_db
from ofo_app.main import create_app
from ofo_app.routes.broker import current_user_ref
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

MIGRATION = "0070_user_builder_state.py"
DRAFT = "/api/builder/draft"
SETTINGS = "/api/builder/settings"


def _leg(**over):
    """A leg of the 3 Nov iron condor (REQ-154 AC-1 example), as the builder sends it."""
    return {"underlying": "NIFTY", "instrument_id": "NSE_FO:44001", "contract_id": 1, "symbol": "NIFTY3NOV22300PE",
            "expiry": "2026-11-03", "instrument_type": "PE", "strike": "22300.00", "lot_size": 65, "action": "BUY",
            "lots": 2, "base_lots": 1, "included": True, "planned_entry": "39.15",
            "captured_at": "2026-10-27T09:50:46+05:30", "close_at": None, "typed": False, "source": "ltp",
            "reason_code": None, "not_live": False, "fill": False} | over


def _draft(**over):
    return {"legs": [_leg()], "strategy_id": None, "strategy_revision": None, "paper_id": None, "net_key": None,
            "view": "estimated_now", "range_start": "22000", "range_end": "23500", "payoff_step": 50,
            "target_level": "22800", "target_at": "2026-10-29T09:50:00+05:30", "include_booked": False,
            "link": None} | over


_SEQ = count(1)


def _put(subject_body: dict, writer: str = "page-load-1", seq: int | None = None) -> dict:
    """The arguments of one PUT: the body, the writer and its counter."""
    return {"json": subject_body, "params": {"writer": writer, "seq": next(_SEQ) if seq is None else seq}}


def _del(subject: str = "new", writer: str = "page-load-1", seq: int | None = None) -> dict:
    return {"params": {"subject": subject, "writer": writer, "seq": next(_SEQ) if seq is None else seq}}


@pytest.fixture
async def conn(app_engine):
    """One connection whose outer transaction is always rolled back (the route's commits become savepoints)."""
    async with app_engine.connect() as c:
        outer = await c.begin()
        try:
            yield c
        finally:
            await outer.rollback()


def _client(conn, user: str = "user-a") -> AsyncClient:
    app = create_app()
    maker = async_sessionmaker(bind=conn, class_=AsyncSession, expire_on_commit=False,
                               join_transaction_mode="create_savepoint")

    async def _db():
        async with maker() as session:
            yield session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[current_user_ref] = lambda: user
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://t")


async def _stored(conn, kind: str = "draft") -> list[tuple[str, dict]]:
    rows = await conn.execute(text("SELECT user_ref, body FROM public.user_builder_state WHERE kind = :k "
                                   "AND user_ref LIKE 'user-%' ORDER BY user_ref"), {"k": kind})
    return [(r.user_ref, r.body if r.body is None or isinstance(r.body, dict) else json.loads(r.body)) for r in rows]


async def test_core_a_draft_is_kept_read_back_as_sent_and_deleted(conn):
    async with _client(conn) as c:
        r = await c.get(DRAFT)
        assert (r.status_code, r.json()["state"], r.json()["draft"]) == (HTTPStatus.OK, "none", None), r.text
        r = await c.put(DRAFT, **_put(_draft()))
        assert r.status_code == HTTPStatus.OK, r.text
        got = (await c.get(DRAFT)).json()
        assert got["state"] == "stored"
        assert got["draft"] == _draft()  # strings stay strings: "22300.00", "39.15", the capture time's offset
        r = await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=3)])))  # one row per subject: the latest write wins
        assert r.status_code == HTTPStatus.OK
        assert [len(b["legs"]) for _, b in await _stored(conn)] == [1]
        assert (await c.get(DRAFT)).json()["draft"]["legs"] == [_leg(lots=3)]
        r = await c.delete(DRAFT, **_del())
        assert (r.status_code, r.json()["state"]) == (HTTPStatus.OK, "none")
        assert (await c.get(DRAFT)).json()["state"] == "none"
        assert [b for _, b in await _stored(conn)] == [None]  # a tombstone: nothing of the strategy is left


async def _kept(c, subject: str | None = None) -> list[int] | None:
    """The lots of the draft read back, or None when the answer is 'none'."""
    got = (await c.get(DRAFT, params={} if subject is None else {"subject": subject})).json()
    return None if got["state"] == "none" else [leg["lots"] for leg in got["draft"]["legs"]]


async def test_one_draft_per_subject_and_no_write_reaches_another(conn):
    new, saved, paper = _draft(), _draft(strategy_id=7, strategy_revision=3, legs=[_leg(lots=4)]), _draft(
        paper_id=9, legs=[_leg(lots=5)])
    async with _client(conn) as c:
        for body in (new, saved, paper):
            assert (await c.put(DRAFT, **_put(body))).status_code == HTTPStatus.OK
        assert [await _kept(c, s) for s in ("new", "7", "9", "8")] == [[2], [4], [5], None]
        assert await _kept(c) == [5]  # no subject: the one written last
        await c.put(DRAFT, **_put(saved))
        assert await _kept(c) == [4]
        assert (await c.delete(DRAFT, **_del("7"))).status_code == HTTPStatus.OK
        assert [await _kept(c, s) for s in ("new", "7", "9")] == [[2], None, [5]]
        assert await _kept(c) == [5]


async def test_a_write_not_newer_than_the_last_from_the_same_writer_changes_nothing(conn):
    async with _client(conn) as c:
        await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=3)]), seq=20))
        for late in (19, 20):  # a slow older PUT lands after a newer one
            assert (await c.put(DRAFT, **_put(_draft(), seq=late))).status_code == HTTPStatus.OK
        assert await _kept(c) == [3]
        await c.delete(DRAFT, **_del(seq=19))  # an older DELETE
        assert await _kept(c) == [3]
        await c.put(DRAFT, **_put(_draft(), writer="page-load-2", seq=5))  # another writer: the latest write wins
        assert await _kept(c) == [2]
        await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=9)]), seq=18))  # still older than writer 1's own 20
        assert await _kept(c) == [2]


async def test_a_delete_leaves_a_tombstone_a_late_put_cannot_undo(conn):
    async with _client(conn) as c:
        await c.delete(DRAFT, **_del("7", seq=8))  # the DELETE overtook the very first PUT
        await c.put(DRAFT, **_put(_draft(strategy_id=7, strategy_revision=3), seq=7))
        assert (await _kept(c, "7"), await _kept(c)) == (None, None)


@pytest.mark.parametrize("params", [
    {}, {"writer": "page-load-1"}, {"writer": "x", "seq": 1}, {"writer": "page-load-1", "seq": 0}])
async def test_a_write_without_its_writer_and_counter_is_refused(conn, params):
    async with _client(conn) as c:
        refused = [await c.put(DRAFT, json=_draft(), params=params),
                   await c.delete(DRAFT, params={"subject": "new", **params}),
                   await c.delete(DRAFT, params={"writer": "page-load-1", "seq": 1})]  # no subject
        assert [r.status_code for r in refused] == [HTTPStatus.UNPROCESSABLE_ENTITY] * 3
        assert await _stored(conn) == []


async def test_every_read_and_write_is_keyed_by_the_user(conn):
    async with _client(conn, "user-a") as a, _client(conn, "user-b") as b:
        assert (await a.put(DRAFT, **_put(_draft()))).status_code == HTTPStatus.OK
        assert (await a.put(SETTINGS, json={"show_legs_as": "quantity"})).status_code == HTTPStatus.OK
        assert (await b.get(DRAFT)).json()["state"] == "none"
        assert (await b.get(SETTINGS)).json()["state"] == "none"
        assert (await b.delete(DRAFT, **_del())).status_code == HTTPStatus.OK  # deletes only b's (nothing)
        assert (await a.get(DRAFT)).json()["state"] == "stored"


@pytest.mark.parametrize("body", [
    _draft(ltp="120.00"),  # AC-3: no live price has a place to go
    _draft(legs=[_leg(ltp="120.00")]),
    _draft(legs=[_leg(quantity=130)]),
    _draft(legs=[_leg(planned_entry=39.15)]),  # money is an exact decimal STRING, never a float (ADR-008)
    _draft(legs=[_leg(strike=22300)]),
    _draft(legs=[_leg(planned_entry="1e3")]),
    _draft(legs=[_leg(lots="2")]),
    _draft(legs=[_leg(lots=0)]),
    _draft(legs=[_leg()] * 41),
    _draft(target_level="about 22800"),
    _draft(link="?draft=everything"),
])
async def test_the_body_is_a_strict_whitelist(conn, body):
    async with _client(conn) as c:
        r = await c.put(DRAFT, **_put(body))
        assert r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, r.text
        assert await _stored(conn) == []


@pytest.mark.parametrize("over", ["lots", "base_lots"])
async def test_a_draft_above_the_lots_limit_setting_is_refused_and_the_book_key_is_not(conn, over):
    """REQ-167 AC-5: the one shared check against ``limits.max_lots``; ``net_key`` is the paper book's own data."""
    async with _client(conn) as c:
        r = await c.put(DRAFT, **_put(_draft(legs=[_leg(**{over: 100_000})])))
        assert r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, r.text
        assert r.json()["what_happened"].startswith("A leg can hold at most 100 lots"), r.text
        assert await _stored(conn) == []
        held = [{"contract_id": 1, "action": "BUY", "lots": 100_000}]  # held before the limit was lowered
        r = await c.put(DRAFT, **_put(_draft(paper_id=9, net_key=held)))
        assert r.status_code == HTTPStatus.OK, r.text


@pytest.mark.parametrize("stored", [{"legs": "gone"}, {"version": 2}, _draft(legs=[_leg(ltp="1")])])
async def test_an_unreadable_stored_draft_says_so_and_is_not_wiped(conn, stored):
    await conn.execute(text("INSERT INTO public.user_builder_state (user_ref, kind, subject, body) "
                            "VALUES ('user-a', 'draft', 'new', CAST(:b AS jsonb))"), {"b": json.dumps(stored)})
    async with _client(conn) as c:
        r = await c.get(DRAFT)
        assert r.status_code == HTTPStatus.OK, r.text
        assert (r.json()["state"], r.json()["draft"]) == ("unreadable", None)
        assert r.json()["reason"] == "The stored copy is not in a form this version of the app can read."
    assert len(await _stored(conn)) == 1  # AC-4: opening never wipes it


async def test_the_lots_or_quantity_choice_is_kept_and_unreadable_is_said(conn):
    async with _client(conn) as c:
        assert (await c.get(SETTINGS)).json() == {"state": "none", "reason": None, "show_legs_as": None}
        assert (await c.put(SETTINGS, json={"show_legs_as": "quantity"})).status_code == HTTPStatus.OK
        assert (await c.get(SETTINGS)).json() == {"state": "stored", "reason": None, "show_legs_as": "quantity"}
        for bad in ({"show_legs_as": "units"}, {"show_legs_as": "lots", "theme": "x"}, {}):
            assert (await c.put(SETTINGS, json=bad)).status_code == HTTPStatus.UNPROCESSABLE_ENTITY
        await conn.execute(text("UPDATE public.user_builder_state SET body = '[]' "
                                "WHERE user_ref = 'user-a' AND kind = 'settings'"))
        assert (await c.get(SETTINGS)).json()["state"] == "unreadable"
    assert await _stored(conn) == []  # a settings write never creates a draft


async def test_updated_at_is_the_database_clock_and_moves_on_each_write(conn):
    async with _client(conn) as c:
        stamps = []
        for lots in (1, 2):
            assert (await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=lots)])))).status_code == HTTPStatus.OK
            stamps.append((await conn.execute(text("SELECT updated_at FROM public.user_builder_state "
                                                   "WHERE user_ref = 'user-a'"))).scalar_one())
        assert stamps[1] > stamps[0]


@pytest.mark.parametrize("sql", [
    "UPDATE public.user_builder_state SET user_ref = 'user-b'",
    "UPDATE public.user_builder_state SET subject = 'new'",
    "DELETE FROM public.user_builder_state",
    "UPDATE public.user_builder_state SET updated_at = now(), kind = 'draft'",
    "TRUNCATE public.user_builder_state",
])
async def test_the_app_role_cannot_rekey_or_truncate(app_engine, sql):
    async with app_engine.connect() as c:
        trans = await c.begin()
        try:
            with pytest.raises(ProgrammingError, match="permission denied"):
                await c.execute(text(sql))
        finally:
            await trans.rollback()


@pytest.mark.parametrize(("user", "kind", "subject"), [
    ("", "draft", "new"), ("user-a", "other", "new"), ("user-a", "draft", "all"), ("user-a", "settings", "new")])
async def test_an_ownerless_row_unknown_kind_or_subject_is_refused(conn, user, kind, subject):
    with pytest.raises(DBAPIError):
        await conn.execute(text("INSERT INTO public.user_builder_state (user_ref, kind, subject, body) "
                                "VALUES (:u, :k, :s, '{}')"), {"u": user, "k": kind, "s": subject})


async def test_the_downgrade_drops_the_table_and_the_upgrade_brings_it_back(admin_engine):
    _, _, down, up = round_trip_sql(MIGRATION)
    there = text("SELECT to_regclass('public.user_builder_state')")
    async with admin_engine.connect() as c:
        trans = await c.begin()
        try:
            for _ in range(2):
                for sql in down:
                    await c.execute(text(sql))
                assert (await c.execute(there)).scalar_one() is None
                for sql in up:
                    await c.execute(text(sql))
                assert (await c.execute(there)).scalar_one() is not None
        finally:
            await trans.rollback()
