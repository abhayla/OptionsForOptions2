"""Issue 1026 (ADR-330 (57)): in scenario mode the answer clock is frozen, so separate order clicks share one
``placed_at``. The closed trade's percent target still reads the book before the CLOSING request, told apart from
earlier requests by stored order identity. Every order here goes through the real order route with that frozen clock
(no hand-set time). Real PostgreSQL; the scenario tests commit, so each takes its own scenario."""
from __future__ import annotations

from http import HTTPStatus

from ofo.engine.orderbook import net_positions
from ofo_app import paper_store
from ofo_app.scenario_mode import refuse_orders
from sqlalchemy import text
from test_adjustment_check import _seeded, app_db_url  # noqa: F401 - the check tests' fixture
from test_adjustment_opportunities import _call
from test_plan_final_target import D, _closed_line, _said, _watch_target

ROUTE_OPEN = {refuse_orders: lambda: None}  # the paper door open; the clock stays the scenario's own frozen one


async def _held(engine, sid):
    async with engine.connect() as conn:
        orders = await paper_store.load(conn, sid)
    book = net_positions([o.order.as_paper() for o in orders], {})
    return orders, {int(p.instrument_id): p.net_quantity for p in book.positions if p.net_quantity != 0}


async def _click(sid, orders):
    status, out = await _call("POST", f"/paper/strategies/{sid}/orders", {"orders": orders}, overrides=ROUTE_OPEN)
    assert status in (HTTPStatus.OK, HTTPStatus.CREATED), out


def _exit(cid, net):
    return {"contract_id": cid, "side": "BUY" if net < 0 else "SELL", "quantity": abs(net), "price": "10",
            "kind": "exit"}


async def _exit_all(engine, sid):
    _, net = await _held(engine, sid)
    await _click(sid, [_exit(c, q) for c, q in net.items()])


async def _roll(engine, sid, leg, price="60"):
    """One basket: buy back the short ``leg`` (0 or 1) and sell the strike 50 further out."""
    _, net = await _held(engine, sid)
    async with engine.connect() as conn:
        rows = (await conn.execute(text(
            "SELECT id, instrument_type, strike FROM public.catalogue_contracts WHERE id = ANY(CAST(:ids AS BIGINT[]))"
        ), {"ids": [c for c, q in net.items() if q < 0]})).all()
        cid, kind, strike = sorted((r.id, r.instrument_type, r.strike) for r in rows)[leg]
        new = (await conn.execute(text(
            "SELECT n.id FROM public.catalogue_contracts AS o JOIN public.catalogue_contracts AS n "
            "ON n.name = o.name AND n.instrument_type = o.instrument_type AND n.expiry = o.expiry "
            "WHERE o.id = :id AND n.strike = :strike AND NOT n.retired AND NOT n.delisted"
        ), {"id": cid, "strike": strike + (50 if kind == "CE" else -50)})).scalar_one()
    await _click(sid, [_exit(cid, net[cid]), {"contract_id": new, "side": "SELL", "quantity": abs(net[cid]),
                                             "price": price, "kind": "add"}])


async def _pages(sid):
    """What the Positions list row and the book page say for this trade: they must be one line."""
    status, listed = await _call("GET", "/paper/strategies", overrides=ROUTE_OPEN)
    assert status == HTTPStatus.OK, listed
    status, book = await _call("GET", f"/paper/strategies/{sid}", overrides=ROUTE_OPEN)
    assert status == HTTPStatus.OK, book
    row = next(s for s in listed["strategies"] if s["strategy_id"] == sid)
    assert row["plan_final_text"] == book["plan_final_text"] is not None, (row["plan_final_text"],
                                                                          book["plan_final_text"])
    return book["plan_final_text"]


async def _one_frozen_stamp(engine, sid, since):
    orders, net = await _held(engine, sid)
    assert net == {} and len({o.order.placed_at for o in orders[since:]}) == 1, orders[since:]


async def test_a_roll_then_exit_all_reads_the_rolled_books_target(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    entry, seeded = await _watch_target(sid), len((await _held(app_db_url, sid))[0])
    await _roll(app_db_url, sid, 0)
    shown = await _watch_target(sid)
    await _exit_all(app_db_url, sid)
    await _one_frozen_stamp(app_db_url, sid, seeded)
    line = await _closed_line(app_db_url, sid)
    print("FIGURES", entry, shown, line)
    assert shown != entry and _said(shown) in line, (entry, shown, line)
    assert _said(shown) in await _pages(sid)


async def test_legs_exited_one_per_click_read_the_book_before_the_last_click(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    entry, seeded = await _watch_target(sid), len((await _held(app_db_url, sid))[0])
    _, net = await _held(app_db_url, sid)
    ordered = sorted(net, key=lambda c: (net[c] > 0, c))  # the sold legs first, a bought leg last
    for cid in ordered[:-1]:
        await _click(sid, [_exit(cid, net[cid])])
    shown = await _watch_target(sid)  # what the watch says with only the last leg open
    await _click(sid, [_exit(ordered[-1], net[ordered[-1]])])
    await _one_frozen_stamp(app_db_url, sid, seeded)
    line = await _closed_line(app_db_url, sid)
    print("FIGURES", entry, shown, line)
    expected = "target not available." if shown is None else _said(shown)
    assert expected in line and _said(entry) not in line, (entry, shown, line)
    assert expected in await _pages(sid)


async def test_two_rolls_then_exit_all_read_the_twice_rolled_books_target(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-13")
    seeded = len((await _held(app_db_url, sid))[0])
    await _roll(app_db_url, sid, 0)
    once = await _watch_target(sid)
    await _roll(app_db_url, sid, 1, "95")
    shown = await _watch_target(sid)
    await _exit_all(app_db_url, sid)
    await _one_frozen_stamp(app_db_url, sid, seeded)
    line = await _closed_line(app_db_url, sid)
    print("FIGURES", once, shown, line)
    assert shown != once and _said(shown) in line and _said(once) not in line, (once, shown, line)
    assert _said(shown) in await _pages(sid)


async def test_a_closing_group_that_cannot_be_told_apart_reads_not_available(app_db_url, monkeypatch):  # noqa: F811
    """One stored request holding an add AND the closing exits at one stamp (what a restored dump would look like:
    every row one transaction): the book before the close is not known, so no figure."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-03")
    orders, net = await _held(app_db_url, sid)
    at = max(o.order.placed_at for o in orders)
    cid = next(c for c, q in net.items() if q > 0)
    merged = [paper_store.NewOrder(cid, "BUY", net[cid], D("10"), "add", at)] + [
        paper_store.NewOrder(c, "BUY" if q < 0 else "SELL", abs(q) * (2 if c == cid else 1), D("10"), "exit", at)
        for c, q in net.items()]
    async with app_db_url.begin() as conn:
        await paper_store.place(conn, "owner", sid, merged)
    assert "target not available." in await _closed_line(app_db_url, sid)
    assert "target not available." in await _pages(sid)
