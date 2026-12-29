"""P10 (ADR-330 (13), (11)): GET /api/strategies/{id}/plan-watch, the live "Plan watch" lines: one per trigger with
fires at / now / distance / state, from the one engine's evaluation (the adjustment check) and the trigger store.
Answer states: plan -> lines; no plan -> the NO_PLAN_TEXT sentence, no plan lines, armed triggers still listed;
prices not live -> state paused, no ``now``; strategy not found -> 404; evaluation unreadable -> refusal, no lines.
"""
from __future__ import annotations

import asyncio
import datetime
import re
from decimal import Decimal

import pytest
from _stand_in_worker import stand_in_worker
from httpx import ASGITransport, AsyncClient
from ofo.errors.explanations import NO_PLAN_TEXT
from ofo.timeutil import IST
from ofo_app import db as app_db
from ofo_app import monitoring_state, paper_store, paper_trigger_store, playbook_store, price_budget
from ofo_app.routes import adjustment_check as check_route
from ofo_app.routes.monitoring_status import get_reader
from test_adjustment_check import (
    _reset_engine,
    _seeded,
    app_db_url,  # noqa: F401 - the fixture of the check tests
)

OK, NOT_FOUND = 200, 404
KEYS = {"key", "kind", "label", "unit", "fires_at", "now", "distance_rs", "distance_pct", "state", "reason"}
STATES = {"watching", "fired", "not_applicable", "not_computable", "paused"}
NA_CALL = "Not applicable: the call side is closed"
NA_PUT = "Not applicable: the put side is closed"


async def _arm(app_engine, sid: int) -> None:
    """One armed index exit (above) and a leg stop on each of two open short legs."""
    async with app_engine.begin() as conn:
        orders = await paper_store.load(conn, sid)
        shorts = sorted({o.order.contract_id for o in orders if o.order.side == "SELL"})[:2]
        await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
            "conditional_exit", "above", Decimal("23400"), underlying="NIFTY"))
        for cid in shorts:
            await paper_trigger_store.add(conn, sid, paper_trigger_store.NewTrigger(
                "leg_stop", "above", Decimal("90"), contract_id=cid))


async def _watch(strategy_id: int) -> tuple[int, dict]:
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    app = stand_in_worker(create_app())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{strategy_id}/plan-watch")
    await app_db.close_db()
    return r.status_code, r.json()


async def test_planned_condor_lines(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)
    status, out = await _watch(sid)
    assert status == OK, out
    assert out["plan_state"] == "planned" and out["no_plan_text"] is None
    lines = out["lines"]
    assert all(set(x) >= KEYS and x["state"] in STATES for x in lines), lines
    kinds = [x["kind"] for x in lines]
    assert kinds.count("leg_stop") == 2 and kinds.count("index_exit") == 1  # noqa: PLR2004
    by_key = {x["key"]: x for x in lines}
    assert {"T-07", "T-06", "stop.credit_x"} <= set(by_key), sorted(by_key)  # target, loss stop, 2x-credit stop
    assert by_key["T-07"]["kind"] == "target" and by_key["T-06"]["kind"] == "stop"
    index = next(x for x in lines if x["kind"] == "index_exit")
    assert (index["fires_at"], index["state"]) == ("23400.00", "watching")
    assert index["now"] == "23050.00" and index["distance_rs"] == "350.00"  # the scenario's spot, 23400 - 23050
    assert out["armed_heading"] is not None
    for leg in (x for x in lines if x["kind"] == "leg_stop"):  # items 5, 6 (27 Nov): date style, level, side, price
        assert leg["label"].endswith(f": fires when the price rises above 90.00; price now {leg['now']}"), leg["label"]
        assert not re.search(r"\d{4}-\d{2}-\d{2}", leg["label"])
        assert re.search(r"on NIFTY \d{1,2} [A-Z][a-z]{2} \d+ (CE|PE):", leg["label"])


