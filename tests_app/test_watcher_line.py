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


def _with_active(reason, why=""):
    return {1: ms.Entry(1, ms.ACTIVE, "", "", None), 2: ms.Entry(2, ms.PAUSED, reason, why, None)}


_OWN = ["stale", "leg_missing", "expiry_kind_unknown", "market_closed", "user_paused"]
_UNWATCHED = [ms.NOT_LISTED, "disconnected", "check_failed"]


@pytest.mark.parametrize("reason", _OWN + _UNWATCHED)
def test_no_trade_positively_active_says_nothing(reason):
    assert route.watcher_line(BEAT, _entry(ms.PAUSED, reason)) is None


def test_no_answer_for_any_trade_says_nothing():
    assert route.watcher_line(BEAT, {}) is None


@pytest.mark.parametrize("reason", _UNWATCHED)
def test_one_trade_the_worker_is_not_watching_withholds_the_line(reason):
    assert route.watcher_line(BEAT, _with_active(reason)) is None


@pytest.mark.parametrize("reason", _OWN)
def test_one_trades_own_pause_beside_a_watched_trade_leaves_the_line(reason):
    assert route.watcher_line(BEAT, _with_active(reason)) == LINE


class _Store:
    """A get/set double holding the heartbeat and the worker's own snapshot."""

    def __init__(self):
        self.kept = {feed_bus.heartbeat_key(): BEAT.isoformat()}

    async def get(self, key):
        return self.kept.get(key)

    async def set(self, key, value, ex=None):
        self.kept[key] = value


@pytest.mark.parametrize("restored", [True, False], ids=["restarted worker", "worker lists nothing"])
def test_an_empty_worker_snapshot_says_nothing(restored):
    store = _Store()

    async def run():
        worker = ms.Publisher(store)
        assert await (worker.restore(BEAT) if restored else worker.publish({}, {}, {}, BEAT))
        return await ms.read_states(store, [1, 2], NOW)
    found = asyncio.run(run())
    assert {e.reason for e in found.values()} == {ms.NOT_LISTED}
    assert route.watcher_line(BEAT, found) is None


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


@pytest.mark.parametrize(("count", "line"), [(route.MAX_IDS, LINE), (route.MAX_IDS + 1, None)])
def test_trades_past_the_cap_are_not_silently_ignored(monkeypatch, count, line):
    async def now(db):
        return NOW

    async def reader(ids, at):
        return {i: ms.Entry(i, ms.ACTIVE, "", "", None) for i in ids}

    async def read(at):
        return BEAT
    monkeypatch.setattr(route, "reader_now", now)
    asked = ",".join(str(i) for i in range(1, count + 1))
    assert asyncio.run(route.monitoring_state(_Db(), reader, read, "u", asked)).watcher_line == line
