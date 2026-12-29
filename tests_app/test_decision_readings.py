"""Issues 802 and 815 (migration 0073): the record keeps the time of the reading that decided a fired stop or index
exit, and whether a basket's index value was live or a not-live value the user confirmed."""
from __future__ import annotations

import datetime
from decimal import Decimal as D

import pytest
from ofo_app import adjustment_readers as readers
from ofo_app import entry_facts_store as facts
from ofo_app import paper_trigger_store as triggers
from sqlalchemy import text
from test_index_one_rule import OLD, _ctx, _quote
from test_paper_monitor import INDEX, Market, _monitor
from test_paper_routes import db  # noqa: F401 - the rollback fixture
from test_stop_fired_message import _condor
from test_strategy_tracking import _setup


async def _ticks(db, sid: int) -> list[tuple]:  # noqa: F811
    rows = await db.execute(text("SELECT trigger_id, tick_at FROM public.paper_trigger_fire_ticks "
                                 "WHERE strategy_id = :s"), {"s": sid})
    return [tuple(r) for r in rows]


@pytest.mark.parametrize("kind", ["leg_stop", "conditional_exit"])
async def test_a_fired_exit_records_the_time_of_the_tick_that_decided_it(db, kind):  # noqa: F811
    market = Market()
    stored, ids, keys = await _condor(db)
    new = (triggers.NewTrigger("leg_stop", "above", D("140.70"), contract_id=ids[0]) if kind == "leg_stop"
           else triggers.NewTrigger("conditional_exit", "above", D("22900"), underlying="NIFTY"))
    added = await triggers.add(db, stored.id, new)
    monitor = _monitor(db, market)
    await monitor.step()
    for key, price in zip(keys, ("141", "20", "130", "34"), strict=True):
        market.tick(key, price)
    decided = market.at
    market.tick(INDEX, "22950.00")
    market.at = decided + datetime.timedelta(seconds=40)  # the fire's clock is later than the tick
    assert await monitor.step() == 1
    [(trigger_id, tick_at)] = await _ticks(db, stored.id)
    assert tick_at == decided and trigger_id == added


async def _kind(db, sid: int, basket: int) -> str | None:  # noqa: F811
    return (await db.execute(text("SELECT spot_kind FROM public.strategy_basket_spot_kinds WHERE strategy_id = :s "
                                  "AND basket_no = :b"), {"s": sid, "b": basket})).scalar_one_or_none()


@pytest.mark.parametrize("kind", ["live", "not_live", None])
async def test_a_basket_keeps_what_kind_of_index_value_it_used(db, kind):  # noqa: F811
    sid = (await _setup(db))[1].id
    when = datetime.datetime(2026, 11, 25, 5, 0, tzinfo=datetime.UTC)
    await facts.record_basket(db, sid, 0, facts.BasketFacts(when, D("24187.35"), None, {}, when, kind))
    assert await _kind(db, sid, 0) == kind
    await facts.record_basket(db, sid, 0, facts.BasketFacts(when, D("24000"), None, {}, when, "live"))
    assert await _kind(db, sid, 0) == kind  # the stored basket is never rewritten, nor given another one's kind


@pytest.mark.parametrize("confirmed, expected", [(False, "live"), (True, "not_live")])
async def test_the_spot_reader_says_which_kind_it_answered(confirmed, expected):
    ctx = _ctx(OLD) if confirmed else _ctx(_quote(D("24100.55")))
    kinds: list[str] = []
    await readers._index_spot_held(ctx, None, "NIFTY", confirmed, kinds)
    assert kinds == [expected]
