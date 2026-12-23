"""Scenario isolation guards (IC e2e paper contract, design decisions 3-5).

``guard_paper_order`` is the route dependency of every route in ``scenario_mode.PAPER_ORDER_ROUTES``. With scenario
mode off it applies only the isolation rule (#659: a scenario strategy -> 409 ``scenario_strategy_isolated``; the rest
unchanged). With scenario mode on it is an ALLOW-LIST: it
lets the request through ONLY when the strategy's stored ``scenario_id`` equals the scenario the process runs under.
Every other answer of the marker read refuses with 409 ``scenario_no_orders`` before the endpoint runs:

- marker equals the current scenario -> allowed;
- marker NULL (a live strategy) -> refused;
- marker of another scenario -> refused;
- no such strategy for this user -> refused (the endpoint never runs, so it cannot write);
- the read fails (database down, column missing) -> refused (fail closed).

``guard_strategy_isolation`` (#659) is the app-wide dependency (``main.create_app``) that applies decision 4 to every
mutating route reaching a stored strategy (``READ_ROUTES`` excepted): ``{strategy_id}`` in the path, an alert or
suggestion id in the path (its strategy), or the ids of a bulk delete. It refuses with 409
``scenario_strategy_isolated``; a marker that cannot be read refuses too, as 503
``internal_system_service_unavailable`` (try again), with a log line: at once when there is no connection
(unreachable, pool full, dropped), else at the first statement the endpoint would run
(``unchecked_strategy``). The two REAL order routes are the exception,
so their order-path refusal still runs before any database use: they call ``check_screen_isolation``, Execute as the
first step of ``order_outcome.guard_real_outcome`` (before the attempt row is committed and before Zerodha is read),
the Return door after its load. The paper order routes are left to ``guard_paper_order``, which
runs after the route's arrival stamp, so the commit deadline counts its database wait.

``check_screen_isolation`` is the screen check's cross-case refusal (decision 4): a scenario strategy in live mode and
a live (or other-scenario) strategy in scenario mode -> 409 ``scenario_strategy_isolated``.

Real order routes (``REAL_ORDER_ROUTES``) keep ``scenario_mode.refuse_orders``: refused in scenario mode, always.
"""
from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator, Callable, Iterable
from typing import Annotated, Any

from fastapi import Depends, Request
from asyncpg import InterfaceError, PostgresError
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from starlette.routing import compile_path

from ofo_app import scenario_mode, unchecked_strategy
from ofo_app.db import get_db
from ofo_app.errors import Failure
from ofo_app.routes.broker import current_user_ref
from ofo_app.strategy_refused import StrategyRefused

ISOLATED_TEMPLATE = "scenario_strategy_isolated"
UNCHECKED_TEMPLATE = unchecked_strategy.TEMPLATE
log = logging.getLogger(__name__)
_MARKER = "SELECT scenario_id FROM public.strategies WHERE id = :id AND user_ref = :user_ref"

_ABSENT = object()

#: path parameter -> the marker read for the strategy it names. A new id that resolves to a strategy is added here
#: (tests_app/test_strategy_isolation_routes.py fails on a mutating route that is in no list).
_BY_SUGGESTION = ("SELECT s.scenario_id FROM public.adjustment_suggestions g JOIN public.strategies s "
                  "ON s.id = g.strategy_id WHERE g.id = :id AND s.user_ref = :user_ref")
_BY_PATH_ID = {"strategy_id": _MARKER, "alert_id": _BY_SUGGESTION, "suggestion_id": _BY_SUGGESTION}
BULK_ROUTES = frozenset({"/strategies/bulk-delete"})  # the ids are in the body: items[].id
#: A POST by shape, a read by contract (REQ-155, suggest-only): not guarded here. The one write it reaches, the stop
#: base backfill every tracked read can make, keeps the line itself (``playbook_store.backfill_stop_base``).
READ_ROUTES = frozenset({"/api/strategies/{strategy_id}/adjustment-approaches"})
_ID_MAX = 9_223_372_036_854_775_807  # BIGSERIAL: a larger number is simply not there
_AS_INT = TypeAdapter(int)  # the SAME reading of an id as the route's own parameter ("7.0" and " 7 " are 7)


async def read_marker(db: Any, user_ref: str, strategy_id: int) -> object:
    """The stored ``scenario_id`` (a str, or None for a live strategy), or ``_ABSENT`` when no such strategy."""
    row = (await db.execute(text(_MARKER), {"id": strategy_id, "user_ref": user_ref})).first()
    return _ABSENT if row is None else row[0]


def _log_unread() -> None:
    """Call it from the ``except`` block: the log line carries the cause."""
    log.warning("isolation: the strategy's scenario marker could not be read; the request is refused", exc_info=True)


def _unchecked() -> StrategyRefused:
    """The marker could not be read: refused, and said as such (never "another mode", which nothing showed). Call it
    from the ``except`` block."""
    _log_unread()
    return StrategyRefused(UNCHECKED_TEMPLATE, Failure.UPSTREAM_BUSY)


def _no_connection(exc: Exception) -> bool:
    """True when no connection could be had or kept: unreachable, refused at connect, pool timeout, dropped mid-read.
    False when the database answered the statement with an error, and for a failure outside the database."""
    if isinstance(exc, DBAPIError):  # SQLAlchemy gives a failed connect no statement
        return exc.connection_invalidated or exc.statement is None
    return isinstance(exc, (OSError, SQLAlchemyError, PostgresError, InterfaceError))  # asyncpg's: raw from a connect


