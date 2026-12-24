"""ADR-358, ADR-355, ADR-333 (5): how long a reached stop on a held position goes on waiting to be set again is each
user's own setting: until he acts (the default, as before) or until the end of the IST day it was reached. The real
worker pass, stop routes and preference store (rolled back). The stop is reached on Thursday 29 October 2026, 10:00
IST.

The store refuses a back-dated preference row, so a choice made before the day ended needs a market day after today:
those cases fire on the next trading day at least a week from now."""
from __future__ import annotations

import datetime

import pytest
from ofo_app import may_act, real_action_store
from ofo_app import user_preferences_store as store
from test_held_stop_set_again_330_70 import _stops, _tick
from test_paper_monitor import INDEX, OPEN_AT, Market
from test_paper_triggers_routes import notified  # noqa: F401 - fixture
from test_real_held_condor_1222 import _index_stop, _leg_stop, _position, _watch, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.reached_stop_watch"
MINUTE, HOUR, DAY = datetime.timedelta(minutes=1), datetime.timedelta(hours=1), datetime.timedelta(days=1)


def _coming_day() -> datetime.datetime:
    today = datetime.datetime.now(datetime.UTC).date()
    ctx = Market().feed.ctx
    for n in range(7, 30):
        at = datetime.datetime.combine(today + n * DAY, OPEN_AT.time(), datetime.UTC)
        if may_act.market_open(ctx, at) and may_act.market_open(ctx, at + HOUR):
            return at
    raise AssertionError("no trading day found")


async def _run(db, monkeypatch, value: str | None, start: datetime.datetime,  # noqa: F811
               after: datetime.timedelta = DAY):
    """Reached at ``start``; the user has chosen ``value`` (now, by the clock); the price is back ``after`` later."""
    app, stored, ids = await _position(db, "held")
    first = await _leg_stop(app, stored.id, ids[0])
    market, keys, monitor = await _watch(db, ids)
    if value is not None:
        await store.set_preference(db, stored.user_ref, KEY, value)
    await store.set_preference(db, "someone-else", KEY, "2")  # another user's choice changes nothing here
    market.at = start
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    while not may_act.market_open(market.feed.ctx, start + after):
        after += DAY
    monkeypatch.setattr(real_action_store, "_now", lambda: start + after)
    await _tick(market, monitor, keys[0], "119.00", start + after)
    async with _client(app) as c:
        shown = (await c.get(f"/paper/strategies/{stored.id}/triggers")).json()["triggers"]
    return await _stops(db, stored.id), [(r["id"], r["state"], r["waiting"]) for r in shown if r["id"] == first], first


@pytest.mark.parametrize("value", [None, "1"])
async def test_until_i_act_the_stop_is_set_again_the_next_day(db, monkeypatch, notified, broker, value):  # noqa: F811
    armed, _shown, first = await _run(db, monkeypatch, value, _coming_day())
    assert len(armed) == 1 and armed[0].trigger.id != first


async def test_until_the_end_of_that_day_the_wait_is_over_the_next_day(db, monkeypatch, notified, broker):  # noqa: F811
    armed, shown, first = await _run(db, monkeypatch, "2", _coming_day())
    assert armed == []
    assert shown == [(first, "fired", False)]  # the Stops panel then says the leg has no stop, and since when


async def test_on_the_day_itself_it_still_waits_and_is_set_again(db, monkeypatch, notified, broker):  # noqa: F811
    armed, _shown, first = await _run(db, monkeypatch, "2", _coming_day(), after=HOUR)
    assert len(armed) == 1 and armed[0].trigger.id != first


async def test_a_choice_made_after_that_day_ended_does_not_end_the_wait(db, monkeypatch, notified, broker):  # noqa: F811
    """The value in force when the day ended decides, so changing it later neither ends nor brings back a wait."""
    armed, _shown, first = await _run(db, monkeypatch, "2", OPEN_AT)
    assert len(armed) == 1 and armed[0].trigger.id != first


@pytest.mark.parametrize("value", ["1", "2"])
async def test_leg_stops_an_index_exit_switched_off_come_back_the_next_day(db, monkeypatch, notified, broker,  # noqa: F811
                                                                           value):
    """Never reached, so "until the end of that day" may not drop them: only the reached index stop ends with its day."""
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    await _leg_stop(app, stored.id, ids[2])
    await _index_stop(app, stored.id)
    market, keys, monitor = await _watch(db, ids)
    await store.set_preference(db, stored.user_ref, KEY, value)
    start = market.at = _coming_day()
    market.tick(INDEX, "19900.00")
    assert await monitor.step() == 1
    assert await _stops(db, stored.id) == []
    later = start + DAY
    while not may_act.market_open(market.feed.ctx, later):
        later += DAY
    monkeypatch.setattr(real_action_store, "_now", lambda: later)
    for key in keys:
        market.tick(key, "40.00")
    await _tick(market, monitor, INDEX, "22900.00", later)
    back = {(r.trigger.kind, r.trigger.contract_id) for r in await _stops(db, stored.id)}
    legs = {("leg_stop", ids[0]), ("leg_stop", ids[2])}
    assert back == (legs if value == "2" else legs | {("conditional_exit", None)})
