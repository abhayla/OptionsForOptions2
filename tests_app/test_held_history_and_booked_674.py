# ruff: noqa: F811 - the imported fixtures are used as test arguments
"""#674 for a condor typed in as "Held at my broker": its adjustment history and booked P&L are read from its own
orders, through the app's doors (ADR-292 (4)/(5), ADR-330 (73), (79), (81)). Real PostgreSQL, rolled back."""
from __future__ import annotations

import datetime
from http import HTTPStatus

from ofo_app.routes.outcome import get_answer_clock
from test_real_held_condor_1222 import _order, _position, _post_orders, broker  # noqa: F401 - fixture
from test_stop_fired_message import db  # noqa: F401 - fixture
from test_strategy_store import _client
from test_strategy_tracking import ANSWERED

LATER = ANSWERED + datetime.timedelta(minutes=30)


async def test_a_held_condors_roll_shows_in_its_history_with_booked_pnl_and_stays_when_closed(db, broker):
    app, stored, ids = await _position(db, "held")
    app.dependency_overrides[get_answer_clock] = lambda: lambda: LATER  # the roll is recorded after the entry
    await _post_orders(app, stored.id, [_order(stored, ids, 0, "exit"), _order(stored, ids, 0, "add")])
    async with _client(app) as c:
        rolled = await c.get(f"/api/strategies/{stored.id}/adjustment-history")
    assert rolled.status_code == HTTPStatus.OK, rolled.text[:300]
    body = rolled.json()
    assert [r["step"] for r in body["rows"]] == ["entry", "adjustment"], body["rows"]
    assert all(r["booked"] is not None for r in body["rows"]), body["rows"]
    assert {r["fill_text"] for r in body["rows"]} == {"Not sent to Zerodha"}, body["rows"]
    app.dependency_overrides[get_answer_clock] = lambda: lambda: LATER + datetime.timedelta(minutes=5)
    await _post_orders(app, stored.id, [_order(stored, ids, i, "exit") for i in range(4)])
    async with _client(app) as c:
        closed = (await c.get(f"/api/strategies/{stored.id}/adjustment-history")).json()
        listed = (await c.get("/strategies")).json()
    assert len(closed["rows"]) == 3 and closed["totals"]["booked"] is not None, closed["totals"]  # noqa: PLR2004
    row = next(r for r in listed["strategies"] if r["id"] == stored.id)
    print("LISTED", {k: v for k, v in row.items() if "book" in k or "pnl" in k or "status" in k})
    assert any(row.get(k) is not None for k in row if "booked" in k or "pnl" in k), row
    assert broker.sends == []
