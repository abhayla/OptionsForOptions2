"""Flaky strategy-live.spec.ts: every socket connection on the TEST-ONLY replay (the strategy, chain and index
sockets; every app page opens the index one) decoded the whole recording again, synchronously on the event loop
(about 0.35 s), so a burst of page loads stopped every other socket's pushes for seconds. A new connection's feed must
not decode the recording, and must still be its own copy of the fed snapshot."""
from __future__ import annotations

import dataclasses
import datetime
import inspect
from collections import deque
from decimal import Decimal
from enum import Enum

from ofo.marketdata.kite_provider import KiteProvider
from ofo_app import replay_mode

LEG = "NSE_FO:44626"
FEW = 10  # a walk that found no more objects than this did not walk the provider


def _feeds() -> replay_mode.ReplayFeeds:
    return replay_mode.ReplayFeeds(replay_mode.build_replay_context())


def test_a_new_connection_decodes_no_recorded_frame(monkeypatch):
    feeds = _feeds()
    decoded = []
    real = KiteProvider.on_frame
    monkeypatch.setattr(KiteProvider, "on_frame", lambda self, *a: decoded.append(1) or real(self, *a))
    for _ in range(3):
        feeds()
    assert len(decoded) == 0


def test_a_connection_starts_at_the_rest_snapshot():
    rest = replay_mode.build_replay_context()
    live = replay_mode.ReplayFeeds(rest)().ctx
    ids = [f"{lc.contract.exchange_segment}:{lc.contract.exchange_token}"
           for lc in rest.provider.instrument_master()]
    assert live.clock() == rest.clock()
    assert all(live.provider.held_quote(i) == rest.provider.held_quote(i) for i in ids)
    assert all(live.provider.latest_depth(i) == rest.provider.latest_depth(i) for i in ids)


def test_each_connection_has_its_own_provider_and_clock():
    feeds = _feeds()
    first, second = feeds(), feeds()
    assert first.ctx.provider is not second.ctx.provider
    assert first.ctx.clock is not second.ctx.clock
    before = second.ctx.provider.held_quote(LEG)
    assert before is not None
    seen = []
    handle = first.fanout.subscribe(seen.append, [LEG])
    first.fanout.unsubscribe(handle)  # the release drops this connection's quote only (ADR-077)
    assert first.ctx.provider.held_quote(LEG) != before
    assert second.ctx.provider.held_quote(LEG) == before


def test_a_copied_connection_still_receives_the_replayed_ticks():
    now = [0.0]
    feeds = replay_mode.ReplayFeeds(replay_mode.build_replay_context(), monotonic=lambda: now[0])
    feed, other = feeds(), feeds()
    seen = []
    handle = feed.fanout.subscribe(seen.append, [LEG])
    feed.fanout.pump_one(handle)  # starts the replay
    seen.clear()
    start = other.ctx.clock()
    now[0] = 12.0  # past one whole loop of the 10 s recording
    feed.fanout.pump_one(handle)
    assert seen and feed.ctx.clock() > start
    assert other.ctx.clock() == start  # the other connection has played nothing


def _mutable_objects(root: object) -> dict[int, str]:
    """id -> path of every object reachable from ``root`` that can be changed in place (not a frozen dataclass, not an
    immutable value, not a function)."""
    found: dict[int, str] = {}
    seen: set[int] = set()
    todo = [(root, "provider")]
    while todo:
        obj, path = todo.pop()
        if id(obj) in seen or isinstance(obj, (str, bytes, int, float, Decimal, Enum, type, type(None),
                                               datetime.date, datetime.timedelta, datetime.tzinfo)) \
                or inspect.isroutine(obj):
            continue
        seen.add(id(obj))
        frozen = dataclasses.is_dataclass(obj) and obj.__dataclass_params__.frozen
        if not frozen and not isinstance(obj, (tuple, frozenset)):
            found[id(obj)] = path
        if isinstance(obj, dict):
            todo.extend((v, f"{path}[{k!r}]") for k, v in obj.items())
        elif isinstance(obj, (list, tuple, set, frozenset, deque)):
            todo.extend((v, f"{path}[]") for v in obj)
        names = list(vars(obj)) if hasattr(obj, "__dict__") else []
        names += [s for s in getattr(type(obj), "__slots__", ()) if hasattr(obj, s)]
        todo.extend((getattr(obj, n), f"{path}.{n}") for n in names)
    return found


def test_two_connections_share_no_mutable_object():
    """Fails when a provider, feed or book gains a mutable attribute that ``fork`` does not copy."""
    feeds = _feeds()
    first, second = feeds().ctx.provider, feeds().ctx.provider
    a, b = _mutable_objects(first), _mutable_objects(second)
    assert len(a) > FEW and len(b) > FEW  # not vacuous: both graphs were walked
    assert sorted(a[i] for i in a.keys() & b.keys()) == []
