"""The words on screen about a stop match what the watcher will do: GET plan-watch against the real paper monitor.

Spec basis (quoted): REQ-115 AC-4 "While a strategy's inputs are stale or the feed is disconnected ... its rule actions
are paused"; REQ-170 AC-5 "Risk exits are not delayed: a stop-loss or conditional exit ... acts on the live price at
once; this requirement applies only to adjustment suggestions" (the user's pause therefore never stops a stop, and the
product already says "Stop-losses and exits still run."); ADR-309 (a fired rule never disappears). The states read are
"watching", "paused" and "fired" (a fired paper leg stop closes its leg, and its line then leaves: ADR-355 (8),
proposed); nothing here reads a value from the monitor's own memory: the route is asked, then the
monitor is stepped, and what it does is compared with what the route had said.
"""
from __future__ import annotations

import dataclasses
import datetime
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest
from ofo_app import adjustment_check as check
from ofo_app import (
    adjustment_readers,
    monitoring_state,
    paper_monitor,
    paper_store,
    paper_trigger_store,
    playbook_store,
    strategy_pause_store,
    tracked_contracts,
)
from ofo_app.routes import adjustment_check as check_route
from ofo_app.routes import plan_watch
from sqlalchemy import text
from test_adjustment_check import (
    _reset_engine,
    _seeded,
    app_db_url,  # noqa: F401 - the fixture of the check tests
)
from test_index_live import quote
from test_paper_monitor import INDEX
from test_plan_watch_in_process import _in_process, _read, _running_monitor

LEG_LEVEL = Decimal("90")
INDEX_LEVEL = Decimal("23400")
AT_ZERO = "(if the index falls to 0)"


async def _arm(app_engine, sid: int) -> tuple[int, list[int]]:
    """(an index exit above, a leg stop at 90 on each of two open short legs); older triggers of the strategy go."""
    async with app_engine.begin() as conn:
        await paper_trigger_store.cancel(conn, sid)
        orders = await paper_store.load(conn, sid)
        shorts = sorted({o.order.contract_id for o in orders if o.order.side == "SELL"})[:2]
        index = await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
            "conditional_exit", "above", INDEX_LEVEL, underlying="NIFTY"))
        legs = [await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
            "leg_stop", "above", LEG_LEVEL, contract_id=cid)) for cid in shorts]
    return index, legs


def _states(out: dict, *ids: int) -> list[str]:
    by_key = {x["key"]: x["state"] for x in out["lines"]}
    return [by_key[f"trigger-{i}"] for i in ids]


async def _fired_and_gone(app_engine, sid: int, trigger_id: int) -> dict:
    """The stop is stored as fired, and its closed leg's line has left the plan watch (ADR-355 (8), proposed)."""
    async with app_engine.connect() as conn:
        rows = await paper_trigger_store.list_for(conn, sid)
    assert next(r for r in rows if r.trigger.id == trigger_id).fired_at is not None
    out = await _read(sid)
    assert f"trigger-{trigger_id}" not in {x["key"] for x in out["lines"]}, out
    return out


def _keys(monitor) -> dict[int, str]:
    """Trigger id -> the feed key the monitor judges it on."""
    return {w.armed.trigger.id: w.key for w in monitor._exits}


def _tick(monitor, key: str, ltp: str) -> None:
    provider = monitor._feed_source().ctx.provider
    provider.tick(quote(key, "NIFTY", ltp, monitor._feed_source().ctx.clock()))


def _no_index_quote_for_the_screen(monkeypatch) -> None:
    async def none(*_a, **_k):
        return SimpleNamespace(available=False, value=None)
    monkeypatch.setattr(check_route, "index_spot_of", none)