async def test_no_plan_sentence_and_armed_triggers_still_listed(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-43", plan=False)
    await _arm(app_db_url, sid)
    status, out = await _watch(sid)
    assert status == OK, out
    assert out["plan_state"] == "no_plan" and out["no_plan_text"] == NO_PLAN_TEXT
    assert [x["kind"] for x in out["lines"] if x["kind"] in ("target", "stop", "credit_stop", "rule")] == []
    assert sorted(x["kind"] for x in out["lines"]) == ["index_exit", "leg_stop", "leg_stop"]


async def test_unknown_strategy_is_404(app_db_url, monkeypatch):  # noqa: F811
    await _seeded(app_db_url, monkeypatch, "ADJ-01")
    status, _out = await _watch(987654)
    assert status == NOT_FOUND


async def test_prices_not_live_every_line_is_paused_with_no_now(app_db_url, monkeypatch):  # noqa: F811
    from ofo_app import adjustment_check as check  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)
    monkeypatch.setattr(check, "prices_fresh", lambda _ctx: False)
    status, out = await _watch_as(sid, ("paused", "stale"))
    assert status == OK, out
    assert out["lines"] and all(x["state"] in ("paused", "price_unseen", "not_computable", "not_applicable")
                                for x in out["lines"])
    assert all(x["now"] is None and x["distance_rs"] is None for x in out["lines"])  # absent, never 0
    # was "paused": the stand-in monitor CLAIMS these stops, so they can fire; only this screen has no price (ADR-340)
    assert {x["state"] for x in out["lines"] if x["kind"] in ("index_exit", "leg_stop")} == {"price_unseen"}
    for leg in (x for x in out["lines"] if x["kind"] == "leg_stop"):  # no price: the level and side, no "price now"
        assert leg["label"].endswith(": fires when the price rises above 90.00"), leg["label"]
    target = next(x for x in out["lines"] if x["kind"] == "target")
    assert target["state"] in ("paused", "not_computable")  # the check itself reads a stale price as not checked


async def test_records_store_unreadable_is_a_refusal_with_no_lines(app_db_url, monkeypatch):  # noqa: F811
    from sqlalchemy.exc import OperationalError  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")

    async def broken(*_a, **_k):
        raise OperationalError("SELECT", {}, Exception("connection lost"))
    monkeypatch.setattr(playbook_store, "open_suggestions", broken)
    status, out = await _watch(sid)
    assert status == 503 and "lines" not in out, out  # noqa: PLR2004 - Failure.UPSTREAM_BUSY


async def _exit_side(app_engine, sid: int, kind: str) -> None:
    """Exit every open leg of one side ("CE" / "PE") with a reducing order at a later time (as the book does it)."""
    import datetime  # noqa: PLC0415

    from ofo_app import tracked_contracts  # noqa: PLC0415
    from ofo_app.paper_book import NewOrder  # noqa: PLC0415
    from ofo_app.routes.paper import identity_of  # noqa: PLC0415

    async with app_engine.begin() as conn:
        orders = await paper_store.load(conn, sid)
        ids = sorted({o.order.contract_id for o in orders})
        found = {c.contract_id: c for c in await tracked_contracts.resolve(conn, ids)}
        net: dict[int, int] = {}
        for o in orders:
            net[o.order.contract_id] = net.get(o.order.contract_id, 0) + (
                o.order.quantity if o.order.side == "BUY" else -o.order.quantity)
        later = max(o.order.placed_at for o in orders) + datetime.timedelta(minutes=30)
        closing = [NewOrder(cid, "SELL" if q > 0 else "BUY", abs(q), Decimal("10"), "exit", later)
                   for cid, q in net.items() if q and identity_of(found[cid])[1].value == kind]
        assert len(closing) == 2, closing  # noqa: PLR2004 - a condor side has two legs
        await paper_store.place(conn, "owner", sid, closing)


async def _with_side_rule(app_engine, sid: int) -> None:
    """The system iron condor plan has no rule that needs a side (T-05, one side's value x the other's, is off and in
    no rule), so the strategy gets its own plan: the system rules plus a rule on T-05, switched on."""
    import copy  # noqa: PLC0415

    async with app_engine.begin() as conn:
        system = await playbook_store.active_for(conn, "owner", "ic")
        mine = await playbook_store.duplicate(conn, "owner", system.id, f"Side rule {sid}")
        body = copy.deepcopy(mine.body)
        body["triggers"]["T-05"]["on"] = True
        body["rules"].append({"any_of": ["T-05"], "id": "T-05"})
        saved = await playbook_store.save_in_place(conn, "owner", mine.id, body, mine.version)
        await playbook_store.accept_plan(conn, "owner", sid, saved.id)


