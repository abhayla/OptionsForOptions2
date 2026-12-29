"""#631: a pooled connection that died (closed by the server or network, or silently black-holed as a broken SSH tunnel
leaves it) must not fail the next request. A local TCP proxy stands for the network; the engine is the app's own."""
from __future__ import annotations

import asyncio
import contextlib
import gc
import inspect
import logging
import os
import re
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit

import pytest
from asyncpg import connect_utils
from ofo_app import (
    catalogue_refresh,
    catalogue_store,
    db,
    errors,
    last_close_store,
    live_market,
    main,
    order_book_store,
    paper_monitor,
    paper_settlement,
    real_settlement,
    worker_watch,
)
from ofo_app.config import get_settings
from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

HELD_SECONDS = 20  # a request must be answered well inside this on a black-holed connection
SESSION_TRIPS = 3  # BEGIN, the statement, COMMIT


class Proxy:
    """Forwards to the real PostgreSQL. ``cut`` closes every open link; ``blackhole`` keeps them open and silent."""

    def __init__(self, host: str, port: int) -> None:
        self.host, self.port = host, port
        self.links: list[tuple[asyncio.StreamWriter, asyncio.StreamWriter, list]] = []
        self.sent: list[bytes] = []  # what the app sent, one entry per wait for an answer (a wire round trip)
        self.delay = 0.0  # seconds added in each direction (a slow but working link)
        self.mute_new = False  # links opened from now on are silent too (a link that is wholly gone)

    async def start(self) -> int:
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        return self.server.sockets[0].getsockname()[1]

    async def _serve(self, reader, writer) -> None:
        up_reader, up_writer = await asyncio.open_connection(self.host, self.port)
        dead: list = [True] if self.mute_new else []
        self.links.append((writer, up_writer, dead))

        async def pump(src, dst, log=None):
            loop = asyncio.get_running_loop()
            late: asyncio.Queue = asyncio.Queue()  # (when due, data); None data is the end of the stream

            async def deliver():
                while True:
                    due, data = await late.get()
                    await asyncio.sleep(max(0.0, due - loop.time()))
                    if data is None:
                        return
                    if not dead:
                        dst.write(data)
                        await dst.drain()

            delivering = asyncio.ensure_future(deliver())
            try:
                while data := await src.read(65536):
                    if log is not None:
                        log.append(data)
                    late.put_nowait((loop.time() + self.delay, data))
            finally:
                late.put_nowait((loop.time() + self.delay, None))
                with contextlib.suppress(Exception):
                    await delivering
                dst.close()
        await asyncio.gather(pump(reader, up_writer, self.sent), pump(up_reader, writer), return_exceptions=True)

    async def cut(self) -> None:
        for a, b, _ in self.links:
            a.transport.abort()
            b.transport.abort()
        self.links.clear()
        await asyncio.sleep(0.2)

    def blackhole(self) -> None:  # the links open now go silent; new ones work
        for _, _, dead in self.links:
            dead.append(True)


@pytest.fixture
async def proxied(app_engine, monkeypatch):
    url = urlsplit(app_engine.url.render_as_string(hide_password=False))
    proxy = Proxy(url.hostname, url.port or 5432)
    port = await proxy.start()
    netloc = f"{url.netloc.rsplit('@', 1)[0]}@127.0.0.1:{port}"
    monkeypatch.setenv("DATABASE_URL", urlunsplit(url._replace(netloc=netloc)))
    for f in (get_settings, db.get_engine, db.get_sessionmaker):
        f.cache_clear()
    yield proxy
    for a, b, _ in proxy.links:
        a.transport.abort()
        b.transport.abort()
    proxy.server.close()
    await db.get_engine().dispose()
    for f in (get_settings, db.get_engine, db.get_sessionmaker):
        f.cache_clear()


async def _read() -> int:
    async with db.get_sessionmaker()() as session:
        return (await session.execute(text("SELECT 1"))).scalar_one()


async def test_the_next_request_after_a_dropped_connection_succeeds(proxied):
    assert await _read() == 1
    await proxied.cut()
    assert await _read() == 1


async def test_the_next_request_after_a_silently_dead_connection_is_answered(proxied):
    assert await _read() == 1
    proxied.blackhole()
    assert await asyncio.wait_for(_read(), HELD_SECONDS) == 1


async def test_two_pooled_connections_that_both_went_silent_do_not_fail_a_request(proxied):
    async with db.get_sessionmaker()() as a, db.get_sessionmaker()() as b:
        await a.execute(text("SELECT 1"))
        await b.execute(text("SELECT 1"))
    proxied.blackhole()
    assert await asyncio.wait_for(_read(), HELD_SECONDS) == 1
    assert await asyncio.wait_for(_read(), HELD_SECONDS) == 1


