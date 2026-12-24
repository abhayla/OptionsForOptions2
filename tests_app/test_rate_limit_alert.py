"""Issue #521 (REQ-118 AC-6): the 429 burst alert reaches the Notifier from both processes that call Kite.

The Notifier itself is faked at ``ofo_app.notifier.notify``; its own POST is proven in test_notifier.py.
"""
from __future__ import annotations

import asyncio
import datetime
import threading

import pytest
from ofo.broker import rate_limit as rl
from ofo.timeutil import IST
from ofo_app import background, notifier
from ofo_app.main import create_app


class Sent:
    def __init__(self, error: Exception | None = None, hold: bool = False) -> None:
        self.calls: list[tuple[tuple, dict]] = []
        self.error, self.arrived, self.release = error, threading.Event(), threading.Event()
        if not hold:
            self.release.set()

    async def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        self.arrived.set()
        await asyncio.to_thread(self.release.wait, 5)
        if self.error is not None:
            raise self.error
        return notifier.SENT


@pytest.fixture
def limiter():
    with rl.use(rl.RateLimiter()) as fresh:
        yield fresh


def _burst(limiter: rl.RateLimiter) -> None:
    for _ in range(rl.ALERT_THRESHOLD):
        limiter.note_429(rl.GROUP_OTHER, "key", "user1234")


def _hour() -> str:
    return f"kite-429-burst-{datetime.datetime.now(IST):%Y-%m-%d-%H}"


def _assert_alert(sent: Sent, started: str) -> None:
    assert sent.arrived.wait(5), "no alert reached the Notifier"
    [(args, kwargs)] = sent.calls
    assert args == ("warning", "Kite is rate-limiting the platform",
                    "Three or more rate-limit answers (429) from Kite within one minute.")
    assert kwargs["type"] == "kite_rate_limit"
    assert kwargs["dedupe_key"] in {started, _hour()}  # the hour the burst fell in


def test_the_api_process_sends_the_alert(limiter, monkeypatch):
    sent = Sent()
    monkeypatch.setattr(notifier, "notify", sent)
    create_app()
    started = _hour()
    _burst(limiter)
    _assert_alert(sent, started)


def test_the_background_worker_sends_the_alert(limiter, monkeypatch):
    sent = Sent()
    monkeypatch.setattr(notifier, "notify", sent)

    async def serve() -> int:  # the worker's own wiring stops here: what main() set up is what is under test
        _burst(limiter)  # from the event loop, as the worker's Kite reads do
        return 0

    monkeypatch.setattr(background, "_serve", serve)
    started = _hour()
    assert background.main([]) == 0
    _assert_alert(sent, started)


@pytest.mark.parametrize("error", [None, RuntimeError("boom")])
async def test_sending_never_blocks_or_fails_the_read(limiter, monkeypatch, error):
    sent = Sent(error=error, hold=True)  # the Notifier does not answer until released
    monkeypatch.setattr(notifier, "notify", sent)
    from ofo_app import rate_limit_alert  # noqa: PLC0415
    rate_limit_alert.install()
    started = asyncio.get_running_loop().time()
    _burst(limiter)
    assert asyncio.get_running_loop().time() - started < 1
    assert limiter.in_cooldown(rl.GROUP_OTHER, "key")
    assert await asyncio.to_thread(sent.arrived.wait, 5)
    sent.release.set()