async def test_one_stop_without_a_price_never_pauses_the_words_of_a_stop_that_will_fire(app_db_url, monkeypatch):  # noqa: F811
    """F1a and F2. One index exit and two leg stops, no index quote; one leg ticks. Its line says "watching" (and it
    then fires at 91), the two without a price say "paused", and the fired one then leaves with its leg."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    index, (first, second) = await _arm(app_db_url, sid)
    _no_index_quote_for_the_screen(monkeypatch)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch, ticks=False)
    _tick(monitor, _keys(monitor)[first], "40.00")
    assert await monitor.step() == 0
    assert _states(await _read(sid), first, second, index) == ["watching", "paused", "paused"]
    _tick(monitor, _keys(monitor)[first], "91.00")
    assert await monitor.step() == 1  # it fired, as its line had said it would
    await _fired_and_gone(app_db_url, sid, first)
    monitor.close()


async def test_a_stop_no_monitor_has_loaded_yet_is_not_said_to_be_watched(app_db_url, monkeypatch):  # noqa: F811
    """F1b."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    _index, (first, _second) = await _arm(app_db_url, sid)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch)
    assert _states(await _read(sid), first) == ["watching"]
    async with app_db_url.begin() as conn:  # set after the monitor's last load; nothing told it
        contract = next(r.trigger.contract_id for r in await paper_trigger_store.list_for(conn, sid)
                        if r.trigger.id == first)
        later = await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
            "leg_stop", "below", Decimal("1"), contract_id=contract))
    await monitor.step()
    assert _states(await _read(sid), first, later) == ["watching", "paused"]
    monitor.notify()
    await monitor.step()
    for key in monitor.watched():
        _tick(monitor, key, "23050.00" if key == INDEX else "40.00")
    await monitor.step()
    assert _states(await _read(sid), later) == ["watching"]
    monitor.close()


async def test_during_the_users_own_pause_an_armed_stop_says_watching_and_fires(app_db_url, monkeypatch):  # noqa: F811
    """F3. REQ-170 AC-5: the pause is of the adjustment checks only."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    _index, (_first, second) = await _arm(app_db_url, sid)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch)
    market_now = datetime.datetime.fromisoformat((await _read(sid))["as_of"])
    async with app_db_url.begin() as conn:  # stored "now" by the database's clock; its end is past the market's time
        await strategy_pause_store._write(conn, "owner", sid, market_now + datetime.timedelta(hours=1),
                                          (await conn.execute(text("SELECT now()"))).scalar_one())
    out = await _read(sid)
    assert out["paused"] is not None, out
    assert _states(out, second) == ["watching"], out
    _tick(monitor, _keys(monitor)[second], "91.00")
    assert await monitor.step() == 1
    await _fired_and_gone(app_db_url, sid, second)
    monitor.close()


async def test_an_index_exit_with_an_unpriced_leg_is_not_said_to_be_watched(app_db_url, monkeypatch):  # noqa: F811
    """An index exit closes every open leg, so it needs every one's price (``PaperMonitor._exit_prices``): with only
    the index quoted it cannot run, and its line never says watching, crossed or not. With every leg priced it does."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-04", plan=False)  # its own: this exit closes it all
    index, _legs = await _arm(app_db_url, sid)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch, ticks=False)
    _tick(monitor, INDEX, "23050.00")
    await monitor.step()
    assert _states(await _read(sid), index) == ["paused"]
    _tick(monitor, INDEX, "23500.00")
    assert await monitor.step() == 0  # crossed, and it could not run
    assert _states(await _read(sid), index) == ["paused"]
    _tick(monitor, INDEX, "23050.00")
    for key in set(monitor._feed_source().ctx.provider.vendor_subscribed) - {INDEX}:  # every held leg
        _tick(monitor, key, "40.00")
    assert await monitor.step() == 0
    assert _states(await _read(sid), index) == ["watching"]
    _tick(monitor, INDEX, "23500.00")
    assert await monitor.step() == 1  # as its line had said it would (every leg closed: plan watch then has no trade)
    monitor.close()


