"""GC-IC1 step 4c core (A-37, ADR-242): a user's watched index level, stored per strategy, makes the REAL background
Worker open ONE adjustment record per crossing episode, through the alert gate (the one writer, ADR-237 (6)).

Scenario ADJ-02 seeded through the app's stores, intraday-pinned (1-minute candles), the Worker on a pinned clock,
records counted by SQL. The scenario settles at spot 23000 with T-01 clear; the watch is set at 23200 ("above"), so
every spot below stays outside T-01's band (it starts near 23383) and only the watch can open a record. The brief's
example (watch 23,800; 23,790 / 23,805 / 23,780 / 23,810) is the same set of offsets around this scenario's level.
"""
from __future__ import annotations

import collections
import copy
import dataclasses
import datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from ofo.adjustment import alert_gate, level_watch
from ofo.settings import calc as settings_calc
from ofo.timeutil import IST
from ofo_app import background, strategy_alert_style_store, strategy_level_watch_store
from sqlalchemy import text
from test_background_worker import (  # noqa: F401 - the shared fixture
    _advance,
    _last_id,
    _push_spot,
    _ready,
    app_db_url,
)

LEVEL = "23200"
ABOVE_ID = "watch.level.above"
EPISODES = 2
WAIT_S = 130  # past the next 1-minute candle close, with room
NEW_LEVEL = "23300"


@pytest.fixture
async def cleared(app_db_url):  # noqa: F811
    """The seed reuses one strategy per scenario: a watch left behind would fire in the next test, so every test ends
    with every watch cleared."""
    yield
    async with app_db_url.connect() as conn:
        sids = (await conn.exec_driver_sql("SELECT DISTINCT strategy_id FROM public.strategy_level_watch")).all()
        for (sid,) in sids:
            for w in await strategy_level_watch_store.watches_of(conn, "owner", sid):
                await strategy_level_watch_store.clear_watch(conn, "owner", sid, w.direction)
        await conn.commit()


async def _watch_rows(engine, sid: int, since: int, rule: str = ABOVE_ID) -> list[tuple]:
    async with engine.connect() as conn:
        rows = (await conn.execute(text("SELECT id, outcome, timeline->0->>'label' FROM public.adjustment_suggestions "
                                        "WHERE strategy_id = :s AND rule_id = :r AND id > :i ORDER BY id"),
                                   {"s": sid, "r": rule, "i": since})).all()
    return [tuple(r) for r in rows]


async def _move(worker, scn, now, spot: str, seconds: int = WAIT_S) -> None:
    now[0] += datetime.timedelta(seconds=5)
    _push_spot(scn, spot, now[0])
    await _advance(worker, now, seconds)


async def test_core_a_watched_level_opens_one_record_per_crossing_episode(app_db_url, monkeypatch, cleared):  # noqa: F811
    sid, scn, now, worker = await _ready(app_db_url, monkeypatch)
    async with app_db_url.connect() as conn:
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await conn.commit()
    await worker.rebuild()  # the rebuild task reads the watch with the gate load (never per check)
    assert worker._gate_load[sid].watches
    base = await _last_id(app_db_url, sid)
    await _move(worker, scn, now, "23190")
    assert await _watch_rows(app_db_url, sid, base) == []  # 10 points under: nothing
    await _move(worker, scn, now, "23205")
    rows = await _watch_rows(app_db_url, sid, base)
    assert len(rows) == 1, rows  # reached at the next close: one record, with its words
    assert rows[0][1] == "open" and rows[0][2] == "Watched level reached (at or above)", rows
    for spot in ("23230", "23260", "23215"):  # further ticks above: the same episode
        await _move(worker, scn, now, spot, 70)
    assert len(await _watch_rows(app_db_url, sid, base)) == 1
    await _move(worker, scn, now, "23180")  # back below at a close: the gate re-arms (ADR-237 (1))
    await _move(worker, scn, now, "23210")
    rows = await _watch_rows(app_db_url, sid, base)
    assert len(rows) == EPISODES, rows  # a new episode: a second record
    assert worker.errors == [] and worker.status[sid] is background.MonitoringStatus.ACTIVE


async def test_a_cleared_watch_opens_nothing(
        app_db_url, monkeypatch, cleared):  # noqa: F811
    sid, scn, now, worker = await _ready(app_db_url, monkeypatch)
    async with app_db_url.connect() as conn:
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await strategy_level_watch_store.clear_watch(conn, "owner", sid, "above")
        await conn.commit()
    await worker.rebuild()
    assert worker._gate_load[sid].watches == ()
    base = await _last_id(app_db_url, sid)
    await _move(worker, scn, now, "23250")
    assert await _watch_rows(app_db_url, sid, base) == []


