# ruff: noqa: F811 - the imported fixtures are used as test arguments
"""#757 and #776: what is judged and stamped for an exit is what holds UNDER the strategy's row lock.

#757 (ADR-330 (6), ADR-008): the fired stop's max-loss line is worked out on the book the door exited, so a lot added
between the worker's first look and the lock is in the figure. #776: the tracking exit's ``placed_at`` is read after the
lock, so an add committed just before it is never stamped later than the exit that closed it.
"""
from __future__ import annotations

import datetime
import itertools
from http import HTTPStatus

from ofo_app import paper_exit, paper_store, strategy_store
from ofo_app.routes import tracking as tracking_routes
from test_exit_door import _client, _closing, _open_book, _setup, dt
from test_paper_monitor import _alerts
from test_stop_fired_message import AT, PRICES, SHORT_CALL, SIDES, D, _fire_leg, db  # noqa: F401 - fixture


async def test_757_a_lot_added_before_the_lock_is_in_the_fired_line(db, monkeypatch):
    real = paper_exit.exit_strategy

    async def add_then_exit(conn, **kw):
        ids = (await strategy_store.load(conn, kw["user_ref"], kw["strategy_id"])).saved.contract_ids
        await paper_store.place(conn, kw["user_ref"], kw["strategy_id"], [
            paper_store.NewOrder(ids[i], SIDES[i], 65, D(PRICES[i]), "add", AT) for i in range(4)])
        return await real(conn, **kw)

    monkeypatch.setattr(paper_exit, "exit_strategy", add_then_exit)
    _m, stored, _ids, fires = await _fire_leg(db, SHORT_CALL, "140.70", "141.00")
    [(_title, text)] = await _alerts(db, stored.id)
    assert fires == 1
    # the condor became two lots before the lock: twice the one-lot figure (Rs 12,025.00)
    assert text.endswith("max loss at that point Rs 24,050.00"), text


async def test_776_the_tracking_exit_is_stamped_after_the_strategy_lock(db, monkeypatch):
    app, stored, *_ = await _setup(db)
    start = dt(2026, 10, 8, 4, 0)
    ticks = (start + datetime.timedelta(seconds=n) for n in itertools.count())
    at_lock: list[datetime.datetime] = []
    real = tracking_routes.store.lock_strategy

    async def locked(conn, user_ref, strategy_id):
        await real(conn, user_ref, strategy_id)
        at_lock.append(next(ticks))

    async with _client(app) as client:
        await _open_book(client, stored)
        app.dependency_overrides[tracking_routes.get_answer_clock] = lambda: lambda: next(ticks)
        monkeypatch.setattr(tracking_routes.store, "lock_strategy", locked)
        reply = await client.post(f"/strategies/{stored.id}/tracking/exit", json={"legs": [0]})  # a sold leg (ADR-330 (71))
    assert reply.status_code == HTTPStatus.OK, reply.text
    (row,) = await _closing(db, stored.id, list(stored.saved.contract_ids))
    assert at_lock and row[-1] > at_lock[0], (row[-1], at_lock)
