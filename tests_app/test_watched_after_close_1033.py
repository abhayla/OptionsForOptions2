# ruff: noqa: F811 - the imported fixture is used as a test argument
"""Issue 1033, two things the screen said about exit watching that were not true (ADR-362 (6), REQ-115 AC-4).

1. A check's "no exit can run now" is about that check's day. It must not outlive the market close: a closed market
   reads "The market is closed.", with no list of exits from Friday (a time exit dated Monday read "not today" on
   Monday).
2. A time exit set at or after the market close never fires (the last check is before 15:30), so it never reads watched.
"""
from __future__ import annotations

import datetime

import pytest
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.exits_now import exits_now
from ofo.adjustment.playbook_eval import Evaluation, Hit, NotChecked, RuleValue
from ofo_app import background, monitoring_state, rule_readings
from ofo_app.routes.monitoring_status import compose
from test_background_cycle import FIRST_ID, scn  # noqa: F401
from test_expired_leg_worker_362 import TODAY, _body, _run, _said
from test_monitoring_status_route import NOW
from test_unknown_kind_publish_fe2_1128 import _published, _system_body

PAUSED = background.MonitoringStatus.PAUSED
CLOSED = background.PriceState.MARKET_CLOSED


def _shown(w):
    """What the screens are told, through the stored snapshot, for the trade as the worker left it."""
    entry = monitoring_state.snapshot(w.status, w.paused_reason, w.paused_why, {}, NOW, w._exits_off)
    (back,) = monitoring_state.decode(monitoring_state.encode(entry, NOW), NOW).values()
    (out,) = compose({FIRST_ID: back}, [FIRST_ID], NOW)
    return out


def _prov(w):
    return w._provider_for(w.monitors[0].feed_owner)


@pytest.mark.parametrize(("waiting", "why"), [
    (False, background.PriceState.NO_EXIT_CAN_RUN), (True, background.PriceState.WAITING_SETTLEMENT)])
async def test_a_no_exit_pause_does_not_outlive_the_market_close(scn, waiting, why):
    body = _body(time_exit={"at": "15:15", "on": "2026-11-09"}, **({sl.RUPEE_LOSS_KEY: "1"} if waiting else {}))
    if not waiting:
        body["rules"] = [r for r in body["rules"] if r["id"] == "T-10b"]
    w, _gate, calls = await _run(scn, body, waiting=waiting)
    assert (w.status[FIRST_ID], w.paused_reason[FIRST_ID]) == (PAUSED, why)
    assert "It runs on 09 Nov 2026, not today." in _said(w)
    prov = _prov(w)
    prov.closed = True
    await w.cycle()
    out = _shown(w)
    assert (w.paused_reason[FIRST_ID], out.reason_text) == (CLOSED, "The market is closed.")
    assert (out.exits_off_text, out.rules_checked, w._exits_off.get(FIRST_ID)) == (None, False, None)
    # the open again, before a check has run: still not watched (no check has found an exit that can run)
    w._fresh_read(FIRST_ID)
    assert (w.status[FIRST_ID], w.paused_reason[FIRST_ID]) == (PAUSED, why)
    assert _said(w) is None  # and nothing from the other day's check is said
    before = len(calls.states)
    prov.closed = False
    w._clock = lambda: scn.clock_at + datetime.timedelta(minutes=1)
    await w.cycle()
    assert len(calls.states) == before + 1 and "It runs on 09 Nov 2026" in _said(w)


async def test_the_unknown_kind_pause_does_not_outlive_the_market_close(scn, monkeypatch):
    """The kind is a fact about the trade, but "its other rules are being checked" is not true of a closed market."""
    w, client, now = await _published(scn, monkeypatch, _system_body("ic"), unknown=True)
    unknown = background.PriceState.EXPIRY_KIND_UNKNOWN
    assert (w.status[FIRST_ID], w.paused_reason[FIRST_ID]) == (PAUSED, unknown)
    assert await rule_readings.read(client, now), "the control: values are published in market hours"

    async def wanted_as_before(_now):  # the double has no tokens: a second write would call a leg unpriceable
        return None

    monkeypatch.setattr(w, "_write_wants", wanted_as_before)
    w._no_token.clear()
    _prov(w).closed = True
    later = now + datetime.timedelta(seconds=66)
    w._clock = lambda: later
    await w.cycle()
    out = _shown(w)
    assert (w.paused_reason[FIRST_ID], out.reason_text, out.rules_checked) == (CLOSED, "The market is closed.", False)
    assert [k for k in await rule_readings.read(client, later) if k[0] == FIRST_ID] == []  # nothing stamped now
    w._fresh_read(FIRST_ID)  # the open again: the debt is still owed until a check finds an exit
    assert (w.status[FIRST_ID], w.paused_reason[FIRST_ID]) == (PAUSED, unknown)


@pytest.mark.parametrize("at", ["15:30", "15:45", "23:59"])
@pytest.mark.parametrize("on", [TODAY, "2026-11-09", "expiry"])
async def test_a_time_exit_at_or_after_the_close_never_reads_watched(scn, at, on):
    w, _gate, _calls = await _run(scn, _body(time_exit={"at": at, "on": on}, **{sl.RUPEE_LOSS_KEY: "1"}))
    assert w.status[FIRST_ID] is PAUSED
    assert (f"Time exit: Its time, {at}, is not before the market closes at 15:30, so it will not run."
            in _said(w)), _said(w)


async def test_the_last_minute_before_the_close_is_watched(scn):
    w, _gate, _calls = await _run(scn, _body(time_exit={"at": "15:29", "on": TODAY}))
    assert w.status[FIRST_ID] is background.MonitoringStatus.ACTIVE


def _exit(value, *, guard=None, rule=None):
    """The one row of the time exit rule, for an evaluation holding ``value``."""
    rule = rule or {"any_of": ["T-10b"]}
    body = {"rules": [{"id": "T-10b", **rule}], "guards": {} if guard is None else {"time_exit": guard}}
    results = (value,) if isinstance(value, NotChecked) else ()
    values = (value,) if isinstance(value, RuleValue) else ()
    (row,) = exits_now(body, Evaluation(None, None, results, {}, (), None, values=values),
                       datetime.date(2026, 11, 6))
    return row


def _value(at, *members):
    hits = (Hit("T-10b", "10:00", at, "ge", False), *members)
    return RuleValue("T-10b", "T-10b", "10:00", at, "ge", False, len(hits), hits=hits)


AFTER = "adjust_trigger_time_exit_after_close"


def test_every_way_a_time_after_the_close_reaches_the_row():
    other = Hit("T-07", "1", "2", "ge", False)
    assert _exit(_value("16:00")).code == AFTER  # the playbook's own stage time, no time typed in the plan
    waits = NotChecked("T-10b", "T-10b", "adjust_trigger_waits_expiry_day", (("day", datetime.date(2026, 11, 9)),))
    assert _exit(waits, guard="15:30").code == AFTER  # not expiry day yet: it will not run on that day either
    assert _exit(_value("15:30", other), guard="15:30", rule={"all_of": ["T-10b", "T-07"]}).code == AFTER
    assert _exit(_value("15:30", other), guard="15:30", rule={"any_of": ["T-10b", "T-07"]}).code is None
    assert _exit(NotChecked("T-10b", "T-10b", "adjust_trigger_switched_off"),
                 guard="15:30").code == "adjust_trigger_switched_off"
