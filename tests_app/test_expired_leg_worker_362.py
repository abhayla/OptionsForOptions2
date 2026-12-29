# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-362 (proposed; REQ-109 AC-7, AC-8), the background worker: while an expired leg waits for its settlement price
the plan's P&L exits (rupee and percent) are paused and say why, the plan's time exit still runs on the legs still
trading, and the expired leg is still open (its side is not called closed, no adjustment is priced). No guessed value.

Scenario ADJ-02 (the seeded NIFTY iron condor, 6 Nov 2026 11:40). The first tests drive the worker with the position
as ``read_tracked`` gives it; the last ones read it from the database, one contract's expiry moved to 5 Nov 2026."""
from __future__ import annotations

import dataclasses
import datetime

import pytest
import test_background_cycle as bc
import test_background_worker as bw
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import stop_lines as sl
from ofo.errors.templates import CATALOGUE
from ofo_app import adjustment_check, background, monitoring_state, paper_book, side_closed
from ofo_app.adjustment_readers import read_tracked
from ofo_app.routes.monitoring_status import compose
from sqlalchemy import text
from test_background_cycle import (  # noqa: F401
    FIRST_ID,
    PREFS,
    Calls,
    FakeGate,
    Prov,
    _system_body,
    _watched,
    _worker,
    scn,
)
from test_background_worker import app_db_url  # noqa: F401 - the fixture
from test_delisted_leg_flagged import _approaches
from test_monitoring_status_route import NOW
from test_plan_watch import _watch

WAITING_CODE = "adjust_trigger_waiting_settlement"
WAITING = background.PriceState.WAITING_SETTLEMENT
TODAY = "2026-11-06"
ADJ_02_EXPIRY = datetime.date(2026, 11, 9)


def _body(**guards) -> dict:
    body = _system_body("ic")
    rules = body["rules"]
    if guards.get("time_exit") and not any(r["id"] == "T-10b" for r in rules):
        rules = [*rules, {"id": "T-10b", "any_of": ["T-10b"]}]
    return {**body, "rules": rules, "guards": {**body.get("guards", {}), **guards}}


async def _run(scn, body: dict, *, waiting: bool = True):
    gate, calls = FakeGate(), Calls()
    watched = []
    for w in _watched(scn):
        tracked = w.tracked
        if waiting:
            legs = tracked.position.legs
            tracked = dataclasses.replace(tracked, position=dataclasses.replace(tracked.position, legs=legs[1:]),
                                          booked=None, expired_waiting=(legs[0],))
        watched.append(dataclasses.replace(w, body=body, tracked=tracked))
    w = _worker(Prov(scn), watched, [scn.clock_at], calls, gate_store=gate)
    await w.cycle()
    return w, gate, calls


def _fired(gate, rule_id: str) -> list:
    return [e for _, e in gate.events if getattr(e, "rule_id", None) == rule_id]


async def test_core_the_rupee_stop_fires_without_an_expired_leg_and_pauses_with_one(scn):
    body = _body(time_exit=None, **{sl.RUPEE_LOSS_KEY: "1"})  # no time exit: nothing else can run
    _w, gate, _calls = await _run(scn, body, waiting=False)
    assert _fired(gate, sl.RUPEE_LOSS_RULE), "the control: the stop is reached when nothing waits"
    w, gate, calls = await _run(scn, body)
    assert _fired(gate, sl.RUPEE_LOSS_RULE) == []
    assert (w.status[FIRST_ID], w.paused_reason[FIRST_ID]) == (background.MonitoringStatus.PAUSED, WAITING)
    state = calls.states[0][1]
    assert state.pnl is None and state.waiting_settlement is True  # never a figure without the expired leg
    ev = pe.evaluate(body, state, None, None, gap_until=PREFS.gap_until)
    money = {r.rule_id: r.code for r in ev.results if isinstance(r, pe.NotChecked)}
    print("NOT CHECKED", money)
    assert money[sl.RUPEE_LOSS_RULE] == WAITING_CODE
    assert not [c for c in money.values() if c.endswith(("missing_pnl", "missing_max_loss", "missing_max_profit"))]


def test_the_pause_and_the_rule_reason_are_said_in_plain_words():
    (out,) = compose({5: monitoring_state.Entry(5, monitoring_state.PAUSED, "waiting_settlement", "", None)}, [5], NOW)
    assert (out.watch_state, out.reason) == ("paused", "waiting_settlement")
    assert out.reason_text == ("The plan's exits are paused: a leg has expired and its settlement price is not "
                               "available, so this trade's P&L is not known.")
    assert CATALOGUE[WAITING_CODE].what_happened == (
        "Paused: a leg has expired and its settlement price is not available, so this trade's P&L is not known.")


