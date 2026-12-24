# Copied/adapted from abhayla/algochanakya@bf9faf7:backend/app/database.py (ADR-047)
# Kept: async engine (jit off), async_sessionmaker(expire_on_commit=False), Base, get_db.
# Dropped: convert_decimals_to_float (float money, ADR-008), init_db/create_all (schema comes only from Alembic),
# the Redis pool, and the print of the database host.
# Changed: the engine is created lazily, so importing this module (or calling create_app) has no side effects.
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from functools import lru_cache, partial
from typing import Any

from asyncpg import connect_utils
from sqlalchemy import event, exc, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from ofo_app import step_timing
from ofo_app.config import get_settings

log = logging.getLogger(__name__)

#: How long the start-up read of the role's connection limit may take; a slower database is a read failure (fail-open).
ROLE_LIMIT_READ_TIMEOUT_SECONDS = 5.0
_ROLE_LIMIT = text("SELECT rolconnlimit, rolsuper FROM pg_roles WHERE rolname = current_user")


class PoolBudgetError(RuntimeError):
    """The pool can open more connections than the database role allows (GC-6 POOL-BUDGET, ADR-048)."""


class Base(DeclarativeBase):
    pass


#: seconds to open a new connection, and for a pooled one to answer its test, before it is given up as dead (#631)
CONNECT_TIMEOUT_S, PING_TIMEOUT_S = 10, 5
#: #927: seconds one statement, BEGIN or COMMIT may take on the client. Above the app role's server limit (30 s,
#: alembic 0001), so a single statement the server can answer is ended by the server first. A batch (executemany) is
#: one operation here but each row has its own server limit, so a batch can reach this on a healthy link: it is then
#: cancelled on the server (``_abort_unanswered``).
COMMAND_TIMEOUT_S = 35
#: seconds the cancel request for a given-up connection may take to reach the server; nobody waits for it
CANCEL_SEND_TIMEOUT_S = 30
#: seconds the close of an engine waits for cancel requests still on their way, before it drops them
CANCEL_DRAIN_TIMEOUT_S = 2
#: seconds of the one more try a cancel request gets when its task is cancelled (the loop is ending); it is awaited
CANCEL_LAST_TRY_S = 2
#: cancel requests on their way (a task nothing refers to may be collected before it ends)
_CANCELS: set[asyncio.Task] = set()


class CommandTimeout(exc.OperationalError, TimeoutError):
    """An operation that passed COMMAND_TIMEOUT_S. Both, because callers catch ``SQLAlchemyError`` (to answer with a
    catalogue sentence) and others ``TimeoutError``; asyncpg's own is only the second."""


def _test_on_checkout(dbapi_connection: Any, _record: Any, _proxy: Any) -> None:
    """#631: a pooled connection the server or network dropped, or one gone silent (a broken tunnel), is replaced
    before a request uses it. Not ``pool_pre_ping``: that has no time limit, and after one its close never returns on
    a silent link, so the connection is aborted here (``terminate``) and every older pooled one is replaced too.

    The test costs no extra round trip: it sends now the BEGIN that SQLAlchemy would send before the first statement
    (``_start_transaction`` / ``_started``: private, SQLAlchemy is pinned; a test fails if they change).
    So after ``engine.connect()`` run the first statement straight away: the transaction is already open, and the role's
    idle-in-transaction limit (60 s) applies to it."""

    async def check(raw: Any) -> None:
        await dbapi_connection._start_transaction()
        if not dbapi_connection._started:  # autocommit sends no BEGIN, so nothing has been tested yet
            await raw.execute("SELECT 1")

    try:
        dbapi_connection.run_async(lambda c: asyncio.wait_for(check(c), PING_TIMEOUT_S))
    except BaseException as e:  # a caller's own shorter limit (a cancel) too: a graceful close would never return
        dbapi_connection.driver_connection.terminate()
        if not isinstance(e, Exception):
            raise
        raise exc.InvalidatePoolError(f"pooled database connection is dead ({type(e).__name__})") from e


def _cancel_done(task: asyncio.Task) -> None:
    _CANCELS.discard(task)
    if not task.cancelled() and task.exception() is not None:
        log.warning("cancel request for an abandoned statement not confirmed (%s)", type(task.exception()).__name__)


