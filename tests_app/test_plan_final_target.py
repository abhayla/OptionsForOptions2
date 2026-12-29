"""ADR-330 (57): a closed trade's PERCENT target reads the figure the plan watch showed before the close (entry or
after a roll), from stored records; where the max profit cannot be determined it stays "not available". Scenario mode
(its own contracts and expiry kind), real PostgreSQL. The scenario tests commit, so each takes its own scenario and
this file is apart from test_plan_final_line.py (finding: a committed catalogue refuses that file's smaller one)."""
from __future__ import annotations

import datetime
from dataclasses import replace
from decimal import Decimal
from http import HTTPStatus

from ofo.engine.display import format_whole_rupees
from ofo.engine.orderbook import net_positions
from ofo_app import paper_store, plan_ending, playbook_store, tracked_contracts
from sqlalchemy import event
from test_adjustment_check import _seeded, app_db_url  # noqa: F401 - the check tests' fixture
from test_plan_watch import _watch

D = Decimal


async def _watch_target(strategy_id):
    status, out = await _watch(strategy_id)
    assert status == HTTPStatus.OK, out
    return next(x for x in out["lines"] if x["kind"] == "target")["fires_at"]


async def _closed_line(app_engine, strategy_id):
    async with app_engine.connect() as conn:
        orders = await paper_store.load(conn, strategy_id)
        return await plan_ending.plan_final_text(conn, "owner", strategy_id, orders, None)


async def _trade(app_engine, strategy_id, orders):
    async with app_engine.begin() as conn:
        await paper_store.place(conn, "owner", strategy_id, orders)


async def _exit_all(app_engine, strategy_id, at):
    async with app_engine.connect() as conn:
        held = await paper_store.load(conn, strategy_id)
    book = net_positions([o.order.as_paper() for o in held], {})
    await _trade(app_engine, strategy_id, [
        paper_store.NewOrder(int(p.instrument_id), "BUY" if p.net_quantity < 0 else "SELL", abs(p.net_quantity),
                             D("10"), "exit", at) for p in book.positions if p.net_quantity != 0])


def _said(amount):
    return f"target Rs {format_whole_rupees(D(amount), signed=False)}."


async def _after(app_engine, strategy_id, minutes):
    async with app_engine.connect() as conn:
        orders = await paper_store.load(conn, strategy_id)
    return max(o.order.placed_at for o in orders) + datetime.timedelta(minutes=minutes)


async def test_a_percent_target_reads_what_the_watch_showed_before_the_close(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    shown = await _watch_target(sid)
    await _exit_all(app_db_url, sid, await _after(app_db_url, sid, 5))
    line = await _closed_line(app_db_url, sid)
    print("FIGURES", shown, line)
    assert _said(shown) in line, (shown, line)


async def test_a_percent_target_after_a_roll_is_the_rolled_books_not_the_entrys(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    entry = await _watch_target(sid)
    async with app_db_url.connect() as conn:
        orders = await paper_store.load(conn, sid)
    sold = next(o.order for o in orders if o.order.side == "SELL")
    at = await _after(app_db_url, sid, 1)
    await _trade(app_db_url, sid, [  # a roll of one short leg: bought back dearer, sold again (one basket)
        paper_store.NewOrder(sold.contract_id, "BUY", sold.quantity, sold.price + D("30"), "exit", at),
        paper_store.NewOrder(sold.contract_id, "SELL", sold.quantity, sold.price + D("20"), "add", at)])
    shown = await _watch_target(sid)
    assert shown != entry
    await _exit_all(app_db_url, sid, await _after(app_db_url, sid, 5))
    line = await _closed_line(app_db_url, sid)
    print("FIGURES", entry, shown, line)
    assert _said(shown) in line and _said(entry) not in line, (entry, shown, line)


async def test_an_unlimited_max_profit_keeps_the_target_not_available(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-03")
    async with app_db_url.connect() as conn:
        orders = await paper_store.load(conn, sid)
    short_call = max((o.order for o in orders if o.order.side == "SELL"), key=lambda o: o.contract_id)
    calls = await _call_contract(app_db_url, [o.order.contract_id for o in orders])
    bought = next(o.order for o in orders if o.order.side == "BUY" and o.order.contract_id in calls)
    at = await _after(app_db_url, sid, 1)
    await _trade(app_db_url, sid, [paper_store.NewOrder(bought.contract_id, "BUY", short_call.quantity * 2,
                                                        bought.price, "add", at)])  # net long calls: no max profit
    await _exit_all(app_db_url, sid, await _after(app_db_url, sid, 5))
    assert "target not available." in await _closed_line(app_db_url, sid)


async def _call_contract(app_engine, ids):
    async with app_engine.connect() as conn:
        found = await tracked_contracts.resolve(conn, sorted(set(ids)))
    return {c.contract_id for c in found if c.stored.listed.contract.instrument_type == "CE"}


async def test_the_percent_reads_do_not_grow_with_the_number_of_ended_trades(app_db_url, monkeypatch):  # noqa: F811
    """The Positions list does fixed database work (finding F-3): one trade or five, the same statements."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-04")
    await _exit_all(app_db_url, sid, await _after(app_db_url, sid, 5))
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_rest):
        statements.append(statement)

    async with app_db_url.connect() as conn:
        orders = await paper_store.load(conn, sid)
        plan = await playbook_store.plan_for(conn, "owner", sid)
        event.listen(conn.sync_connection, "before_cursor_execute", record)
        counts, figures = [], []
        for size in (1, 5):
            statements.clear()
            got = await plan_ending.percent_targets(
                conn, [(replace(plan, strategy_id=sid + n), orders) for n in range(size)])
            counts.append(len(statements))
            figures.append(sorted(set(got.values())))
    print("STATEMENTS", counts, figures)
    assert counts[0] == counts[1] > 0 and figures[0] == figures[1], (counts, figures)
