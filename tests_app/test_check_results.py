"""REQ-165 AC-6 (phase 1): the worker's typed check result in Redis (``ofo_app.check_results``).

The core proof runs the screen's own check of the seeded scenario condor ADJ-02, stores what it evaluated, reads it back
from a real Redis and composes the reply's results and limits again with the route's own functions. The rest is the
store's answer states: stated, absent, unreadable, wrong shape, naive time, time ahead, other fingerprint, store down.
"""
from __future__ import annotations

import dataclasses
import datetime
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
import redis.asyncio as aioredis
from ofo.adjustment import level_watch, preferences
from ofo.adjustment import playbook_eval as pe
from ofo.engine.metrics import UNLIMITED
from ofo.errors import render
from ofo.errors.explanations import render_explanation
from ofo.settings import calc
from ofo.timeutil import IST
from ofo_app import adjustment_check as check
from ofo_app import (
    adjustment_readers,
    background,
    scenario_mode,
    settings_store,
    user_preferences_store,
)
from ofo_app import check_results as store
from ofo_app import db as app_db
from ofo_app.routes import adjustment_check as route
from ofo_app.routes.outcome import load_charge_rates
from redis.exceptions import ConnectionError as RedisConnectionError
from test_adjustment_check import _check, _seeded, app_db_url  # noqa: F401 - app_db_url is a fixture

SID = 7
AT = datetime.datetime(2026, 11, 2, 11, 40, 5, tzinfo=IST)
EVERY = Decimal("30")
STAMP = "f" * 64


@pytest.fixture
async def bus(redis_url):
    client = aioredis.from_url(redis_url, decode_responses=True)
    await client.delete(store.key(SID))
    yield client
    await client.delete(store.key(SID))
    await client.aclose()


def _evaluation() -> pe.Evaluation:
    """One of every stored shape, with each value type the evaluator uses."""
    day = datetime.date(2026, 11, 5)
    hit = pe.Hit("T-01", Decimal("0.34160000000000000001"), Decimal("0.5"), "le", True,
                 beyond=("PE", Decimal("24000"), Decimal("12.50")), side="CE")
    results = (
        pe.Flag("R1", "T-01", "Middle", hit.value, hit.threshold, "le", (hit,), hit.beyond),
        pe.Flag("R2", "T-10b", None, "15:00", "14:30", "ge"),
        pe.NotChecked("R3", "T-09", "adjust_trigger_waits_expiry_day", (("day", day),)),
        pe.NotChecked("R4", "T-09", "adjust_trigger_no_stage", (("days", 40),)),
        pe.AlreadyTrue("R5", "T-02", Decimal("-10.05"), Decimal("0"), cmp="lt", after=2))
    return pe.Evaluation(
        "Last day", 2, results, {"R1": {"held_at_entry": False, "seen_clear": True}}, ("R6",), "adjust_x",
        values=(pe.RuleValue("R6", "T-03", Decimal("0.20"), Decimal("0.35"), "ge", False, later=(Decimal("0.30"),),
                             hits=(hit,)),),
        limits=(pe.LimitNow("R7", "T-06", Decimal("80"), Decimal("1234.55"), (Decimal("40"),), None, "checked", None),
                pe.LimitNow("R8", "T-07", None, None, (), Decimal("5"), "not_checked", "adjust_trigger_missing_pnl")))


def _state() -> SimpleNamespace:
    return SimpleNamespace(pnl=Decimal("-1500.75"), pnl_after=None, pnl_after_reason="charges_not_read",
                           max_profit=pe.UNLIMITED, max_profit_at_zero=True, adjustment_approach="A-05",
                           adjustment_cost=Decimal("312.40"), adjustment_unpriced=1,
                           expiry=datetime.date(2026, 11, 5))


async def _put(bus, *, at=AT, stamp=STAMP) -> bool:
    return await store.write(bus, SID, at=at, every=EVERY, fingerprint=stamp, evaluation=_evaluation(), state=_state())


async def test_every_stored_shape_reads_back_equal_and_exact(bus):
    assert await _put(bus) is True
    got = await store.read(bus, SID, AT, STAMP)
    want = _evaluation()
    assert got is not None and (got.at, got.every, got.fingerprint) == (AT, EVERY, STAMP)
    assert got.evaluation.results == want.results and got.evaluation.values == want.values
    assert got.evaluation.limits == want.limits
    assert (got.evaluation.stage_name, got.evaluation.stage_index, got.evaluation.withheld, got.evaluation.clear) == (
        "Last day", 2, "adjust_x", ("R6",))
    assert got.evaluation.memory == {}  # the rule memory is not stored
    assert str(got.evaluation.results[0].value) == "0.34160000000000000001"
    assert got.figures == store.Figures(**vars(_state()))
    assert 0 < await bus.ttl(store.key(SID)) <= store.TTL_S


