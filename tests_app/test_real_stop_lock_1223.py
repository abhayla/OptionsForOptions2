"""A stop reached on a HELD position takes the strategy row lock before it reads the legs, as the paper door does.

Two real connections, committed rows. The user's own change (an exit, an add) is in flight on one: the strategy lock is
held and the orders are written, not committed. The worker's fire runs on the other. It must wait, then act on the
position as the change left it. Without the lock it reads the old legs: its record and alert name a leg already exited
and miss the added units, or the two deadlock on the stop's row. Each test also proves the stop does fire.
Spec basis: ADR-292 (4)/(5), ADR-330 (73), ADR-281.
"""
from __future__ import annotations

import asyncio
from decimal import Decimal as D

import test_paper_monitor as pm
from ofo_app import (
    held_entry_store,
    paper_monitor,
    paper_store,
    real_action_store,
    settings_store,
    strategy_store,
    tracked_contracts,
)
from ofo_app import paper_trigger_store as triggers
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from test_exit_door import _remove_paper_rows, _someone_waits_on_a_lock
from test_strategy_tracking import _user, _with_draft

LOT = 65


class _Held:
    """One committed held condor (one lot a leg), its armed stops, and a monitor on its own connections."""

    def __init__(self, engine, user: str) -> None:
        self.engine, self.user, self.contract_ids = engine, user, []
        self.market = pm.Market()
        sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        self.monitor = paper_monitor.PaperMonitor(sessions, lambda: self.market.feed,
                                                  leg_prices=self.market.leg_prices, read_settings=self._settings,
                                                  monotonic=lambda: 0.0)

    async def _settings(self):
        async with self.engine.connect() as conn:
            return await settings_store.settings_in_force(conn)

    async def store(self, new_triggers) -> None:
        async with self.engine.connect() as conn:
            every = text("SELECT id FROM public.catalogue_contracts")
            before = {r[0] for r in await conn.execute(every)}
            await conn.rollback()
            async with conn.begin():
                _, stored = await _with_draft(conn, self.user)
                self.contract_ids = sorted({r[0] for r in await conn.execute(every)} - before)
                self.id, self.ids = stored.id, list(stored.saved.contract_ids)
                self.sides = [leg.action.value for leg in stored.saved.definition.legs]
                await paper_store.place(conn, self.user, self.id, [self.order(i, "open") for i in range(4)])
                await held_entry_store.record(conn, self.id, pm.OPEN_AT, "Zerodha")
                for new in new_triggers(self.ids):
                    await triggers.add(conn, self.id, new)
            async with conn.begin():
                assert (await strategy_store.kinds_of(conn, [self.id]))[self.id] == "real"
                self.contracts = await tracked_contracts.resolve(conn, self.ids)
        self.keys = [c.feed_key for c in self.contracts]

    def order(self, i: int, kind: str) -> paper_store.NewOrder:
        side = self.closing(i) if kind == "exit" else self.sides[i]
        return paper_store.NewOrder(self.ids[i], side, LOT, D("30.00"), kind, pm.OPEN_AT)

    def closing(self, i: int) -> str:
        return "BUY" if self.sides[i] == "SELL" else "SELL"

    async def watch(self) -> None:
        self.market.tick(pm.INDEX, "22900.00")
        for key in self.keys:
            self.market.tick(key, "40.00")
        assert await self.monitor.step() == 0, "nothing is crossed yet"

    async def fire_while_in_flight(self, orders, *, written_first: bool) -> int:
        """The user's change holds the strategy lock; the worker's pass starts; once it waits on a database lock the
        change commits. ``written_first``: the orders are already written when the pass starts; else they are written
        while it waits. Returns the pass's fires."""
        async with self.engine.connect() as conn, conn.begin():
            await strategy_store.lock_strategy(conn, self.user, self.id)
            if written_first:
                await paper_store.place(conn, self.user, self.id, orders)
            fire = asyncio.create_task(self.monitor.step())
            waits = False
            for _ in range(100):
                waits = await _someone_waits_on_a_lock(self.engine)
                if waits or fire.done():
                    break
                await asyncio.sleep(0.05)
            assert waits, "the worker's fire never met the change in flight: this run proves nothing"
            if not written_first:  # the exit cancels the leg's stop too: a fire that claimed it first deadlocks here
                await paper_store.place(conn, self.user, self.id, orders)
        return await asyncio.wait_for(fire, 30)

    async def fired(self) -> list[dict[int, tuple[str, int]]]:
        """Each ``stop_fired`` record, oldest first: contract id -> (closing side, units)."""
        async with self.engine.connect() as conn:
            return [{leg.contract_id: (leg.side, leg.quantity) for leg in r.legs}
                    for r in await real_action_store.load(conn, self.id) if r.action == "stop_fired"]

    async def alerts(self) -> list[str]:
        async with self.engine.connect() as conn:
            return [body for _title, body in await pm._alerts(conn, self.id)]