# ---- issue 1013: a watch moved or removed while the worker runs never alerts on the old level ---------------------
CANDLE_MIN = {"intraday": 1, "monthly": 15}


def _with_t20_rule(scn):
    """The plan also has a rule made of trigger T-20, which reads the same watches."""
    async def lister():
        watched = await background.owner_lister(scn.provider)
        out = []
        for w in watched:
            body = copy.deepcopy(dict(w.body))
            body["triggers"]["T-20"] = {**body["triggers"].get("T-20", {}), "on": True, "data": "user"}
            body["rules"] = [r for r in body["rules"] if r["id"] != "T-20"] + [{"id": "T-20", "any_of": ["T-20"]}]
            out.append(dataclasses.replace(w, body=body))
        return out
    return lister


async def _mid_candle(app_db_url, monkeypatch, style: str, rule: str = ABOVE_ID,  # noqa: F811, PLR0913
                      lister_for=None):
    """A worker of ``style`` with the watch at LEVEL, spot past it and sampled, the candle still running."""
    sid, scn, now, worker = await _ready(app_db_url, monkeypatch, lister_for=lister_for)
    async with app_db_url.connect() as conn:
        await strategy_alert_style_store.set_pin(conn, "owner", sid, style)
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await conn.commit()
    try:
        await worker.rebuild()
        base = await _last_id(app_db_url, sid)
        minutes = CANDLE_MIN[style]
        anchor = now[0].astimezone(IST).replace(hour=9, minute=15, second=0, microsecond=0)
        start = anchor + datetime.timedelta(minutes=minutes) * ((now[0] - anchor) // datetime.timedelta(
            minutes=minutes) + 1)
        _push_spot(scn, "23000", now[0])
        await _advance(worker, now, int((start - now[0]).total_seconds()) + 2)
        _push_spot(scn, "23210", now[0])
        for _ in range(minutes * 60 - 10):
            await _advance(worker, now, 1)
            pending = worker._gate[sid].rule(rule).pending
            if pending is not None and alert_gate.level_of(pending.spec, pending.value) >= 0:
                break
        assert pending is not None and alert_gate.level_of(pending.spec, pending.value) >= 0, pending
        assert await _watch_rows(app_db_url, sid, base, rule) == []
    except BaseException:
        await _unpin(app_db_url, sid)
        raise
    return sid, scn, now, worker, base, pending.end


async def _unpin(engine, sid: int) -> None:
    async with engine.connect() as conn:  # the seeded strategy is reused: the other tests expect intraday
        await strategy_alert_style_store.set_pin(conn, "owner", sid, "intraday")
        await conn.commit()


async def _change(engine, sid: int, level: str | None) -> None:
    async with engine.connect() as conn:
        if level is None:
            await strategy_level_watch_store.clear_watch(conn, "owner", sid, "above")
        else:
            await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", level)
        await conn.commit()


async def _thresholds(engine, sid: int, since: int, rule: str = ABOVE_ID) -> list:
    async with engine.connect() as conn:
        rows = (await conn.execute(text("SELECT threshold FROM public.adjustment_suggestions WHERE strategy_id = :s "
                                        "AND rule_id = :r AND id > :i ORDER BY id"),
                                   {"s": sid, "r": rule, "i": since})).all()
    return [r[0] for r in rows]


@pytest.mark.parametrize("style", ["intraday", "monthly"])
@pytest.mark.parametrize("new_level", [NEW_LEVEL, None], ids=["moved", "removed"])
@pytest.mark.parametrize("reread", [True, False], ids=["re-read", "not-yet-re-read"])
async def test_a_moved_or_removed_watch_never_alerts_on_the_old_level(  # noqa: PLR0913
        app_db_url, monkeypatch, cleared, style, new_level, reread):  # noqa: F811 - the fixtures
    sid, scn, now, worker, base, end = await _mid_candle(app_db_url, monkeypatch, style)
    try:
        await _change(app_db_url, sid, new_level)
        if reread:
            await worker.rebuild()
        await _advance(worker, now, int((end - now[0]).total_seconds()) + 15)
        assert await _watch_rows(app_db_url, sid, base) == []
        await worker.rebuild()
        _push_spot(scn, "23250", now[0] + datetime.timedelta(seconds=1))  # past the old level, short of the new
        await _advance(worker, now, CANDLE_MIN[style] * 60 * 2)
        assert await _watch_rows(app_db_url, sid, base) == []
        if new_level is not None:  # the new level still alerts, at a candle close, with its own figure
            _push_spot(scn, "23310", now[0] + datetime.timedelta(seconds=1))
            await _advance(worker, now, CANDLE_MIN[style] * 60 * 2)
            assert await _thresholds(app_db_url, sid, base) == [Decimal(new_level)]
        assert worker.errors == [], worker.errors
    finally:
        await _unpin(app_db_url, sid)