async def test_a_request_given_up_during_the_test_of_a_dead_connection_frees_its_slot(proxied):
    """A caller with a shorter limit than the ping (the app's 2 s catalogue read) must not hang on the dead link."""
    assert await _read() == 1
    proxied.blackhole()
    given_up = asyncio.ensure_future(asyncio.wait_for(_read(), 1))
    done, _ = await asyncio.wait({given_up}, timeout=HELD_SECONDS)
    assert done and isinstance(given_up.exception(), TimeoutError), "the given-up request never returned"
    assert db.get_engine().pool.checkedout() == 0 and await _read() == 1


async def _bounded(work) -> BaseException:
    """``work`` must END by itself inside HELD_SECONDS (never cancelled by the test, which would mask a hang)."""
    task = asyncio.ensure_future(work)
    done, _ = await asyncio.wait({task}, timeout=HELD_SECONDS)
    assert done, "the call on the silent link never returned"
    return task.exception()


async def _assert_slot_free_and_next_use_works() -> None:
    assert db.get_engine().pool.checkedout() == 0
    assert await asyncio.wait_for(_read(), HELD_SECONDS) == 1


@pytest.mark.parametrize("step", ["statement", "commit"])
async def test_a_link_that_goes_silent_during_a_statement_or_commit_raises_and_frees_the_slot(
        proxied, monkeypatch, step):
    """#927 item 2: nothing else bounds this wait; the server's statement limit cannot reach a silent link."""
    monkeypatch.setattr(db, "COMMAND_TIMEOUT_S", 1)

    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT 1"))
            proxied.blackhole()
            await (session.execute(text("SELECT 2")) if step == "statement" else session.commit())

    raised = await _bounded(work())
    # a caller catches SQLAlchemyError (a catalogue sentence, never a bare 500) or TimeoutError: both must hold
    assert isinstance(raised, TimeoutError) and isinstance(raised, SQLAlchemyError), repr(raised)
    assert raised.connection_invalidated and not errors.busy_database_error(raised)
    await _assert_slot_free_and_next_use_works()


async def test_a_caller_that_gives_up_during_a_statement_on_a_silent_link_gets_its_answer(proxied):
    """A shorter limit of the caller (a cancel) must not then wait on a graceful close that never returns."""
    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT 1"))
            proxied.blackhole()
            async with asyncio.timeout(1):
                await session.execute(text("SELECT 2"))

    raised = await _bounded(work())
    assert isinstance(raised, TimeoutError) and not isinstance(raised, SQLAlchemyError)  # a cancel is not converted
    await _assert_slot_free_and_next_use_works()


_LOCK_KEY = 927_631
_FREED_WITHIN = 10  # well under the role's 30 s statement limit, which would free the lock by itself


async def _lock_is_freed(direct, within: int = _FREED_WITHIN) -> bool:
    """Polls from a connection of its own until the advisory lock can be taken, or ``within`` seconds have passed."""
    async with direct.connect() as other:
        for _ in range(within * 10):
            if (await other.execute(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})).scalar_one():
                return True
            await other.rollback()
            await asyncio.sleep(0.1)
    return False


@pytest.mark.parametrize("how", ["cancel", "client timeout"])
async def test_an_abandoned_statement_on_a_healthy_link_is_cancelled_on_the_server(proxied, app_engine, monkeypatch,
                                                                                   how):
    """Aborting at once drops asyncpg's cancel request: the server would run on, keeping its locks and role slot."""
    if how == "client timeout":
        monkeypatch.setattr(db, "COMMAND_TIMEOUT_S", 1)

    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})
            slow = session.execute(text("SELECT pg_sleep(25)"))
            if how == "cancel":
                async with asyncio.timeout(1):
                    await slow
            else:
                await slow

    assert isinstance(await _bounded(work()), TimeoutError)
    assert await _lock_is_freed(app_engine), "the abandoned statement still holds its lock"
    await _assert_slot_free_and_next_use_works()


@pytest.mark.parametrize("turns", [0, 1, 3], ids=["not yet run", "one turn", "three turns"])
async def test_a_loop_that_ends_at_once_still_gets_the_cancel_out(app_engine, turns):
    """The background role and the scripts are ``asyncio.run`` with no ``close_db``: the shutdown cancels the request's
    task, whether it has had no, one or a few turns of the loop."""
    url = app_engine.url.render_as_string(hide_password=False)

    async def abandon() -> None:
        engine = create_async_engine(url)
        db.guard_engine(engine)
        with contextlib.suppress(TimeoutError):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})
                async with asyncio.timeout(0.5):
                    await conn.execute(text("SELECT pg_sleep(25)"))
        for _ in range(turns):
            await asyncio.sleep(0)

    await asyncio.wait_for(asyncio.to_thread(lambda: asyncio.run(abandon())), HELD_SECONDS)
    assert await _lock_is_freed(app_engine), "the abandoned statement still holds its lock"