async def test_closed_call_side_rules_read_not_applicable_and_put_side_keeps_working(app_db_url, monkeypatch):  # noqa: F811
    """ADR-330 (2)(a), P10: the call side fully exited -> each rule that needs the call side reads "Not applicable: the
    call side is closed" (state not_applicable, the existing state / reason fields); the rules that still fit keep
    their own state."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _with_side_rule(app_db_url, sid)
    status, before = await _watch(sid)
    assert status == OK, before
    assert not [x for x in before["lines"] if x["reason"] == NA_CALL]  # nothing closed yet
    assert next(x for x in before["lines"] if x["key"] == "T-05")["state"] in ("watching", "fired")
    await _exit_side(app_db_url, sid, "CE")
    status, out = await _watch(sid)
    assert status == OK, out
    shown = {x["key"]: x for x in out["lines"] if x["section"] == "plan"}
    na = {k: x for k, x in shown.items() if x["state"] == "not_applicable"}
    assert set(na) == {"T-05"}, shown  # the one rule that needs both sides; every other rule still fits
    for x in na.values():
        assert x["reason"] == NA_CALL, x
        assert x["now"] is None and x["fires_at"] is None and x["distance_rs"] is None and x["distance_pct"] is None
    kept = [x for x in shown.values() if x["state"] != "not_applicable"]
    assert {"T-07", "T-06"} <= {x["key"] for x in kept}  # target and loss stop are not side rules
    assert {x["state"] for x in kept if x["key"] in ("T-07", "T-06")} <= {"watching", "fired"}  # they keep working
    assert {x["state"] for x in kept} <= {"watching", "fired", "not_computable"}, kept  # each its own state
    assert all(x["reason"] != NA_CALL for x in kept)


async def test_closed_put_side_reads_put_and_unreadable_entry_judges_no_side(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")  # its own strategy: the call test closed ADJ-01's call side
    await _with_side_rule(app_db_url, sid)
    await _exit_side(app_db_url, sid, "PE")
    status, out = await _watch(sid)
    assert status == OK, out
    reasons = {x["reason"] for x in out["lines"] if x["state"] == "not_applicable" and x["section"] == "plan"}
    assert reasons == {NA_PUT}, reasons
    from ofo_app.routes import plan_watch as pw  # noqa: PLC0415
    monkeypatch.setattr(pw, "_closed", lambda _run: frozenset())  # an unreadable entry: nothing judged closed
    status, out = await _watch(sid)
    assert status == OK and not [x for x in out["lines"] if x["reason"] == NA_PUT], out


async def test_no_database_connection_is_held_while_the_market_is_read(app_db_url, monkeypatch):  # noqa: F811
    """The API pool is small (4): plan-watch gives its connection back before the (slow) price reads, as the adjustment
    check does (D-36 c). The market read is wrapped: the pool must have nothing checked out while it runs."""
    from ofo_app.adjustment_readers import read_market  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415
    from ofo_app.routes.adjustment import get_market_reader  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    held: list[int] = []

    async def slow_market(tracked, ctx):
        held.append(app_db.get_engine().pool.checkedout())
        return await read_market(tracked, ctx)
    await _arm(app_db_url, sid)  # the armed lines are the one thing this route still reads the market for
    _reset_engine()
    app = stand_in_worker(create_app())
    app.dependency_overrides[get_market_reader] = lambda: slow_market
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/plan-watch")
    await app_db.close_db()
    assert r.status_code == OK, r.text
    assert held and set(held) == {0}, held


async def _watch_dep(strategy_id: int, dep, reader) -> tuple[int, dict]:
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    app = stand_in_worker(create_app())
    app.dependency_overrides[dep] = lambda: reader
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        # a regression (the budget removed) raises TimeoutError here instead of hanging the run
        r = await asyncio.wait_for(ac.get(f"/api/strategies/{strategy_id}/plan-watch"), 5)
    await app_db.close_db()
    return r.status_code, r.json()


# The two cut-market tests below judge the plan against the server's own clock (``read_market(tracked, None)`` stamps
# ``server_now()``). The seeded plan has a "before the weekend, from 15:00" rule that fires on a Friday after 15:00 IST,
# so unpinned they failed every Friday afternoon (27 Nov 2026, 22:30 IST). They are pinned to a mid-week market time.
CLOCK_PIN = datetime.datetime(2026, 11, 25, 5, 30, tzinfo=datetime.UTC)  # Wednesday 25 Nov 2026, 11:00 IST


def _pin_server_clock(monkeypatch, at=CLOCK_PIN) -> None:
    monkeypatch.setattr("ofo_app.adjustment_readers.server_now", lambda: at)


async def test_a_hanging_market_read_is_cut_at_the_budget_and_answers_not_live(app_db_url, monkeypatch):  # noqa: F811
    """REQ-119 AC-4: the price read never answers; the route still answers (its budget cuts the read), with the existing
    "prices not live" shape: every line paused / not checked, no `now`, no distance (absent, never 0). The cut-off read
    is cancelled (not left running) and held no database connection while it waited. No clock is measured: a read that
    was not cut would hang this test."""
    from ofo_app.routes.adjustment import get_market_reader  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    _pin_server_clock(monkeypatch)
    await _arm(app_db_url, sid)
    monkeypatch.setattr(price_budget, "PRICE_BUDGET_S", 0.05)  # Lane J2: the one budget (watch_of wraps the readers)
    seen: dict[str, object] = {"held": None, "cancelled": False}

    async def hangs(_tracked, _ctx):
        seen["held"] = app_db.get_engine().pool.checkedout()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            seen["cancelled"] = True
            raise
    status, out = await _watch_dep(sid, get_market_reader, hangs)
    assert status == OK, out
    assert seen == {"held": 0, "cancelled": True}, seen
    assert out["lines"] and all(x["state"] in ("paused", "price_unseen", "not_computable", "not_applicable")
                                for x in out["lines"])
    assert all(x["now"] is None and x["distance_rs"] is None for x in out["lines"])
    # was "paused": the stand-in monitor CLAIMS these stops; only this screen has no price (ADR-340)
    armed = {x["state"] for x in out["lines"] if x["kind"] in ("index_exit", "leg_stop")}  # a leg an earlier test
    assert "price_unseen" in armed and armed <= {"price_unseen", "not_computable"}, armed  # exited: "not_computable"
    assert set(out) == {"strategy_id", "as_of", "as_of_text", "plan_state", "no_plan_text", "armed_heading", "paused",
                        "monitoring", "not_checked_text", "lines"}


async def test_a_hanging_index_quote_is_cut_at_the_budget_and_cancelled(app_db_url, monkeypatch):  # noqa: F811
    """The quote is asked only when the feed holds no usable index tick (ADR-330 (39); REQ-118: the door judges the tick
    first), so this market has none. The quote never answers: the budget cuts and cancels it, the route answers
    (no hang) with the quote FAILED: no line states a live figure (absent, never 0)."""
    import dataclasses  # noqa: PLC0415

    from ofo.marketdata.spot_source import SourceReading, SourceState  # noqa: PLC0415
    from ofo_app.adjustment_readers import read_market  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415
    from ofo_app.routes.adjustment import get_market_reader, get_rest_spot_reader  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    monkeypatch.setattr(price_budget, "PRICE_BUDGET_S", 1.0)  # the real market read must fit, on a slow runner too
    seen = {"cancelled": False}

    async def no_tick(tracked, ctx):  # the real read, with the feed's index tick taken away
        market = await read_market(tracked, ctx)
        return dataclasses.replace(market, feed=SourceReading(SourceState.ABSENT), feed_quote=None)

    async def hangs(_underlying):
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            seen["cancelled"] = True
            raise
    await _arm(app_db_url, sid)  # the armed lines are what asks for the index quote
    _reset_engine()
    app = stand_in_worker(create_app())
    app.dependency_overrides[get_market_reader] = lambda: no_tick
    app.dependency_overrides[get_rest_spot_reader] = lambda: hangs
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await asyncio.wait_for(ac.get(f"/api/strategies/{sid}/plan-watch"), 5)
    await app_db.close_db()
    out = r.json()
    assert r.status_code == OK, out
    assert seen["cancelled"] is True, seen
    # was: no line at all with a price. A leg stop's words and price depend on its OWN leg, which the market read did
    # answer (ADR-340): only the index is missing, so only the plan lines and the index exit show none
    assert out["lines"] and all(x["now"] is None and x["distance_rs"] is None for x in out["lines"]
                                if x["kind"] != "leg_stop"), out["lines"]

async def test_a_quote_answering_after_the_market_was_cut_is_not_asked(app_db_url, monkeypatch):  # noqa: F811
    """The market read is cut (not connected, ctx still live); a REST reader that would answer a STATED spot at once
    must not be called: the quote reads FAILED, so the answer is the plain "prices not live" one (never a 500)."""
    from ofo.marketdata.spot_source import SourceReading, SourceState  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415
    from ofo_app.routes.adjustment import get_market_reader, get_rest_spot_reader  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    _pin_server_clock(monkeypatch)
    await _arm(app_db_url, sid)
    monkeypatch.setattr(price_budget, "PRICE_BUDGET_S", 0.05)  # Lane J2: the one budget (watch_of wraps the readers)
    called: list[str] = []

    async def hangs(_tracked, _ctx):
        await asyncio.Event().wait()

    async def instant(underlying):
        called.append(underlying)
        return SourceReading(SourceState.STATED, Decimal("23050"))
    _reset_engine()
    app = stand_in_worker(create_app())
    app.dependency_overrides[get_market_reader] = lambda: hangs
    app.dependency_overrides[get_rest_spot_reader] = lambda: instant
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await asyncio.wait_for(ac.get(f"/api/strategies/{sid}/plan-watch"), 5)
    await app_db.close_db()
    out = r.json()
    assert r.status_code == OK, out
    assert called == [], called
    assert out["lines"] and all(x["state"] in ("paused", "price_unseen", "not_computable", "not_applicable")
                                for x in out["lines"])
    assert all(x["now"] is None and x["distance_rs"] is None for x in out["lines"])


async def test_a_read_inside_the_budget_is_untouched(app_db_url, monkeypatch):  # noqa: F811
    """The good answer: the budget changes nothing when the reads answer (live figures as before)."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    status, out = await _watch(sid)
    assert status == OK and any(x["now"] is not None for x in out["lines"]), out