async def test_a_watch_moved_below_an_unmoving_price_alerts_with_no_new_tick(
        app_db_url, monkeypatch, cleared):  # noqa: F811
    """The move itself is a reason to check: the new level is judged although no price changed after it."""
    sid, _scn, now, worker, base, _end = await _mid_candle(app_db_url, monkeypatch, "intraday")
    await _change(app_db_url, sid, "23205")
    await worker.rebuild()
    await _advance(worker, now, WAIT_S)
    assert await _thresholds(app_db_url, sid, base) == [Decimal("23205")]


async def test_a_close_is_never_confirmed_after_the_plan_changed(app_db_url, monkeypatch, cleared):  # noqa: F811
    """The plan re-read window (a check restored the gate on the old body): the sample taken before the change is
    dropped, so its candle close raises nothing."""
    sid, _scn, _now, worker, base, end = await _mid_candle(app_db_url, monkeypatch, "intraday")
    watched = next(w for w in worker.monitors if w.strategy_id == sid)
    watched = dataclasses.replace(watched, body={**watched.body, "edited": True})
    await worker._gate_step(watched, end + datetime.timedelta(seconds=1), worker._preset[sid], {})
    await worker.drain_writes()
    assert await _watch_rows(app_db_url, sid, base) == []


@pytest.mark.parametrize("away", [None, NEW_LEVEL], ids=["removed-and-set-again", "moved-away-and-back"])
async def test_a_watch_set_back_within_one_re_read_still_alerts(app_db_url, monkeypatch, cleared, away):  # noqa: F811
    """The writer drops the crossing (the watch was not there at its close); the gate forgets the record it opened, so
    the watch that is back before the re-read alerts at a later close."""
    sid, scn, now, worker, base, end = await _mid_candle(app_db_url, monkeypatch, "intraday")
    await _change(app_db_url, sid, away)
    await _advance(worker, now, int((end - now[0]).total_seconds()) + 5)
    assert await _watch_rows(app_db_url, sid, base) == []
    await _change(app_db_url, sid, LEVEL)
    await worker.rebuild()
    await _advance(worker, now, WAIT_S)
    assert await _thresholds(app_db_url, sid, base) == [Decimal(LEVEL)]
    assert worker.errors == [], worker.errors


@pytest.mark.parametrize("new_level", [NEW_LEVEL, None], ids=["moved", "removed"])
@pytest.mark.parametrize("reread", [True, False], ids=["re-read", "not-yet-re-read"])
async def test_the_t20_rule_never_alerts_on_a_moved_or_removed_level(  # noqa: PLR0913
        app_db_url, monkeypatch, cleared, new_level, reread):  # noqa: F811 - the fixtures
    sid, scn, now, worker, base, end = await _mid_candle(app_db_url, monkeypatch, "intraday", "T-20", _with_t20_rule)
    await _change(app_db_url, sid, new_level)
    if reread:
        await worker.rebuild()
    await _advance(worker, now, int((end - now[0]).total_seconds()) + 15)
    assert await _watch_rows(app_db_url, sid, base, "T-20") == []
    await worker.rebuild()
    _push_spot(scn, "23250", now[0] + datetime.timedelta(seconds=1))
    await _advance(worker, now, 120)
    assert await _watch_rows(app_db_url, sid, base, "T-20") == []
    if new_level is not None:
        _push_spot(scn, "23310", now[0] + datetime.timedelta(seconds=1))
        await _advance(worker, now, 120)
        assert await _thresholds(app_db_url, sid, base, "T-20") == [Decimal(new_level)]
    assert worker.errors == [], worker.errors


async def _t01_count(engine, sid: int, since: int) -> int:
    return len(await _watch_rows(engine, sid, since, "T-01"))


