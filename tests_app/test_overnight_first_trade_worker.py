"""PROOF (no fix): the REAL background Worker judges Monday 09:15 on option prices that last arrived on Friday.

ADJ-02 is seeded as in ``test_background_worker.py``. Friday 11:40 the feed is fed whole; on Monday 09:15 ONLY the
index ticks: no option contract has traded. The real Worker, and the real paper monitor reading the Worker's own
snapshot over a fake Redis (the bus mode), must judge nothing on those option prices.
"""
from __future__ import annotations

import datetime
import types

import fakeredis
from ofo.marketdata.fanout import FanOut
from ofo.timeutil import IST
from ofo_app import paper_monitor
from ofo_app import paper_trigger_store as triggers
from ofo_app.live_market import KiteProvider
from ofo_app.live_push import LiveFeed
from ofo_app.routes.outcome import MarketContext
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_background_worker import (  # noqa: F401
    BEFORE_CROSS_SPOT,
    CROSS_SPOT,
    _Draining,
    _pin_intraday,
    _push_spot,
    _seeded,
    _worker,
    app_db_url,
)

CLEAR_SECONDS = 120
MONDAY = datetime.datetime(2026, 11, 9, 9, 15, 5, tzinfo=IST)  # the scenario is Friday 2026-11-06 11:40 IST
SECONDS = 300  # spot clear of the line for two 1-minute closes, then across it for three


async def test_no_rule_is_judged_on_fridays_option_prices(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seeded(app_db_url, monkeypatch)
    await _pin_intraday(app_db_url, sid)
    now = [MONDAY]
    scn.clock_box[0] = MONDAY
    worker = _worker(scn, lambda: now[0])
    for s in range(SECONDS):
        now[0] = MONDAY + datetime.timedelta(seconds=s)
        if s % 10 == 0:
            scn.clock_box[0] = now[0]
            _push_spot(scn, BEFORE_CROSS_SPOT if s <= CLEAR_SECONDS else CROSS_SPOT, now[0])
        await worker.cycle()
    assert worker.errors == []
    async with app_db_url.connect() as conn:
        held = (await conn.execute(text("SELECT rule_id, value, reason FROM public.adjustment_held_crossings "
                                        "WHERE strategy_id = :s"), {"s": sid})).all()
        opened = (await conn.execute(text("SELECT rule_id FROM public.adjustment_suggestions "
                                          "WHERE strategy_id = :s"), {"s": sid})).all()
    judged = sorted({(r[0], str(r[1]), r[2]) for r in held})
    assert (judged, opened) == ([], []), (f"rules judged on Friday's option prices (status {worker.status.get(sid)}): "
                                          f"held {judged}, opened {opened}")


async def test_the_monitor_never_fires_a_leg_stop_on_the_workers_reading_of_fridays_price(app_db_url,  # noqa: F811
                                                                                          monkeypatch):
    sid, scn = await _seeded(app_db_url, monkeypatch)
    redis = fakeredis.FakeAsyncRedis()
    monkeypatch.setattr(paper_monitor, "_bus_client", lambda: redis)
    now = [MONDAY]
    worker = _Draining(**_worker_arguments(scn, lambda: now[0]), want_client=redis)
    async with app_db_url.connect() as conn:
        leg = (await conn.execute(text("SELECT contract_id FROM public.paper_orders WHERE strategy_id = :s "
                                       "AND side = 'SELL' ORDER BY id LIMIT 1"), {"s": sid})).scalar_one()
    scn.clock_box[0] = MONDAY
    _push_spot(scn, CROSS_SPOT, MONDAY)
    await worker.cycle()
    async with app_db_url.begin() as conn:
        await triggers.add(conn, sid, triggers.NewTrigger("leg_stop", "above", paper_monitor.Decimal("0.05"),
                                                          contract_id=leg))
    sessions = async_sessionmaker(app_db_url, expire_on_commit=False)
    api = KiteProvider(scn.provider.instrument_master(), clock=lambda: now[0])  # the API's book: restarted, no leg yet
    api.on_connected(now[0])
    _push_spot(types.SimpleNamespace(provider=types.SimpleNamespace(
        underlying_quote=scn.provider.underlying_quote, instrument_master=api.instrument_master,
        on_frame=api.on_frame)), CROSS_SPOT, now[0])
    feed = LiveFeed(MarketContext(api, lambda: now[0], scn.rate, None), FanOut(api))

    async def read_settings():
        return worker._settings(now[0])

    monitor = paper_monitor.PaperMonitor(sessions, lambda: feed, read_settings=read_settings, monotonic=lambda: 0.0)
    await monitor.step()
    await monitor.step()
    async with app_db_url.connect() as conn:
        fired = (await conn.execute(text("SELECT price FROM public.paper_orders WHERE strategy_id = :s "
                                         "AND kind = 'stop'"), {"s": sid})).all()
    assert fired == [], f"a leg stop fired on Friday's price with no option tick on Monday: {fired}"


def _worker_arguments(scn, clock) -> dict:
    """The constructor arguments ``test_background_worker._worker`` uses, plus nothing: kept in one place."""
    made = _worker(scn, clock)
    return {"provider_for": made._provider_for, "lister": made._lister, "clock": clock,
            "settings": made._settings, "preferences": made._preferences, "user_values": made._user_values_read}