async def test_the_time_exit_still_fires_for_the_legs_still_trading(scn):
    body = _body(time_exit={"at": "09:20", "on": TODAY}, **{sl.RUPEE_LOSS_KEY: "1"})
    w, gate, _calls = await _run(scn, body)
    assert w.status[FIRST_ID] is background.MonitoringStatus.ACTIVE
    (event,) = _fired(gate, "T-10b")
    label = background.record_fields(event).label
    assert label == adjustment_check.PLAN_TIME_EXIT_LIVE_LABEL
    line = str(adjustment_check._percent_line("T-10b", label, "clock", "11:40", "09:20", None))
    print("LINE", line)
    assert line == ("Time exit reached for the legs still trading: the plan's time exit is 09:20. A leg of this trade "
                    "has expired and stays open here: settlement price not available")
    assert _fired(gate, sl.RUPEE_LOSS_RULE) == []


async def test_a_time_exit_later_today_keeps_the_trade_watched(scn):
    w, gate, _calls = await _run(scn, _body(time_exit={"at": "15:15", "on": TODAY}))
    assert w.status[FIRST_ID] is background.MonitoringStatus.ACTIVE and _fired(gate, "T-10b") == []


def _said(w) -> str | None:
    """The line the screens show, through the stored snapshot, for the trade as the worker left it."""
    entry = monitoring_state.snapshot(w.status, w.paused_reason, w.paused_why, {}, NOW, w._exits_off)
    (back,) = monitoring_state.decode(monitoring_state.encode(entry, NOW), NOW).values()
    (out,) = compose({FIRST_ID: back}, [FIRST_ID], NOW)
    return out.exits_off_text


MONEY_OFF = ("Paused: a leg has expired and its settlement price is not available, so this trade's P&L is not known.")


async def test_core_a_time_exit_whose_day_has_passed_never_keeps_the_trade_watched(scn):
    """The independent check's case: the rupee stop is paused and the time exit's day is over. No exit can run."""
    w, gate, _calls = await _run(scn, _body(time_exit={"at": "15:15", "on": "2026-11-05"}, **{sl.RUPEE_LOSS_KEY: "1"}))
    assert (w.status[FIRST_ID], w.paused_reason[FIRST_ID]) == (background.MonitoringStatus.PAUSED, WAITING)
    assert len(_fired(gate, "T-10b")) == 1 and _fired(gate, sl.RUPEE_LOSS_RULE) == []  # ADR-351: said once
    said = _said(w)
    print("SAID", said)
    assert said.startswith("Cannot run now. ")
    assert f"Profit target (%), Stop loss in rupees: {MONEY_OFF}" in said  # one reason said once for both
    assert "Time exit: Its day, 05 Nov 2026, has passed, so it will not run." in said


@pytest.mark.parametrize(("time_exit", "line"), [
    ({"at": "15:15", "on": "2026-11-09"}, "Time exit: It runs on 09 Nov 2026, not today."),
    ("15:15", "Time exit: No value is set for this rule in the Middle stage."),
    (None, None)])
async def test_a_time_exit_of_another_day_does_not_make_the_trade_watched_today(scn, time_exit, line):
    w, _gate, _calls = await _run(scn, _body(time_exit=time_exit, **{sl.RUPEE_LOSS_KEY: "1"}))
    assert w.status[FIRST_ID] is background.MonitoringStatus.PAUSED
    assert line is None or line in _said(w)


async def test_a_watched_trade_names_the_exits_that_cannot_run(scn):
    w, _gate, _calls = await _run(scn, _body(time_exit={"at": "15:15", "on": TODAY}, **{sl.RUPEE_LOSS_KEY: "1"}))
    assert w.status[FIRST_ID] is background.MonitoringStatus.ACTIVE
    said = _said(w)
    assert f"Stop loss in rupees: {MONEY_OFF}" in said and "Time exit" not in said


async def test_a_passed_time_exit_beside_a_stop_that_runs_is_named_and_the_trade_is_watched(scn):
    body = _body(time_exit={"at": "15:15", "on": "2026-11-05"}, **{sl.RUPEE_LOSS_KEY: "9000000"})
    w, _gate, _calls = await _run(scn, body, waiting=False)  # nothing has expired: the same rule for every trade
    assert w.status[FIRST_ID] is background.MonitoringStatus.ACTIVE
    assert "Time exit: Its day, 05 Nov 2026, has passed, so it will not run." in _said(w)
    assert "Stop loss in rupees" not in _said(w)


