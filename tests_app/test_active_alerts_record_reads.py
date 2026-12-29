"""#1018: the Active alerts list reads the real trades' stop records in one statement, not one per trade (real DB).

Scope: alerts that are not stop alerts. A real "stop reached" alert still reads its trade's stops and open legs one
trade at a time (``routes.alerts._leg_scope``)."""
from __future__ import annotations

import datetime
from decimal import Decimal

import test_adjustment_check as check_test
from ofo_app import actionable_alerts as aa
from ofo_app import held_entry_store, real_action_store
from sqlalchemy import event
from sqlalchemy.engine import Engine
from test_adjustment_opportunities import _call
from test_alert_label_reads import FIRED, _trade
from test_execution_plan_store import LOT

app_db_url = check_test.app_db_url
OK = 200
STOPPED = datetime.datetime(2026, 10, 9, 5, 40, tzinfo=datetime.UTC)


async def _alerted(engine, sort: str) -> int:
    """One real trade of the sort with one open alert and one stored "stop reached" record."""
    sid = await _trade(engine, "paper" if sort == "held" else sort)
    async with engine.begin() as conn:
        if sort == "held":  # typed in as "held at my broker" (ADR-292): paper orders plus the held row, a real position
            await held_entry_store.record(conn, sid, FIRED, None)
        assert await aa.raise_actionable(conn, "owner", sid, "T-06", "plan_loss_stop", at=FIRED,
                                         value=Decimal("15.5750"), threshold=Decimal("15.4000")) is not None
        await real_action_store.record(conn, user_ref="owner", strategy_id=sid, action="stop_fired",
                                       legs=(real_action_store.Leg(1, "BUY", LOT, Decimal("7.00")),),
                                       stored_at=STOPPED, trigger_id=sid)
    return sid


async def _active_statements() -> tuple[int, list[dict]]:
    seen: list[str] = []

    def count(conn, cursor, statement, *rest):
        seen.append(statement)

    event.listen(Engine, "before_cursor_execute", count)
    try:
        status, body = await _call("GET", "/api/alerts/active")
    finally:
        event.remove(Engine, "before_cursor_execute", count)
    assert status == OK, body
    return len(seen), body["alerts"]


async def test_active_statements_do_not_grow_with_the_number_of_real_trades(app_db_url):
    sids = [await _alerted(app_db_url, sort) for sort in ("held", "filled")]
    few, rows = await _active_statements()
    assert {r["position_kind"] for r in rows} == {"real"}
    sids += [await _alerted(app_db_url, sort) for sort in ("held", "filled") * 4]
    many, rows = await _active_statements()
    assert many == few
    assert sorted(r["strategy_id"] for r in rows) == sorted(sids)


async def test_the_one_read_answers_what_reading_each_trade_answered(app_db_url):
    """``reached_many`` against ``load``, trade by trade: two stops on one trade, a newer record that is not a stop,
    a trade with no record and an id that does not exist."""
    two, none = await _alerted(app_db_url, "held"), await _trade(app_db_url, "paper")
    async with app_db_url.begin() as conn:
        for action, trigger in (("stop_fired", two + 1000), ("exit", None)):
            await real_action_store.record(conn, user_ref="owner", strategy_id=two, action=action,
                                           legs=(real_action_store.Leg(1, "BUY", LOT, Decimal("9.00")),),
                                           stored_at=STOPPED, trigger_id=trigger)
    asked = [two, two, none, two + 5000]
    async with app_db_url.connect() as conn:
        one_by_one = {r.trigger_id: r for sid in sorted(set(asked)) for r in await real_action_store.load(conn, sid)
                      if r.action == "stop_fired" and r.trigger_id is not None}
        assert await real_action_store.reached_many(conn, asked) == one_by_one
        assert set(one_by_one) == {two, two + 1000}
        assert await real_action_store.reached_many(conn, []) == {}