async def test_a_just_saved_draft_reads_as_no_plan_never_not_found(app_db_url, monkeypatch):  # noqa: F811
    """Issue-list row 3 (27 Nov): a draft saved in the builder shows "This strategy was not found" in Plan watch."""
    from ofo.strategy import stored_form as sf  # noqa: PLC0415
    from ofo_app import strategy_store  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    async with app_db_url.begin() as conn:
        order = next(o for o in await paper_store.load(conn, sid) if o.order.side == "SELL")
        saved = await strategy_store.build_definition(conn, "NIFTY", [sf.LegChoice(
            contract_id=order.order.contract_id, action=sf.Action.SELL, quantity=order.order.quantity)], rules_ref="t3")
        draft = await strategy_store.save_draft(conn, "owner", saved)
    status, out = await _watch(draft.id)
    assert status == OK, out
    assert out["plan_state"] == "no_plan" and out["lines"] == []
    assert (await _watch(draft.id + 100000))[0] == NOT_FOUND  # a strategy that does not exist stays "not found"


REAL_LINE = "Real position: exit and protect it in Kite. Stops and alerts here cover paper trades only."
UNKNOWN_LINE = ("Cannot tell whether this is a real or a paper position, so Exit and Stops are not shown. "
                "Check it in Kite.")