SLOW_ONE_WAY_S = 0.5  # about 1 s round trip


@pytest.mark.parametrize("how", ["cancel", "client timeout"])
async def test_an_abandoned_statement_on_a_slow_working_link_is_cancelled_and_holds_nobody(proxied, app_engine,
                                                                                          monkeypatch, caplog, how):
    """The cancel request needs longer than any close limit worth making a caller wait for: it is sent on its own."""
    if how == "client timeout":
        monkeypatch.setattr(db, "COMMAND_TIMEOUT_S", 3)
    loop = asyncio.get_running_loop()
    began = []

    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})
            began.append(loop.time())
            slow = session.execute(text("SELECT pg_sleep(25)"))
            if how == "cancel":
                async with asyncio.timeout(3):
                    await slow
            else:
                await slow

    assert await _read() == 1  # the pooled connection is opened before the link turns slow
    proxied.delay = SLOW_ONE_WAY_S
    raised = await _bounded(work())
    given_up = loop.time()
    assert isinstance(raised, TimeoutError), repr(raised)
    # the client limit counts per operation (prepare, then execute), so a timeout may follow the start by two of them
    assert given_up - began[0] < (3.5 if how == "cancel" else 6.5), "the caller was held after it gave up"
    assert db.get_engine().pool.checkedout() == 0
    assert await _lock_is_freed(app_engine), "the abandoned statement still holds its lock"
    gc.collect()
    assert not [r.getMessage() for r in caplog.records if r.name == "asyncio" and r.levelname == "ERROR"]
    print(f"\n{how}: lock free {loop.time() - given_up:.1f} s after the caller was answered")


def test_the_private_asyncpg_cancel_api_is_the_one_the_app_calls():
    """asyncpg is pinned (0.31.0); ``db._send_cancel`` uses these private names.
    Fails on an upgrade that changes them."""
    names = list(inspect.signature(connect_utils._cancel).parameters)
    assert names == ["loop", "addr", "params", "backend_pid", "backend_secret"]


async def test_the_private_asyncpg_connection_fields_the_cancel_needs_are_there(app_engine):
    async with app_engine.connect() as conn:
        raw = (await conn.get_raw_connection()).driver_connection
        assert raw._addr and raw._params is not None
        assert raw._protocol.backend_pid == raw.get_server_pid() and isinstance(raw._protocol.backend_secret, int)


_ABANDONING_PROGRAM = """
import asyncio, os, signal, sys
from ofo.broker import egress
egress.install()
from ofo_app import db
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


async def main():
    engine = create_async_engine(os.environ["DATABASE_URL"])
    db.guard_engine(engine)
    locked = asyncio.Event()

    async def worker():
        async with engine.connect() as conn:
            await conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": int(sys.argv[2])})
            locked.set()
            await conn.execute(text("SELECT pg_sleep(25)"))

    task = asyncio.create_task(worker())
    await locked.wait()
    await asyncio.sleep(1.5)  # the sleep is running on the server
    print("abandoning", flush=True)
    if sys.argv[1] == "interrupt":  # Ctrl-C: asyncio.run cancels the main task, then every other one
        signal.raise_signal(signal.SIGINT)
        await asyncio.sleep(30)


try:
    asyncio.run(main())
except KeyboardInterrupt:
    print("interrupted", flush=True)
"""


_AFTER_EXIT = 3


