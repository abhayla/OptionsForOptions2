"""A dated time exit whose day passed before any check saw it (the app or worker was off then): what the worker process,
the screen check and the plan watch answer the next day. PINS CURRENT BEHAVIOUR: no alert, before or after the time.
The open question is ADR-351 (proposed). Chain as ``test_plan_stop_worker_chain.py`` (g): PATH-93, one-minute frames
from 11:40 on Fri 6 Nov 2026; the time exit is 11:43 on Thu 5 Nov. The same-day case is that file's (g).

Spec basis: ADR-330 (3), (7).
"""
from __future__ import annotations

import datetime

import pytest
from test_adjustment_opportunities import _call
from test_plan_stop_worker_chain import chain_for  # noqa: F401 - the fixture is used by name

pytestmark = pytest.mark.real_preferences
OK = 200
LAST_FRAME = 9
TODAY, EXPIRY = datetime.date(2026, 11, 25), datetime.date(2026, 12, 1)
AT = "14:30"


async def test_a_time_exit_dated_yesterday_never_alerts_today(chain_for, monkeypatch):  # noqa: F811
    c = await chain_for("PATH-93")
    await c.seed(monkeypatch, plan=False)
    await c.type_plan(guards={}, time_exit="11:43", time_exit_on="2026-11-05", keep=("T-10b",))
    c.start_worker()
    for frame in (0, 2, 3, 4, LAST_FRAME):  # before the time of day, at it, after it
        await c.go_to(frame)
        assert await c.plan_alerts() == [], (frame, c.log()[-1500:])
    status, check = await _call("GET", f"/api/strategies/{c.sid}/adjustment-check")
    assert status == OK
    assert [r for r in check["results"] if r["rule_id"] == "T-10b"] == [], check["results"]  # evaluated, not met
    status, watch = await _call("GET", f"/api/strategies/{c.sid}/plan-watch")
    assert status == OK
    assert [x["state"] for x in watch["lines"] if x["key"] == "T-10b"] == ["watching"], watch["lines"]
    assert await c.orders_count() == c.orders_at_start


def test_save_refuses_a_past_date_and_a_non_trading_day():
    """A past date cannot be typed: it only becomes past after the save. A Saturday cannot be typed either."""
    from ofo_app.playbook_store import PlaybookStoreError  # noqa: PLC0415
    from ofo_app.routes import adjustment_plan as route  # noqa: PLC0415

    for day in ("2026-11-24", "2026-11-28"):
        with pytest.raises(PlaybookStoreError):
            route.check_time_exit_day({"at": AT, "on": day}, TODAY, EXPIRY)
    route.check_time_exit_day({"at": AT, "on": "2026-11-25"}, TODAY, EXPIRY)  # today is accepted