def _armed_only(out: dict) -> list[dict]:
    return [x for x in out["lines"] if x["kind"] in ("index_exit", "leg_stop")]


async def test_r6_a_held_real_position_reads_its_armed_lines_live_like_paper(app_db_url, monkeypatch):  # noqa: F811
    """R6 (ADR-330 (64)): the armed rows stay stored, but a held (real) position never shows them as live: each reads
    ``not_applicable`` with the position-kind sentence, no price and no distance."""
    from ofo.marketdata.kite_provider import IST  # noqa: PLC0415
    from ofo_app import held_entry_store  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)
    async with app_db_url.begin() as conn:
        await held_entry_store.record(conn, sid, datetime.datetime(2026, 11, 27, 10, 0, tzinfo=IST), "Zerodha")
    status, out = await _watch(sid)
    assert status == OK, out
    armed = _armed_only(out)
    assert {x["kind"] for x in armed} == {"index_exit", "leg_stop"}
    for x in armed:  # Lane R1 (ADR-330 (73)): live lines now; only an unreadable kind reads not applicable
        assert x["state"] != "not_applicable" and x["reason"] != REAL_LINE, x


async def test_r6_an_unknown_kind_reads_its_armed_lines_not_applicable_with_the_unknown_sentence(app_db_url,  # noqa: F811
                                                                                                monkeypatch):
    from ofo_app import strategy_store  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)

    async def unknown(_conn, ids):
        return dict.fromkeys(ids, "unknown")
    monkeypatch.setattr(strategy_store, "kinds_of", unknown)
    status, out = await _watch(sid)
    assert status == OK, out
    armed = _armed_only(out)
    assert len(armed) >= 3  # noqa: PLR2004 - the three armed here (a shared test database keeps earlier rows)
    for x in armed:
        assert (x["state"], x["now"], x["distance_rs"], x["distance_pct"], x["reason"]) == (
            "not_applicable", None, None, None, UNKNOWN_LINE), x


async def test_f4_a_failing_kind_read_is_the_not_available_refusal_and_stores_nothing(app_db_url, monkeypatch):  # noqa: F811
    """F4: ``kinds_of`` raises ``SQLAlchemyError`` -> 503 with the catalogue sentence, never a plain 500, no lines."""
    from ofo.errors import render  # noqa: PLC0415
    from ofo_app import strategy_store  # noqa: PLC0415
    from sqlalchemy.exc import OperationalError  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _arm(app_db_url, sid)

    async def broken(*_a, **_k):
        raise OperationalError("SELECT", {}, Exception("connection lost"))
    monkeypatch.setattr(strategy_store, "kinds_of", broken)
    status, out = await _watch(sid)
    assert status == 503 and "lines" not in out, out  # noqa: PLR2004 - Failure.UPSTREAM_BUSY
    assert out["what_happened"] == render("user_input_request_not_available").what_happened


# ---- REQ-165 AC-6: the plan lines are the background worker's stored check -------------------------------------------

NOT_CHECKED = "Not checked yet."
FIRED_AT = datetime.datetime(2026, 11, 2, 9, 45, tzinfo=datetime.UTC)


async def _record(engine, sid: int, rule: str = "T-06") -> None:
    async with engine.begin() as conn:
        await playbook_store.open_suggestion(
            conn, "owner", sid, rule, shown_at=FIRED_AT, trigger_id="T-06", stage="Middle", value=Decimal("61.0000"),
            threshold=Decimal("50.0000"), cmp="ge", label="Loss as % of max loss", unit="%")


