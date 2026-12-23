"""PostgreSQL store of the paper stop triggers and their alerts (GC-TP step 7a; ADR-207 (5); REQ-109 AC-8). Schema:
migration 0029.

- add / cancel / list_for: one strategy's triggers; the route checks the strategy's owner first (strategy_store.load).
- armed: every armed trigger of every user (fired_at and cancelled_at NULL) with its strategy's user, name and
  underlying, in ONE query whatever the count (finding F-3); and orders_of: the paper orders of those strategies, in
  ONE query.
- claim_fire: ``UPDATE ... SET fired_at = clock_timestamp() WHERE id = :id AND fired_at IS NULL AND cancelled_at IS
  NULL RETURNING id``; True only for the one caller that fires (two ticks, two monitors, a restart: one winner). The
  database guard (0029) also refuses any later change of fired_at.
- add_alert / alerts / mark_all_read: the alert rows. One alert per trigger (a unique index).
Insert and update only; nothing is deleted. The caller commits.
"""
from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ofo.tracking.stops import Trigger
from sqlalchemy import text

from ofo_app import paper_store

_TRIGGER_COLUMNS = "t.id, t.strategy_id, t.kind, t.direction, t.level, t.contract_id, t.underlying"
_ADD = text("INSERT INTO public.paper_triggers (strategy_id, kind, contract_id, underlying, direction, level) "
            "VALUES (:strategy_id, :kind, :contract_id, :underlying, :direction, :level) RETURNING id")
_FOR = text(f"SELECT {_TRIGGER_COLUMNS}, t.created_at, t.fired_at, t.cancelled_at "  # noqa: S608 constant columns
            "FROM public.paper_triggers AS t WHERE t.strategy_id = :sid ORDER BY t.id")
#: ``{scope}`` = ``scenario_mode.scope_clause("s")`` (IC e2e decision 4): the live monitor never arms a scenario
#: strategy's stop, a scenario process never arms a real one.
_ARMED_SQL = (f"SELECT {_TRIGGER_COLUMNS}, s.user_ref, s.name, s.underlying AS strategy_underlying "  # noqa: S608
              "FROM public.paper_triggers AS t JOIN public.strategies AS s ON s.id = t.strategy_id "
              "WHERE t.fired_at IS NULL AND t.cancelled_at IS NULL AND s.deleted_at IS NULL AND {scope} ORDER BY t.id")
#: ADR-330 (70), ADR-331 (proposed): the reached stops to be set again, read from what is already stored (no column of
#: its own). ``f`` = the fired stop whose alert is unanswered or answered continue; ``t`` = that stop and the ones the
#: same fire disarmed (``_USED``: cancelled within seconds of it). The wait ends when: the user answered exit on any
#: reached stop of the strategy since; the leg (for an index exit, every leg) is closed; or a stop of the same kind, leg
#: and direction was saved after the fire, unless it is only another of this fire's own levels set again. ``since`` is
#: the record's time, the monitor's own clock.
_USED = "(t.id = f.id OR t.cancelled_at BETWEEN f.fired_at AND f.fired_at + INTERVAL '5 seconds')"
_SAME = ("{n}.strategy_id = t.strategy_id AND {n}.kind = t.kind AND {n}.direction = t.direction "
         "AND {n}.contract_id IS NOT DISTINCT FROM t.contract_id")
_WAITING_SQL = (
    f"SELECT DISTINCT {_TRIGGER_COLUMNS}, s.user_ref, s.name, s.underlying AS strategy_underlying, "  # noqa: S608
    "r.stored_at AS since, COALESCE(g.answer = 'continue', FALSE) AS continued "
    "FROM public.paper_triggers AS f "
    "JOIN public.real_action_records AS r ON r.trigger_id = f.id AND r.action = 'stop_fired' "
    "JOIN public.adjustment_suggestions AS g ON g.strategy_id = f.strategy_id "
    "AND g.kind = 'real_stop_fired' AND g.rule_id = 'stop.' || f.id "
    f"JOIN public.paper_triggers AS t ON t.strategy_id = f.strategy_id AND {_USED} "
    "JOIN public.strategies AS s ON s.id = f.strategy_id "
    "WHERE f.fired_at IS NOT NULL AND (g.answer IS NULL OR g.answer = 'continue') AND s.deleted_at IS NULL "
    "AND NOT EXISTS (SELECT 1 FROM public.adjustment_suggestions AS x WHERE x.strategy_id = f.strategy_id "
    "AND x.kind = 'real_stop_fired' AND x.answer = 'exit' AND x.answered_at >= r.stored_at) "
    "AND EXISTS (SELECT 1 FROM public.paper_orders AS o WHERE o.strategy_id = f.strategy_id "
    "AND (t.contract_id IS NULL OR o.contract_id = t.contract_id) GROUP BY o.contract_id "
    "HAVING SUM(CASE o.side WHEN 'BUY' THEN o.quantity ELSE -o.quantity END) <> 0) "
    "AND NOT EXISTS (SELECT 1 FROM public.paper_triggers AS n WHERE " + _SAME.format(n="n") + " "
    "AND n.created_at > f.fired_at AND (n.level = t.level OR NOT EXISTS (SELECT 1 FROM public.paper_triggers AS u "
    "WHERE " + _SAME.format(n="u") + " AND u.level = n.level AND u.id < n.id "
    "AND (u.id = f.id OR u.cancelled_at BETWEEN f.fired_at AND f.fired_at + INTERVAL '5 seconds')))) "
    "AND {scope} ORDER BY t.id")


