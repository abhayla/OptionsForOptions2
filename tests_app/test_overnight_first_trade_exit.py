"""ADR-353 (PROPOSED): an untraded leg must not hold back the whole index exit. Real monitor, real database; the Kite
frames and the clock are faked (the harness of ``test_overnight_first_trade``). ids[0] is SOLD, ids[1] BOUGHT."""
from __future__ import annotations

import datetime

from ofo_app import actionable_alerts as aa
from ofo_app import paper_trigger_store as triggers
from sqlalchemy import text
from test_overnight_first_trade import TODAY, YESTERDAY, D, _run, _set_up
from test_paper_monitor import _monitor, _stops, db  # noqa: F401 - db is a fixture

LATER = TODAY + datetime.timedelta(minutes=30)


async def _exit_armed(db, market, stored, keys, *, traded: tuple[bool, bool]):  # noqa: F811
    sold_traded, bought_traded = traded
    monitor = _monitor(db, market)
    await monitor.step()
    await triggers.add(db, stored.id, triggers.NewTrigger("conditional_exit", "below", D("22850.00"),
                                                          underlying="NIFTY"))
    monitor.notify()
    await monitor.step()
    market.at = TODAY
    market.option(keys[0], "41.00", TODAY if sold_traded else YESTERDAY, TODAY)
    market.option(keys[1], "12.50", TODAY if bought_traded else YESTERDAY, TODAY)
    market.index("22800.00")
    await _run(monitor)
    return monitor


async def _closed(db, stored) -> list[int]:  # noqa: F811
    return [r[0] for r in (await db.execute(text(
        "SELECT contract_id FROM public.paper_orders WHERE strategy_id = :s AND trigger_id IS NOT NULL ORDER BY id"),
        {"s": stored.id})).all()]


async def _messages(db, stored) -> list[str]:  # noqa: F811
    user = (await db.execute(text("SELECT user_ref FROM public.strategies WHERE id = :s"),
                             {"s": stored.id})).scalar_one()
    return [a.note[0] for a in await aa.history(db, user) if a.strategy_id == stored.id and a.note is not None]


async def test_an_untraded_bought_wing_does_not_hold_back_the_sold_leg(db):  # noqa: F811
    market, stored, ids, keys = await _set_up(db)
    monitor = await _exit_armed(db, market, stored, keys, traded=(True, False))
    assert await _closed(db, stored) == [ids[0]]
    market.index("22795.00")
    await _run(monitor)
    assert await _closed(db, stored) == [ids[0]], "no second order while the wing waits"
    assert "exit_waiting_first_price" in await _messages(db, stored), "the wait is said"
    # it trades after the index came back, and after a restart of the monitor: the started exit completes
    market.at = LATER
    monitor = _monitor(db, market)
    await monitor.step()
    market.index("22900.00")
    market.option(keys[1], "11.00", LATER, LATER)
    market.index("22905.00")
    await _run(monitor)
    assert await _closed(db, stored) == [ids[0], ids[1]]
    assert len(await _stops(db, stored.id)) == len(ids)


async def test_an_untraded_sold_leg_keeps_its_bought_cover(db):  # noqa: F811
    market, stored, ids, keys = await _set_up(db)
    monitor = await _exit_armed(db, market, stored, keys, traded=(False, True))
    assert await _closed(db, stored) == []
    market.at = LATER
    monitor.notify()
    await monitor.step()  # ``_run`` released the monitor's subscription: take it again before the ticks
    market.option(keys[0], "45.00", LATER, LATER)
    market.option(keys[1], "11.00", LATER, LATER)
    market.index("22790.00")
    await _run(monitor)
    assert sorted(await _closed(db, stored)) == sorted(ids)


async def test_a_packet_with_no_trade_time_keeps_a_leg_that_traded_today_live(db):  # noqa: F811
    market, _stored, _ids, keys = await _set_up(db)
    market.provider.subscribe([keys[0]])
    market.at = TODAY
    market.option(keys[0], "41.00", TODAY, TODAY)
    market.option(keys[0], "41.50", datetime.datetime.fromtimestamp(0, TODAY.tzinfo), TODAY)
    assert not market.provider.awaiting_first_trade(keys[0], TODAY)
