"""How a server role's process (``python -m <module>``) ends on SIGTERM.

Python's default is to die at once, running no cleanup: a statement still running on the server keeps its row locks
until the server's own 30 s limit ends it, and the restarted role waits behind them. Here SIGTERM cancels the role as
Ctrl-C does (every transaction rolls back, the server is asked to cancel what still runs, ``close_db`` waits for those
requests), and the process then ends by SIGTERM, as before. A second SIGTERM, or ``STOP_LIMIT_S``, ends it at once.
The API needs none of this: uvicorn handles SIGTERM. Windows delivers no SIGTERM: there Ctrl-C does the cleanup and a
hard kill does none.
"""
from __future__ import annotations

import asyncio
import logging
import signal
from collections.abc import Callable, Coroutine
from typing import Any

from ofo_app.db import close_db

log = logging.getLogger(__name__)

#: seconds the cleanup after a SIGTERM may take before the process ends without it (above ``close_db``'s own limits)
STOP_LIMIT_S = 30


def _die() -> None:
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.raise_signal(signal.SIGTERM)


def run_role(role: Callable[[], Coroutine[Any, Any, int]]) -> int:
    """``asyncio.run(role())`` with SIGTERM stopping the role cleanly."""
    return asyncio.run(_run(role))


async def _run(role: Callable[[], Coroutine[Any, Any, int]]) -> int:
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    asked = False

    def cancel() -> None:
        loop.call_later(STOP_LIMIT_S, _die)
        task.cancel()

    def on_sigterm(_signum: int, _frame: object) -> None:  # not the loop's handler: a blocked loop still hears a 2nd
        nonlocal asked
        if asked:
            _die()
        asked = True
        loop.call_soon_threadsafe(cancel)

    previous = signal.signal(signal.SIGTERM, on_sigterm)
    try:
        try:
            result = await role()
        except BaseException as exc:
            if not asked:
                raise
            if not isinstance(exc, asyncio.CancelledError):
                log.error("the role failed while stopping: %s", type(exc).__name__)
        if not asked:
            return result
        await _finish(task)
        _die()  # here, not after ``asyncio.run``: that would first wait for every pool thread's blocking call
        return 0  # not reached where SIGTERM ends a process
    finally:
        signal.signal(signal.SIGTERM, previous)


async def _finish(task: asyncio.Task) -> None:
    """What ``asyncio.run`` would do next: the tasks the role cancelled but did not await end here, so the statements
    they were running are given up too; then ``close_db`` waits for those cancel requests."""
    task.uncancel()
    others = asyncio.all_tasks() - {task}
    for other in others:
        other.cancel()
    if others:
        await asyncio.wait(others)
    try:
        await close_db()
    except Exception as exc:  # noqa: BLE001 - the process ends whatever this raised
        log.error("close_db failed while stopping: %s", type(exc).__name__)