def _armed() -> tuple[Any, dict]:
    from ofo_app.scenario_mode import scope_clause  # noqa: PLC0415 - the one isolation helper
    clause, params = scope_clause("s")
    return text(_ARMED_SQL.format(scope=clause)), params


#: every contract with a non-zero net paper quantity in a live strategy of this process's scope, with the strategy's
#: underlying: the legs the standing hold keeps on the feed (finding a-requests-release-parks-a-shared-subscription).
_OPEN_LEGS_SQL = ("SELECT o.contract_id, s.underlying AS strategy_underlying FROM public.paper_orders AS o "
                  "JOIN public.strategies AS s ON s.id = o.strategy_id WHERE s.deleted_at IS NULL AND {scope} "
                  "GROUP BY o.strategy_id, o.contract_id, s.underlying "
                  "HAVING SUM(CASE o.side WHEN 'BUY' THEN o.quantity ELSE -o.quantity END) <> 0")
_ORDERS_OF = text("SELECT id, strategy_id, contract_id, side, quantity, price, kind, placed_at, created_at, reason, "
                  "trigger_id FROM public.paper_orders WHERE strategy_id = ANY(:ids) ORDER BY strategy_id, id")
_CLAIM = text("UPDATE public.paper_triggers SET fired_at = clock_timestamp() "
              "WHERE id = :id AND fired_at IS NULL AND cancelled_at IS NULL RETURNING id")
_CANCEL = text("UPDATE public.paper_triggers SET cancelled_at = clock_timestamp() "
               "WHERE strategy_id = :sid AND (CAST(:id AS BIGINT) IS NULL OR id = :id) "
               "AND fired_at IS NULL AND cancelled_at IS NULL RETURNING id")
_ALERT = text("INSERT INTO public.paper_alerts (strategy_id, trigger_id, title, body) "
              "VALUES (:sid, :tid, :title, :body) RETURNING id")
#: D-29: the alert readers and the mark-read write see this process's own strategies only (``{scope}`` =
#: ``scenario_mode.scope_clause("s")``): a live process never lists, counts or marks a scenario strategy's alert, and a
#: scenario process only its own scenario's.
_ALERTS_SQL = ("SELECT a.id, a.strategy_id, a.trigger_id, a.created_at, a.title, a.body, a.read_at, s.name "
               "FROM public.paper_alerts AS a JOIN public.strategies AS s ON s.id = a.strategy_id "
               "WHERE s.user_ref = :user_ref AND s.deleted_at IS NULL AND {scope} ORDER BY a.id DESC LIMIT :limit")
_UNREAD_SQL = ("SELECT count(*) FROM public.paper_alerts AS a JOIN public.strategies AS s ON s.id = a.strategy_id "
               "WHERE s.user_ref = :user_ref AND s.deleted_at IS NULL AND a.read_at IS NULL AND {scope}")
_READ_ALL_SQL = ("UPDATE public.paper_alerts AS a SET read_at = clock_timestamp() FROM public.strategies AS s "
                 "WHERE s.id = a.strategy_id AND s.user_ref = :user_ref AND a.read_at IS NULL AND {scope}")


def _scoped(sql: str) -> tuple[Any, dict]:
    from ofo_app.scenario_mode import scope_clause  # noqa: PLC0415 - the one isolation helper
    clause, params = scope_clause("s")
    return text(sql.format(scope=clause)), params


@dataclass(frozen=True)
class ArmedTrigger:
    trigger: Trigger
    user_ref: str
    name: str | None
    underlying: str  # the strategy's


@dataclass(frozen=True)
class TriggerRow:
    trigger: Trigger
    created_at: datetime.datetime
    fired_at: datetime.datetime | None
    cancelled_at: datetime.datetime | None


@dataclass(frozen=True)
class AlertRow:
    id: int
    strategy_id: int
    trigger_id: int
    created_at: datetime.datetime
    title: str
    body: str
    read_at: datetime.datetime | None
    strategy_name: str | None = None  # GC-TP step 4a: the strategy's saved name (shown through strategy_name_shown)


