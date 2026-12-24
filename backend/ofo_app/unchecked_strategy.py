"""#659: the mark of a request whose strategy marker could not be read. While it is set, no SQLAlchemy engine runs a
statement: each one is refused as 503 ``internal_system_service_unavailable`` before the driver sees it, so nothing is
read or written for that strategy, and a refusal a route makes before its first statement stays as it is.

The listener is on the ``Engine`` class, so it covers every engine of the process. The mark is a ``ContextVar``:
SQLAlchemy's greenlet, ``asyncio.to_thread`` and a child task all see it. It is switched off when the request ends, so a
task started inside the request is not left refused. A load whose result every user shares (and may cache) starts in
``unmarked_context`` instead.
"""
from __future__ import annotations

import contextlib
import contextvars
from collections.abc import Iterator

from sqlalchemy import event
from sqlalchemy.engine import Engine

from ofo_app.errors import Failure
from ofo_app.strategy_refused import StrategyRefused

TEMPLATE = "internal_system_service_unavailable"


class _Mark:
    def __init__(self) -> None:
        self.on = True


_CURRENT: contextvars.ContextVar[_Mark | None] = contextvars.ContextVar("ofo_unchecked_strategy", default=None)


@contextlib.contextmanager
def blocked() -> Iterator[None]:
    """Refuses every statement run in this context until the block ends."""
    mark = _Mark()
    token = _CURRENT.set(mark)
    try:
        yield
    finally:
        mark.on = False  # the copies of this context too
        _CURRENT.reset(token)


def unmarked_context() -> contextvars.Context:
    """The current context without the mark, for a task whose work is not this request's own."""
    context = contextvars.copy_context()
    context.run(_CURRENT.set, None)
    return context


def _refuse_while_marked(*_event_args: object) -> None:
    mark = _CURRENT.get()
    if mark is not None and mark.on:
        raise StrategyRefused(TEMPLATE, Failure.UPSTREAM_BUSY)


event.listen(Engine, "before_cursor_execute", _refuse_while_marked)
