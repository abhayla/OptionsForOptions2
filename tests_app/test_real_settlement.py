"""GC-ICGUIDE g22 (audit C6): the real-strategy expiry step names every expired held leg; it never guesses a price.

Spec basis: ADR-083 (an expired leg is closed at the exchange settlement price; the source is unproven, so no price is
guessed), REQ-060 AC-2, ADR-016..019 (no silent fix). Real input: the recorded catalogue fixture of
test_execution_plan_store (REAL_SYMBOL NIFTY26O1322800CE, expiry 13 Oct 2026). DB tests need TEST_DATABASE_URL and
skip locally without it (CI's PostgreSQL); each runs inside a rolled-back transaction.
"""
from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.timeutil import IST
from ofo_app import (
    catalogue_refresh,
    last_close_store,
    live_market,
    main,
    paper_monitor,
    paper_settlement,
    worker_watch,
)
from ofo_app import order_book_store as books
from ofo_app import real_settlement as rs
from test_execution_plan_store import REAL_INSTRUMENT, _Tx
from test_order_book_store import _holding

AFTER = datetime.datetime(2026, 10, 14, 10, 0, tzinfo=IST)  # the day after the 13 Oct expiry
BEFORE = datetime.datetime(2026, 10, 1, 10, 0, tzinfo=IST)


async def _mine(tx, now, price_of=rs.no_stored_price):
    run = await rs.settle_expired_real(tx.conn, now, price_of)
    return run, [leg for leg in run.legs if leg.strategy_id == tx.strategy_id]


async def test_core_an_expired_real_leg_is_named_awaiting_settlement(app_engine):
    """Core: before the step nothing named the leg (0 callers); now one run names it AWAITING with the reason."""
    async with _Tx(app_engine) as tx:
        await books.record_adopted(tx.conn, tx.user, tx.strategy_id, _holding())
        _, mine = await _mine(tx, AFTER)
        assert [(leg.instrument_id, leg.units, leg.state, leg.reason) for leg in mine] == [
            (REAL_INSTRUMENT, 65, rs.AWAITING, rs.REASON_NO_PRICE)]
        assert mine[0].expiry == datetime.date(2026, 10, 13)


async def test_a_leg_on_a_live_contract_is_not_named(app_engine):
    async with _Tx(app_engine) as tx:
        await books.record_adopted(tx.conn, tx.user, tx.strategy_id, _holding())
        assert (await _mine(tx, BEFORE))[1] == []


async def test_price_stated_is_reported_priced_and_nothing_is_written(app_engine):
    async with _Tx(app_engine) as tx:
        await books.record_adopted(tx.conn, tx.user, tx.strategy_id, _holding())
        _, mine = await _mine(tx, AFTER, lambda _c: D("12.50"))
        assert [(leg.state, leg.reason) for leg in mine] == [(rs.PRICED, rs.REASON_NO_TABLE)]
        assert len(await books.adopted_for(tx.conn, tx.user, tx.strategy_id)) == 1


async def test_contract_not_in_the_catalogue_is_awaiting_with_its_own_reason(app_engine, monkeypatch):
    class Empty:
        def get(self, _id):
            return None

    async def empty(_conn):
        return Empty()

    async with _Tx(app_engine) as tx:
        await books.record_adopted(tx.conn, tx.user, tx.strategy_id, _holding())
        monkeypatch.setattr(rs, "load_catalogue", empty)
        _, mine = await _mine(tx, AFTER)
        assert [(leg.state, leg.reason) for leg in mine] == [(rs.AWAITING, rs.REASON_NO_CONTRACT)]


async def test_a_failed_read_writes_nothing_and_lists_the_strategy(app_engine, monkeypatch):
    async def boom(*_a):
        raise RuntimeError("db hiccup")

    async with _Tx(app_engine) as tx:
        await books.record_adopted(tx.conn, tx.user, tx.strategy_id, _holding())
        monkeypatch.setattr(rs.books, "adopted_for", boom)
        run, mine = await _mine(tx, AFTER)
        assert tx.strategy_id in run.failed and mine == []


async def test_a_second_run_answers_the_same_and_changes_nothing(app_engine):
    async with _Tx(app_engine) as tx:
        await books.record_adopted(tx.conn, tx.user, tx.strategy_id, _holding())
        first = (await _mine(tx, AFTER))[1]
        assert (await _mine(tx, AFTER))[1] == first


@pytest.mark.parametrize("live", [True, False], ids=["live", "market-off"])
async def test_main_starts_and_stops_the_real_step(monkeypatch, caplog, live):
    """The real ``main._lifespan`` and the real ``start_if`` / ``stop``: live, the step is started once, runs while the
    app serves and is cancelled by the real stop on shutdown; with the market off it is never started."""
    market = _Market()
    started: list[asyncio.Task[None]] = []
    stopped: list[object] = []
    real_stop = rs.stop

    def start() -> asyncio.Task[None]:  # only the job's body is replaced: no database, no clock
        started.append(asyncio.create_task(asyncio.sleep(60)))
        return started[-1]

    async def stop(task) -> None:
        stopped.append(task)
        await real_stop(task)

    async def nothing(*_args) -> None:
        pass

    monkeypatch.setattr(rs, "start", start)
    monkeypatch.setattr(rs, "stop", stop)
    monkeypatch.setattr(main._egress, "installed", lambda: True)
    monkeypatch.setattr(main, "verify_pool_budget", nothing)
    monkeypatch.setattr(main, "close_db", nothing)
    monkeypatch.setattr(live_market, "live_requested", lambda: live)
    monkeypatch.setattr(live_market, "LiveMarket", lambda: market)
    monkeypatch.setattr(live_market, "_current", None)
    monkeypatch.setattr(catalogue_refresh, "refresh_requested", lambda: False)
    for module, attr in ((last_close_store, "start"), (worker_watch, "start_if"), (paper_settlement, "start"),
                         (paper_monitor, "start")):
        monkeypatch.setattr(module, attr, lambda *_args: None)
    app = SimpleNamespace(state=SimpleNamespace(broker=SimpleNamespace(config=None)))

    try:
        async with main._lifespan(app):
            assert len(started) == (1 if live else 0) and stopped == []
            assert not any(task.done() for task in started)
        assert stopped == (started if live else [None])
        assert all(task.cancelled() for task in started)
        assert market.closed is live
        assert not [m for m in caplog.messages if m.startswith("shutdown step")]
    finally:
        for task in started:
            task.cancel()


class _Market:
    state = None
    closed = False

    async def start(self, _config) -> None:
        pass

    async def close(self) -> None:
        self.closed = True
