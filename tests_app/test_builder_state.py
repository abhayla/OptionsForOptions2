"""REQ-154 (issue 751) and REQ-138 AC-2 (issue 750): the builder state kept per user (migration 0070,
``ofo_app.builder_state_store``, ``routes.builder_state``).

Spec basis: REQ-154 AC-2 ("The unsaved strategy is stored on the server for the signed-in user ... restored on any
browser or device"); AC-3 ("Live prices are never stored"); AC-4 ("If the stored draft cannot be read, the builder opens
empty and says 'Your unsaved strategy could not be restored' with the reason"); REQ-138 AC-2 (settings saved per user);
ADR-339 (PROPOSED): one kept NEW strategy per user, changed only by a sender that holds it, and saved as a strategy at
most once (issue 985). Real PostgreSQL only; every test rolls back.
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
from test_strategy_followups import _ConnMaker
from test_strategy_store import LOT, _app, _body, _user, _with_draft
from test_strategy_store import _client as _strategy_client

MIGRATION = "0070_user_builder_state.py"
DRAFT = "/api/builder/draft"
SETTINGS = "/api/builder/settings"


def _leg(**over):
    """A leg of the 3 Nov iron condor (REQ-154 AC-1 example), as the builder sends it."""
    return {"underlying": "NIFTY", "instrument_id": "NSE_FO:44001", "contract_id": 1, "symbol": "NIFTY3NOV22300PE",
            "expiry": "2026-11-03", "instrument_type": "PE", "strike": "22300.00", "lot_size": 65, "action": "BUY",
            "lots": 2, "base_lots": 1, "included": True, "planned_entry": "39.15",
            "captured_at": "2026-10-27T09:50:46+05:30", "close_at": None, "typed": False, "source": "ltp",
            "reason_code": None, "not_live": False} | over


def _draft(**over):
    return {"legs": [_leg()], "view": "estimated_now", "range_start": "22000", "range_end": "23500", "payoff_step": 50,
            "target_level": "22800", "target_at": "2026-10-29T09:50:00+05:30", "include_booked": False,
            "link": None} | over


_SEQ = count(1)


def _put(body: dict, writer: str = "page-load-1", seq: int | None = None, holds: int = 0) -> dict:
    """The arguments of one PUT: the body, the writer, its counter and the copy version it holds (0: none)."""
    return {"json": body, "params": {"writer": writer, "seq": next(_SEQ) if seq is None else seq, "holds": holds}}


def _del(writer: str = "page-load-1", seq: int | None = None, holds: int = 0) -> dict:
    return {"params": {"writer": writer, "seq": next(_SEQ) if seq is None else seq, "holds": holds}}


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
        copy_id = r.json()["copy_id"]
        got = (await c.get(DRAFT)).json()
        assert (got["state"], got["copy_id"], got["version"]) == ("stored", copy_id, 1)
        assert got["draft"] == _draft()  # strings stay strings: "22300.00", "39.15", the capture time's offset
        r = await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=3)]), holds=1))  # one row per user
        assert (r.json()["state"], r.json()["copy_id"], r.json()["version"]) == ("stored", copy_id, 2)
        assert [len(b["legs"]) for _, b in await _stored(conn)] == [1]
        assert (await c.get(DRAFT)).json()["draft"]["legs"] == [_leg(lots=3)]
        r = await c.delete(DRAFT, **_del(holds=2))
        assert (r.status_code, r.json()["state"]) == (HTTPStatus.OK, "none")
        assert (await c.get(DRAFT)).json()["state"] == "none"
        assert [b for _, b in await _stored(conn)] == [None]  # a tombstone: nothing of the strategy is left
        r = await c.put(DRAFT, **_put(_draft()))  # with nothing kept, a page holding nothing may make a new copy
        assert r.json()["state"] == "stored" and r.json()["copy_id"] != copy_id


async def _kept(c) -> list[int] | None:
    """The lots of the draft read back, or None when the answer is 'none'."""
    got = (await c.get(DRAFT)).json()
    return None if got["state"] == "none" else [leg["lots"] for leg in got["draft"]["legs"]]


@pytest.mark.parametrize("holds", [0, 1])
async def test_985_3_a_page_that_does_not_hold_the_copy_removes_and_overwrites_nothing(conn, holds):
    async with _client(conn) as c:
        await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=3)]), writer="page-load-a"))
        r = await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=4)]), writer="page-load-b", holds=1))  # b restored it
        assert r.json()["state"] == "stored"
        removed = await c.delete(DRAFT, **_del(writer="page-load-a", holds=holds))
        written = await c.put(DRAFT, **_put(_draft(), writer="page-load-a", holds=holds))
        assert [removed.json()["state"], written.json()["state"]] == ["refused", "refused"]
        assert await _kept(c) == [4]


async def test_985_7_a_retried_removal_leaves_a_newer_copy_from_another_page(conn):
    async with _client(conn) as c:
        await c.put(DRAFT, **_put(_draft(), writer="page-load-a"))  # version 1; its removal then failed
        await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=7)]), writer="page-load-b", holds=1))
        r = await c.delete(DRAFT, **_del(writer="page-load-a", holds=1))
        assert r.json()["state"] == "refused"
        assert await _kept(c) == [7]


async def test_a_write_not_newer_than_the_last_from_the_same_writer_changes_nothing(conn):
    async with _client(conn) as c:
        await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=3)]), seq=20))
        for late in (19, 20):  # a slow older PUT lands after a newer one; it is ignored, not "another tab"
            r = await c.put(DRAFT, **_put(_draft(), seq=late, holds=1))
            assert (r.status_code, r.json()["state"]) == (HTTPStatus.OK, "stored")
        assert await _kept(c) == [3]
        await c.delete(DRAFT, **_del(seq=19, holds=1))  # an older DELETE
        assert await _kept(c) == [3]
        r = await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=5)]), seq=21))  # its own write sent before the reply came
        assert (r.json()["state"], await _kept(c)) == ("stored", [5])


async def test_a_delete_leaves_a_tombstone_a_late_put_cannot_undo(conn):
    async with _client(conn) as c:
        await c.delete(DRAFT, **_del(seq=8))  # nothing kept yet: nothing to tombstone or a DELETE that overtook a PUT
        await c.put(DRAFT, **_put(_draft(), seq=7))
        assert await _kept(c) is None


@pytest.mark.parametrize("params", [
    {}, {"writer": "page-load-1"}, {"writer": "x", "seq": 1, "holds": 0},
    {"writer": "page-load-1", "seq": 0, "holds": 0},
    {"writer": "page-load-1", "seq": 1}])
async def test_a_write_without_its_writer_counter_and_held_version_is_refused(conn, params):
    async with _client(conn) as c:
        refused = [await c.put(DRAFT, json=_draft(), params=params), await c.delete(DRAFT, params=params)]
        assert [r.status_code for r in refused] == [HTTPStatus.UNPROCESSABLE_ENTITY] * 2
        assert await _stored(conn) == []


# ---- the copy becomes a saved strategy at most once (POST /strategies with kept_copy) --------------------------------


def _kept_of(ids: dict[str, int], lots: int = 1) -> dict:
    """The kept copy of the four legs ``_body`` saves."""
    return _draft(legs=[_leg(contract_id=x["contract_id"], action=x["action"], lots=lots, base_lots=None, lot_size=LOT)
                        for x in _body(ids)["legs"]])


def _save(ids: dict[str, int], copy: dict, writer: str, holds: int, seq: int | None = None) -> dict:
    return _body(ids) | {"kept_copy": {"id": copy["copy_id"], "version": holds, "writer": writer,
                                       "seq": next(_SEQ) if seq is None else seq}}


@pytest.fixture
async def saving(app_engine):
    """(connection, the contract ids, a client of the whole app) for one user; rolled back."""
    async with app_engine.connect() as c:
        trans = await c.begin()
        try:
            ids, _ = await _with_draft(c, user := _user())
            async with _strategy_client(_app(_ConnMaker(c), user)) as ac:
                yield c, ids, ac
        finally:
            await trans.rollback()


API_DRAFT = "/builder/draft"


async def _count(ac) -> int:
    return len((await ac.get("/strategies")).json()["strategies"])


async def test_985_1_the_same_copy_saved_again_makes_no_second_strategy(saving):
    _, ids, ac = saving
    copy = (await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids), writer="page-load-a"))).json()
    before = await _count(ac)
    first = await ac.post("/strategies", json=_save(ids, copy, "page-load-a", 1))
    assert first.status_code == HTTPStatus.CREATED, first.text
    assert (await ac.get("/api" + API_DRAFT)).json()["state"] == "none"  # removed in the same request
    again = await ac.post("/strategies", json=_save(ids, copy, "page-load-b", 1))  # the reloaded page
    assert again.status_code == HTTPStatus.CREATED, again.text
    assert (again.json()["id"], again.json()["already_saved"]) == (first.json()["id"], True)
    assert "already_saved" not in first.json()
    assert await _count(ac) == before + 1


async def test_985_10_after_a_save_an_old_page_cannot_bring_the_copy_back(saving):
    _, ids, ac = saving
    copy = (await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids), writer="page-load-a"))).json()
    saved = await ac.post("/strategies", json=_save(ids, copy, "page-load-b", 1))  # b restored it and saved
    assert saved.status_code == HTTPStatus.CREATED, saved.text
    late = await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids, lots=2), writer="page-load-a", holds=1))
    assert late.json()["state"] == "refused"
    assert (await ac.get("/api" + API_DRAFT)).json()["state"] == "none"


async def test_985_3_a_stale_pages_save_leaves_the_newer_copy_which_can_still_be_saved(saving):
    _, ids, ac = saving
    copy = (await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids), writer="page-load-a"))).json()
    await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids, lots=2), writer="page-load-b", holds=1))
    before = await _count(ac)
    stale = await ac.post("/strategies", json=_save(ids, copy, "page-load-a", 1))
    assert stale.status_code == HTTPStatus.CREATED, stale.text
    got = (await ac.get("/api" + API_DRAFT)).json()
    assert (got["state"], got["version"], [x["lots"] for x in got["draft"]["legs"]]) == ("stored", 2, [2] * 4)
    newer = await ac.post("/strategies", json=_save(ids, copy, "page-load-b", 2))  # other legs: its own strategy
    assert newer.status_code == HTTPStatus.CREATED, newer.text
    assert await _count(ac) == before + 2
    assert (await ac.get("/api" + API_DRAFT)).json()["state"] == "none"


async def test_985_1_a_save_still_counts_when_the_reloaded_page_wrote_the_same_legs_first(saving):
    _, ids, ac = saving
    copy = (await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids), writer="page-load-a"))).json()
    await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids), writer="page-load-b", holds=1))  # before a's Save landed
    first = await ac.post("/strategies", json=_save(ids, copy, "page-load-a", 1))
    again = await ac.post("/strategies", json=_save(ids, copy, "page-load-b", 2))
    assert (again.json()["id"], again.json()["already_saved"]) == (first.json()["id"], True), again.text


async def test_a_save_that_is_refused_keeps_the_copy(saving):
    _, ids, ac = saving
    copy = (await ac.put("/api" + API_DRAFT, **_put(_kept_of(ids), writer="page-load-a"))).json()
    refused = await ac.post("/strategies", json=_save(ids, copy, "page-load-a", 1) | {"name": ""})
    assert refused.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, refused.text
    assert (await ac.get("/api" + API_DRAFT)).json()["state"] == "stored"


async def test_every_read_and_write_is_keyed_by_the_user(conn):
    async with _client(conn, "user-a") as a, _client(conn, "user-b") as b:
        assert (await a.put(DRAFT, **_put(_draft()))).status_code == HTTPStatus.OK
        assert (await a.put(SETTINGS, json={"show_legs_as": "quantity"})).status_code == HTTPStatus.OK
        assert (await b.get(DRAFT)).json()["state"] == "none"
        assert (await b.get(SETTINGS)).json()["state"] == "none"
        assert (await b.delete(DRAFT, **_del(holds=1))).status_code == HTTPStatus.OK  # deletes only b's (nothing)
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
    _draft(strategy_id=7),  # ADR-339 (4): a saved, paper or real trade has no place in the kept copy
    _draft(paper_id=9),
])
async def test_the_body_is_a_strict_whitelist(conn, body):
    async with _client(conn) as c:
        r = await c.put(DRAFT, **_put(body))
        assert r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, r.text
        assert await _stored(conn) == []


@pytest.mark.parametrize("over", ["lots", "base_lots"])
async def test_a_draft_above_the_lots_limit_setting_is_refused(conn, over):
    """REQ-167 AC-5: the one shared check against ``limits.max_lots``."""
    async with _client(conn) as c:
        r = await c.put(DRAFT, **_put(_draft(legs=[_leg(**{over: 100_000})])))
        assert r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, r.text
        assert r.json()["what_happened"].startswith("A leg can hold at most 100 lots"), r.text
        assert await _stored(conn) == []


@pytest.mark.parametrize("stored", [{"legs": "gone"}, {"version": 2}, _draft(legs=[_leg(ltp="1")])])
async def test_an_unreadable_stored_draft_says_so_and_is_not_wiped(conn, stored):
    await conn.execute(text("INSERT INTO public.user_builder_state (user_ref, kind, body, copy_id) "
                            "VALUES ('user-a', 'draft', CAST(:b AS jsonb), 'c1')"), {"b": json.dumps(stored)})
    async with _client(conn) as c:
        r = await c.get(DRAFT)
        assert r.status_code == HTTPStatus.OK, r.text
        assert (r.json()["state"], r.json()["draft"], r.json()["version"]) == ("unreadable", None, 1)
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
            reply = await c.put(DRAFT, **_put(_draft(legs=[_leg(lots=lots)]), holds=lots - 1))
            assert reply.status_code == HTTPStatus.OK
            stamps.append((await conn.execute(text("SELECT updated_at FROM public.user_builder_state "
                                                   "WHERE user_ref = 'user-a'"))).scalar_one())
        assert stamps[1] > stamps[0]


@pytest.mark.parametrize("sql", [
    "UPDATE public.user_builder_state SET user_ref = 'user-b'",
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


@pytest.mark.parametrize(("user", "kind", "body"), [("", "draft", "{}"), ("user-a", "other", "{}"),
                                                    ("user-a", "settings", None)])
async def test_an_ownerless_row_unknown_kind_or_empty_setting_is_refused(conn, user, kind, body):
    with pytest.raises(DBAPIError):
        await conn.execute(text("INSERT INTO public.user_builder_state (user_ref, kind, body) "
                                "VALUES (:u, :k, CAST(:b AS jsonb))"), {"u": user, "k": kind, "b": body})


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
