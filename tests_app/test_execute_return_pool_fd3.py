"""Lane FD3 item 4 (ADR-016 to ADR-019; D-36 (c)): the real door gives its pooled connection back before EVERY Zerodha
or market wait, and the return takes the strategy lock only AFTER them. The double-order guard is unchanged:
``record_plan`` takes the lock again and re-checks (open plan, number above the highest, tag taken). Real PostgreSQL,
rolled back."""
from __future__ import annotations

from http import HTTPStatus

import pytest
from ofo_app.routes import execute as ex_route
from ofo_app.routes import execution_return as ret_route
from test_execution_return import _app_for, _data, _market, _post, _Reads, _sold, _store_plan

SEVEN = 7  # what the waited function returns


async def test_off_loop_gives_the_connection_back_before_the_thread_runs():
    seen: list[str] = []

    class Db:
        async def commit(self):
            seen.append("release")

    def wait():
        seen.append("wait")
        return 7

    req = ex_route._Request(Db(), "u", 1, "ENTRY", None, None, None, None, None)
    assert await ex_route._off_loop(req, wait) == SEVEN
    assert seen == ["release", "wait"]


@pytest.mark.usefixtures("app_engine", "order_path_on")
async def test_the_return_reads_zerodha_and_the_market_before_it_takes_the_lock(app_engine, admin_engine, monkeypatch):
    from ofo_app import adjustment_readers  # noqa: PLC0415
    from ofo_app.routes import outcome  # noqa: PLC0415
    from test_execute_route import _strategy_one  # noqa: PLC0415
    from test_strategy_store import _user  # noqa: PLC0415

    order: list[str] = []
    real_read, real_lock = ret_route._read_zerodha, ret_route.store.lock_strategy
    real_release = ret_route.release_connection

    def read(req, catalogue):
        order.append("zerodha")
        return real_read(req, catalogue)

    async def lock(*a, **k):
        order.append("lock")
        return await real_lock(*a, **k)

    async def release(db):
        order.append("release")
        return await real_release(db)

    async def iv(*_a):
        order.append("market")

    monkeypatch.setattr(ret_route, "_read_zerodha", read)
    monkeypatch.setattr(ret_route.store, "lock_strategy", lock)
    monkeypatch.setattr(ret_route, "release_connection", release)
    monkeypatch.setattr(adjustment_readers, "atm_iv_now", iv)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("TEST_CATALOGUE_DATE", "2026-10-16")
    async with admin_engine.connect() as conn:
        trans = await conn.begin()
        try:
            user = _user()
            sid = await _strategy_one(conn, user, app_engine.url.username)
            await _store_plan(conn, user, sid, ("ENTRY", "SELL", "5.45"))
            reads = _Reads("122104", orders=_sold(_data("orders-122104")), trades=_sold(_data("trades-122104")))
            app = _app_for(conn, user, reads)
            from test_execution_return import ENTRY_SPOT  # noqa: PLC0415
            app.dependency_overrides[outcome.get_market_context] = lambda: _market(ENTRY_SPOT)
            order.clear()  # the setup above locks too
            resp = await _post(app, sid)
            assert resp.status_code == HTTPStatus.OK, resp.text
        finally:
            await trans.rollback()
    assert order.index("release") < order.index("zerodha") < order.index("market") < order.index("lock"), order


@pytest.mark.usefixtures("app_engine", "order_path_on")
async def test_every_zerodha_read_of_the_real_execute_door_follows_a_release(app_engine, admin_engine, monkeypatch):
    """#603 item 1: between a database statement and any Zerodha read of one Execute press there is a release."""
    from sqlalchemy.ext.asyncio import AsyncSession  # noqa: PLC0415
    from test_execute_route import (  # noqa: PLC0415
        AT,
        RATES,
        _Quotes,
        _Replay,
        _session_for,
        _strategy_one,
    )
    from test_execute_route import (  # noqa: PLC0415
        _post as press,
    )
    from test_strategy_followups import _ConnMaker  # noqa: PLC0415
    from test_strategy_store import _app, _user  # noqa: PLC0415

    events: list[str] = []
    real_release, real_execute = ex_route.release_connection, AsyncSession.execute

    async def release(db):
        await real_release(db)
        events.append("release")

    async def statement(self, *a, **k):
        events.append("db")
        return await real_execute(self, *a, **k)

    class Calls(list):
        def append(self, url):
            events.append("zerodha")
            super().append(url)

    monkeypatch.setattr(ex_route, "release_connection", release)
    monkeypatch.setattr(AsyncSession, "execute", statement)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("TEST_CATALOGUE_DATE", "2026-10-16")
    async with admin_engine.connect() as conn:
        trans = await conn.begin()
        try:
            user = _user()
            sid = await _strategy_one(conn, user, app_engine.url.username)
            app = _app(_ConnMaker(conn), user)
            app.dependency_overrides[ex_route.get_quote_reader] = _Quotes
            app.dependency_overrides[ex_route.get_execute_clock] = lambda: (lambda: AT)
            app.dependency_overrides[ex_route.load_charge_rates] = lambda: RATES
            replay = _Replay(funds="1003", basket_total="354.25", orders=None, positions="positions-151006")
            replay.calls = Calls()
            app.dependency_overrides[ex_route.get_kite_session] = lambda: _session_for(replay)
            resp = await press(app, sid, "ENTRY")
            assert resp.status_code == HTTPStatus.OK, resp.text
        finally:
            await trans.rollback()
    reads = [i for i, e in enumerate(events) if e == "zerodha"]
    assert len(reads) == 7  # noqa: PLR2004 - KITE_READS_PER_EXECUTE: orders, quote, 2x funds, 2x margin, positions
    for i in reads:
        before = next((e for e in reversed(events[:i]) if e != "zerodha"), None)
        assert before == "release", (i, events)
