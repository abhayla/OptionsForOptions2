"""The "background watcher is running" line on GET /api/monitoring-state (ADR-340, PROPOSED).

Spec basis: REQ-115 AC-6 (no worker heartbeat for 2 minutes = down or late), REQ-165 AC-6, REQ-049 (health colours and
dot are reserved: the line is plain text); the spec is silent on a positive sign. Fail closed, every answer state: stated
(fresh beat), absent (no beat key), late (older than 2 minutes), unreadable (not a time, no zone, from the future),
failed (store raises), no bus (in-process feed: no worker), and a fresh beat whose trades read that the worker or its
exit checks cannot be trusted."""
from __future__ import annotations

import asyncio
import datetime

import pytest
from ofo.timeutil import IST
from ofo_app import feed_bus, feed_mode
from ofo_app import monitoring_state as ms
from ofo_app.routes import monitoring_status as route

NOW = datetime.datetime(2026, 11, 27, 10, 42, 30, tzinfo=IST)
BEAT = NOW - datetime.timedelta(seconds=25)
LINE = "Background watcher running, last reported 10:42:05 IST"


class _Client:
    def __init__(self, raw=None, boom=False):
        self.raw, self.boom = raw, boom

    async def get(self, key):
        if self.boom:
            raise OSError("down")
        return self.raw if key == feed_bus.heartbeat_key() else None

    async def aclose(self):
        return None


def _beat(monkeypatch, client, mode=feed_mode.BUS):
    monkeypatch.setattr(route.feed_mode, "feed_mode", lambda: mode)
    monkeypatch.setattr(route.feed_mode, "redis_url", lambda: "redis://unused")
    monkeypatch.setattr(route.feed_bus, "new_client", lambda url: client)
    return asyncio.run(route.read_beat(NOW))


def _entry(status=ms.ACTIVE, reason="", why=""):
    return {1: ms.Entry(1, status, reason, why, None)}


def test_a_fresh_beat_is_the_workers_own_time_in_ist(monkeypatch):
    beat = _beat(monkeypatch, _Client(BEAT.astimezone(datetime.UTC).isoformat().encode()))
    assert beat == BEAT
    assert route.watcher_line(beat, _entry()) == LINE


@pytest.mark.parametrize("client", [
    _Client(None), _Client(boom=True), _Client("not a time"), _Client("2026-11-27T10:42:05"),
    _Client((NOW - datetime.timedelta(seconds=feed_bus.HEARTBEAT_STALE_S + 1)).isoformat()),
    _Client((NOW + datetime.timedelta(seconds=feed_bus.HEARTBEAT_SKEW_S + 1)).isoformat()),
], ids=["absent", "store failed", "not a time", "no zone", "late", "from the future"])
def test_anything_but_a_fresh_beat_says_nothing(monkeypatch, client):
    assert _beat(monkeypatch, client) is None
    assert route.watcher_line(None, _entry()) is None


def test_no_bus_means_no_worker_and_no_line(monkeypatch):
    assert _beat(monkeypatch, _Client(BEAT.isoformat()), mode="inprocess") is None


@pytest.mark.parametrize(("reason", "why"), [
    (ms.WORKERS_DOWN, ""), (ms.NO_BUS, ""), (ms.STATE_UNREADABLE, ""), ("stale", ms.INDEX_EXITS_NOT_RUN),
    ("stale", ms.EXITS_NOT_CHECKED_YET), ("stale", ms.BOOK_NOT_READ),
])
def test_a_trade_that_doubts_the_watcher_itself_withholds_the_line(reason, why):
    assert route.watcher_line(BEAT, _entry(ms.PAUSED, reason, why)) is None


@pytest.mark.parametrize("reason", ["stale", ms.NOT_LISTED, "market_closed", "user_paused"])
def test_one_trades_own_pause_leaves_the_worker_line(reason):
    assert route.watcher_line(BEAT, _entry(ms.PAUSED, reason)) == LINE


class _Db:
    async def execute(self, *a, **k):
        class _R:
            def first(self):
                return None
        return _R()


@pytest.mark.parametrize(("beat", "line"), [(BEAT, LINE), (None, None)])
def test_the_route_carries_the_line(monkeypatch, beat, line):
    async def now(db):
        return NOW

    async def reader(ids, at):
        return _entry()

    async def read(at):
        return beat
    monkeypatch.setattr(route, "reader_now", now)
    out = asyncio.run(route.monitoring_state(_Db(), reader, read, "u", "1"))
    assert out.watcher_line == line
    assert asyncio.run(route.monitoring_state(_Db(), reader, read, "u", "")).watcher_line is None