async def _deliver_cancel(request: Callable[[], Awaitable[None]]) -> None:
    """Sends one cancel request. A loop that ends cancels this task (``asyncio.run`` does, then waits for it) and
    most callers never call ``close_db``: one more short try is made before the task ends."""
    try:
        async with asyncio.timeout(CANCEL_SEND_TIMEOUT_S):
            await request()
    except asyncio.CancelledError:
        try:
            async with asyncio.timeout(CANCEL_LAST_TRY_S):
                await request()
        except Exception as e:  # noqa: BLE001 - the cancel of this task is what must be raised
            log.warning("cancel request for an abandoned statement not confirmed (%s)", type(e).__name__)
        raise


def _send_cancel(raw: Any) -> None:
    """Starts, and does not wait for, the request that makes the server stop what ``raw`` still runs. It travels on a
    link of its own, so ``raw`` can be aborted straight away. asyncpg's own is no use: it reads the protocol when it
    starts, which ``terminate`` removes. Private asyncpg names (0.31.0 is pinned; a test fails if they change)."""
    protocol = raw._protocol
    if protocol is None:  # already aborted
        return
    loop = asyncio.get_running_loop()
    request = partial(connect_utils._cancel, loop=loop, addr=raw._addr, params=raw._params,
                      backend_pid=protocol.backend_pid, backend_secret=protocol.backend_secret)
    # eager: the task is inside its ``try`` before this returns. A task cancelled before its first step runs no code.
    task = asyncio.Task(_deliver_cancel(request), loop=loop, eager_start=True)
    _CANCELS.add(task)
    task.add_done_callback(_cancel_done)


async def end_pending_cancels() -> None:
    """Before an event loop is stopped: give its cancel requests a moment, then one last short try each."""
    loop = asyncio.get_running_loop()
    mine = [task for task in list(_CANCELS) if task.get_loop() is loop]
    if not mine:
        return
    _, late = await asyncio.wait(mine, timeout=CANCEL_DRAIN_TIMEOUT_S)
    for task in late:
        task.cancel()
    await asyncio.gather(*late, return_exceptions=True)


def _abort_unanswered(context: Any) -> BaseException | None:
    """#927: an operation that ran out of time, or was cancelled, leaves a connection that is given up here.

    The server is asked to cancel the statement, or it would run on, keeping its locks and a role connection slot; then
    the connection is aborted. Nothing is awaited: neither a silent link nor a slow one holds the caller or the pool
    slot. Returns the error to raise instead of a bare ``TimeoutError``."""
    error = context.original_exception
    if not isinstance(error, TimeoutError | asyncio.CancelledError) or context.connection is None \
            or context.connection.invalidated:
        return None
    if isinstance(error, TimeoutError):  # a cancel already discards the connection
        context.is_disconnect = True
    raw = context.connection.connection.dbapi_connection.driver_connection
    try:
        _send_cancel(raw)
    except Exception as e:  # noqa: BLE001 - the connection is aborted and the caller answered whatever happens here
        log.warning("cancel request for an abandoned statement not sent (%s)", type(e).__name__)
    finally:
        raw.terminate()
    if not isinstance(error, TimeoutError):
        return None
    return CommandTimeout(context.statement, context.parameters, error, hide_parameters=True,
                          connection_invalidated=True)


def _apply_options_before_begin(dialect: Any) -> None:
    """The check above has already sent BEGIN. SQLAlchemy drops it itself for a new isolation level, but not for
    ``postgresql_readonly`` / ``postgresql_deferrable``, which would then be silently ignored: drop it here too."""
    def dropping_begin(set_option: Any) -> Any:
        def apply(connection: Any, value: Any) -> None:
            connection.rollback()  # no statement has run: SQLAlchemy refuses these inside a transaction
            set_option(connection, value)
        return apply

    dialect.set_readonly = dropping_begin(dialect.set_readonly)
    dialect.set_deferrable = dropping_begin(dialect.set_deferrable)


def guard_engine(engine: AsyncEngine) -> None:
    """A link gone silent never leaves a caller of ``engine`` waiting for ever: a pooled connection is tested when
    checked out (never ``pool_pre_ping``), one with an unanswered operation is cancelled on the server and aborted.
    The engine's own ``command_timeout`` is what ends such an operation. Every pooled engine of the app goes through
    here."""
    event.listen(engine.sync_engine, "checkout", _test_on_checkout)
    event.listen(engine.sync_engine, "handle_error", _abort_unanswered, retval=True)
    _apply_options_before_begin(engine.sync_engine.dialect)