async def test_an_old_result_is_still_read_with_its_own_time(bus):
    await _put(bus)
    got = await store.read(bus, SID, AT + datetime.timedelta(days=3), STAMP)
    assert got is not None and got.at == AT


async def test_nothing_stored_is_none(bus):
    assert await store.read(bus, SID, AT, STAMP) is None
    assert await store.read(None, SID, AT, STAMP) is None


async def test_another_fingerprint_is_none(bus):
    await _put(bus)
    assert await store.read(bus, SID, AT, "0" * 64) is None


@pytest.mark.parametrize(("ahead_s", "readable"), [(5, True), (6, False)])
async def test_a_time_ahead_of_the_reader_by_more_than_the_skew_is_none(bus, ahead_s, readable):
    await _put(bus)
    got = await store.read(bus, SID, AT - datetime.timedelta(seconds=ahead_s), STAMP)
    assert (got is not None) is readable


def _broken(change) -> str:
    body = json.loads(store.encode(AT, EVERY, STAMP, _evaluation(), _state()))
    change(body)
    return json.dumps(body)


_BAD = {
    "not_json": "{", "not_an_object": "[1]", "empty": "",
    "naive_time": _broken(lambda b: b.update(at="2026-11-02T11:40:05")),
    "no_time": _broken(lambda b: b.pop("at")),
    "other_version": _broken(lambda b: b.update(v=999)),
    "no_results": _broken(lambda b: b.pop("results")),
    "unknown_kind": _broken(lambda b: b["results"][0].update(kind="held")),
    "row_missing_a_field": _broken(lambda b: b["results"][0].pop("threshold")),
    "value_not_a_number": _broken(lambda b: b["results"][0].update(value={"D": "abc"})),
    "value_not_finite": _broken(lambda b: b["results"][0].update(value={"D": "NaN"})),
    "float_every": _broken(lambda b: b.update(every=30.0)),
    "figures_missing": _broken(lambda b: b["figures"].pop("pnl")),
}


@pytest.mark.parametrize("raw", list(_BAD.values()), ids=list(_BAD))
async def test_an_unreadable_or_wrong_shaped_value_is_none(bus, raw):
    await bus.set(store.key(SID), raw)
    assert await store.read(bus, SID, AT, STAMP) is None


class _Down:
    async def get(self, _key):
        raise RedisConnectionError("secret-host:6379")

    async def set(self, _key, _value, ex=None):
        raise RedisConnectionError("secret-host:6379")


async def test_a_store_that_cannot_answer_reads_none_and_write_never_raises_and_logs_the_type_only(caplog):
    assert await store.read(_Down(), SID, AT, STAMP) is None
    assert await store.write(_Down(), SID, at=AT, every=EVERY, fingerprint=STAMP, evaluation=_evaluation(),
                             state=_state()) is False
    assert "ConnectionError" in caplog.text and "secret-host" not in caplog.text


async def test_a_naive_time_or_a_float_is_never_written(bus):
    assert await _put(bus, at=AT.replace(tzinfo=None)) is False
    floated = _state()
    floated.pnl = -1500.75
    assert await store.write(bus, SID, at=AT, every=EVERY, fingerprint=STAMP, evaluation=_evaluation(),
                             state=floated) is False
    assert await bus.get(store.key(SID)) is None


# ---- the fingerprint ---------------------------------------------------------------------------------------------

def _inputs() -> dict:
    leg = SimpleNamespace(tradingsymbol="NIFTY24000PE", side="SELL", type="PE", strike=Decimal("24000"),
                          expiry=datetime.date(2026, 11, 5), lots=1, lot=75, entry=Decimal("80.00"))
    wing = SimpleNamespace(**{**vars(leg), "tradingsymbol": "NIFTY23800PE", "side": "BUY"})
    tracked = SimpleNamespace(
        position=SimpleNamespace(underlying="NIFTY", legs=(leg, wing)), booked=Decimal("0"),
        paid_charges=None, paid_exact=None, adjustments_used=0, entered_at=AT, real_book=False, contract_gone=False,
        stop_base=SimpleNamespace(max_loss=Decimal("9000"), credit=Decimal("6000"), taken_at=AT))
    resolved = check.Resolved("plan", {"guards": {"a": "1"}, "triggers": {}}, 3, None, False, saved_before_adr247=False)
    return {"resolved": resolved, "tracked": tracked, "entry_facts": None,
            "user_values": {"adjustments.x": Decimal("2")},
            "prefs": SimpleNamespace(approach={"w": Decimal("0.2")}, gap_until="09:30"),
            "admin": {calc.CARRY_GAP_PERCENT: Decimal("2")}, "watches": (), "rates": None}