async def test_a_wing_with_no_quote_does_not_pause_the_words_of_the_other_stops(app_db_url, monkeypatch):  # noqa: F811
    """A leg stop needs only its own leg's price. The screen's read gets no quote for one wing (the real reply shape:
    the frozen read lacks it, so the market says ``prices_stale``); the monitor judges the short legs' stops."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-03", plan=False)
    _index, (first, second) = await _arm(app_db_url, sid)
    async with app_db_url.connect() as conn:
        wing = min(o.order.contract_id for o in await paper_store.load(conn, sid) if o.order.side == "BUY")
        lc = (await tracked_contracts.resolve(conn, [wing]))[0].stored.listed.contract
    iid = f"{lc.exchange_segment}:{lc.exchange_token}"
    real, dropped = adjustment_readers.held_read, []

    async def without_the_wing(*a, **k):
        frozen = await real(*a, **k)
        dropped.append(iid in frozen.quotes)
        return dataclasses.replace(frozen, quotes={x: q for x, q in frozen.quotes.items() if x != iid})
    monkeypatch.setattr(adjustment_readers, "held_read", without_the_wing)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch)
    out = await _read(sid)
    assert dropped and all(dropped), "the wing was never in the screen's read: nothing was proven"
    assert _states(out, first, second) == ["watching", "watching"], out
    _tick(monitor, _keys(monitor)[first], "91.00")
    assert await monitor.step() == 1
    assert _states(await _fired_and_gone(app_db_url, sid, first), second) == ["watching"]
    monitor.close()


async def test_a_two_expiry_trade_shows_each_stop_its_own_contracts_price_and_words(app_db_url, monkeypatch):  # noqa: F811
    """ADJ-37, a real calendar: SELL 23000 CE 3 Nov (106.90) and BUY 23000 CE 9 Nov (219.90). The screen's read says
    ``prices_stale`` (its own-leg health covers the nearest expiry only), and both contracts share type and strike."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-37", plan=False)
    async with app_db_url.begin() as conn:
        await paper_trigger_store.cancel(conn, sid)
        orders = await paper_store.load(conn, sid)
        sides = {o.order.side: o.order.contract_id for o in orders}
        near, far = [await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
            "leg_stop", "above", level, contract_id=sides[side]))
            for side, level in (("SELL", Decimal("150")), ("BUY", Decimal("900")))]
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch)
    for trigger_id, price in ((near, "106.90"), (far, "219.90")):  # the monitor's feed quotes what the screen reads
        _tick(monitor, _keys(monitor)[trigger_id], price)
    assert await monitor.step() == 0
    out = await _read(sid)
    lines = {x["key"]: x for x in out["lines"]}
    assert [(lines[f"trigger-{i}"]["now"], lines[f"trigger-{i}"]["state"]) for i in (near, far)] == [
        ("106.90", "watching"), ("219.90", "watching")], out
    _tick(monitor, _keys(monitor)[near], "151.00")
    assert await monitor.step() == 1  # it fired, as its line had said it would
    await _fired_and_gone(app_db_url, sid, near)
    monitor.close()


async def test_the_workers_stored_check_keeps_the_words_for_a_max_profit_at_zero(app_db_url, monkeypatch):  # noqa: F811
    """#692 in bus mode: the check is written to the stored shape and read back, and the sentence still says it."""
    from test_plan_watch import _watch  # noqa: PLC0415 - the stand-in worker's read

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    real = check.state_of

    def at_zero(*a, **k):
        return dataclasses.replace(real(*a, **k), max_profit_at_zero=True)
    monkeypatch.setattr(check, "state_of", at_zero)
    _reset_engine()
    status, out = await _watch(sid)
    assert status == 200, out  # noqa: PLR2004
    target = next(x for x in out["lines"] if x["kind"] == "target")
    assert AT_ZERO in target["label"], target


