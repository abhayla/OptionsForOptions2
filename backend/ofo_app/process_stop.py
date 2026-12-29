"""How a server role's process (``python -m <module>``) ends on SIGTERM or Ctrl-C (SIGINT).

Python's default on SIGTERM is to die at once, running no cleanup: a statement still running on the server keeps its row
locks until the server's own 30 s limit ends it, and the restarted role waits behind them. Here the first stop signal
cancels the role (every transaction rolls back, the server is asked to cancel what still runs, ``close_db`` waits for
those requests), and the process then ends by that signal. LATER STOP SIGNALS ARE IGNORED: one stop arrives more than
once (a service stop signals the whole process group and the supervisor forwards it as well; Ctrl-C reaches both), so
a repeat is not a request to skip the cleanup. ``STOP_LIMIT_S`` after the first signal the process ends without it
(SIGALRM: the kernel ends it even when the event loop is blocked); SIGKILL ends it at once. A SIGINT the process was
started to ignore stays ignored.

The API needs none of this: uvicorn handles SIGTERM. Windows delivers no SIGTERM and has no SIGALRM: there Ctrl-C does
the cleanup and a hard kill (``taskkill /F``, ``TerminateProcess``) does none.
"""
from __future__ import annotations

import asyncio
import logging
import signal
import threading
from collections.abc import Callable, Coroutine
from typing import Any

from ofo_app.db import close_db

log = logging.getLogger(__name__)

#: seconds the cleanup after a stop signal may take before the process ends without it (above ``close_db``'s own limits)
STOP_LIMIT_S = 30


def _die(signum: int) -> None:
    signal.signal(signum, signal.SIG_DFL)
    signal.raise_signal(signum)


def _limit_the_stop() -> None:
    """End the process ``STOP_LIMIT_S`` from now whatever it is doing."""
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.alarm(STOP_LIMIT_S)
    else:  # Windows
        timer = threading.Timer(STOP_LIMIT_S, signal.raise_signal, (signal.SIGABRT,))  # ends the process
        timer.daemon = True
        timer.start()


class _Stop:
    """The first stop signal of a role's process; every later one is the same stop again."""

    def __init__(self, loop: asyncio.AbstractEventLoop, task: asyncio.Task) -> None:
        self.signum: int | None = None
        self.role_ended = False
        self._loop, self._task = loop, task

    def on_signal(self, signum: int, _frame: object) -> None:  # not the loop's handler: it must run for a blocked loop
        if self.signum is None:
            self.signum = signum
            _limit_the_stop()
            self._loop.call_soon_threadsafe(self._cancel)

    def _cancel(self) -> None:
        if not self.role_ended:  # a stop that lands as the role returns must not cancel the close that follows
            self._task.cancel()


def run_role(role: Callable[[], Coroutine[Any, Any, int]]) -> int:
    """``asyncio.run(role())`` with SIGTERM and SIGINT stopping the role cleanly, once."""
    return asyncio.run(_run(role))


async def _run(role: Callable[[], Coroutine[Any, Any, int]]) -> int:
    task = asyncio.current_task()
    stop = _Stop(asyncio.get_running_loop(), task)
    handled = [signal.SIGTERM]
    if signal.getsignal(signal.SIGINT) is not signal.SIG_IGN:
        handled.append(signal.SIGINT)
    previous = {signum: signal.signal(signum, stop.on_signal) for signum in handled}
    try:
        try:
            result = await role()
        except BaseException as exc:
            if stop.signum is None:
                raise
            if not isinstance(exc, asyncio.CancelledError):
                log.error("the role failed while stopping: %s", type(exc).__name__)
        finally:
            stop.role_ended = True
        if stop.signum is None:
            return result
        await _finish(task)
        _die(stop.signum)  # here, not after ``asyncio.run``: that would first wait for every blocking call in the pool
        return 0  # not reached where a signal ends a process
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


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
