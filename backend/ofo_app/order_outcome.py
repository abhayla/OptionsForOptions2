"""The unknown-outcome block: ONE durable guard every order door passes (Lane B2, weekend round 3; migration 0063).

Spec basis: ADR-016 to ADR-019 (submitted is not executed; no automatic retry; an unresolved outcome blocks the next
execution), ADR-330 (58) (paper and real alike: the same rule, the door tag only), ADR-017 (the request key).

The request key (``request_key``) only de-duplicates the SAME key and body. A retry with another body or key (a changed
``prices_not_live_confirmed``, an add whose key follows the live price) is a new request, so a second order could follow
an order whose outcome was never known. This module is the server's guarantee, whatever the key or the body:

* Every order request OPENS an attempt for its strategy before it does anything else (``public.order_attempts``,
  committed at once, in its own transaction). A partial unique index allows ONE open attempt per strategy, so two tabs
  or two requests cannot both pass: the second is refused while the first runs.
* An open attempt closes when its outcome is known: the request ended without an exception (``stored``); it ended with a
  clean refusal (a ``StrategyRefused``) and the database holds nothing from it (``not_stored``), or holds orders
  (``stored``). Any other end (a crash, a failed or late commit, a cancelled request, a failed read after the commit)
  leaves it OPEN: the outcome is unknown.
* A request that finds an open attempt looks at what the database holds: orders, plans or a finished key row written
  since the attempt began -> it was ``stored``; nothing, and the attempt is older than ``SETTLE_SECONDS`` (longer than
  any request or commit can run) -> ``not_stored``; otherwise the new request is REFUSED (``order_outcome_unknown``),
  nothing is stored, and the page reads the strategy's orders. Release is therefore automatic once the outcome is
  known; no request is ever retried by the server (ADR-017).
* A table that cannot be read or written refuses the request (``request_key_store_unavailable``): fail closed.

The guard is a dependency of every route in ``scenario_mode.ORDER_ROUTES`` except the Return door (it RECORDS an
outcome); ``scenario_mode.misguarded_order_routes`` fails the start-up when one lacks it.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated, Any

from fastapi import Depends, Request
from ofo.errors import UserFacingError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ofo_app.db import get_db
from ofo_app.errors import Failure
from ofo_app.routes.broker import current_user_ref
from ofo_app.strategy_refused import StrategyRefused

_LOG = logging.getLogger(__name__)

#: An open attempt older than this with nothing stored is known not stored: far beyond the 8 s request deadline and
#: any commit; the unknown-outcome window of the request key is 120 s too.
SETTLE_SECONDS = 120
#: How long a request waits for an earlier attempt that may still be RUNNING to close before it is refused as unknown.
WAIT_SECONDS = 1.5
POLL_SECONDS = 0.05
UNKNOWN_TEMPLATE = "order_outcome_unknown"
STORE_TEMPLATE = "request_key_store_unavailable"

_OWNS = text("SELECT 1 FROM public.strategies WHERE id = :s AND user_ref = :u")
_OPEN = text(
    "INSERT INTO public.order_attempts (user_ref, strategy_id, door, state) VALUES (:u, :s, :d, 'open') "
    "ON CONFLICT (strategy_id) WHERE state = 'open' DO NOTHING RETURNING id")
_READ_OPEN = text(
    "SELECT a.id, a.started_at, a.started_at < clock_timestamp() - make_interval(secs => :settle) AS settled, "
    "(EXISTS (SELECT 1 FROM public.paper_orders o WHERE o.strategy_id = a.strategy_id "
    "          AND o.created_at >= a.started_at AND o.kind NOT IN ('stop', 'settle')) "
    " OR EXISTS (SELECT 1 FROM public.execution_plans p WHERE p.strategy_id = a.strategy_id "
    "            AND p.created_at >= a.started_at) "
    " OR EXISTS (SELECT 1 FROM public.order_request_keys k WHERE k.strategy_id = a.strategy_id "
    "            AND k.created_at >= a.started_at)) AS stored "
    "FROM public.order_attempts a WHERE a.strategy_id = :s AND a.state = 'open'")
_STORED_SINCE = text(
    "SELECT (EXISTS (SELECT 1 FROM public.paper_orders o WHERE o.strategy_id = a.strategy_id "
    "                AND o.created_at >= a.started_at AND o.kind NOT IN ('stop', 'settle')) "
    " OR EXISTS (SELECT 1 FROM public.execution_plans p WHERE p.strategy_id = a.strategy_id "
    "            AND p.created_at >= a.started_at) "
    " OR EXISTS (SELECT 1 FROM public.order_request_keys k WHERE k.strategy_id = a.strategy_id "
    "            AND k.created_at >= a.started_at)) FROM public.order_attempts a WHERE a.id = :id")
_CLOSE = text("UPDATE public.order_attempts SET state = :st, resolved_at = clock_timestamp() "
              "WHERE id = :id AND state = 'open'")


def _refused(template: str, failure: Failure = Failure.CONFLICT) -> StrategyRefused:
    return StrategyRefused(template, failure)


async def _end_transaction(db: Any, commit: bool) -> None:
    try:
        await (db.commit() if commit else db.rollback())
    except Exception:  # noqa: BLE001 - the answer is decided either way
        _LOG.warning("order outcome: could not end the guard's transaction", exc_info=True)


#: Answers "is this request an EXACT repeat (same request key AND same body) of the request that left the attempt open?"
ExactRepeat = Callable[[], Awaitable[bool]]


async def _wait_or_adopt(db: Any, earlier_id: int, deadline: float, repeat: ExactRepeat | None) -> int | None:
    """The earlier attempt is open and nothing says how it ended: an EXACT repeat adopts it (its id); anything else
    waits a moment (None: ask again) and is refused as unknown once the deadline has passed."""
    await _end_transaction(db, commit=False)
    if repeat is not None and await repeat():
        return int(earlier_id)  # adopted: this request's end closes it by what the database holds
    if time.monotonic() >= deadline:
        raise _refused(UNKNOWN_TEMPLATE)
    await asyncio.sleep(POLL_SECONDS)
    return None


async def open_attempt(db: Any, user_ref: str, strategy_id: int, door: str, repeat: ExactRepeat | None = None) -> int:
    """Opens the strategy's one attempt and returns its id (committed). Refuses (nothing stored) while an earlier
    attempt's outcome is unknown, or when the table cannot be used. An EXACT repeat (``repeat``: same request key and
    same body, Lane B1b, build failure F-2) is not a new order: it adopts the open attempt and goes on to the request
    key, whose durable claim answers the first result or places once, never twice."""
    try:
        if (await db.execute(_OWNS, {"u": user_ref, "s": strategy_id})).first() is None:
            await _end_transaction(db, commit=False)  # the door's own answer for a strategy that is not the user's
            raise _refused("user_input_request_not_available", Failure.NOT_FOUND)
        deadline = time.monotonic() + WAIT_SECONDS
        while True:
            row = (await db.execute(_OPEN, {"u": user_ref, "s": strategy_id, "d": door})).first()
            if row is not None:
                await db.commit()
                return int(row[0])
            earlier = (await db.execute(_READ_OPEN, {"s": strategy_id, "settle": SETTLE_SECONDS})).first()
            if earlier is None:  # it closed between the two statements: try the claim again
                continue
            if earlier.stored:
                await db.execute(_CLOSE, {"st": "stored", "id": earlier.id})
            elif earlier.settled:
                await db.execute(_CLOSE, {"st": "not_stored", "id": earlier.id})
            else:
                # Lane B1b (build failure F-3, 28 Nov): the earlier attempt is either still RUNNING (two identical saves
                # at one instant: it closes within moments) or its request died (it never closes). Wait a little for the
                # first; a request that is still open after ``WAIT_SECONDS`` is the unknown outcome, refused as before.
                adopted = await _wait_or_adopt(db, earlier.id, deadline, repeat)
                if adopted is not None:
                    return adopted
                continue
            await db.commit()
    except StrategyRefused:
        raise
    except (SQLAlchemyError, OSError, TimeoutError):
        await _end_transaction(db, commit=False)
        raise _refused(STORE_TEMPLATE, Failure.UPSTREAM_BUSY) from None

#: An exception that is a clean refusal made by the app before it stored anything it could not undo.
_CLEAN = (StrategyRefused, UserFacingError)
#: framework refusals raised before the endpoint body runs (a body the schema refuses, an HTTP error), matched by
#: class name: this module builds no response text and imports no error body type (the error-boundary scan)
_CLEAN_FRAMEWORK = frozenset({"RequestValidationError", "HTTPException"})


def _is_clean(error: BaseException) -> bool:
    return isinstance(error, _CLEAN) or type(error).__name__ in _CLEAN_FRAMEWORK


async def close_attempt(db: Any, attempt_id: int, error: BaseException | None) -> None:
    """Closes the attempt when its outcome is known (module docstring); leaves it open otherwise. Never raises: a
    failure here leaves the attempt open, which blocks the strategy until the window passes (fail closed)."""
    try:
        if error is None:
            state = "stored"
        elif _is_clean(error):
            await db.rollback()  # the request's own transaction is over before the database is asked what it holds
            state = "stored" if (await db.execute(_STORED_SINCE, {"id": attempt_id})).scalar_one() else "not_stored"
        else:
            _LOG.warning("order outcome: attempt %s stays open, the request ended with %r", attempt_id, error)
            return
        await db.execute(_CLOSE, {"st": state, "id": attempt_id})
        await db.commit()
    except Exception:  # noqa: BLE001 - see the docstring
        _LOG.warning("order outcome: attempt %s could not be closed", attempt_id, exc_info=True)
        await _end_transaction(db, commit=False)


@contextlib.asynccontextmanager
async def attempt(door: str, strategy_id: int, db: Any, user_ref: str,
                  repeat: ExactRepeat | None = None) -> AsyncIterator[None]:
    """Opens the strategy's attempt, runs the request, closes the attempt by how the request ended."""
    attempt_id = await open_attempt(db, user_ref, strategy_id, door, repeat)
    try:
        yield
    except BaseException as error:
        await close_attempt(db, attempt_id, error)
        raise
    await close_attempt(db, attempt_id, None)


async def guard_paper_outcome(strategy_id: int, db: Annotated[Any, Depends(get_db)],
                              user_ref: Annotated[str, Depends(current_user_ref)],
                              request: Request) -> AsyncIterator[None]:
    """The dependency of every paper order route (``scenario_mode.PAPER_ORDER_ROUTES``). A route with a request key
    sets ``request.state.exact_repeat`` before this runs (``routes.paper._note_exact_repeat``)."""
    async with attempt("paper", strategy_id, db, user_ref, getattr(request.state, "exact_repeat", None)):
        yield


async def guard_real_outcome(strategy_id: int, db: Annotated[Any, Depends(get_db)],
                             user_ref: Annotated[str, Depends(current_user_ref)]) -> AsyncIterator[None]:
    """The dependency of the real Execute door (the Return door records an outcome and is not guarded)."""
    async with attempt("real", strategy_id, db, user_ref):
        yield