async def test_in_process_an_open_record_of_a_rule_not_checked_is_still_shown(app_db_url, monkeypatch):  # noqa: F811
    """F4 (ADR-309): a plan's strategy with an open record of a rule its check does not read."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    async with app_db_url.begin() as conn:
        await playbook_store.open_suggestion(
            conn, "owner", sid, "gone.rule", shown_at=datetime.datetime(2026, 10, 28, 8, 0, tzinfo=datetime.UTC),
            trigger_id="T-06", stage="Middle", value=61, threshold=50, cmp="ge", label="Loss as % of max loss",
            unit="%")
    out = await _read(sid)
    assert ("gone.rule", "fired") in [(x["key"], x["state"]) for x in out["lines"]], out


async def test_the_monitors_report_on_the_bus_claims_each_stop_on_its_own(app_db_url, monkeypatch, redis_url):  # noqa: F811
    """F1a in bus mode: the real monitor's report, read by the route's own reader. A stop with no price is not in it,
    the one that ticked is; a slot written without a list of stops claims none."""
    import redis.asyncio as aioredis  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    index, (first, second) = await _arm(app_db_url, sid)
    bus = aioredis.from_url(redis_url)
    await bus.flushdb()
    monkeypatch.setattr(paper_monitor, "_bus_client", lambda: bus)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch, ticks=False)
    _tick(monitor, _keys(monitor)[first], "40.00")
    await monitor.step()
    now = monitor._feed_source().ctx.clock()
    assert await monitoring_state.read_judged_stops(bus, now) == frozenset({first})
    assert not {second, index} & monitor.judged_stops()
    await bus.flushdb()
    await bus.hset(monitoring_state.exit_slots_key(), "older",
                   json.dumps({"at": now.isoformat(), "not_run": {}, "watching": [sid]}))
    assert await monitoring_state.read_judged_stops(bus, now) == frozenset()
    monitor.close()
    await bus.aclose()


async def test_a_fired_index_exit_says_fired_whatever_the_monitor_and_the_prices_say(app_db_url, monkeypatch):  # noqa: F811
    """F2 for the index exit. It is claimed as a fire claims it, with the legs still open (a real position's case): no
    monitor claims it and no price is fresh, and its line still says fired."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-43", plan=False)
    index, _legs = await _arm(app_db_url, sid)
    async with app_db_url.begin() as conn:
        assert await paper_trigger_store.claim_fire(conn, index)
    monkeypatch.setattr(check, "prices_fresh", lambda _ctx: False)
    assert _states(await _read(sid), index) == ["fired"]


@pytest.mark.parametrize(("case", "state"), [
    ({"fired": True, "claimed": False, "seen": False, "gone": True}, "fired"),
    ({"fired": False, "claimed": True, "seen": True, "gone": False}, "watching"),
    ({"fired": False, "claimed": True, "seen": False, "gone": False}, "price_unseen"),
    ({"fired": False, "claimed": None, "seen": True, "gone": False}, "price_unseen"),
    ({"fired": False, "claimed": True, "seen": True, "gone": True}, "not_computable"),
    ({"fired": False, "claimed": False, "seen": True, "gone": False}, "paused"),
    ({"fired": False, "claimed": False, "seen": False, "gone": False}, "paused"),
], ids=["fired", "claimed, price here", "claimed, no price here", "claim unreadable", "leg closed",
        "not claimed", "not claimed, no price"])
def test_every_answer_state_of_an_armed_line(case, state):
    assert plan_watch._armed_state(**case) == state


MAY_ACT = "Cannot show live price. Your stop may still act."


def _by_id(out: dict, i: int) -> dict:
    return next(x for x in out["lines"] if x["key"] == f"trigger-{i}")


@pytest.mark.parametrize(("lost", "scn"), [("feed stale", "ADJ-05"), ("screen read cut", "ADJ-07"),
                                           ("its own quote missing", "ADJ-08")])