def _trigger(r: Any) -> Trigger:
    return Trigger(int(r.id), int(r.strategy_id), r.kind, r.direction, Decimal(r.level),
                   None if r.contract_id is None else int(r.contract_id), r.underlying)


@dataclass(frozen=True)
class NewTrigger:
    kind: str
    direction: str
    level: Decimal
    contract_id: int | None = None  # leg_stop
    underlying: str | None = None  # conditional_exit


async def add(conn: Any, strategy_id: int, new: NewTrigger) -> int:
    row = (await conn.execute(_ADD, {"strategy_id": strategy_id, "kind": new.kind, "contract_id": new.contract_id,
                                     "underlying": new.underlying, "direction": new.direction,
                                     "level": new.level})).one()
    return int(row.id)


async def cancel(conn: Any, strategy_id: int, trigger_id: int | None = None) -> list[int]:
    """Cancels one armed trigger of the strategy (or every armed one when ``trigger_id`` is None); the ids cancelled."""
    return [int(r.id) for r in (await conn.execute(_CANCEL, {"sid": strategy_id, "id": trigger_id})).all()]


@dataclass(frozen=True)
class WaitingTrigger:
    armed: ArmedTrigger
    since: datetime.datetime  # when it was reached
    continued: bool  # the user answered "continue": only the price is waited for


async def waiting(conn: Any) -> list[WaitingTrigger]:
    listing, scope = _scoped(_WAITING_SQL)
    return [WaitingTrigger(ArmedTrigger(_trigger(r), r.user_ref, r.name, r.strategy_underlying), r.since,
                           bool(r.continued))
            for r in (await conn.execute(listing, scope)).all()]


async def list_for(conn: Any, strategy_id: int) -> list[TriggerRow]:
    return [TriggerRow(_trigger(r), r.created_at, r.fired_at, r.cancelled_at)
            for r in (await conn.execute(_FOR, {"sid": strategy_id})).all()]


async def armed(conn: Any) -> list[ArmedTrigger]:
    return [ArmedTrigger(_trigger(r), r.user_ref, r.name, r.strategy_underlying)
            for r in (await conn.execute(*_armed())).all()]


async def open_legs(conn: Any) -> list[tuple[int, str]]:
    """(contract_id, underlying) of every open paper leg of every live strategy, in ONE query whatever the count."""
    from ofo_app.scenario_mode import scope_clause  # noqa: PLC0415 - the one isolation helper
    clause, params = scope_clause("s")
    rows = (await conn.execute(text(_OPEN_LEGS_SQL.format(scope=clause)), params)).all()
    return [(int(r.contract_id), r.strategy_underlying) for r in rows]


async def orders_of(conn: Any, strategy_ids: Sequence[int]) -> dict[int, list[paper_store.StoredOrder]]:
    out: dict[int, list[paper_store.StoredOrder]] = {sid: [] for sid in strategy_ids}
    if not strategy_ids:
        return out
    for r in (await conn.execute(_ORDERS_OF, {"ids": list(strategy_ids)})).all():
        order = paper_store.NewOrder(int(r.contract_id), r.side, int(r.quantity), r.price, r.kind, r.placed_at,
                                     r.reason, None if r.trigger_id is None else int(r.trigger_id))
        out[int(r.strategy_id)].append(paper_store.StoredOrder(int(r.id), int(r.strategy_id), order, r.created_at))
    return out


async def claim_fire(conn: Any, trigger_id: int) -> bool:
    return (await conn.execute(_CLAIM, {"id": trigger_id})).first() is not None


async def add_alert(conn: Any, strategy_id: int, trigger_id: int, title: str, body: str) -> int:
    row = (await conn.execute(_ALERT, {"sid": strategy_id, "tid": trigger_id, "title": title, "body": body})).one()
    return int(row.id)


async def alerts(conn: Any, user_ref: str, limit: int = 100) -> tuple[list[AlertRow], int]:
    """The user's newest alerts first (at most ``limit``) and the user's unread count."""
    listing, scope = _scoped(_ALERTS_SQL)
    counting, _ = _scoped(_UNREAD_SQL)
    rows = [AlertRow(int(r.id), int(r.strategy_id), int(r.trigger_id), r.created_at, r.title, r.body, r.read_at,
                     r.name)
            for r in (await conn.execute(listing, {"user_ref": user_ref, "limit": limit, **scope})).all()]
    unread = int((await conn.execute(counting, {"user_ref": user_ref, **scope})).scalar_one())
    return rows, unread


async def mark_all_read(conn: Any, user_ref: str) -> int:
    marking, scope = _scoped(_READ_ALL_SQL)
    return (await conn.execute(marking, {"user_ref": user_ref, **scope})).rowcount