async def _remove(admin_engine, held: _Held) -> None:
    mine = "(SELECT id FROM public.strategies WHERE user_ref = :u)"
    async with admin_engine.connect() as conn, conn.begin():
        alerts = [r[0] for r in await conn.execute(text(
            "SELECT c.table_name FROM information_schema.columns c JOIN information_schema.tables t "
            "USING (table_schema, table_name) WHERE c.table_schema = 'public' AND c.column_name = 'strategy_id' "
            "AND t.table_type = 'BASE TABLE' AND c.table_name LIKE '%alert%' ORDER BY 1"))]
        for table in (*alerts, "real_action_records", "strategy_held_entries"):
            await conn.execute(text(f'ALTER TABLE public."{table}" DISABLE TRIGGER USER'))
            await conn.execute(text(f'DELETE FROM public."{table}" WHERE strategy_id IN {mine}'),  # noqa: S608
                               {"u": held.user})
            await conn.execute(text(f'ALTER TABLE public."{table}" ENABLE TRIGGER USER'))
    await _remove_paper_rows(admin_engine, held.user, held.contract_ids)


async def test_an_index_stop_waits_for_the_change_in_flight_and_covers_the_legs_it_left(app_engine, admin_engine):
    """In flight: leg 0 exited, one lot added to leg 1. The stop fires once, for legs 1 (two lots), 2 and 3."""
    held = _Held(app_engine, _user())
    try:
        await held.store(lambda _ids: [triggers.NewTrigger("conditional_exit", "below", pm.LEVEL, underlying="NIFTY")])
        await held.watch()
        held.market.tick(pm.INDEX, "22849.95")
        fires = await held.fire_while_in_flight([held.order(0, "exit"), held.order(1, "add")],
                                                written_first=True)
        assert held.monitor.failures == 0
        assert fires == 1, "the stop does fire"
        assert await held.fired() == [{held.ids[1]: (held.closing(1), 2 * LOT), held.ids[2]: (held.closing(2), LOT),
                                       held.ids[3]: (held.closing(3), LOT)}]
        (alert,) = await held.alerts()
        named = [str(paper_monitor._contract_text(c)) in alert for c in held.contracts]
        assert named == [False, True, True, True], alert
    finally:
        held.monitor.close()
        await _remove(admin_engine, held)


async def test_a_leg_stop_firing_while_its_leg_is_exited_stores_nothing_and_never_deadlocks(app_engine, admin_engine):
    """First the leg 1 stop fires on this position (the watch works). Then the leg 0 stop is reached while leg 0's exit
    is in flight, and that exit cancels the stop: no second record, no second alert, no deadlock."""
    held = _Held(app_engine, _user())
    try:
        await held.store(lambda ids: [triggers.NewTrigger("leg_stop", "above", D("120.00"), contract_id=ids[i])
                                      for i in (0, 1)])
        await held.watch()
        held.market.tick(held.keys[1], "130.00")
        assert await held.monitor.step() == 1, "the stop does fire"
        first = [{held.ids[1]: (held.closing(1), LOT)}]
        assert await held.fired() == first
        assert await held.monitor.step() == 0

        held.market.tick(held.keys[0], "130.00")
        assert await held.fire_while_in_flight([held.order(0, "exit")], written_first=False) == 0
        assert held.monitor.failures == 0, "no deadlock, no timeout"
        assert await held.fired() == first
        assert len(await held.alerts()) == 1
    finally:
        held.monitor.close()
        await _remove(admin_engine, held)
