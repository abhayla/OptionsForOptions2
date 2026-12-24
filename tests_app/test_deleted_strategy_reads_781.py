"""#781: a soft-deleted strategy (``strategies.deleted_at``) is read and written by nothing but the named exceptions.

Spec basis: ADR-293 (3) "Nothing of a deleted strategy stays visible or counted", Undo brings all of it back; REQ-070
AC-6; Q224 / ADR-016..019 (an unresolved mismatch keeps blocking); IC e2e decision 4 (the live / scenario line).
"""
from __future__ import annotations

import importlib
import pkgutil
import re
from decimal import Decimal as D

import ofo_app
import pytest
import test_adjustment_check as check_test
from ofo_app import actionable_alerts as aa
from ofo_app import paper_trigger_store as pts
from ofo_app import plan_watch_prefetch as pf
from ofo_app import playbook_store as pb
from ofo_app import strategy_store
from sqlalchemy import text
from sqlalchemy.sql.elements import TextClause
from test_adjustment_check import _seeded
from test_adjustment_opportunities import _call
from test_alert_routes import FIRED

app_db_url = check_test.app_db_url
OK, CONFLICT, NOT_FOUND = 200, 409, 404
HIDE = text("UPDATE public.strategies SET deleted_at = now() WHERE id = :i")
SHOW = text("UPDATE public.strategies SET deleted_at = NULL WHERE id = :i")
READS_A_STRATEGY = re.compile(r"\b(?:FROM|JOIN|UPDATE)\s+public\.strategies\b")

#: Statements that must see a deleted strategy, or run only on an id an earlier filtered read or lock already checked.
#: A new statement that reads ``public.strategies`` filters ``deleted_at IS NULL`` or is added here with its reason.
SEES_DELETED = {
    # must see it
    "strategy_store._SELECT_HIDDEN": "Undo reads the deleted row",
    "strategy_store._CLEAR_DELETED": "Undo writes the deleted row",
    "reconciliation_store._SHARED": "Q224: a deleted holder's unresolved mismatch keeps blocking (ADR-016..019)",
    "scenario_guard._MARKER": "undelete across the live / scenario line must still be refused",
    "scenario_guard._BY_SUGGESTION": "the same line guard, by record id; excluding would let a request through",
    "routes.execution_return._OTHER_STRATEGIES": "units other strategies hold: dropping one would loosen the gate",
    "actionable_alerts._TRADE_STATUS": "excluding answers 'not closed', which loosens; the writes refuse a deleted one",
    "order_outcome._OWNS": "a repeat of a placed order's key must still reach its first answer (ADR-017)",
    # after the strategy's row lock or an owned load in the same transaction
    "order_book_store._REVISION": "after lock_strategy",
    "paper_store._CLOSE": "after lock_strategy",
    "paper_store._STATUS": "after lock_strategy",
    "strategy_store._RENAME": "after _locked",
    "strategy_store._UPDATE": "after _locked",
    "strategy_store._CAN_DELETE": "after _locked, or an owned load",
    "strategy_store._DELETABLE": "after _locked",
    "strategy_store._HELD": "after _locked, or an owned load",
    "strategy_store._HAS_ORDER": "after an owned load",
    "strategy_store._KINDS": "ids come from filtered lists or owned loads; absent reads 'unknown'",
    "strategy_store._CLAIM_TAG": "writes beside the row lock of a send",
    "strategy_store._CLAIM_READ_TAGS": "only the ids _KINDS was asked for",
    # the batched check reader, each the twin of a statement above
    "plan_watch_prefetch.ORIGINAL.marker": "twin of scenario_guard._MARKER",
    "plan_watch_prefetch.ORIGINAL.kinds": "twin of strategy_store._KINDS",
    "plan_watch_prefetch._TABLES.kinds": "twin of strategy_store._KINDS",
    "plan_watch_prefetch._TABLES.strategies": "answers the marker (sees deleted) and ownership (its 'live' column)",
}