async def guard_paper_order(strategy_id: int, db: Annotated[Any, Depends(get_db)],
                            user_ref: Annotated[str, Depends(current_user_ref)]) -> None:
    current = scenario_mode.current_id()
    try:
        marker = await read_marker(db, user_ref, strategy_id)
    except Exception:  # noqa: BLE001 - an unreadable marker is never "the same side" (fail closed)
        if current is None:
            await _rollback(db)
            raise _unchecked() from None
        marker = _ABSENT
    await _rollback(db)  # the read holds the request's connection; the settings read after this guard opens its own
    if current is None:  # live mode: the isolation rule only (#659); an absent strategy is the route's own 404
        if isolation_refusal(marker, current):
            raise StrategyRefused(ISOLATED_TEMPLATE, Failure.CONFLICT)
        return
    if marker is _ABSENT or marker != current:
        raise StrategyRefused(scenario_mode.TEMPLATE, Failure.CONFLICT)


def _id_of(raw: object) -> int | None:
    """The stored id ``raw`` names, or None: the route's own validation or 404 answers it, and it reaches no row."""
    try:
        value = _AS_INT.validate_python(raw)
    except ValidationError:
        return None
    return value if 1 <= value <= _ID_MAX else None


def _local_path(request: Request) -> str:
    """The requested path below any deployment prefix: what the route templates above are written against."""
    return request.url.path.removeprefix(request.base_url.path.rstrip("/"))


def _is_one_of(path: str, templates: Iterable[str]) -> bool:
    return any(compile_path(template)[0].match(path) for template in templates)


async def _named(request: Request, path: str) -> list[tuple[str, int]]:
    """``(marker read, id)`` for every stored strategy this mutating request names."""
    if request.method not in scenario_mode.MUTATING_METHODS or _is_one_of(path, READ_ROUTES):
        return []
    found = [(sql, _id_of(request.path_params[name])) for name, sql in _BY_PATH_ID.items()
             if name in request.path_params]
    if _is_one_of(path, BULK_ROUTES):
        try:
            body = await request.json()  # already read and kept by the framework
            found += [(_MARKER, _id_of(item["id"])) for item in body["items"]]
        except (ValueError, KeyError, TypeError):
            pass  # not the body the route accepts: it is refused there and deletes nothing
    return [(sql, ident) for sql, ident in found if ident is not None]


async def session_source() -> Callable[[], AsyncIterator[Any]]:
    """The session dependency ``guard_strategy_isolation`` opens, only once a request names a strategy: resolving
    ``get_db`` itself would open a session on every route, before the order-path refusal too. The app assembly
    (``main.create_app``) overrides this so that whatever replaces ``get_db`` there is what gets opened."""
    return get_db


async def guard_strategy_isolation(
        request: Request, user_ref: Annotated[str, Depends(current_user_ref)],
        sessions: Annotated[Callable[[], AsyncIterator[Any]], Depends(session_source)]) -> AsyncIterator[None]:
    """Refuses a write across the live / scenario line (#659) before the endpoint runs. It reads on its own short
    session (closed before the route takes one), so a route that names no strategy costs no database work. One
    isolated item refuses a whole bulk delete: nothing is deleted. With no connection (``_no_connection``) the request
    is refused here, so it does not wait a second time. Any other unreadable marker lets the endpoint start with every
    database statement refused (``unchecked_strategy``): its own checks that need no database answer as before, and
    nothing is read or written for the strategy."""
    if await _marker_unread(request, user_ref, sessions):
        with unchecked_strategy.blocked():
            yield
    else:
        yield


async def _marker_unread(request: Request, user_ref: str, sessions: Callable[[], AsyncIterator[Any]]) -> bool:
    """True when a strategy this request names has a marker that could not be read; raises 409 for one across the
    line."""
    path = _local_path(request)
    named = await _named(request, path)
    if not named:
        return False
    order_paths = [template for method, template in scenario_mode.ORDER_ROUTES if method == request.method]
    if _is_one_of(path, order_paths):
        return False  # real: its own door checks; paper: guard_paper_order, which runs after the route's arrival stamp
    current = scenario_mode.current_id()
    try:
        async with contextlib.asynccontextmanager(sessions)() as db:
            refused = False
            for sql, ident in named:
                row = (await db.execute(text(sql), {"id": ident, "user_ref": user_ref})).first()
                refused = refused or isolation_refusal(_ABSENT if row is None else row[0], current)
    except Exception as exc:  # noqa: BLE001 - an unreadable marker is never "the same side" (fail closed)
        # bulk delete answers each item's failure inside a 200: refused here, as a whole
        if _no_connection(exc) or _is_one_of(path, BULK_ROUTES):
            raise _unchecked() from None
        _log_unread()
        return True
    if refused:
        raise StrategyRefused(ISOLATED_TEMPLATE, Failure.CONFLICT)
    return False


async def _rollback(db: Any) -> None:
    with contextlib.suppress(Exception):  # the refusal is the answer either way
        await db.rollback()


def isolation_refusal(marker: object, current: str | None) -> bool:
    """True when the screen check must refuse: live mode on a scenario strategy, or scenario mode on a strategy whose
    marker is not the current scenario (NULL or another id). An absent strategy is left to the route's own 404."""
    if marker is _ABSENT:
        return False
    if current is None:
        return marker is not None
    return marker != current


async def check_screen_isolation(db: Any, user_ref: str, strategy_id: int) -> None:
    """Refuses (409 ``scenario_strategy_isolated``) a screen check across the live / scenario line."""
    if isolation_refusal(await read_marker(db, user_ref, strategy_id), scenario_mode.current_id()):
        raise StrategyRefused(ISOLATED_TEMPLATE, Failure.CONFLICT)
