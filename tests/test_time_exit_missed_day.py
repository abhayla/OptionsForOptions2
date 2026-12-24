"""A plan's dated time exit whose day has passed, against a controlled clock. PINS CURRENT BEHAVIOUR: it never becomes
due again (not at 10:00 next day, not at 14:30). Whether it should be "due now" is the open question of ADR-351
(proposed). Change these expectations only with that answer.

Spec basis: ADR-330 (7) (one date and one time, raised once at that moment); ADR-310 (2); ADR-283 (2).
"""
from __future__ import annotations

import datetime
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent / "adjustment"))  # the evaluator tests' own builders
from ofo.adjustment.approaches import _Refused, _time_exit_due
from ofo.adjustment.playbook_eval import Flag, exit_inputs
from test_adjust_scenarios import load
from test_playbook_eval import body_of, entry_of, evaluate, state_of

D = datetime.date
TODAY, YESTERDAY, TOMORROW = D(2026, 11, 25), D(2026, 11, 24), D(2026, 11, 26)  # Tue, Wed, Thu
EXPIRY = D(2026, 12, 1)
AT = "14:30"


def _answers(today, hhmm, on):
    """(the clock rule T-10b flags, the A-35 time-exit approach is offered) at this clock."""
    sc = load("ADJ-14")
    guard = {"at": AT, "on": on}
    body = body_of(sc)
    body = {**body, "guards": {**body.get("guards", {}), "time_exit": guard}}
    state = replace(state_of(sc), today=today, expiry=EXPIRY, hhmm=hhmm, days_left=(EXPIRY - today).days)
    entry = replace(entry_of(sc), today=D(2026, 11, 23), expiry=EXPIRY, hhmm="10:00")
    ev = evaluate(body, state, {}, entry)
    flagged = any(isinstance(r, Flag) and r.rule_id == "T-10b" for r in ev.results)
    position = SimpleNamespace(today=today, legs=[SimpleNamespace(expiry=EXPIRY)])
    try:
        _time_exit_due(position, exit_inputs(body, {"time_exit": guard}, state))
        offered = True
    except _Refused:
        offered = False
    return flagged, offered


@pytest.mark.parametrize(("today", "hhmm", "on", "due"), [
    pytest.param(TODAY, "10:00", YESTERDAY, False, id="past-date-10:00"),
    pytest.param(TODAY, AT, YESTERDAY, False, id="past-date-at-the-time"),
    pytest.param(TODAY, "15:29", YESTERDAY, False, id="past-date-after-the-time"),
    pytest.param(TODAY, "14:29", TODAY, False, id="today-before"),
    pytest.param(TODAY, AT, TODAY, True, id="today-at"),
    pytest.param(TODAY, "15:29", TODAY, True, id="today-after"),
    pytest.param(TODAY, "15:29", TOMORROW, False, id="future-date"),
    pytest.param(TODAY, "15:29", "expiry", False, id="undated-before-expiry-day"),
    pytest.param(EXPIRY, "14:29", "expiry", False, id="undated-expiry-day-before"),
    pytest.param(EXPIRY, AT, "expiry", True, id="undated-expiry-day-at"),
    pytest.param(D(2026, 11, 28), "15:00", D(2026, 11, 27), False, id="non-trading-day-after-the-date"),
])
def test_clock_rule_and_time_exit_approach(today, hhmm, on, due):
    assert _answers(today, hhmm, on if isinstance(on, str) else on.isoformat()) == (due, due)


def test_save_refuses_a_past_date_and_a_non_trading_day():
    """A past date cannot be typed: it only becomes past after the save. A Saturday cannot be typed either."""
    from ofo_app.playbook_store import PlaybookStoreError  # noqa: PLC0415
    from ofo_app.routes import adjustment_plan as route  # noqa: PLC0415

    for day in ("2026-11-24", "2026-11-28"):
        with pytest.raises(PlaybookStoreError):
            route.check_time_exit_day({"at": AT, "on": day}, TODAY, EXPIRY)
    route.check_time_exit_day({"at": AT, "on": "2026-11-25"}, TODAY, EXPIRY)  # today is accepted
