"""#927 item 3: the history and last-close stores run their own engines. A link gone silent, under a pooled connection
or under a statement in flight, must not leave a call that never returns (each call waits on ``.result()`` with no limit
of its own). A local TCP proxy stands for the network (``test_db_dropped_connection``)."""
from __future__ import annotations

import asyncio
import datetime
import logging
import threading

import pytest
from ofo_app import db, history_store, last_close_store
from ofo_app.config import get_settings
from sqlalchemy import event

from tests_app.test_db_dropped_connection import HELD_SECONDS, proxied  # noqa: F401 - a fixture

DAY = datetime.date(2026, 10, 8)
STORES = {
    "history": (history_store, "PostgresHistoryStore", lambda store: store.day_status(DAY)),
    "last_close": (last_close_store, "PostgresLastCloseStore", lambda store: store.read_latest(["NONE"])),
}


async def _answered(call) -> BaseException | None:
    """The blocking ``call``, on a worker thread, must END inside HELD_SECONDS; what it raised, or None."""
    task = asyncio.ensure_future(asyncio.to_thread(call))
    done, _ = await asyncio.wait({task}, timeout=HELD_SECONDS)
    assert done, "the store call on the silent link never returned"
    return task.exception()


@pytest.mark.parametrize("name", STORES)
async def test_the_next_call_after_a_pooled_connection_went_silent_is_answered(proxied, name):  # noqa: F811
    module, cls, read = STORES[name]
    store = getattr(module, cls)(get_settings().DATABASE_URL)
    assert await _answered(lambda: read(store)) is None
    proxied.blackhole()
    assert await _answered(lambda: read(store)) is None
    await asyncio.to_thread(store.close)


@pytest.mark.parametrize("name", STORES)
async def test_a_link_that_goes_silent_during_a_statement_raises_and_the_store_recovers(proxied, monkeypatch, name):  # noqa: F811
    module, cls, read = STORES[name]
    monkeypatch.setattr(module, "_COMMAND_TIMEOUT_S", 1)
    store = getattr(module, cls)(get_settings().DATABASE_URL, down_backoff_s=0)
    silence_next = []

    def before(*_args):
        if silence_next:
            silence_next.clear()
            proxied.blackhole()

    assert await _answered(lambda: read(store)) is None
    event.listen(store._engine.sync_engine, "before_cursor_execute", before)
    silence_next.append(True)
    assert isinstance(await _answered(lambda: read(store)), TimeoutError)
    assert store._engine.pool.checkedout() == 0
    assert await _answered(lambda: read(store)) is None
    await asyncio.to_thread(store.close)


@pytest.mark.parametrize("name", STORES)
async def test_a_store_closes_at_once_while_its_cancel_request_is_unanswered(proxied, monkeypatch, caplog, name):  # noqa: F811
    """The request is not on the store's own loop: stopping that loop neither waits for it nor destroys it."""
    module, cls, read = STORES[name]
    monkeypatch.setattr(module, "_COMMAND_TIMEOUT_S", 1)
    monkeypatch.setattr(db, "CANCEL_SEND_TIMEOUT_S", 3)
    store = getattr(module, cls)(get_settings().DATABASE_URL, down_backoff_s=0)
    silence_next = []

    def before(*_args):
        if silence_next:
            silence_next.clear()
            proxied.blackhole()
            proxied.mute_new = True

    assert await _answered(lambda: read(store)) is None
    event.listen(store._engine.sync_engine, "before_cursor_execute", before)
    silence_next.append(True)
    assert isinstance(await _answered(lambda: read(store)), TimeoutError)
    (thread,) = [t for t in threading.enumerate() if t.name == db.CANCEL_THREAD_NAME]
    assert await _answered(store.close) is None
    assert thread.is_alive()
    await asyncio.to_thread(thread.join, HELD_SECONDS)
    assert not thread.is_alive()
    assert not [r for r in caplog.records if r.name == "asyncio" and r.levelno >= logging.ERROR]