@pytest.mark.parametrize("link", ["direct", "host name", "slow"])
@pytest.mark.parametrize("how", ["main returns", "interrupt"])
async def test_a_process_that_ends_with_a_statement_running_still_cancels_it(proxied, app_engine, how, link):
    """A process of its own, so that the exit is real: a worker task is cancelled by ``asyncio.run``'s own shutdown,
    and no ``close_db`` is called. ``host name``: the name is looked up after ``main`` has ended."""
    url = app_engine.url
    if link == "slow":
        url = get_settings().DATABASE_URL  # through the proxy
        proxied.delay = SLOW_ONE_WAY_S
    else:
        url = url.set(host="localhost") if link == "host name" else url
        url = url.render_as_string(hide_password=False)
    backend = Path(db.__file__).parent.parent
    env = {**os.environ, "DATABASE_URL": url, "PYTHONPATH": str(backend)}
    out = await asyncio.to_thread(
        subprocess.run, [sys.executable, "-c", _ABANDONING_PROGRAM, how, str(_LOCK_KEY)], env=env, cwd=backend,
        capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and "abandoning" in out.stdout, out.stderr
    assert ("interrupted" in out.stdout) == (how == "interrupt"), out.stdout
    # the process has ended, so the request is already with the server: the lock goes at once
    assert await _lock_is_freed(app_engine, within=_AFTER_EXIT), "the lock outlived the process"
    assert "Task was destroyed" not in out.stderr and "not confirmed" not in out.stderr, out.stderr


_UVICORN_PROGRAM = """
import asyncio, contextlib, os, sys
from ofo.broker import egress
egress.install()
import uvicorn
from fastapi import FastAPI
from ofo_app import db
from sqlalchemy import text


@contextlib.asynccontextmanager
async def lifespan(_app):  # the order of main._lifespan: background work is stopped, then close_db
    locked = asyncio.Event()

    async def worker():
        async with db.get_engine().connect() as conn:
            await conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": int(sys.argv[1])})
            locked.set()
            await conn.execute(text("SELECT pg_sleep(25)"))

    task = asyncio.create_task(worker())
    await locked.wait()
    await asyncio.sleep(1.5)  # the sleep is running on the server
    print("serving", flush=True)
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await db.close_db()


uvicorn.run(FastAPI(lifespan=lifespan), host="127.0.0.1", port=0, loop="ofo_app.event_loop:selector_loop")
"""


@pytest.mark.parametrize("link", ["direct", "slow"])
async def test_a_uvicorn_server_stopped_by_sigterm_still_cancels_its_statement(proxied, app_engine, link):
    """uvicorn raises SIGTERM again after its shutdown, so the process dies without joining any thread: what
    ``close_db`` does not wait for is never sent."""
    url = app_engine.url.render_as_string(hide_password=False)
    if link == "slow":
        url = get_settings().DATABASE_URL  # through the proxy
        proxied.delay = SLOW_ONE_WAY_S
    backend = Path(db.__file__).parent.parent
    env = {**os.environ, "DATABASE_URL": url, "PYTHONPATH": str(backend)}
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-c", _UVICORN_PROGRAM, str(_LOCK_KEY), env=env, cwd=backend,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        ready = await asyncio.wait_for(process.stdout.readline(), 60)
        assert ready.strip() == b"serving", ready
        await asyncio.sleep(0.5)  # uvicorn takes its signal handlers before start-up; the socket opens after it
        process.send_signal(signal.SIGTERM)
        _out, err = await asyncio.wait_for(process.communicate(), HELD_SECONDS)
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    assert process.returncode == -signal.SIGTERM, err.decode()  # the exit that skips the interpreter's own join
    assert await _lock_is_freed(app_engine, within=_AFTER_EXIT), f"the lock outlived the process\n{err.decode()}"


def _cancel_threads() -> list[threading.Thread]:
    return [t for t in threading.enumerate() if t.name == db.CANCEL_THREAD_NAME]


async def _abandon_on_a_silent_link(proxy: Proxy) -> BaseException:
    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT 1"))
            proxy.blackhole()
            proxy.mute_new = True
            async with asyncio.timeout(1):
                await session.execute(text("SELECT 2"))

    raised = await _bounded(work())
    assert db.get_engine().pool.checkedout() == 0
    return raised


async def _cancel_threads_ended() -> None:
    for thread in _cancel_threads():
        await asyncio.to_thread(thread.join, HELD_SECONDS)
    assert not _cancel_threads()


async def test_a_cancel_request_nobody_answers_is_dropped_after_its_limit(proxied, monkeypatch, caplog):
    monkeypatch.setattr(db, "CANCEL_SEND_TIMEOUT_S", 2)
    assert isinstance(await _abandon_on_a_silent_link(proxied), TimeoutError)
    (thread,) = _cancel_threads()  # still waiting for its answer, so the caller did not wait for it
    assert not thread.daemon  # the process waits for it, at most for the limit
    await _cancel_threads_ended()
    assert "cancel request for an abandoned statement not confirmed (TimeoutError)" in caplog.messages
    assert not [r for r in caplog.records if r.name == "asyncio" and r.levelno >= logging.ERROR]


async def test_close_db_waits_for_the_cancel_requests_under_one_limit_and_leaves_the_loop_free(proxied, monkeypatch,
                                                                                               caplog):
    monkeypatch.setattr(db, "CANCEL_SEND_TIMEOUT_S", 8)
    monkeypatch.setattr(db, "CLOSE_CANCEL_WAIT_S", wait := 2)
    for _ in range(requests := 2):  # nobody answers them
        proxied.mute_new = False
        assert isinstance(await _abandon_on_a_silent_link(proxied), TimeoutError)
        await asyncio.sleep(0.5)  # the proxy takes the request's link while it is still a silent one
    assert len(_cancel_threads()) == requests
    loop = asyncio.get_running_loop()
    ticks = []

    async def tick() -> None:
        while True:
            ticks.append(loop.time())
            await asyncio.sleep(0.1)

    ticker = asyncio.create_task(tick())
    began = loop.time()
    await db.close_db()
    took = loop.time() - began
    ticker.cancel()
    assert wait - 0.1 < took < wait * requests - 0.5, took  # one limit for all of them, not one each
    assert len(ticks) > wait * 5, "the event loop was blocked"  # a tick each 0.1 s: at least half of them
    assert "2 cancel requests for abandoned statements still on their way at close" in caplog.messages
    await _cancel_threads_ended()


@pytest.mark.parametrize("starts_after", [None, 0.3], ids=["never starts", "starts late"])
async def test_close_db_counts_a_cancel_thread_still_starting_and_does_not_raise(monkeypatch, caplog, starts_after):
    """``threading.enumerate`` lists a thread whose ``start`` has not finished; ``join`` on it raises RuntimeError."""
    monkeypatch.setattr(db, "CLOSE_CANCEL_WAIT_S", wait := 1)
    thread = threading.Thread(target=time.sleep, args=(0.1,), name=db.CANCEL_THREAD_NAME)
    listed = threading.enumerate
    monkeypatch.setattr(threading, "enumerate",
                        lambda: [*listed(), *([thread] if not thread.ident else [])])
    loop = asyncio.get_running_loop()
    if starts_after is not None:
        loop.call_later(starts_after, thread.start)
    began = loop.time()
    await db.close_db()
    took = loop.time() - began
    if starts_after is None:
        assert wait - 0.1 < took < wait + 1, took
        assert "1 cancel requests for abandoned statements still on their way at close" in caplog.messages
    else:
        assert starts_after < took < wait and not thread.is_alive(), took


@pytest.mark.parametrize("pending", [False, True], ids=["no cancel request", "one on its way"])
async def test_a_busy_default_executor_does_not_delay_close_db(monkeypatch, pending):
    monkeypatch.setattr(db, "CLOSE_CANCEL_WAIT_S", 1)
    release = threading.Event()
    loop = asyncio.get_running_loop()
    executor = ThreadPoolExecutor(max_workers=1)
    # the loop is the whole session's: monkeypatch puts its own executor back, or every later test has one worker
    monkeypatch.setattr(loop, "_default_executor", executor)
    busy = loop.run_in_executor(None, release.wait, HELD_SECONDS)
    other = threading.Thread(target=release.wait, args=(HELD_SECONDS,), name=db.CANCEL_THREAD_NAME)
    if pending:
        other.start()
    try:
        began = loop.time()
        await asyncio.wait_for(db.close_db(), HELD_SECONDS / 2)
        assert loop.time() - began < (2 if pending else 0.5)
    finally:
        release.set()
        await busy
        executor.shutdown()
        if pending:
            other.join()


async def test_close_db_is_bounded_when_the_idle_connections_are_silent(proxied, monkeypatch, caplog):
    """A graceful close of a silent connection ends only at the client limit (35 s), one connection after another."""
    monkeypatch.setattr(db, "CLOSE_DISPOSE_LIMIT_S", limit := 2)
    async with db.get_sessionmaker()() as a, db.get_sessionmaker()() as b:
        await a.execute(text("SELECT 1"))
        await b.execute(text("SELECT 1"))
    proxied.blackhole()
    proxied.mute_new = True
    loop = asyncio.get_running_loop()
    began = loop.time()
    assert await _bounded(db.close_db()) is None
    assert loop.time() - began < limit + db.CLOSE_ABORT_WAIT_S + 1
    assert f"pooled database connections not closed within {limit} s; left for the process to end" in caplog.messages


_SHUTDOWN_STEPS = {  # what main._lifespan stops, by the name each failure is logged under
    "last_close_store": (last_close_store, "stop"), "last_close_seed": (last_close_store, "expect_seed"),
    "worker_watch": (worker_watch, "stop"), "real_settlement": (real_settlement, "stop"),
    "paper_settlement": (paper_settlement, "stop"), "paper_monitor": (paper_monitor, "stop"),
    "catalogue_refresh": (catalogue_refresh, "stop"), "live_market_unset": (live_market, "set_current"),
    "live_market": (None, "close"),
}


_SHUTDOWN_TASKS = (  # the six background tasks the lifespan starts, and how
    (last_close_store, "start"), (worker_watch, "start_if"), (real_settlement, "start_if"),
    (paper_settlement, "start"), (paper_monitor, "start"), (catalogue_refresh, "start"))


async def _fails(*_args) -> None:
    raise RuntimeError("boom")


class _Market:
    state = None
    closed = False

    async def start(self, _config) -> None:
        pass

    async def close(self) -> None:
        self.closed = True


def _fails_when_given_nothing(real):
    """For the two plain calls of the shutdown: the start-up call (a true value) still works."""
    def call(value):
        if not value:
            raise RuntimeError("boom")
        real(value)
    return call


@pytest.fixture
def lifespan_parts(monkeypatch):
    """The real ``main._lifespan`` with everything it starts replaced: what was started, closed and called."""
    tasks: dict[str, asyncio.Task] = {}
    markets: list[_Market] = []
    closes: list[str] = []

    def starter(name):
        def start(*_args):
            tasks[name] = asyncio.create_task(asyncio.sleep(HELD_SECONDS))
            return tasks[name]
        return start

    def market():
        markets.append(_Market())
        return markets[-1]

    async def verified() -> None:
        pass

    async def close_db() -> None:
        closes.append("close_db")

    monkeypatch.setattr(main._egress, "installed", lambda: True)
    monkeypatch.setattr(main, "verify_pool_budget", verified)
    monkeypatch.setattr(main, "close_db", close_db)
    monkeypatch.setattr(live_market, "live_requested", lambda: True)
    monkeypatch.setattr(live_market, "LiveMarket", market)
    monkeypatch.setattr(live_market, "_current", None)
    monkeypatch.setattr(catalogue_refresh, "refresh_requested", lambda: True)
    for module, attr in _SHUTDOWN_TASKS:
        monkeypatch.setattr(module, attr, starter(module.__name__.rsplit(".", 1)[1]))
    yield SimpleNamespace(tasks=tasks, markets=markets, closes=closes)
    for task in tasks.values():
        task.cancel()


@pytest.mark.parametrize("exit_by", ["shutdown", "error at yield"])
@pytest.mark.parametrize("broken", list(_SHUTDOWN_STEPS))
async def test_a_failing_shutdown_step_skips_no_other_step_and_not_close_db(monkeypatch, caplog, lifespan_parts,
                                                                          broken, exit_by):
    module, attr = _SHUTDOWN_STEPS[broken]
    if broken in ("last_close_seed", "live_market_unset"):
        real = last_close_store.expect_seed if broken == "last_close_seed" else live_market.set_current
        monkeypatch.setattr(module, attr, _fails_when_given_nothing(real))
    else:
        monkeypatch.setattr(module or _Market, attr, _fails)
    app = SimpleNamespace(state=SimpleNamespace(broker=SimpleNamespace(config=None)))

    async def serve():
        async with main._lifespan(app):
            if exit_by == "error at yield":
                raise KeyError("served")

    with pytest.raises(KeyError) if exit_by == "error at yield" else contextlib.nullcontext():
        await serve()
    tasks = lifespan_parts.tasks
    assert lifespan_parts.closes == ["close_db"]
    assert broken == "live_market" or lifespan_parts.markets[0].closed
    assert len(tasks) == len(_SHUTDOWN_TASKS)
    assert [n for n, t in tasks.items() if not t.done()] == ([broken] if broken in tasks else [])
    assert f"shutdown step {broken} failed: RuntimeError" in caplog.messages


async def test_the_last_close_store_is_closed_even_when_its_task_had_failed():
    closed = []

    async def fails():
        raise RuntimeError("boom")

    task = asyncio.create_task(fails())
    task._ofo_store = SimpleNamespace(close=lambda: closed.append(True))
    await asyncio.wait({task})
    with pytest.raises(RuntimeError):
        await last_close_store.stop(task)
    assert closed


async def test_a_cancel_thread_that_cannot_start_is_logged_and_the_caller_answered(proxied, monkeypatch, caplog):
    """As during interpreter shutdown, where ``Thread.start`` raises."""
    start = threading.Thread.start

    def refuse(thread):
        if thread.name == db.CANCEL_THREAD_NAME:
            raise RuntimeError("can't create new thread at interpreter shutdown")
        start(thread)

    monkeypatch.setattr(threading.Thread, "start", refuse)
    monkeypatch.setattr(db, "_CANCEL_SLOTS", threading.BoundedSemaphore(1))
    assert isinstance(await _abandon_on_a_silent_link(proxied), TimeoutError)
    assert "cancel request for an abandoned statement not sent (RuntimeError)" in caplog.messages
    assert db._CANCEL_SLOTS.acquire(blocking=False), "the slot was not given back"


async def test_no_more_cancel_threads_than_the_cap_and_no_caller_waits_for_one(proxied, monkeypatch, caplog):
    monkeypatch.setattr(db, "_CANCEL_SLOTS", threading.BoundedSemaphore(1))
    monkeypatch.setattr(db, "CANCEL_SEND_TIMEOUT_S", 8)
    assert isinstance(await _abandon_on_a_silent_link(proxied), TimeoutError)
    await asyncio.sleep(0.5)  # the proxy takes the cancel request's link while it is still a silent one
    proxied.mute_new = False
    assert isinstance(await _abandon_on_a_silent_link(proxied), TimeoutError)
    assert len(_cancel_threads()) == 1
    assert any("too many cancel requests" in m for m in caplog.messages)
    await _cancel_threads_ended()
    assert db._CANCEL_SLOTS.acquire(blocking=False), "the slot was not given back"


async def test_a_second_cancel_while_the_connection_is_being_given_up_still_frees_the_slot(proxied):
    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT 1"))
            proxied.blackhole()
            await session.execute(text("SELECT 2"))

    task = asyncio.ensure_future(work())
    for _ in range(2):  # the second one arrives while the close waits on the silent link
        await asyncio.sleep(0.3)
        task.cancel()
    done, _ = await asyncio.wait({task}, timeout=HELD_SECONDS)
    assert done and task.cancelled()
    await _assert_slot_free_and_next_use_works()


async def test_a_large_catalogue_write_is_sent_in_bounded_batches(monkeypatch):
    """asyncpg times a whole batch as one operation, the server each row: an unsplit first load of the catalogue could
    pass the client limit on a slow link while the server is content."""
    monkeypatch.setattr(catalogue_store, "WRITE_BATCH_ROWS", 2)
    sizes = []

    class Conn:
        async def execute(self, _statement, rows):
            sizes.append(len(rows))

    await catalogue_store._execute_many(Conn(), text("SELECT 1"), [{}] * 5)
    assert sizes == [2, 2, 1]


def test_the_client_limit_is_above_the_server_statement_limit():
    """It must never fire before the app role's own ``statement_timeout`` (alembic 0001) would."""
    baseline = Path(db.__file__).parent / "alembic" / "versions" / "0001_baseline_ledger_clock.py"
    server = re.search(r'^APP_ROLE_STATEMENT_TIMEOUT = "(\d+)s"$', baseline.read_text(encoding="utf-8"), re.M)
    assert int(server.group(1)) < db.COMMAND_TIMEOUT_S


async def _trips(proxy: Proxy, work) -> list[bytes]:
    await work()  # first use: the connection is opened and the statement prepared
    proxy.sent.clear()
    await work()
    return list(proxy.sent)


async def test_the_check_of_a_pooled_connection_costs_no_extra_round_trip(proxied):
    async def work():
        async with db.get_sessionmaker()() as session:
            await session.execute(text("SELECT 1"))
            await session.commit()

    sent = await _trips(proxied, work)
    assert len(sent) == SESSION_TRIPS, sent  # the check is the BEGIN, so it adds none


async def test_the_check_is_the_transaction_the_private_sqlalchemy_api_opens(proxied):
    """``_started`` / ``_start_transaction`` are private to SQLAlchemy (2.0.44 is pinned). This fails on an upgrade
    that drops them or changes what they mean."""
    async with db.get_engine().connect() as conn:
        raw = await conn.get_raw_connection()
        assert raw.dbapi_connection._started is True and raw.driver_connection.is_in_transaction()
        await conn.execute(text("SELECT 1"))
        await conn.commit()
        assert raw.dbapi_connection._started is False and not raw.driver_connection.is_in_transaction()


@pytest.mark.parametrize(("option", "value", "setting", "expected"), [
    ("postgresql_readonly", True, "transaction_read_only", "on"),
    ("postgresql_deferrable", True, "transaction_deferrable", "on"),
    ("isolation_level", "REPEATABLE READ", "transaction_isolation", "repeatable read"),
])
async def test_an_option_set_after_checkout_is_still_applied(proxied, option, value, setting, expected):
    async with db.get_engine().connect() as conn:
        await conn.execution_options(**{option: value})
        assert (await conn.execute(text(f"SHOW {setting}"))).scalar_one() == expected


async def test_autocommit_set_after_checkout_leaves_no_transaction_open(proxied):
    async with db.get_engine().connect() as conn:
        await conn.execution_options(isolation_level="AUTOCOMMIT")
        await conn.execute(text("SELECT 1"))
        assert not (await conn.get_raw_connection()).driver_connection.is_in_transaction()


async def test_an_autocommit_connection_is_still_checked(proxied):
    """Autocommit opens no transaction, so the check must send its own statement rather than nothing."""
    engine = create_async_engine(get_settings().DATABASE_URL, isolation_level="AUTOCOMMIT",
                                 connect_args={"ssl": False})  # so the proxy can read the statement
    event.listen(engine.sync_engine, "checkout", db._test_on_checkout)

    async def work():
        async with engine.connect():
            pass

    try:
        sent = await _trips(proxied, work)
        assert len(sent) == 1 and b"SELECT 1" in sent[0], sent
    finally:
        await engine.dispose()


def test_a_timed_out_insert_of_a_holding_is_not_reported_as_a_bad_holding():
    """``CommandTimeout`` is a ``DBAPIError`` too: the store that refuses those as bad input must let it through."""
    timed_out = db.CommandTimeout("INSERT", None, TimeoutError())
    with pytest.raises(db.CommandTimeout):
        order_book_store._refuse_insert(timed_out)


# ---- shutdown: SIGTERM on the background roles, and a close that needs no pool thread ------------------------------

_ROLE_PROGRAM = """
import asyncio, sys
from ofo.broker import egress
egress.install()
from ofo_app import db
from sqlalchemy import text

role, how, key = sys.argv[1], sys.argv[2], int(sys.argv[3])


async def statement(locked):
    async with db.get_engine().connect() as conn:
        await conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": key})
        locked.set()
        await conn.execute(text("SELECT pg_sleep(25)"))


async def role_body(*_args):  # stands for the role's own loop: its statement runs in a task it cancels, never awaits
    locked = asyncio.Event()
    child = asyncio.create_task(statement(locked))
    await locked.wait()
    await asyncio.sleep(1.5)  # the sleep is running on the server
    print("running", flush=True)
    try:
        await asyncio.sleep(60)
    except asyncio.CancelledError:
        if how != "swallows the stop":
            raise
        print("swallowed", flush=True)
        await asyncio.sleep(60)
    finally:
        child.cancel()


if how == "swallows the stop":
    from ofo_app import process_stop
    process_stop.STOP_LIMIT_S = 3

if role == "background":
    from ofo_app import background
    background._serve_live = role_body
    raise SystemExit(background.main([]))
from ofo_app import feed_main


async def feed_body():
    try:
        await role_body()
    finally:
        await db.close_db()


feed_main._main = feed_body
raise SystemExit(feed_main.main())
"""


async def _start_role(app_engine, role: str, how: str):
    backend = Path(db.__file__).parent.parent
    env = {**os.environ, "DATABASE_URL": app_engine.url.render_as_string(hide_password=False),
           "PYTHONPATH": str(backend)}
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-c", _ROLE_PROGRAM, role, how, str(_LOCK_KEY), env=env, cwd=backend,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    ready = await asyncio.wait_for(process.stdout.readline(), 60)
    if ready.strip() != b"running":
        process.kill()
        raise AssertionError((await process.communicate())[1].decode())
    return process


async def _end(process) -> None:
    if process.returncode is None:
        process.kill()
        await process.wait()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows sends no SIGTERM: Ctrl-C or a hard kill only")
@pytest.mark.parametrize("role", ["background", "liveprices"])
async def test_a_role_stopped_by_sigterm_cancels_its_statement(app_engine, role):
    process = await _start_role(app_engine, role, "stops")
    try:
        process.send_signal(signal.SIGTERM)
        _out, err = await asyncio.wait_for(process.communicate(), HELD_SECONDS)
    finally:
        await _end(process)
    assert process.returncode == -signal.SIGTERM, err.decode()  # ends as before, as far as its supervisor can tell
    assert await _lock_is_freed(app_engine, within=_AFTER_EXIT), f"the lock outlived the process\n{err.decode()}"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows sends no SIGTERM: Ctrl-C or a hard kill only")
async def test_a_role_that_does_not_stop_ends_at_the_limit_and_not_at_a_repeated_sigterm(app_engine):
    """A repeat is the same stop from a second sender (the group and the supervisor): only the limit forces the end."""
    process = await _start_role(app_engine, "background", "swallows the stop")
    try:
        process.send_signal(signal.SIGTERM)
        assert (await asyncio.wait_for(process.stdout.readline(), 60)).strip() == b"swallowed"
        process.send_signal(signal.SIGTERM)
        _out, err = await asyncio.wait_for(process.communicate(), HELD_SECONDS)
    finally:
        await _end(process)
    assert process.returncode == -signal.SIGALRM, err.decode()


async def test_stopping_the_last_close_task_needs_no_thread_of_the_default_executor(monkeypatch):
    """Slow reads can hold every pool thread; the app's later stop steps and close_db must not wait behind them."""
    release = threading.Event()
    loop = asyncio.get_running_loop()
    executor = ThreadPoolExecutor(max_workers=1)
    monkeypatch.setattr(loop, "_default_executor", executor)  # monkeypatch puts the session's own back
    busy = loop.run_in_executor(None, release.wait, HELD_SECONDS)
    store = last_close_store.PostgresLastCloseStore("postgresql+asyncpg://nobody@127.0.0.1:1/none")  # never connects
    task = loop.create_task(asyncio.sleep(HELD_SECONDS))
    task._ofo_store = store  # as ``start`` does
    try:
        await last_close_store.stop(task)
        assert not busy.done(), "stop waited for the busy pool"
        assert store._loop.is_closed(), "the store was not closed"
    finally:
        release.set()
        await busy
        executor.shutdown()
