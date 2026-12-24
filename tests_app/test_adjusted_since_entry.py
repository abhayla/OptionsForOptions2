"""ADR-330 (1), second paragraph (owner 26 Nov): "an adjustment of the trade (for example a roll of the tested side)
does not move the stop amounts either; only the user editing the plan does. The plan then shows the unchanged stop with
a line that the trade has been adjusted since entry, so he can edit it if he wants."

Real paper flow: entry, plan accept, later basket and plan read all go through the HTTP routes on real PostgreSQL (every
test rolled back). What counts as an adjustment is ADR-255 (a later basket that changes the open position; a partial
exit counts, closing every open leg does not). Only the order clock is moved: the entry basket is the first
``placed_at``, so a later basket needs a later one.
"""
from __future__ import annotations

import asyncio
import datetime
from http import HTTPStatus

import pytest
import test_stop_base_fixed as stop_base
from ofo_app import adjustment_readers as readers
from ofo_app.routes.outcome import get_answer_clock
from test_strategy_store import _client
from test_strategy_tracking import ANSWERED, _paper_body, _setup

LINE = "This trade has been adjusted since entry."
QTY = 65
LATER = ANSWERED + datetime.timedelta(hours=1)
ENTRY, ADJUSTMENT = stop_base.ENTRY, stop_base.ADJUSTMENT
seams = stop_base.seams  # the faked book and store


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


def _leg(cid: int, side: str, kind: str) -> dict:
    return {"contract_id": cid, "side": side, "quantity": QTY, "price": "20.00", "kind": kind}


async def _entered_with_plan(db):
    """The four-leg condor added to paper, then its plan accepted from the sheet's own prefill."""
    app, stored, *_ = await _setup(db)
    path = f"/api/strategies/{stored.id}/adjustment-plan"
    async with _client(app) as c:
        placed = await c.post(f"/paper/strategies/{stored.id}/orders", json=_paper_body(stored))
        assert placed.status_code == HTTPStatus.CREATED, placed.text
        sheet = (await c.get(path)).json()
        accepted = await c.post(path, json={"playbook_id": sheet["prefill"]["playbook_id"]})
        assert accepted.status_code == HTTPStatus.OK, accepted.text
    return app, stored, path, accepted.json()


async def _later_basket(app, stored, orders: list[dict]) -> None:
    app.dependency_overrides[get_answer_clock] = lambda: lambda: LATER
    async with _client(app) as c:
        reply = await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": orders})
    assert reply.status_code == HTTPStatus.CREATED, reply.text


async def _read(app, path: str) -> dict:
    async with _client(app) as c:
        reply = await c.get(path)
    assert reply.status_code == HTTPStatus.OK, reply.text
    return reply.json()


def _stops(out: dict) -> dict:
    """Every stop figure the plan shows: the lines in force (kind -> rupee amount) and the plan's own stop fields."""
    plan = out["plan"]
    return {"lines": {x["kind"]: x["amount"] for x in out["stops"]["lines"]},
            "plan": (plan["stop"], plan["stop_rupees"], plan["stop_per_lot"])}


def _line_of(out: dict) -> str | None:
    return out["plan"]["adjusted_line"]


def _roll(stored) -> list[dict]:
    """Roll one short leg: buy it back, sell it again."""
    cid = stored.saved.contract_ids[0]
    side = stored.saved.definition.legs[0].action.value
    other = "BUY" if side == "SELL" else "SELL"
    return [_leg(cid, other, "exit"), _leg(cid, side, "add")]


def _close(stored, positions: range) -> list[dict]:
    legs = stored.saved.definition.legs
    return [_leg(stored.saved.contract_ids[i], "BUY" if legs[i].action.value == "SELL" else "SELL", "exit")
            for i in positions]


async def test_a_roll_keeps_the_stop_amounts_and_the_plan_says_the_trade_was_adjusted(db):
    app, stored, path, before = await _entered_with_plan(db)
    assert _line_of(before) is None
    assert [v for v in _stops(before)["lines"].values() if v is not None] and _stops(before)["plan"][1] is not None
    await _later_basket(app, stored, _roll(stored))
    after = await _read(app, path)
    assert _stops(after) == _stops(before)
    assert _line_of(after) == LINE


async def test_a_partial_close_counts_as_an_adjustment_adr255(db):
    app, stored, path, before = await _entered_with_plan(db)
    await _later_basket(app, stored, _close(stored, range(2)))
    after = await _read(app, path)
    assert _stops(after) == _stops(before)
    assert _line_of(after) == LINE


async def test_an_edit_of_the_plan_after_a_roll_still_says_adjusted(db):
    app, stored, path, before = await _entered_with_plan(db)
    await _later_basket(app, stored, _roll(stored))
    async with _client(app) as c:
        edited = await c.put(path, json={"playbook_id": before["plan"]["playbook_id"], "stop": "30"})
    assert edited.status_code == HTTPStatus.OK, edited.text
    assert _line_of(edited.json()) == LINE


async def test_the_entry_alone_is_not_an_adjustment(db):
    app, _, path, _ = await _entered_with_plan(db)
    assert _line_of(await _read(app, path)) is None


async def test_a_history_that_cannot_be_read_says_nothing(db, monkeypatch):
    app, stored, path, _ = await _entered_with_plan(db)
    await _later_basket(app, stored, _roll(stored))
    monkeypatch.setattr(readers, "history_count", lambda *_a: None)
    assert _line_of(await _read(app, path)) is None


@pytest.mark.parametrize(("orders", "adjusted"), [(ENTRY, False), (ENTRY + ADJUSTMENT, True)])
def test_a_real_book_is_judged_from_the_orders_the_app_holds(seams, monkeypatch, orders, adjusted):
    """No paper order: the real book. The adjustment count stays unknown there (ADR-276 (4)), but a later basket the
    app holds is still said."""
    async def real_rows(*_a):
        return orders
    monkeypatch.setattr(readers, "_real_rows", real_rows)
    seams.orders = []
    tracked = asyncio.run(readers._tracked_on(None, 21, None))
    assert tracked.real_book and tracked.adjustments_used is None
    assert tracked.adjusted_since_entry is adjusted