async def _watch_as(sid: int, entry: tuple[str, str] | tuple[str, str, str] | None = None, result: str = "worker",
                    age: datetime.timedelta = datetime.timedelta()) -> tuple[int, dict]:
    """The single route with the batch route's row checked against it. ``entry``: the worker's monitoring answer as
    (status, reason[, why]), None = watching. ``result``: "worker" or "none" (the worker has none of these inputs)."""
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    _reset_engine()
    app = stand_in_worker(create_app(), age=age)
    if entry is not None:
        async def monitoring():
            async def read(ids, _now):
                return {i: monitoring_state.Entry(i, entry[0], entry[1], "".join(entry[2:]), None) for i in ids}
            return read
        app.dependency_overrides[get_reader] = monitoring
    if result == "none":
        async def results():
            async def read(_sid, _now, _fingerprint):
                return None
            return read
        app.dependency_overrides[check_route.get_result_reader] = results
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/plan-watch")
        many = await ac.get(f"/api/plan-watch?strategy_ids={sid}")
    await app_db.close_db()
    assert many.status_code == OK, many.text
    row = many.json()["items"][0]["watch"]
    assert [(x["key"], x["state"]) for x in row["lines"]] == [(x["key"], x["state"]) for x in r.json()["lines"]]
    assert (row["monitoring"], row["not_checked_text"]) == (r.json()["monitoring"], r.json()["not_checked_text"])
    return r.status_code, r.json()


def _plan(out: dict) -> list[dict]:
    return [x for x in out["lines"] if x["section"] == "plan"]


def _no_rule_values(out: dict) -> None:
    """At most open records (fired, in their own words): no level and no figure of any check. (The file's tests share
    one seeded strategy, so an earlier test's record may still be open.)"""
    assert all((x["state"], x["fires_at"], x["now"]) == ("fired", None, None) for x in _plan(out)), out
    assert (out["as_of"], out["as_of_text"]) == (None, None)


def _only_the_open_alert(out: dict) -> None:
    line, = _plan(out)
    assert (line["key"], line["state"], line["fires_at"], line["now"]) == ("T-06", "fired", None, None), line
    assert "Loss" in line["label"] or "loss" in line["label"], line
    assert (out["as_of"], out["as_of_text"]) == (None, None)


@pytest.mark.parametrize("reason", ["workers_down", "no_bus", "state_unreadable"])
async def test_a_worker_down_or_unreadable_gives_no_rule_value_and_keeps_the_open_alert(app_db_url, monkeypatch,  # noqa: F811
                                                                                       reason):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _record(app_db_url, sid)
    status, out = await _watch_as(sid, ("paused", reason))
    assert status == OK, out
    _only_the_open_alert(out)
    assert out["monitoring"]["badge_text"] == "Monitoring paused" and out["monitoring"]["reason"] == reason
    assert out["not_checked_text"] is None


@pytest.mark.parametrize(("entry", "result"), [(None, "none"), (("paused", "not_listed"), "worker")])
async def test_no_check_of_these_inputs_says_not_checked(app_db_url, monkeypatch, entry, result):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _record(app_db_url, sid)
    status, out = await _watch_as(sid, entry, result)
    assert status == OK, out
    _only_the_open_alert(out)
    assert out["not_checked_text"] == NOT_CHECKED