async def test_a_plan_with_no_exit_that_can_run_is_not_watched_and_says_so(scn):
    w, _gate, _calls = await _run(scn, bc.NO_RULES, waiting=False)
    assert w.paused_reason[FIRST_ID] is background.PriceState.NO_EXIT_CAN_RUN
    (out,) = compose({5: monitoring_state.Entry(5, monitoring_state.PAUSED, "no_exit_can_run", "", None)}, [5], NOW)
    assert (out.reason_text, out.rules_checked) == ("None of this trade's exits can run now.", True)


# ---- the position read from the real database ------------------------------------------------------------------------
async def _expire(engine, sid: int, pick) -> list[int]:
    """Moves the expiry of the picked open legs' contracts to the day before the scenario's clock."""
    async with engine.connect() as conn:
        ids = [o.order.contract_id for o in await paper_book.load_owned(conn, "owner", sid)]
        rows = (await conn.execute(text("SELECT id, instrument_type, strike FROM public.catalogue_contracts "
                                        "WHERE id = ANY(:i) ORDER BY strike"), {"i": ids})).all()
    gone = [r.id for r in rows if pick(r)]
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE public.catalogue_contracts SET expiry = DATE '2026-11-05' WHERE id = ANY(:i)"),
                           {"i": gone})
    return gone


@pytest.fixture
async def engine(app_db_url):
    """The seeded database; every contract's expiry is put back after the test."""
    async with app_db_url.connect() as conn:
        before = (await conn.execute(text("SELECT id, expiry FROM public.catalogue_contracts"))).all()
    yield app_db_url
    async with app_db_url.begin() as conn:
        for r in (await conn.execute(text("SELECT id FROM public.catalogue_contracts WHERE expiry = "
                                          "ANY(ARRAY[DATE '2026-11-05', DATE '2026-11-06'])"))).all():
            old = next((b.expiry for b in before if b.id == r.id), ADJ_02_EXPIRY)
            await conn.execute(text("UPDATE public.catalogue_contracts SET expiry = :e WHERE id = :i"),
                               {"e": old, "i": r.id})


async def test_the_position_read_keeps_the_live_legs_and_names_no_total(engine, monkeypatch):
    sid, scenario = await bw._seeded(engine, monkeypatch)
    before = await read_tracked(sid, None)
    assert len(before.position.legs) == 4 and before.expired_waiting == ()  # noqa: PLR2004
    gone = await _expire(engine, sid, lambda r: r.instrument_type == "PE")
    assert len(gone) == 2  # noqa: PLR2004 - both legs of the put side
    after = await read_tracked(sid, None)
    assert {x.type for x in after.position.legs} == {"CE"}
    assert len(after.position.legs) == len(after.expired_waiting) == 2  # noqa: PLR2004
    assert after.booked is None and after.contract_gone is False

    calls = bc.Calls()
    worker = bc._worker(scenario.provider, await background.owner_lister(scenario.provider), [scenario.clock_at], calls)
    await worker.cycle()
    assert [s for s, _ in calls.states] == [sid] and calls.states[0][1].waiting_settlement is True
    async with engine.connect() as conn:  # the put side has expired but is still open: it is not "closed"
        assert await side_closed.raise_if_closed(conn, "owner", sid, after, at=scenario.clock_at) is None
    assert await _approaches(sid) == 409  # noqa: PLR2004 - as before: nothing is priced against an unknown result
    status, view = await _watch(sid)
    assert status == 200  # noqa: PLR2004
    target = next(x for x in view["lines"] if x["key"] == "T-07")  # the screen's own row of the plan's profit target
    assert target["now"] is None and target["label"] == (
        "Target: not being checked: Paused: a leg has expired and its settlement price is not available, so this "
        "trade's P&L is not known.")


async def test_every_leg_expired_is_read_whole_and_stays_paused_as_before(engine, monkeypatch):
    sid, _ = await bw._seeded(engine, monkeypatch)
    await _expire(engine, sid, lambda _r: True)
    tracked = await read_tracked(sid, None)
    assert len(tracked.position.legs) == 4 and tracked.expired_waiting == ()  # noqa: PLR2004


async def test_on_the_expiry_day_before_the_close_the_leg_is_still_a_live_leg(engine, monkeypatch):
    sid, _scenario = await bw._seeded(engine, monkeypatch)
    gone = await _expire(engine, sid, lambda r: r.instrument_type == "PE")
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE public.catalogue_contracts SET expiry = DATE '2026-11-06' "
                                "WHERE id = ANY(:i)"), {"i": gone})
    tracked = await read_tracked(sid, None)
    assert len(tracked.position.legs) == 4 and tracked.expired_waiting == ()  # noqa: PLR2004
