"""ADR-358 / ADR-330 (70) / ADR-333 (1): ``adjustments.stop_reset_wait_minutes``, each user's own wait before an
UNANSWERED reached stop is set again, on the real worker path (``PaperMonitor.step``). Numbers: a sold leg, stop above
120.00, reached at 121.00."""
from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from ofo_app import settings_store
from ofo_app import user_preferences_store as prefs
from sqlalchemy import text
from test_held_stop_set_again_330_70 import MINUTE, _answer, _fired, _stops, _tick
from test_paper_triggers_routes import notified  # noqa: F401 - fixture
from test_real_held_condor_1222 import _leg_stop, _position, _watch, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client

pytestmark = pytest.mark.real_preferences

KEY = "adjustments.stop_reset_wait_minutes"


async def _set_back(world, stored, at):
    """One safe-side tick at ``at``: whether the stop is set again."""
    conn, market, monitor, key = world
    await _tick(market, monitor, key, "119.00", at)
    return len(await _stops(conn, stored.id)) == 1


async def _chosen(conn, minutes, value_for=None):
    """A fired stop whose owner (or ``value_for``, another user) chose ``minutes``."""
    app, stored, ids, first, market, keys, monitor = await _fired(conn)
    await prefs.set_preference(conn, value_for or stored.user_ref, KEY, minutes)
    await monitor.reload()
    return app, stored, ids, first, market, keys, monitor


@pytest.mark.parametrize("minutes", [1, 30, 90])
async def test_an_unanswered_stop_waits_the_users_minutes(db, notified, broker, minutes):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _chosen(db, str(minutes))
    start = market.at
    assert not await _set_back((db, market, monitor, keys[0]), stored, start + minutes * MINUTE - MINUTE / 2)
    assert await _set_back((db, market, monitor, keys[0]), stored, start + minutes * MINUTE + MINUTE / 2)


async def test_after_continue_there_is_no_wait(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _chosen(db, "375")
    await _answer(db, stored, "continue", market.at)
    await monitor.reload()  # the periodic reload
    assert await _set_back((db, market, monitor, keys[0]), stored, market.at + MINUTE)


async def test_zero_never_fires_again_while_the_price_is_still_past(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _chosen(db, "0")
    start = market.at
    for n in range(1, 6):
        assert await _tick(market, monitor, keys[0], "121.00", start + n * MINUTE) == 0
    assert await _stops(db, stored.id) == []
    assert await _set_back((db, market, monitor, keys[0]), stored, start + 6 * MINUTE)
    assert await _tick(market, monitor, keys[0], "121.00", start + 7 * MINUTE) == 1  # a new crossing, once


async def test_another_users_value_is_not_applied(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _chosen(db, "375", value_for="someone-else")
    assert await _set_back((db, market, monitor, keys[0]), stored, market.at + 6 * MINUTE)


async def test_the_admin_default_applies_to_a_user_who_chose_nothing(db, notified, broker):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _fired(db)
    await settings_store.add_setting(db, KEY, "20", set_by="admin-test", correlation_id="c2-test")
    await monitor.reload()
    start = market.at
    assert not await _set_back((db, market, monitor, keys[0]), stored, start + 19 * MINUTE)
    assert await _set_back((db, market, monitor, keys[0]), stored, start + 21 * MINUTE)


@pytest.mark.parametrize("bad", ["500", "-1", "2.5"])
async def test_a_bad_stored_value_waits_five_minutes(db, notified, broker, bad):  # noqa: F811
    _app, stored, _ids, _first, market, keys, monitor = await _fired(db)
    await db.execute(text("INSERT INTO public.user_adjustment_preferences (user_ref, key, value, effective_from, note)"
                          " VALUES (:u, :k, :v, clock_timestamp(), '')"),
                     {"u": stored.user_ref, "k": KEY, "v": Decimal(bad)})
    await monitor.reload()
    start = market.at
    assert not await _set_back((db, market, monitor, keys[0]), stored, start + 4 * MINUTE)
    assert await _set_back((db, market, monitor, keys[0]), stored, start + 6 * MINUTE)


async def test_a_stop_that_was_not_reached_keeps_watching(db, notified, broker):  # noqa: F811
    app, stored, ids = await _position(db, "held")
    await _leg_stop(app, stored.id, ids[0])
    other = await _leg_stop(app, stored.id, ids[2])
    await prefs.set_preference(db, stored.user_ref, KEY, "375")
    market, keys, monitor = await _watch(db, ids)
    market.tick(keys[0], "121.00")
    assert await monitor.step() == 1
    assert [r.trigger.id for r in await _stops(db, stored.id)] == [other]
    assert await _tick(market, monitor, keys[2], "121.00", market.at + datetime.timedelta(minutes=1)) == 1


@pytest.mark.parametrize("minutes", ["0", "45"])
async def test_the_stops_reply_states_the_users_wait(db, notified, broker, minutes):  # noqa: F811
    app, stored, *_ = await _chosen(db, minutes)
    async with _client(app) as c:
        rows = (await c.get(f"/paper/strategies/{stored.id}/triggers")).json()["triggers"]
    assert [r["waiting_minutes"] for r in rows if r["waiting"]] == [int(minutes)]
