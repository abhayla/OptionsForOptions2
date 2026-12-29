"""``adjustments.missed_time_exit`` (ADR-358, ADR-351): the user's choice for a plan time exit whose day passed unseen.
1 (default, "Alert me once") is ADR-351 (``test_plan_time_exit_missed_day.py``); 2 ("Stay quiet") says nothing for a
missed day, while a time exit on its own day still alerts. Changing quiet to alert tells an already-missed date once.
Same chain as that file (PATH-93, one-minute frames from 11:40 on Fri 6 Nov 2026).

Spec basis: ADR-351, ADR-358, ADR-245.
"""
from __future__ import annotations

import pytest
from test_adjustment_opportunities import _call
from test_plan_stop_worker_chain import chain_for  # noqa: F401 - the fixture is used by name
from test_plan_time_exit_missed_day import (
    PASSED,
    _line,
    _restart,
    _screen,
    _start,
    _time_alerts,
    _words,
)
from test_user_preferences import PREFS

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.missed_time_exit"
ALERT, QUIET = "1", "2"
OK = 200


def _choose(value: str):
    async def save(c):
        status, reply = await _call("POST", f"{PREFS}/{KEY}", {"value": value})
        assert status == OK, reply
    return save


@pytest.mark.parametrize("value", [ALERT, QUIET], ids=["alert", "quiet"])
async def test_the_saved_choice_decides_a_missed_day(chain_for, monkeypatch, value):  # noqa: F811
    c = await _start(chain_for, monkeypatch, before=_choose(value))
    await c.go_to(0)
    await c.go_to(2)
    await _restart(c, 3)
    await c.go_to(5)
    line = await _line(c)
    if value == ALERT:
        assert await _words(c) == [PASSED], c.log()[-1500:]
        assert (line["state"], line["label"]) == ("fired", PASSED), line
        return
    assert await _time_alerts(c) == [], c.log()[-1500:]
    assert (line["state"], line["label"]) == ("not_computable", "Time exit at 11:43 on 05 Nov 2026"), line
    assert [r for r in await _screen(c) if r["kind"] == "flag"] == []
    for path in ("/api/alerts/active", f"/api/strategies/{c.sid}/plan-watch",
                 f"/api/strategies/{c.sid}/adjustment-check"):
        _, said = await _call("GET", path)
        assert "date has passed" not in str(said), (path, said)


async def test_stay_quiet_still_alerts_on_the_time_exits_own_day(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, on="2026-11-06", before=_choose(QUIET))
    await c.go_to(3)
    await c.alert_at_once("plan_time_exit", next_frame=4)
    line = await _line(c)
    assert (line["state"], line["label"]) == ("fired", "Time exit reached"), line
    assert len(await _time_alerts(c)) == 1


async def test_changing_quiet_to_alert_tells_an_already_missed_date_once(chain_for, monkeypatch):  # noqa: F811
    c = await _start(chain_for, monkeypatch, before=_choose(QUIET))
    await c.go_to(0)
    await c.go_to(2)
    assert await _time_alerts(c) == []
    await _choose(ALERT)(c)
    await _restart(c, 3)  # the worker reads the user's values at its rebuild
    await c.go_to(5)
    await _restart(c, 6)
    await c.go_to(7)
    assert await _words(c) == [PASSED], c.log()[-1500:]
    assert len(await _time_alerts(c)) == 1