def test_the_fingerprint_reads_equal_inputs_the_same():
    base = store.fingerprint(**_inputs())
    same = _inputs()
    same["tracked"].position.legs = tuple(reversed(same["tracked"].position.legs))
    same["tracked"].booked = Decimal("0.00")
    same["tracked"].stop_base.taken_at = AT + datetime.timedelta(hours=1)
    same["admin"] = {**same["admin"], "speeds.open_strategy_seconds": Decimal("9")}  # not read by the check
    assert store.fingerprint(**same) == base


def _leg(field, value):
    def change(x):
        setattr(x["tracked"].position.legs[0], field, value)
    return change


_CHANGES = {
    "body": lambda x: x.update(resolved=check.Resolved("plan", {"guards": {"a": "2"}, "triggers": {}}, 3, None, False,
                                                       saved_before_adr247=False)),
    "saved_before_adr247": lambda x: x.update(resolved=check.Resolved("plan", x["resolved"].body, 3, None, False,
                                                                      saved_before_adr247=True)),
    "symbol": _leg("tradingsymbol", "OTHER"), "side": _leg("side", "BUY"), "lots": _leg("lots", 2),
    "entry": _leg("entry", Decimal("81")), "expiry": _leg("expiry", datetime.date(2026, 11, 12)),
    "lot_size": _leg("lot", 65),
    "adjustments_used": lambda x: setattr(x["tracked"], "adjustments_used", 1),
    "booked": lambda x: setattr(x["tracked"], "booked", Decimal("5")),
    "stop_base": lambda x: setattr(x["tracked"].stop_base, "max_loss", UNLIMITED),
    "expired_leg_waits": lambda x: setattr(x["tracked"], "expired_waiting", (x["tracked"].position.legs[0],)),
    "contract_gone": lambda x: setattr(x["tracked"], "contract_gone", True),
    "entry_facts": lambda x: x.update(entry_facts={"entry_spot": Decimal("24100")}),
    "user_value": lambda x: x.update(user_values={"adjustments.x": Decimal("3")}),
    "gap_until": lambda x: setattr(x["prefs"], "gap_until", "09:45"),
    "admin_value": lambda x: x.update(admin={calc.CARRY_GAP_PERCENT: Decimal("3")}),
    "watch": lambda x: x.update(watches=(level_watch.LevelWatch("above", Decimal("25000")),)),
    "rates": lambda x: x.update(rates={"brokerage": Decimal("20")}),
}


@pytest.mark.parametrize("change", list(_CHANGES.values()), ids=list(_CHANGES))
def test_each_input_that_changes_the_verdict_changes_the_fingerprint(change):
    changed = _inputs()
    change(changed)
    assert store.fingerprint(**changed) != store.fingerprint(**_inputs())


def test_a_float_input_is_refused_not_hashed():
    bad = _inputs()
    bad["tracked"].booked = 0.1
    with pytest.raises(TypeError):
        store.fingerprint(**bad)


# ---- core proof: the scenario condor's own check, through a real Redis -------------------------------------------

def _composed(got: store.CheckResult, run, open_recs=()) -> tuple[list[dict], list[dict], list[dict]]:
    """The reply's results, limits and watched rules from the STORED result, by the route's own functions."""
    ev, figures, body = got.evaluation, got.figures, run.body
    shown = route.shown_results(ev, open_recs)
    live = route.live_values(ev)
    wording = render_explanation("adjust_check_flag_user")  # the reader's own: the plan's rules
    unset = route.target_is_unset("plan", body.get("guards"))
    results = [route.result_out(r, wording, {}, body=body, cheapest=route.cheapest(figures),
                                target=check.target_of(figures))
               | {"stop_text": route.stop_text(r, ev.limits, figures.pnl, {}, got.at.astimezone(IST).date())}
               | route.live_fields(r.rule_id, live, {}, run.out.as_of_text)
               for r in shown]
    out = route.AdjustmentCheckOut.model_validate({
        **dict(run.out), "stage": check.stage_out(ev.stage_name, ev.stage_index),
        "withheld": None if ev.withheld is None else render(ev.withheld),
        "results": results, "limits": route.limits_out(ev.limits, unset),
        "watched": route.watched_out(ev, shown, body, route.cheapest(figures), figures.expiry)}).model_dump(mode="json")
    return out["results"], out["limits"], out["watched"]