async def test_an_old_check_is_not_current_while_the_worker_says_it_is_watching(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    status, out = await _watch_as(sid, age=datetime.timedelta(seconds=301))
    assert status == OK and out["not_checked_text"] == NOT_CHECKED, out
    _no_rule_values(out)


async def test_market_closed_shows_the_last_check_with_its_time_and_nothing_reads_watching(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _record(app_db_url, sid)
    _status, live = await _watch_as(sid)
    status, closed = await _watch_as(sid, ("paused", "market_closed"))
    assert status == OK, closed
    assert closed["monitoring"]["reason_text"] == "The market is closed."
    assert (closed["as_of"], closed["as_of_text"]) == (live["as_of"], live["as_of_text"]) and live["as_of"]
    before = {x["key"]: x for x in _plan(live)}
    after = {x["key"]: x for x in _plan(closed)}
    assert set(after) == set(before) and {x["state"] for x in before.values()} >= {"watching", "fired"}
    for key, line in after.items():
        assert (line["fires_at"], line["now"]) == (before[key]["fires_at"], before[key]["now"])
        assert line["state"] == ("paused" if before[key]["state"] == "watching" else before[key]["state"]), line
    assert after["T-06"]["state"] == "fired"


#: one time for the route's clock and the monitor's report in the tests that write a real report
REPORT_NOW = datetime.datetime(2026, 11, 27, 5, 0, tzinfo=datetime.UTC)
OTHER_SID = 987654


async def _publish_report(client, app_engine, sid: int, report: str,
                          now: datetime.datetime) -> None:
    """The paper monitor's own report, written by its own publisher (or not at all, or garbage)."""
    publisher = monitoring_state.ExitsPublisher(client)
    async with app_engine.connect() as conn:
        stops = [r.trigger.id for r in await paper_trigger_store.list_for(conn, sid) if r.cancelled_at is None]
    runs = {i: monitoring_state.Armed(sid, monitoring_state.INDEX_EXIT, "") for i in stops}  # judged, could run
    if report == "judged":
        await publisher.publish([sid], {}, now, armed=runs)
    elif report == "not_run":
        await publisher.publish([sid], {sid: monitoring_state.INDEX_NOT_LIVE}, now)
    elif report == "stale":
        await publisher.publish([sid], {}, now - datetime.timedelta(seconds=300), armed=runs)
    elif report == "another_trade":
        await publisher.publish([OTHER_SID], {}, now, armed={
            max(stops) + 1000: monitoring_state.Armed(OTHER_SID, monitoring_state.INDEX_EXIT, "")})
    elif report == "unreadable":
        await client.hset(monitoring_state.exit_slots_key(), "m", "not json")


@pytest.mark.parametrize("report", ["judged", "none", "not_run", "stale", "another_trade", "unreadable"])
@pytest.mark.parametrize("trade", ["worker_down", "no_plan"])
async def test_an_armed_line_reads_watching_only_on_the_monitors_own_report(
        app_db_url, monkeypatch, redis_url, trade, report):  # noqa: F811
    """The API's monitor judges the Stops-panel exits, not the worker: whatever the worker's state (down) and with no
    plan (no monitoring read at all), an armed line reads "watching" only when the monitor's report says so."""
    from ofo_app import feed_bus  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415
    from ofo_app.routes import plan_watch as route  # noqa: PLC0415

    plan = trade == "worker_down"
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01" if plan else "ADJ-43", plan=plan)
    await _arm(app_db_url, sid)
    monkeypatch.setenv("FEED_MODE", "bus")
    monkeypatch.setenv("REDIS_URL", redis_url)
    client = feed_bus.new_client(redis_url)
    await client.flushdb()
    await _publish_report(client, app_db_url, sid, report, REPORT_NOW)
    await client.aclose()
    _reset_engine()
    app = stand_in_worker(create_app())
    app.dependency_overrides.pop(route.get_exit_reader)  # the real reader of the report

    async def clock():
        async def now(_db):
            return REPORT_NOW
        return now

    async def monitoring():
        async def read(ids, _now):
            return {i: monitoring_state.Entry(i, "paused", monitoring_state.WORKERS_DOWN, "", None) for i in ids}
        return read
    app.dependency_overrides[check_route.get_check_clock] = clock
    app.dependency_overrides[get_reader] = monitoring
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        single = (await ac.get(f"/api/strategies/{sid}/plan-watch")).json()
        row = (await ac.get(f"/api/plan-watch?strategy_ids={sid}")).json()["items"][0]["watch"]
    await app_db.close_db()
    for out in (single, row):
        armed = _armed_only(out)
        states = {x["state"] for x in armed}  # a leg an earlier test exited has no price: "not_computable"
        # a report that cannot be read was "paused": what the monitor claims is then not known (ADR-340)
        said = {"judged": "watching", "unreadable": "price_unseen"}.get(report, "paused")
        assert said in states and states <= {said, "not_computable"}, armed


async def test_an_old_check_is_dropped_while_the_worker_is_active_and_only_the_exits_are_paused(
        app_db_url, monkeypatch, redis_url):  # noqa: F811
    """The exit report turns an ACTIVE entry paused; the worker itself is still watching, so the age rule applies."""
    from ofo_app import feed_bus  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    client = feed_bus.new_client(redis_url)
    await client.flushdb()

    async def monitoring():
        async def read(ids, now):
            await _publish_report(client, app_db_url, sid, "not_run", now)
            active = {i: monitoring_state.Entry(i, monitoring_state.ACTIVE, "", "", None) for i in ids}
            return await monitoring_state._with_index_exits(client, active, now)
        return read
    _reset_engine()
    app = stand_in_worker(create_app(), age=datetime.timedelta(seconds=301))
    app.dependency_overrides[get_reader] = monitoring
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        watch = (await ac.get(f"/api/strategies/{sid}/plan-watch")).json()
        checked = (await ac.get(f"/api/strategies/{sid}/adjustment-check")).json()
    await app_db.close_db()
    await client.aclose()
    for out in (watch, checked):
        assert out["monitoring"]["reason"] == "stale" and out["not_checked_text"] == NOT_CHECKED, out
        assert out["as_of"] is None, out


async def test_in_bus_mode_the_route_computes_no_check_and_reads_no_price_without_an_armed_trigger(
        app_db_url, monkeypatch, redis_url):  # noqa: F811
    from ofo_app import adjustment_check as check  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415
    from ofo_app.routes import adjustment as approaches  # noqa: PLC0415
    from ofo_app.routes import plan_watch as route  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")  # no trigger is armed on it

    def never(*_a, **_k):
        raise AssertionError("plan watch computed a check or read a price")
    for name in ("state_of", "evaluate_stored", "evaluate_and_remember"):
        monkeypatch.setattr(check, name, never)
    monkeypatch.setattr(check_route, "run_check", never)
    monkeypatch.setattr(route, "run_check", never)
    monkeypatch.setenv("FEED_MODE", "bus")
    monkeypatch.setenv("REDIS_URL", redis_url)
    _reset_engine()
    app = create_app()

    async def refuse():
        return never
    for dependency in (approaches.get_market_reader, approaches.get_rest_spot_reader, approaches.get_approach_margin):
        app.dependency_overrides[dependency] = refuse
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/plan-watch")
    await app_db.close_db()
    assert r.status_code == OK, r.text


@pytest.mark.parametrize(("mode", "reason"), [(None, "no_bus"), ("bus", "workers_down")])
async def test_each_feed_mode_with_no_worker_says_so_and_never_not_checked_yet(app_db_url, monkeypatch, redis_url,  # noqa: F811
                                                                              mode, reason):
    """The real app, real monitoring and result readers. In-process (no worker runs there) the route makes its own check
    and shows its levels, nothing watching; in bus mode a down worker leaves no computed value."""
    import redis.asyncio as aioredis  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415

    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    if mode is None:
        monkeypatch.delenv("FEED_MODE", raising=False)
    else:
        monkeypatch.setenv("FEED_MODE", mode)
    monkeypatch.setenv("REDIS_URL", redis_url)
    bus = aioredis.from_url(redis_url, decode_responses=True)
    await bus.flushdb()
    await bus.aclose()
    _reset_engine()
    async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://t") as ac:
        r = await ac.get(f"/api/strategies/{sid}/plan-watch")
    await app_db.close_db()
    out = r.json()
    assert r.status_code == OK, out
    assert out["monitoring"]["reason"] == reason and out["not_checked_text"] is None and NOT_CHECKED not in r.text
    if mode is None:
        target = next(x for x in _plan(out) if x["key"] == "T-07")
        # "fired" when an earlier test of this file left its legs past the target; the level is the plan's either way
        assert target["fires_at"] == "2609.75" and target["state"] in ("paused", "fired"), target
        assert "watching" not in {x["state"] for x in out["lines"]}
    else:
        _no_rule_values(out)


async def test_a_dated_time_exit_is_not_said_to_be_another_days_on_its_own_day(app_db_url, monkeypatch):  # noqa: F811
    """Issue 1033: the stored check is Friday's, the screen is read on Monday, the exit's own day. "Not today" is judged
    on the day of the reading, never on the day of the stored check."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    _status, first = await _watch_as(sid)
    checked = datetime.datetime.fromisoformat(first["as_of"]).astimezone(IST).date()
    day = checked + datetime.timedelta(days=5)  # Wednesday 28 Oct -> Monday 2 Nov
    async with app_db_url.begin() as conn:
        system = await playbook_store.active_for(conn, "owner", "ic")
        rules = [r for r in system.body["rules"] if r["id"] != "T-10b"] + [{"id": "T-10b", "any_of": ["T-10b"]}]
        guards = {**system.body.get("guards", {}), "time_exit": {"at": "15:15", "on": day.isoformat()}}
        await playbook_store.accept_plan(conn, "owner", sid, system.id, body={**system.body, "rules": rules,
                                                                             "guards": guards})
    said = f"It runs on {day:%d %b %Y}, not today."
    _status, out = await _watch_as(sid)  # the control: read on the check's own day, it is another day's exit
    assert any(said in str(x["reason"]) for x in _plan(out)), _plan(out)
    closed = ("paused", "market_closed")
    _status, out = await _watch_as(sid, closed, age=datetime.timedelta(days=4))  # still before its day
    assert any(said in str(x["reason"]) for x in _plan(out)), _plan(out)
    _status, out = await _watch_as(sid, closed, age=datetime.timedelta(days=5))  # its own day
    assert out["as_of"] is not None and _plan(out), out
    assert not any("not today" in str(x["reason"]) for x in _plan(out)), [x for x in _plan(out) if x["key"] == "T-10b"]
    assert not any(x["state"] == "watching" for x in _plan(out)), out