async def test_a_claimed_stop_with_no_price_on_screen_says_it_may_still_act(app_db_url, monkeypatch, lost,  # noqa: F811
                                                                           scn):
    """The walk of 24 Dec (ic-walk/build1001): a condor with one sold leg that has no quote, after a restart. Its stop
    cannot fire (no price for the monitor either): "paused". The index exit would close that leg: "paused". The other
    sold leg's stop is claimed: "watching", and when THIS screen loses the price (not the monitor) it says it may still
    act, never "paused"; then it fires, as the words allowed."""
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, scn, plan=False)  # its own: its legs must still be open
    index, (first, second) = await _arm(app_db_url, sid)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch, ticks=False)  # just restarted
    mine, dead = _keys(monitor)[first], _keys(monitor)[second]
    real = adjustment_readers.held_read
    hidden = {dead}

    async def without(*a, **k):
        frozen = await real(*a, **k)
        return dataclasses.replace(frozen, quotes={x: q for x, q in frozen.quotes.items() if x not in hidden})
    monkeypatch.setattr(adjustment_readers, "held_read", without)
    for key in set(monitor._feed_source().ctx.provider.vendor_subscribed) - {dead}:
        _tick(monitor, key, "23050.00" if key == INDEX else "30.00")
    await monitor.step()
    assert _states(await _read(sid), first, second, index) == ["watching", "paused", "paused"]
    if lost == "feed stale":
        monkeypatch.setattr(check, "prices_fresh", lambda _ctx: False)
    elif lost == "screen read cut":
        async def nothing(*a, **k):
            return dataclasses.replace(await real(*a, **k), quotes={})
        monkeypatch.setattr(adjustment_readers, "held_read", nothing)
    else:
        hidden.add(mine)
    out = await _read(sid)
    line = _by_id(out, first)
    assert (line["state"], line["reason"], line["now"]) == ("price_unseen", MAY_ACT, None), out
    assert _states(out, second, index) == ["paused", "paused"], out
    _tick(monitor, mine, "91.00")
    assert await monitor.step() == 1
    await _fired_and_gone(app_db_url, sid, first)
    monitor.close()


@pytest.mark.parametrize("broken", ["store down", "not our shape"])
async def test_a_claim_that_cannot_be_read_says_neither_off_nor_watching(app_db_url, monkeypatch, redis_url,  # noqa: F811
                                                                         broken):
    """Bus mode: the monitor's report cannot be read, so what it claims is not known."""
    import redis.asyncio as aioredis  # noqa: PLC0415

    bus = aioredis.from_url(redis_url)
    await bus.flushdb()
    now = datetime.datetime(2026, 10, 28, 8, 0, tzinfo=datetime.UTC)
    assert await monitoring_state.read_judged_stops(bus, now) == frozenset()  # no monitor wrote: nothing claimed
    if broken == "store down":
        async def down(_client):
            raise OSError("store down")
        monkeypatch.setattr(monitoring_state, "read_exits_raw", down)
    else:
        await bus.hset(monitoring_state.exit_slots_key(), "older", "not json {")
    assert await monitoring_state.read_judged_stops(bus, now) is None
    await bus.aclose()
    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-06", plan=False)
    index, (first, second) = await _arm(app_db_url, sid)
    monkeypatch.setattr(paper_monitor, "judged_stops", lambda: None)
    out = await _read(sid)
    for i in (index, first, second):
        line = _by_id(out, i)
        assert (line["state"], line["reason"], line["now"]) == ("price_unseen", MAY_ACT, None), out


async def _read_at(sid: int, now: datetime.datetime) -> dict:
    """The real route with its clock at the monitor's (the report's freshness is judged by that clock)."""
    from httpx import ASGITransport, AsyncClient  # noqa: PLC0415
    from ofo_app import db as app_db  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first

    async def clock():
        async def at(_db):
            return now
        return at
    _reset_engine()
    app = create_app()
    app.dependency_overrides[check_route.get_check_clock] = clock
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/plan-watch")
    await app_db.close_db()
    assert r.status_code == 200, r.text  # noqa: PLR2004
    return r.json()