@lru_cache
def get_engine() -> AsyncEngine:
    settings = get_settings()
    engine = create_async_engine(
        settings.DATABASE_URL,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        connect_args={"server_settings": {"jit": "off"}, "timeout": CONNECT_TIMEOUT_S,
                      "command_timeout": COMMAND_TIMEOUT_S},
    )
    guard_engine(engine)
    step_timing.install_db_events(engine.sync_engine)  # per-request db ms / query count on the request log line
    _install_query_counter(engine.sync_engine)
    return engine


#: Lane B1b (W-34): statements this process has sent, so a start-up line can say how many a slow link paid for
QUERIES_SENT = [0]


def _install_query_counter(engine: object) -> None:
    """Counts every statement; with ``OFO_TEST_QUERY_DELAY_MS`` set AND ``APP_ENV=test`` also waits that long before
    each one (a test-only stand-in for a slow link: the PC measured about 134 ms per query). Never active outside a
    test."""
    import os  # noqa: PLC0415
    import time  # noqa: PLC0415

    from sqlalchemy import event  # noqa: PLC0415

    from ofo_app.config import app_env  # noqa: PLC0415
    try:
        delay = float(os.environ.get("OFO_TEST_QUERY_DELAY_MS", "0")) / 1000.0 if app_env() == "test" else 0.0
    except ValueError:
        delay = 0.0

    echo = app_env() == "test" and os.environ.get("OFO_TEST_QUERY_ECHO") == "1"

    def before(_conn: object, _cursor: object, statement: str, *_args: object) -> None:
        QUERIES_SENT[0] += 1
        if echo:  # test only: the statements a start-up pays for, one line each (first 90 characters)
            log.info("statement #%d: %s", QUERIES_SENT[0], " ".join(statement.split())[:90])
        if delay > 0:
            time.sleep(delay)
    event.listen(engine, "before_cursor_execute", before)


@lru_cache
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), class_=AsyncSession, expire_on_commit=False)


async def release_connection(db: object) -> None:
    """D-36 (c), D-38: end the request session's read-only transaction so its pooled connection goes back BEFORE a
    live-feed hold or a broker/REST read is waited on (DB_POOL_SIZE is small: a connection held across a wait starves
    /health and every other DB route). The session stays usable (its next statement starts a new transaction on a
    fresh checkout; ``expire_on_commit`` is off, so rows read stay readable). A request with no real session (a test
    double without ``commit``) has nothing to give back. Lane R, 27 Nov: shared; routes call it, a repo_scan test
    (tests/test_pool_release_before_market_wait.py) checks every route that waits."""
    commit = getattr(db, "commit", None)
    if commit is not None:
        await commit()


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request."""
    async with get_sessionmaker()() as session:
        try:
            yield session
        finally:
            await session.close()


async def close_db() -> None:
    await end_pending_cancels()
    if get_engine.cache_info().currsize:
        await get_engine().dispose()


def pool_maximum() -> int:
    """The most connections ONE API process can open: pool_size + max_overflow, from the settings."""
    settings = get_settings()
    return settings.DB_POOL_SIZE + settings.DB_MAX_OVERFLOW


def check_pool_against_role_limit(pool_max: int, role_limit: int) -> None:
    """Refuses a pool larger than the role's connection limit; -1 means the role is unlimited."""
    if role_limit != -1 and pool_max > role_limit:
        raise PoolBudgetError(
            f"DB_POOL_SIZE + DB_MAX_OVERFLOW = {pool_max} is above the database role's connection limit of "
            f"{role_limit}: lower DB_POOL_SIZE / DB_MAX_OVERFLOW (and divide the limit by the number of API processes)")


async def verify_pool_budget(engine: AsyncEngine | None = None) -> None:
    """Start-up check (GC-6): read the role's ``rolconnlimit`` once and refuse to start when the pool can exceed it.
    Fail-open ONLY when the read itself fails (logged as a warning); a known excess is never let through. A superuser
    is skipped: PostgreSQL does not enforce ``rolconnlimit`` for one."""
    try:
        async with asyncio.timeout(ROLE_LIMIT_READ_TIMEOUT_SECONDS):
            async with (engine or get_engine()).connect() as conn:
                limit, superuser = (await conn.execute(_ROLE_LIMIT)).one()
                role_limit = int(limit)
    except Exception as exc:  # noqa: BLE001 - an unreadable limit does not stop the app; the reason class is logged
        log.warning("database role connection limit not read (%s); pool budget not checked", type(exc).__name__)
        return
    if superuser:  # PostgreSQL does not enforce a connection limit on a superuser
        return
    check_pool_against_role_limit(pool_maximum(), role_limit)