def _statements() -> dict[str, str]:
    found = {}
    for info in pkgutil.walk_packages(ofo_app.__path__, "ofo_app."):
        if ".alembic" in info.name:
            continue
        for name, value in vars(importlib.import_module(info.name)).items():
            sql = value.text if isinstance(value, TextClause) else value
            if isinstance(sql, str) and name.startswith("_") and READS_A_STRATEGY.search(sql):
                found[f"{info.name.removeprefix('ofo_app.')}.{name}"] = sql
    del found["plan_watch_prefetch._SUGGESTION_FROM"]  # a FROM fragment: judged as used, in _TABLES below
    found |= {f"plan_watch_prefetch.ORIGINAL.{k}": v for k, v in pf.ORIGINAL.items() if READS_A_STRATEGY.search(v)}
    found |= {f"plan_watch_prefetch._TABLES.{k}": t.tail for k, t in pf._TABLES.items()
              if READS_A_STRATEGY.search(t.tail)}
    return found


def test_every_statement_reading_a_strategy_leaves_a_deleted_one_out_or_says_why():
    unfiltered = {key for key, sql in _statements().items() if "deleted_at IS NULL" not in sql}
    assert unfiltered - set(SEES_DELETED) == set()
    assert set(SEES_DELETED) - unfiltered == set(), "a stale exception"


async def _with_record(app_db_url, monkeypatch):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    async with app_db_url.begin() as conn:
        alert = await aa.raise_actionable(conn, "owner", sid, "T-06", "plan_loss_stop", at=FIRED, value=D("15.5"),
                                          threshold=D("15.4"), trigger_id="T-06", stage=None)
    return sid, alert.id


async def _run(engine, sql, **params):
    async with engine.begin() as conn:
        return await conn.execute(sql, params)


async def _row(engine, alert_id: int):
    result = await _run(engine, text("SELECT outcome, timeline::text FROM public.adjustment_suggestions "
                                     "WHERE id = :i"), i=alert_id)
    return tuple(result.one())


async def test_the_record_readers_answer_nothing_for_a_deleted_strategy_and_undo_brings_them_back(app_db_url,
                                                                                                  monkeypatch):
    sid, alert_id = await _with_record(app_db_url, monkeypatch)
    async with app_db_url.begin() as conn:
        assert [s.id for s in await pb.open_suggestions(conn, "owner", sid)] == [alert_id]  # control
    await _run(app_db_url, HIDE, i=sid)
    async with app_db_url.begin() as conn:
        assert await pb.open_suggestions(conn, "owner", sid) == []
        assert await pb.suggestions(conn, "owner", sid) == []
        assert await pb.placed_links(conn, "owner", sid) == {}
        batched = (await pf.read_all(conn, [sid], "owner")).data  # the plan watch's one-query twin
        assert (batched["open"].get(sid, []), batched["plan"].get(sid, [])) == ([], [])
    await _run(app_db_url, SHOW, i=sid)
    async with app_db_url.begin() as conn:
        assert [s.id for s in await pb.open_suggestions(conn, "owner", sid)] == [alert_id]


@pytest.mark.parametrize("close", [pb.dismiss, pb.act_on])
async def test_a_deleted_strategys_record_cannot_be_answered_and_stays_open_for_undo(app_db_url, monkeypatch, close):
    sid, alert_id = await _with_record(app_db_url, monkeypatch)
    before = await _row(app_db_url, alert_id)
    await _run(app_db_url, HIDE, i=sid)
    async with app_db_url.begin() as conn:
        with pytest.raises(strategy_store.StrategyStoreError) as refused:
            await close(conn, "owner", alert_id)
    assert refused.value.code == pb.SUGGESTION_NOT_FOUND
    assert await _row(app_db_url, alert_id) == before


@pytest.mark.parametrize("answer", ["dismiss", "acted-on"])
async def test_the_inbox_answer_routes_say_not_found_for_a_deleted_strategy(app_db_url, monkeypatch, answer):
    sid, alert_id = await _with_record(app_db_url, monkeypatch)
    before = await _row(app_db_url, alert_id)
    await _run(app_db_url, HIDE, i=sid)
    status, body = await _call("POST", f"/api/adjustment-opportunities/{alert_id}/{answer}", {})
    assert status == NOT_FOUND, (status, body)
    assert await _row(app_db_url, alert_id) == before