async def test_the_line_shows_the_price_the_watcher_judged_by_with_its_time_not_the_screens_mid(
        app_db_url, monkeypatch, redis_url):  # noqa: F811
    """O1 (independent check of 24 Dec): last trade 88, bid 93, ask 95. The screen's mark is the mid 94 (ADR-266), the
    stop above 90 is judged on the last trade: the line said "price now 94.00", "Watching", and nothing fired. It says
    88.00, the price the watcher judged by, with its time; in this process and through the report on the bus."""
    import redis.asyncio as aioredis  # noqa: PLC0415

    _in_process(monkeypatch)
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-09", plan=False)
    _index, (first, _second) = await _arm(app_db_url, sid)
    bus = aioredis.from_url(redis_url)
    await bus.flushdb()
    monkeypatch.setattr(paper_monitor, "_bus_client", lambda: bus)
    monitor, _clock = await _running_monitor(app_db_url, monkeypatch, ticks=False)
    mine = _keys(monitor)[first]
    real = adjustment_readers.held_read

    async def outside_the_book(*a, **k):
        frozen = await real(*a, **k)
        held = dict(frozen.quotes)
        held[mine] = dataclasses.replace(held[mine], ltp=Decimal("88.00"), bid=Decimal("93.00"),
                                         ask=Decimal("95.00"))
        return dataclasses.replace(frozen, quotes=held)
    monkeypatch.setattr(adjustment_readers, "held_read", outside_the_book)
    _tick(monitor, mine, "88.00")
    traded = monitor._feed_source().ctx.clock()
    assert await monitor.step() == 0
    out = await _read(sid)
    line = _by_id(out, first)
    assert (line["state"], line["now"], line["distance_rs"]) == ("watching", "88.00", "2.00"), out
    assert line["label"].endswith("fires when the price rises above 90.00; price now 88.00"), out
    assert line["label_no_price"].endswith("fires when the price rises above 90.00"), out
    ist = traded.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
    assert line["now_at_text"] == f"at {ist:%H:%M:%S} IST", out

    now = monitor._feed_source().ctx.clock()
    claims = await monitoring_state.read_judged_stops(bus, now)
    judged = claims.price_of(first)
    assert (str(judged.value), judged.at) == ("88.00", traded)
    monkeypatch.setenv("FEED_MODE", "bus")
    monkeypatch.setenv("REDIS_URL", redis_url)
    from ofo_app.routes.plan_watch import read_judged  # noqa: PLC0415
    assert (await read_judged(now)).price_of(first) == judged
    line = _by_id(await _read_at(sid, now), first)  # the route itself in bus mode, on the monitor's own report
    assert (line["state"], line["now"], line["distance_rs"], line["now_at_text"]) == (
        "watching", "88.00", "2.00", f"at {ist:%H:%M:%S} IST"), line
    monkeypatch.delenv("FEED_MODE")

    # a report with no price for a claimed stop (an older monitor, or an unreadable entry): no price is shown
    monkeypatch.setattr(paper_monitor, "judged_stops", lambda: frozenset({first}))
    out = await _read(sid)
    line = _by_id(out, first)
    assert (line["state"], line["reason"], line["now"], line["distance_rs"], line["now_at_text"]) == (
        "price_unseen", MAY_ACT, None, None, None), out
    assert line["label"].endswith("fires when the price rises above 90.00"), out
    # no claim: "Paused", and no price of the screen's own beside it
    monkeypatch.setattr(paper_monitor, "judged_stops", frozenset)
    line = _by_id(await _read(sid), first)
    assert (line["state"], line["now"], line["now_at_text"]) == ("paused", None, None), line
    assert "price now" not in line["label"], line
    monitor.close()
    await bus.aclose()


async def test_a_report_price_that_cannot_be_read_gives_no_price_and_keeps_the_claim(redis_url):
    import redis.asyncio as aioredis  # noqa: PLC0415

    bus = aioredis.from_url(redis_url)
    now = datetime.datetime(2026, 10, 28, 8, 0, tzinfo=datetime.UTC)
    good = {"value": "88.00", "at": now.isoformat(), "judged": now.isoformat()}
    for bad in (None, "88", [], {}, good | {"value": 88.0}, good | {"value": "NaN"}, good | {"value": "-1"},
                good | {"at": "2026-10-28T08:00:00"}, good | {"judged": None}):
        await bus.flushdb()
        await bus.hset(monitoring_state.exit_slots_key(), "m", json.dumps(
            {"at": now.isoformat(), "not_run": {}, "watching": [1], "stops": [7], "prices": {"7": bad}}))
        claims = await monitoring_state.read_judged_stops(bus, now)
        assert claims == frozenset({7}) and claims.price_of(7) is None, bad
    await bus.aclose()