@pytest.mark.parametrize("scenario", ["ADJ-02", "ADJ-24b"])
async def test_the_stored_check_composes_the_same_rows_and_limits_as_the_route(app_db_url, monkeypatch,  # noqa: F811
                                                                               redis_url, scenario):
    sid = await _seeded(app_db_url, monkeypatch, scenario)
    runs = []
    real = route.run_check

    async def kept(*args, **kwargs):
        runs.append(await real(*args, **kwargs))
        return runs[-1]
    monkeypatch.setattr(route, "run_check", kept)
    status, reply = await _check(scenario, sid)
    assert status == 200 and reply["results"] and reply["limits"], reply  # noqa: PLR2004
    run = runs[0]
    client = aioredis.from_url(redis_url)  # bytes, as a client without decode_responses gives them
    try:
        assert await store.write(client, sid, at=run.out.as_of, every=EVERY, fingerprint=STAMP, evaluation=run.ev,
                                 state=run.state) is True
        got = await store.read(client, sid, run.out.as_of, STAMP)
        assert got is not None
        results, limits, watched = _composed(got, run)
        assert results == reply["results"]
        assert limits == reply["limits"]
        assert watched == reply["watched"]
        assert got.evaluation.results == run.ev.results and got.evaluation.limits == run.ev.limits
        assert got.evaluation.values == tuple(dataclasses.replace(v, carry=None) for v in run.ev.values)
    finally:
        await client.delete(store.key(sid))
        await client.aclose()


async def test_the_workers_listing_and_the_screens_reads_give_one_fingerprint(app_db_url, monkeypatch):  # noqa: F811
    """The same stored condor: ``background.owner_lister`` (the worker's inputs) and the reads the screen's route makes
    hash to the same value, so the worker's result is not refused for who computed it."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    scn = scenario_mode.current()
    async with app_db.get_sessionmaker()() as db:
        await scenario_mode.sync_frame(db, scn)
    rates = await load_charge_rates()
    listed = await background.owner_lister(scn.provider, rates_of=load_charge_rates, kinds={})
    watched = next(w for w in listed if w.strategy_id == sid)
    tracked = await adjustment_readers.read_tracked(sid, rates)
    async with app_db.get_sessionmaker()() as db:
        resolved = await check.resolve(db, watched.user_ref, sid,
                                       check.entry_type(tracked, scn.provider.instrument_master()))
        facts = await adjustment_readers.entry_facts_in(db, sid)
        values = await user_preferences_store.values_for(db, watched.user_ref)
        admin = await settings_store.settings_in_force(db)
    common = {"user_values": values, "prefs": preferences.from_values(values), "admin": admin, "watches": ()}
    worker = store.fingerprint(resolved=watched.resolved, tracked=watched.tracked, entry_facts=watched.entry_facts,
                               rates=watched.charge_rates, **common)
    screen = store.fingerprint(resolved=resolved, tracked=tracked, entry_facts=facts, rates=rates, **common)
    assert resolved.body is not None and worker == screen


async def test_the_passed_day_of_a_time_exit_reads_back(bus):
    """ADR-351 / ADR-362 (6): the plan watch words a stored check from it, so a stored check keeps it."""
    hit = pe.Hit("T-10b", "11:40", "15:15", "ge", True, passed_on=datetime.date(2026, 11, 5))
    flag = pe.Flag("T-10b", "T-10b", "Middle", "11:40", "15:15", "ge", (hit,))
    ev = dataclasses.replace(_evaluation(), results=(flag,),
                             values=(pe.RuleValue("T-10b", "T-10b", "11:40", "15:15", "ge", True, hits=(hit,)),))
    assert await store.write(bus, SID, at=AT, every=EVERY, fingerprint=STAMP, evaluation=ev, state=_state()) is True
    got = await store.read(bus, SID, AT, STAMP)
    assert got is not None
    assert got.evaluation.results[0].members[0].passed_on == got.evaluation.values[0].hits[0].passed_on == hit.passed_on