async def test_a_dismissed_record_of_a_deleted_strategy_is_neither_read_nor_marked(app_db_url, monkeypatch):
    sid, alert_id = await _with_record(app_db_url, monkeypatch)
    async with app_db_url.begin() as conn:
        await pb.dismiss(conn, "owner", alert_id)
        assert list(await pb.dismissed_holding(conn, "owner", sid)) == ["T-06"]  # control
    before = await _row(app_db_url, alert_id)
    await _run(app_db_url, HIDE, i=sid)
    async with app_db_url.begin() as conn:
        assert await pb.dismissed_holding(conn, "owner", sid) == {}
        await pb.mark_cleared(conn, "owner", alert_id)
    assert await _row(app_db_url, alert_id) == before


async def test_an_order_link_writes_nothing_on_a_deleted_strategys_record(app_db_url, monkeypatch):
    sid, alert_id = await _with_record(app_db_url, monkeypatch)
    before = await _row(app_db_url, alert_id)
    await _run(app_db_url, HIDE, i=sid)
    async with app_db_url.begin() as conn:
        await pb.link_orders(conn, "owner", sid, alert_id, [1], 1)
    assert await _row(app_db_url, alert_id) == before


async def test_popup_facts_and_the_stop_base_backfill_leave_a_deleted_strategy_alone(app_db_url, monkeypatch):
    sid, _ = await _with_record(app_db_url, monkeypatch)
    await _run(app_db_url, text("UPDATE public.strategy_adjustment_plans SET stop_base = NULL "
                                "WHERE strategy_id = :i"), i=sid)
    async with app_db_url.begin() as conn:
        assert sid in (await pb.popup_facts(conn, "owner", [sid]))[0]  # control: it has orders
    await _run(app_db_url, HIDE, i=sid)
    async with app_db_url.begin() as conn:
        assert await pb.popup_facts(conn, "owner", [sid]) == ({}, {})
        assert await pb.backfill_stop_base(conn, sid, {"probe": "1"}) is False
    await _run(app_db_url, SHOW, i=sid)
    async with app_db_url.begin() as conn:
        assert await pb.backfill_stop_base(conn, sid, {"probe": "1"}) is True  # control: it was writable


async def test_mark_all_read_leaves_a_deleted_strategys_alert_unread_for_undo(app_db_url, monkeypatch):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    async with app_db_url.begin() as conn:
        tid = (await conn.execute(text(
            "INSERT INTO public.paper_triggers (strategy_id, kind, underlying, direction, level) "
            "VALUES (:s, 'conditional_exit', 'NIFTY', 'below', 22850.00) RETURNING id"), {"s": sid})).scalar_one()
        await pts.add_alert(conn, sid, int(tid), "a", "b")
    await _run(app_db_url, HIDE, i=sid)
    async with app_db_url.begin() as conn:
        await pts.mark_all_read(conn, "owner")
    await _run(app_db_url, SHOW, i=sid)
    async with app_db_url.begin() as conn:
        assert (await pts.alerts(conn, "owner"))[1] == 1


async def test_undelete_of_a_scenario_strategy_is_still_refused_from_the_other_side(app_db_url, monkeypatch):
    """Why ``scenario_guard._MARKER`` keeps seeing a deleted row: live mode must not restore a scenario strategy."""
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")  # carries the ADJ-02 scenario marker
    await _run(app_db_url, HIDE, i=sid)
    monkeypatch.delenv("OFO_SCENARIO", raising=False)
    from ofo_app import scenario_mode  # noqa: PLC0415
    scenario_mode._loaded.clear()
    status, body = await _call("POST", f"/strategies/{sid}/undelete", {"expected_revision": 1})
    assert status == CONFLICT, (status, body)