@pytest.mark.parametrize("later_batch", [False, True], ids=["same-step", "later-step"])
async def test_a_failing_watch_read_holds_back_no_other_alert(  # noqa: PLR0913
        app_db_url, monkeypatch, cleared, later_batch):  # noqa: F811 - the fixtures
    """The writer cannot read the watches (a real failed statement in its transaction): the other alerts are written,
    the watch crossing alone is kept and written once the read works."""
    sid, _scn, now, worker = await _ready(app_db_url, monkeypatch)
    async with app_db_url.connect() as conn:
        await strategy_level_watch_store.set_watch(conn, "owner", sid, "above", LEVEL)
        await conn.commit()
    base = await _last_id(app_db_url, sid)
    watched = next(w for w in worker.monitors if w.strategy_id == sid)
    real = strategy_level_watch_store.watches_of

    async def broken(db, *_a):
        await db.execute(text("SELECT 1/0"))

    def opened(rule: str, level: str) -> alert_gate.Opened:
        return alert_gate.Opened(rule, now[0], 0, Decimal(level), Decimal(level), None, Decimal(level),
                                 Decimal(level), Decimal(level))

    watch, loss = opened(ABOVE_ID, LEVEL), opened("T-01", "1")
    steps = [(watch,), (loss,)] if later_batch else [(watch, loss)]
    worker._gate_events[sid] = collections.deque(background.GateBatch(watched, e, now[0]) for e in steps)
    monkeypatch.setattr(strategy_level_watch_store, "watches_of", broken)
    await worker.drain_writes()
    assert await _t01_count(app_db_url, sid, base) == 1
    assert await _watch_rows(app_db_url, sid, base) == []
    assert [e for b in worker._gate_events[sid] for e in b.events] == [watch]
    monkeypatch.setattr(strategy_level_watch_store, "watches_of", real)
    await worker.drain_writes()
    assert len(await _watch_rows(app_db_url, sid, base)) == 1 and sid not in worker._gate_events
    assert await _t01_count(app_db_url, sid, base) == 1


RULES_WITH_LIMITS = ("T-13", "T-20", "sit.S-02", "sit.S-12", "T-01", ABOVE_ID)


@pytest.mark.parametrize(("changed", "dropped"), [
    ("gap", {"T-13"}), ("s02", {"sit.S-02"}), ("s12", {"sit.S-12"}), ("watch", {ABOVE_ID, "T-20"})])
def test_a_changed_limit_drops_only_the_samples_of_the_rules_that_read_it(changed, dropped):
    worker = background.Worker.__new__(background.Worker)
    worker._gate_limits, worker._signature, worker._tick, worker._last_check = {}, {}, {}, {}
    worker._gate_load = {7: background.GateLoad(alert_gate.GateRows((), 0), watches=(
        level_watch.LevelWatch("above", Decimal(LEVEL)),))}
    worker._values = {settings_calc.SITUATION_NET_DELTA_PER_LOT: Decimal("0.15"),
                      settings_calc.SITUATION_BIG_WIN_PERCENT: Decimal(40)}
    worker._prefs_of = {"owner": SimpleNamespace(gap_until="09:30")}
    body = {"rules": [{"id": "T-13", "any_of": ["T-13"]}, {"id": "T-20", "all_of": ["T-20", "T-03"]},
                      {"id": "T-01", "any_of": ["T-01"]}]}
    w = SimpleNamespace(strategy_id=7, user_ref="owner", body=body)
    state = alert_gate.initial_state()
    end = datetime.datetime(2026, 11, 17, 10, 41, tzinfo=IST)
    for rid in RULES_WITH_LIMITS:
        pending = alert_gate._Pending(end, True, alert_gate.RuleSpec(rid, "bool", ()))
        state = state.with_rule(rid, alert_gate._Rule(pending=pending))
    state = worker._on_current_limits(w, state)  # the first look: nothing changed yet
    if changed == "gap":
        worker._prefs_of["owner"] = SimpleNamespace(gap_until="09:45")
    elif changed == "watch":
        worker._gate_load[7] = background.GateLoad(alert_gate.GateRows((), 0))
    else:
        key = settings_calc.SITUATION_NET_DELTA_PER_LOT if changed == "s02" else settings_calc.SITUATION_BIG_WIN_PERCENT
        worker._values[key] += 1
    state = worker._on_current_limits(w, state)
    assert {rid for rid in RULES_WITH_LIMITS if state.rule(rid).pending is None} == dropped
