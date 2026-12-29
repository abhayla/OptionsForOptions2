"""GET /api/strategies/{id}/plan-watch (P10, ADR-330 (13), (11)): the live "Plan watch": one line per trigger with
fires at / now / distance / state, in rupees and percent.

Which check is shown depends on the feed mode (``feed_mode``), never on whether a result happens to exist.

BUS: the plan lines are the BACKGROUND WORKER's last stored check (REQ-165 AC-6): the same reading as the adjustment
check (``adjustment_check.worker_check``), never a computed one (ADR-008), so a worker that is down shows no computed
value. The Stops-panel triggers are judged by the API's own monitor (``paper_monitor``), not by the worker: their lines
come from the trigger store, with the index value and leg prices read here for DISPLAY (only when a trigger is armed).

IN-PROCESS (FEED_MODE unset): no worker runs, so the route makes its own check (``adjustment_check.run_check``). Nothing
watches the PLAN lines there: none reads "watching" (they read "paused") and ``monitoring`` says so. An armed line reads
"watching" only while this process's paper monitor says it judges that stop (``paper_monitor.judged_stops``, same 30 s
rule).

Money figures: P&L levels in rupees; an index exit in index points; a leg stop in the option's price per unit (each
line's ``unit`` says which). ``as_of`` is the time of the shown check; None = no check is shown.

Answer states of the plan lines (bus): the worker down or late or unreadable -> ``monitoring`` (the paused sentence)
and NO rule value; no check of these inputs (just saved or restarted, or older than it can be while the worker says it
is watching) -> ``not_checked_text`` and no rule value; a check shown while the worker says it is not watching (market
closed, a price not live) -> the check's figures with its time, ``monitoring`` beside them and no line "watching". In
both modes: no plan (source "none") -> ``no_plan_text``, the armed triggers still listed (ADR-330 (11)); the user's
pause in force -> no rule values (the armed lines are unaffected); a limit or rule that could not be checked ->
"not_computable" with
its reason; a rule true since tracking started -> "not_applicable" (F-71); a rule that needs a side the entry strategy
had and no longer has open -> "not_applicable" with "Not applicable: the call / put side is closed" (ADR-330 (2) (a);
entry or open legs unreadable -> no side judged closed, the rule keeps its state). In EVERY state a fired rule or open
alert record reads "fired" (ADR-309).

Answer states of an armed line (``_armed_state``), one stop at a time: fired -> "fired", whatever else is true. Whether
the stop can act is the monitor's claim ALONE (bus: its exit report; in-process: the running monitor), whatever the
worker says, with or without a plan, during the user's own pause of the adjustment checks. Claimed: "watching" when this
report carries the price the monitor judged that stop by AND this screen has a price of it (a leg stop: its own
contract, expiry included; an index exit: the index). ``now`` and the label's price are the MONITOR's price with its
time (``now_at_text``), never this screen's mark (ADR-340 (3) PROPOSED). Else
"price_unseen" ("Cannot show live price. Your stop may still act.", ADR-340 PROPOSED): the feed not fresh, the market
read cut or not connected, no quote. Claim unreadable (the report cannot be read) -> "price_unseen" too, with no price:
neither off nor watched can be said. Not claimed (not loaded, no reading, crossed and not run, monitor gone or silent)
-> "paused", with no price. A leg no longer open, or whose contract is unreadable -> "not_computable". No price to
show: no ``now`` (never 0, never an old number).
The price reads (market, REST index quote) not
answered within ``price_budget.PRICE_BUDGET_S`` (``watch_of`` wraps the readers) are cancelled and read as "not
connected"; the cut REST read is shielded (only the waiting request is cancelled, the shared read finishes).

Records unreadable, trigger store unreadable -> a refusal, no lines (fail closed); strategy not found or another user's
-> its 404. Writes nothing. Suggest-only (ADR-003): nothing here exits anything.
"""
from __future__ import annotations

import asyncio
import dataclasses
import datetime
import functools
import logging
import time
from collections.abc import Callable, Mapping
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from ofo.adjustment import conditions, side_scope
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import stop_lines as sl
from ofo.charges import ChargeRates
from ofo.engine import adjust_money
from ofo.errors.explanations import EarlierDay, render_explanation
from ofo.money import HUNDREDTH, PAISE
from ofo.strategy.definition import display_contract
from ofo.timeutil import IST
from sqlalchemy.exc import SQLAlchemyError

from ofo_app import adjustment_check as check
from ofo_app import (
    feed_bus,
    feed_mode,
    monitoring_state,
    paper_book,
    paper_trigger_store,
    price_budget,
    step_timing,
    tracked_contracts,
)
from ofo_app.adjustment_readers import Prefetched
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, Money
from ofo_app.db import get_db, release_connection
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.routes.adjustment import (
    ApproachMargin,
    MarketReader,
    RestSpotReader,
    TrackedReader,
    get_approach_margin,
    get_market_reader,
    get_rest_spot_reader,
    get_tracked_reader,
)
from ofo_app.routes.adjustment_check import (
    CheckClock,
    CheckPauseOut,
    CheckRun,
    ResultReader,
    WorkerCheck,
    as_in_process,
    checks_itself,
    get_check_clock,
    get_feed_mode,
    get_result_reader,
    run_check,
    worker_check,
)
from ofo_app.routes.adjustment_preferences import UserPreferences, UserValuesIn
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.monitoring_status import MonitoringOut, get_reader
from ofo_app.routes.outcome import MarketContext, get_market_context, index_spot_of, load_charge_rates
from ofo_app.routes.paper import identity_of
from ofo_app.strategy_refused import StrategyRefused

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
_NOT_AVAILABLE = "user_input_request_not_available"
PERCENT = Decimal(100)
SHOWN_PCT = HUNDREDTH
_PCT_UNIT = "%"

LineKind = Literal["target", "stop", "credit_stop", "rule", "index_exit", "leg_stop"]
LineState = Literal["watching", "fired", "not_applicable", "not_computable", "paused", "price_unseen"]
LineUnit = Literal["pnl_rupees", "index_points", "option_price", "percent", "rule_unit"]


class ExpiryKindMemo(dict):
    """The single route's expiry-kind memo, kept across calls (the batch route's per-request memo, fix A of the API
    memory round 2): (underlying, nearest expiry) -> expiry kind, so ``stored_kind`` stops loading the whole stored
    catalogue on every call. An entry expires after ``ttl`` seconds and the memo holds at most ``limit`` entries (the
    oldest goes first), so it cannot grow with calls; an empty (not known) kind is never stored, as in the batch."""

    def __init__(self, ttl: float = 600.0, limit: int = 64, clock: Callable[[], float] = time.monotonic) -> None:
        super().__init__()
        self._ttl, self._limit, self._clock = ttl, limit, clock

    def get(self, key, default=None):  # type: ignore[override]
        hit = super().get(key)
        if hit is None:
            return default
        kind, until = hit
        if self._clock() >= until:
            self.pop(key, None)
            return default
        return kind

    def setdefault(self, key, kind):  # type: ignore[override]
        if not kind:
            return kind
        current = self.get(key)
        if current is not None:
            return current
        while len(self) >= self._limit:
            self.pop(next(iter(self)))
        self[key] = (kind, self._clock() + self._ttl)
        return kind


#: the one memo of the single plan-watch route (a process-wide read of the stored catalogue's expiry kinds)
SINGLE_EXPIRY_KINDS = ExpiryKindMemo()


@dataclasses.dataclass
class BatchReads:
    """What the batch route read ONCE for all its rows (Lane B3, I-48), keyed by strategy id or contract id, so a row
    never takes another row's entry: ``triggers`` (each row's own stored triggers), ``contracts`` (the stored answer
    of every contract those triggers name, one ``tracked_contracts.resolve``), ``kinds`` (each row's position kind,
    one ``kinds_of``) and ``expiry_kinds`` ((underlying, nearest expiry) -> expiry kind, the memo ``read_tracked``
    takes as ``kinds``; filled by the first row that reads it). A key that is absent is read by the row itself, as the
    single route reads it: the prefetch is never a reason to answer less."""

    triggers: Mapping[int, list[paper_trigger_store.TriggerRow]] = dataclasses.field(default_factory=dict)
    contracts: Mapping[int, tracked_contracts.TrackedContract] = dataclasses.field(default_factory=dict)
    kinds: Mapping[int, str] = dataclasses.field(default_factory=dict)
    expiry_kinds: dict[tuple[str, datetime.date], str] = dataclasses.field(default_factory=dict)
    #: the rows' paper orders and the answers of every contract they and the triggers name (``read_tracked``'s input)
    tracked: Prefetched = dataclasses.field(default_factory=Prefetched)
    #: puts the request's session back as it was (``plan_watch_prefetch.install`` made it answer the check path's
    #: per-row statements from the batch's set-based reads for the request); a no-op when nothing was installed
    restore: Callable[[], None] = lambda: None


async def prefetch(db: Any, strategy_ids: list[int], user_ref: str) -> BatchReads:
    """The batch's shared reads, a FIXED number of queries whatever the number of rows (PC round 2 W-02: one round trip
    costs about 134 ms, 136 statements for nine rows took 18 s): one query per table for all ids
    (``plan_watch_prefetch.read_all``), the rows' paper orders, ONE contract resolve (orders and triggers) and ONE
    kind read. A failed read leaves the rows to read for themselves, as the single route does; the session is rolled
    back first when the failure was a database error."""
    from ofo_app import strategy_store  # noqa: PLC0415 - late: strategy_store reaches the order modules
    reads = BatchReads()
    restore: Callable[[], None] = reads.restore
    try:
        # in the try: a changed statement stops the prefetch, not the batch
        from ofo_app import (  # noqa: PLC0415
            plan_watch_prefetch,
        )
        pre = await plan_watch_prefetch.read_all(db, strategy_ids, user_ref)
        restore = plan_watch_prefetch.install(db, pre)
        mine = [sid for sid in strategy_ids if sid in pre.data["strategies"]]  # another's id reads for itself
        orders = await paper_book.load_owned_many(db, user_ref, mine)  # answered from memory by the installed execute
        triggers = {}
        for sid in mine:  # answered from memory too: no query
            rows = await paper_trigger_store.list_for(db, sid)
            triggers[sid] = [r for r in reversed(rows) if r.cancelled_at is None]
        ids = sorted({r.trigger.contract_id for rows in triggers.values() for r in rows
                      if r.trigger.contract_id is not None}
                     | {o.order.contract_id for rows in orders.values() for o in rows})
        found = {c.contract_id: c for c in await tracked_contracts.resolve(db, ids)} if ids else {}
        with_rows = [sid for sid, rows in triggers.items() if rows]
        kinds = await strategy_store.kinds_of(db, with_rows) if with_rows else {}
    except asyncio.CancelledError:  # the request went away between the install and the return: put the session back
        restore()
        raise
    except Exception as exc:  # noqa: BLE001 - the prefetch is only a saving: any failure, each row reads for itself
        log.warning("plan watch batch: shared reads failed, each row reads for itself: %s", type(exc).__name__)
        restore()
        rollback = getattr(db, "rollback", None)
        if rollback is not None and isinstance(exc, SQLAlchemyError):  # a failed statement leaves the session unusable
            try:
                await rollback()
            except Exception:  # noqa: BLE001 - a broken connection: the rows then refuse one by one, never a whole 500
                log.warning("plan watch batch: rollback after the shared reads failed too")
        return reads
    reads.triggers, reads.contracts, reads.kinds = triggers, found, kinds
    reads.tracked = Prefetched(orders, found)
    reads.restore = restore
    return reads


class WatchLineOut(ApiModel):
    """One trigger. ``fires_at`` / ``now`` / ``distance_rs`` are in the line's ``unit``; ``distance_pct`` is the
    distance as a percent (of the fires-at level for a P&L line, of ``now`` for a price line, percentage points for a
    percent rule). ``now`` and the distances are None (never 0) when the line is paused or not computable."""

    key: Identifier
    kind: LineKind
    section: Literal["plan", "armed"]
    label: CatalogueText
    unit: LineUnit
    fires_at: Money | None
    now: Money | None
    distance_rs: Money | None
    distance_pct: Money | None
    state: LineState
    reason: CatalogueText | None = None
    #: an armed line's ``now`` is the price the monitor judged by: its time (server text)
    now_at_text: CatalogueText | None = None
    #: the label without its price, for a screen that can no longer say the price (its own read failed)
    label_no_price: CatalogueText | None = None


class PlanWatchOut(ApiModel):
    strategy_id: int
    as_of: datetime.datetime | None  # the time of the shown check; None = no check is shown
    as_of_text: CatalogueText | None
    plan_state: Literal["planned", "no_plan", "paused"]
    no_plan_text: CatalogueText | None
    armed_heading: CatalogueText | None
    paused: CheckPauseOut | None = None
    #: REQ-115 AC-6: the worker is not watching this trade now -> its paused badge and reason
    monitoring: MonitoringOut | None = None
    not_checked_text: CatalogueText | None = None  # the worker is alive and has no check of the strategy as it is now
    lines: list[WatchLineOut]


ExitReader = Callable[[datetime.datetime], Any]


async def read_judged(now: datetime.datetime) -> monitoring_state.Claims | None:
    """The seam a test replaces: the stops the monitor claims, each with the price it judged by (None: not known).
    Bus: the Redis read of its exit report; in-process: asked of the monitor running in this process."""
    if feed_mode.feed_mode() != feed_mode.BUS:
        from ofo_app import paper_monitor  # noqa: PLC0415 - late: paper_monitor reaches the order modules
        return paper_monitor.judged_stops()
    client = feed_bus.new_client(feed_mode.redis_url())
    try:
        return await monitoring_state.read_judged_stops(client, now)
    finally:
        await client.aclose()  # type: ignore[attr-defined]


async def get_exit_reader() -> ExitReader:
    return read_judged


def _q(v: Decimal | None) -> Decimal | None:
    return None if v is None else v.quantize(PAISE, rounding=ROUND_HALF_UP)


def _pct(distance: Decimal | None, reference: Decimal | None) -> Decimal | None:
    if distance is None or reference is None or reference == 0:
        return None
    return (distance / abs(reference) * PERCENT).quantize(SHOWN_PCT, rounding=ROUND_HALF_UP)


def _line(key: str, kind: str, section: str, label: Any, unit: str, state: str, *,  # noqa: PLR0913
          fires: Decimal | None = None, now: Decimal | None = None, distance: Decimal | None = None,
          pct: Decimal | None = None, reason: Any = None, now_at: Any = None, label_no_price: Any = None) -> dict:
    return {"key": key, "kind": kind, "section": section, "label": label, "unit": unit, "fires_at": _q(fires),
            "now": _q(now), "distance_rs": _q(distance), "distance_pct": pct, "state": state, "reason": reason,
            "now_at_text": now_at, "label_no_price": label_no_price}


def _judged_at(price: monitoring_state.JudgedPrice) -> Any:
    """"at HH:MM:SS IST", with the date when the price is from an earlier day than the monitor's comparison."""
    earlier = price.at.astimezone(IST).date() < price.judged_at.astimezone(IST).date()
    return render_explanation("plan_watch_judged_at", time=EarlierDay(price.at) if earlier else price.at)


def _closed(run: CheckRun) -> frozenset[str]:
    """The sides ("call" / "put") the entry strategy had and no longer has open; empty when it cannot be said."""
    entry = getattr(run.tracked, "entry_position", None)
    now = getattr(run.tracked, "position", None)
    return side_scope.closed_sides(getattr(entry, "legs", None), getattr(now, "legs", None))


_NOT_APPLICABLE = {"call": "plan_watch_side_not_applicable_call", "put": "plan_watch_side_not_applicable_put"}


def _plan_lines(run: CheckRun, live: bool) -> list[dict]:
    lines = _plan_lines_all(run, live)
    shown = frozenset(r.rule_id for r in run.out.results)
    body = conditions.split(run.body, shown) if run.body else run.body  # ADR-371
    gone = side_scope.rule_notes(body, _closed(run))  # rule id -> its closed side(s); {} when nothing is closed
    if not gone:
        return lines
    rule_of = {lim.trigger_id: lim.rule_id for lim in (run.ev.limits if run.ev else ())}
    out = []
    for x in lines:
        rid = rule_of.get(x["key"], x["key"])  # a rule line's key is its rule id; a limit's, its trigger
        side = sorted(gone[rid])[0] if rid in gone else None
        # one sentence per side; a side the catalogue does not name keeps the line as it was (fail closed)
        out.append(x if side not in _NOT_APPLICABLE else _line(
            x["key"], x["kind"], "plan", x["label"], x["unit"], "not_applicable",
            reason=render_explanation(_NOT_APPLICABLE[side])))
    return out


def _plan_lines_all(run: CheckRun, live: bool) -> list[dict]:
    out, state, ev = run.out, run.state, run.ev
    if state is None or ev is None:
        return []
    results = {r.rule_id: r for r in out.results}
    fired = {rid for rid, r in results.items() if r.kind == "flag"}
    lines: list[dict] = []
    seen: set[str] = set()
    pnl = state.pnl if live else None
    # ADR-268 (1): the rules whose value rests on a delta taken as 1 (a true-since-tracking-started one has no value)
    taken = {r.rule_id for r in (*getattr(ev, "results", ()), *ev.values)
             if (getattr(r, "beyond", None) or ("",))[0] == pe.DELTA_TAKEN}
    for lim, shown in zip(ev.limits, out.limits, strict=True):
        seen.add(lim.rule_id)
        kind = ("target" if lim.trigger_id == "T-07" or lim.rule_id == sl.RUPEE_PROFIT_RULE
                else "credit_stop" if lim.rule_id == sl.CREDIT_RULE else "stop")
        label = shown.text or render_explanation("adjust_condition_line_id", label=check.rule_id_words(lim.trigger_id))
        if lim.state == "already_true":
            lines.append(_line(lim.trigger_id, kind, "plan", label, "pnl_rupees", "not_applicable"))
            continue
        fires = _fires_at(kind, lim, state)
        if lim.state == "not_checked" or fires is None:
            # W-30: a row that is not checked still carries its level when the evaluator has one (never a guess); the
            # reason it is not checked travels beside it
            lines.append(_line(lim.trigger_id, kind, "plan", label, "pnl_rupees", "not_computable", fires=fires,
                               reason=shown.reason))
            continue
        if not live or pnl is None:
            lines.append(_line(lim.trigger_id, kind, "plan", label, "pnl_rupees", "paused", fires=fires))
            continue
        # rupees still to go before the line is reached
        distance = adjust_money.distance_to_level(fires, pnl, kind == "target")
        lines.append(_line(lim.trigger_id, kind, "plan", label, "pnl_rupees",
                           "fired" if lim.rule_id in fired else "watching", fires=fires, now=pnl, distance=distance,
                           pct=_pct(distance, fires)))
    for v in ev.values:  # each other rule the evaluator checked, true or false
        if v.rule_id in seen or v.trigger_id in sl.STOP_TRIGGERS:
            continue
        seen.add(v.rule_id)
        lines.append(_rule_line(v, run, live, v.rule_id in fired, v.rule_id in taken))
    for rid, r in results.items():  # a rule with no value: not checked, or true since tracking started
        if rid in seen or r.trigger_id in sl.STOP_TRIGGERS or r.kind == "flag":
            continue
        seen.add(rid)
        label = _rule_label(run, r.trigger_id, rid in taken)
        lines.append(_line(rid, "rule", "plan", label, "rule_unit",
                           "not_applicable" if r.kind == "already_true" else "not_computable", reason=r.reason))
    return lines


def _record_kind_of(rule_id: str, trigger_id: str) -> str:
    if rule_id == sl.CREDIT_RULE:
        return "credit_stop"
    if trigger_id == "T-07" or rule_id == sl.RUPEE_PROFIT_RULE:
        return "target"
    return "stop" if trigger_id in sl.STOP_TRIGGERS or rule_id == sl.RUPEE_LOSS_RULE else "rule"


def _fired(run: CheckRun, lines: list[dict]) -> list[dict]:
    """ADR-309: a fired rule or open record never disappears. Its line reads "fired" whatever the check could read of
    it; one with no line (no check shown, or nothing evaluated) gets one in the record's own words."""
    fired = {r.rule_id: r for r in run.out.results if r.kind == "flag"}
    rule_of = {lim.trigger_id: lim.rule_id for lim in (run.ev.limits if run.ev else ())}
    out, seen = [], set()
    for line in lines:
        rid = rule_of.get(line["key"], line["key"])
        if rid in fired:
            seen.add(rid)
        out.append(line | {"state": "fired"} if rid in fired else line)
    for rid, r in fired.items():
        if rid not in seen:
            label = r.stop_text or r.condition or render_explanation("adjust_condition_line_id", label=r.trigger_id)
            out.append(_line(rid, _record_kind_of(rid, r.trigger_id), "plan", label, "rule_unit", "fired"))
    return out


def _label_of(run: CheckRun, trigger_id: str) -> str:
    if pe.is_day_rule_id(trigger_id):  # ADR-267 amendment: a day rule names itself (item 90)
        return check.day_rule_words(trigger_id)
    label, _unit = check.trigger_words(run.body, trigger_id)
    return label if label else check.rule_id_words(trigger_id)


def _fires_at(kind: str, lim: pe.LimitNow, state: pe.StrategyState) -> Decimal | None:
    """The P&L level, in rupees, at which the limit is reached: the target = its % of max profit; a stop = minus the
    evaluator's own rupee loss line (``LimitNow.amount``); None = not known (never a guess)."""
    if kind == "target":
        if lim.rule_id == sl.RUPEE_PROFIT_RULE:  # the plan's rupee profit: its amount IS the level (plus, not minus)
            return lim.amount if isinstance(lim.amount, Decimal) else None
        if isinstance(state.max_profit, Decimal) and isinstance(lim.threshold, Decimal):
            return adjust_money.pct_of(state.max_profit, lim.threshold)
        return None
    return -lim.amount if isinstance(lim.amount, Decimal) else None


def _rule_label(run: CheckRun, trigger_id: str, delta_taken: bool, fired: bool = False) -> Any:
    """A rule row's name; with the decided words when its value rests on a delta taken as 1 (the check's own line).
    The plan's time exit: its planned time until it fired, and "date has passed" once its day is gone (ADR-351)."""
    if trigger_id == check.TIME_EXIT_TRIGGER:
        flag = next((r for r in getattr(run.ev, "results", ()) if isinstance(r, pe.Flag)
                     and r.trigger_id == trigger_id), None)
        words = check.passed_time_exit_line(run.body, flag)
        if words is None and not fired:
            words = check.planned_time_exit_line(run.body)
        if words is not None:
            return words
    label = render_explanation("adjust_condition_line_id", label=_label_of(run, trigger_id))
    return render_explanation("adjust_condition_line_delta_taken", line=label) if delta_taken else label


def _rule_line(v: pe.RuleValue, run: CheckRun, live: bool, fired: bool, delta_taken: bool = False) -> dict:
    label = _rule_label(run, v.trigger_id, delta_taken, fired)
    if not (isinstance(v.value, Decimal) and isinstance(v.threshold, Decimal)):  # a clock rule: no number to subtract
        said = "fired" if fired else "watching" if live else "paused"
        return _line(v.rule_id, "rule", "plan", label, "rule_unit", said)
    _label, unit = check.trigger_words(run.body, v.trigger_id)
    percent = unit == _PCT_UNIT
    kind = "percent" if percent else "rule_unit"
    if not live:
        return _line(v.rule_id, "rule", "plan", label, kind, "paused", fires=v.threshold)
    distance = adjust_money.distance_to_level(v.threshold, v.value, v.cmp == "ge")  # still to go (negative: past)
    return _line(v.rule_id, "rule", "plan", label, kind, "fired" if fired else "watching", fires=v.threshold,
                 now=v.value, pct=_q(distance) if percent else None)


async def _is_own(db: Any, user_ref: str, strategy_id: int) -> bool:
    """True when the strategy exists and belongs to the user (a draft or a tracked one); any read failure: False."""
    from ofo_app import playbook_store  # noqa: PLC0415 - database layer at run time
    try:
        await playbook_store.require_owned(db, user_ref, strategy_id)
    except Exception:  # noqa: BLE001 - not owned, gone, or unreadable: the caller keeps the original refusal
        return False
    return True


async def _armed_reads(db: Any, strategy_id: int, reads: BatchReads | None) -> tuple[list, dict, str]:
    """(the row's live trigger rows, their contracts by id, the position kind): from the batch's shared read of THIS
    row when it has one, else read here, as the single route does; a key the batch did not read is read here."""
    from ofo_app import position_kind, strategy_store  # noqa: PLC0415 - late: strategy_store reaches the order modules
    mine = reads.triggers.get(strategy_id) if reads is not None else None
    rows = mine if mine is not None else [
        r for r in reversed(await paper_trigger_store.list_for(db, strategy_id)) if r.cancelled_at is None]
    ids = sorted({r.trigger.contract_id for r in rows if r.trigger.contract_id is not None})
    shared = reads.contracts if reads is not None else {}
    found = {cid: shared[cid] for cid in ids if cid in shared}
    missing = [cid for cid in ids if cid not in found]
    if missing:
        found |= {c.contract_id: c for c in await tracked_contracts.resolve(db, missing)}
    if not rows:
        return rows, found, position_kind.UNKNOWN
    if reads is not None and strategy_id in reads.kinds:
        return rows, found, reads.kinds[strategy_id]
    return rows, found, (await strategy_store.kinds_of(db, [strategy_id])).get(strategy_id, position_kind.UNKNOWN)


async def _standing(db: Any, strategy_id: int, rows: list) -> list:
    """The rows still worth a line: a reached stop leaves once it was set again (a later row of the same definition), or
    its leg is closed. A later row counts even when cancelled. A position with no order book keeps every row (nothing
    here says the leg is closed)."""
    if all(r.fired_at is None for r in rows):
        return rows
    from ofo.tracking.orderbook import net_positions  # noqa: PLC0415

    from ofo_app import paper_store  # noqa: PLC0415 - late: it reaches the order modules
    book = await paper_store.load(db, strategy_id)
    every = await paper_trigger_store.list_for(db, strategy_id)  # cancelled rows too: they end a reached stop
    open_ids = {int(p.instrument_id) for p in net_positions([o.order.as_paper() for o in book], {}).positions
                if p.net_quantity} if book else None

    def stands(r: Any) -> bool:
        t = r.trigger
        if r.fired_at is None:
            return True
        if t.kind == "leg_stop" and open_ids is not None and t.contract_id not in open_ids:
            return False
        later = (o.trigger for o in every if o.trigger.id > t.id)
        return not any(dataclasses.replace(x, id=t.id) == t for x in later)

    return [r for r in rows if stands(r)]


async def _armed_of(db: Any, strategy_id: int, reads: BatchReads | None) -> tuple[list, dict, str]:
    """``_armed_reads``, or the refusal when the trigger store cannot be read (never "none armed")."""
    try:
        return await _armed_reads(db, strategy_id, reads)
    except SQLAlchemyError as exc:
        log.warning("plan watch: triggers of strategy %s unreadable: %s", strategy_id, type(exc).__name__)
        raise StrategyRefused(_NOT_AVAILABLE, Failure.UPSTREAM_BUSY) from None


def _armed_state(*, fired: bool, claimed: bool | None, seen: bool, gone: bool) -> str:
    """The one state of an armed line. Whether the stop can act is the MONITOR's word (``claimed``; None = its claim
    could not be read), never this screen's: what the screen can read of the price (``seen``) only chooses between
    "watching" and "price_unseen" (ADR-340, PROPOSED) for a claimed stop. Fired stays fired (ADR-309); a leg that is
    no longer open (``gone``) has nothing to watch."""
    if fired:
        return "fired"
    if gone:
        return "not_computable"
    if claimed is None:
        return "price_unseen"  # neither "watching" nor "paused" can be said
    if not claimed:
        return "paused"
    return "watching" if seen else "price_unseen"


async def _armed_lines(db: Any, strategy_id: int, run: CheckRun, reads: BatchReads | None = None,  # noqa: PLR0913
                       *, armed: tuple[list, dict, str] | None = None,
                       judged: frozenset[int] | None = frozenset(), feed_ok: bool = True) -> list[dict]:
    from ofo_app import position_kind  # noqa: PLC0415 - late: position_kind reaches the order modules
    rows, found, kind = armed if armed is not None else await _armed_of(db, strategy_id, reads)
    marks = _leg_marks(run)
    try:
        rows = await _standing(db, strategy_id, rows)
    except SQLAlchemyError as exc:
        log.warning("plan watch: orders of strategy %s unreadable: %s", strategy_id, type(exc).__name__)
        raise StrategyRefused(_NOT_AVAILABLE, Failure.UPSTREAM_BUSY) from None
    # this SCREEN has no live price: the feed is not fresh, or its own market read gave nothing (cut at the budget, not
    # connected: no chain). It never says a stop is not watched: that is the monitor's claim, stop by stop
    blind = not feed_ok or (run.market is not None and not run.market.chain)
    open_legs = None if run.tracked is None else {x.tradingsymbol for x in run.tracked.position.legs}
    lines = []
    for r in rows:
        t = r.trigger
        up = t.direction == "above"
        fired, gone = r.fired_at is not None, False
        key = f"trigger-{t.id}"
        kind_out = "index_exit" if t.kind == "conditional_exit" else "leg_stop"
        if t.kind == "conditional_exit":
            label = plain = render_explanation("plan_watch_index_above" if up else "plan_watch_index_below",
                                               level=t.level)
            unit, price = "index_points", run.spot
        else:
            try:
                identity = identity_of(found[t.contract_id])
            except (KeyError, RuntimeError):
                lines.append(_line(key, kind_out, "armed", render_explanation(
                    "adjust_condition_line_id", label="leg stop"), "option_price",
                    "fired" if fired else "not_computable", fires=t.level))
                continue
            leg = display_contract(identity)  # the app's one contract style: "NIFTY 3 Nov 22650 PE", never an ISO date
            mine = found[t.contract_id].stored.listed.broker_refs[0].broker_symbol  # the contract, expiry and all
            gone = open_legs is not None and mine not in open_legs
            unit, price = "option_price", marks.get(mine)
            side = "above" if up else "below"
            label = plain = render_explanation(f"plan_watch_leg_{side}", leg=leg, level=t.level)
        claimed = None if judged is None else t.id in judged
        # the price shown is ONLY the one the monitor judged this stop by; no claim, or a claim with no price: none
        price_of = getattr(judged, "price_of", None)
        used = price_of(t.id) if claimed and price_of is not None else None
        # ... and only while this screen itself has a price for this stop's own contract (ADR-340 (2))
        seen = used is not None and price is not None and not blind
        state = _armed_state(fired=fired, claimed=claimed, seen=seen, gone=gone)
        said = render_explanation("plan_watch_stop_may_act") if state == "price_unseen" else None
        if not (seen and claimed) or gone or fired:  # no price to show: no `now` (never an old number)
            lines.append(_line(key, kind_out, "armed", label, unit, state, fires=t.level, reason=said))
            continue
        shown = _q(used.value)
        if kind_out == "leg_stop":  # the sentence carries the price beside the level (item 6)
            label = render_explanation(f"plan_watch_leg_{side}_now", leg=leg, level=t.level, now=shown)
        distance = adjust_money.distance_to_level(t.level, shown, up)
        lines.append(_line(key, kind_out, "armed", label, unit, state, fires=t.level, now=shown, distance=distance,
                           pct=_pct(distance, shown), now_at=_judged_at(used), label_no_price=plain))
    if kind == position_kind.UNKNOWN:
        # Lane R1 (ADR-330 (73)): a REAL position's stops are live lines now; only an unreadable kind (fail closed)
        # shows its armed rows as "not applicable", with the position-kind sentence, no price and no distance
        lines = [ln if ln["state"] == "fired" else
                 {**ln, "label": ln["label_no_price"] or ln["label"], "state": "not_applicable", "now": None,
                  "now_at_text": None, "distance_rs": None, "distance_pct": None,
                  "reason": position_kind.line_of(kind)} for ln in lines]
    return lines


def _leg_marks(run: CheckRun) -> dict[str, Decimal | None]:
    """Trading symbol (one contract, expiry too) -> the open leg's mark now (the check's own ``mark_of``); empty
    when no market or position."""
    if run.market is None or run.tracked is None:
        return {}
    rows = {x.tradingsymbol: x for x in run.market.chain}
    return {x.tradingsymbol: check.mark_of(rows.get(x.tradingsymbol)) for x in run.tracked.position.legs}


def _remember_kind(reads: BatchReads, run: CheckRun) -> None:
    """Record the row's non-empty expiry kind under (underlying, nearest open expiry), the key ``read_tracked`` looks
    up (``_stored_kind_or_empty``); an empty (not known) kind is never recorded, so the next row reads it itself."""
    position = getattr(run.tracked, "position", None)
    legs = getattr(position, "legs", None)
    kind = getattr(position, "expiry_kind", "")
    if position is not None and legs and kind:
        reads.expiry_kinds.setdefault((position.underlying, min(x.expiry for x in legs)), kind)


async def _worker_run(shown: WorkerCheck, strategy_id: int, *, db: Any, armed: bool,  # noqa: PLR0913
                      ctx: MarketContext | None, market_reader: MarketReader, rest_reader: RestSpotReader,
                      exits: ExitReader) -> tuple[CheckRun, frozenset[int] | None]:
    """Bus mode: (the worker's stored check as a ``CheckRun``, the stops the monitor says it judges; None = its report
    could not be read). Display prices are read only when a trigger is armed."""
    tracked, found = shown.tracked, shown.found
    market, spot, fresh, judged = None, None, None, frozenset()
    if armed:
        await release_connection(db)  # D-36 (c): market and REST reads wait on the broker
        judged = await exits(shown.now)  # the monitor's word, whatever the worker's
        market = await market_reader(tracked, ctx)
        answer = await index_spot_of(market, rest_reader, tracked.position.underlying, ctx)
        spot = answer.value if answer.available else None
        fresh = False if tracked.contract_gone else check.prices_fresh(ctx)  # #126: a gone contract has no live price
    run = CheckRun(shown.out, None if found is None else found.figures, None if found is None else found.evaluation,
                   shown.resolved.body, tracked, market, spot, fresh)
    return run, judged


async def watch_of(  # noqa: PLR0913 - the route's inputs, passed on
        strategy_id: int, *, db: Any, user_ref: str, tracked_reader: TrackedReader, market_reader: MarketReader,
        rest_reader: RestSpotReader, ctx: MarketContext | None, rates: ChargeRates | None, prefs: Any,
        user_values: Any, monitoring: Any, results: ResultReader, clock: CheckClock, exits: ExitReader,
        margin_of: ApproachMargin, mode: str,
        reads: BatchReads | None = None) -> PlanWatchOut:
    """ONE strategy's Plan watch: the single route's whole answer, also what the batch route answers per row (same code,
    so the same lines, wording and refusals; ADR-008). ``reads``: what the batch read once for all its rows; None
    (the single route) reads everything here. The screen-isolation check runs once, first in ``worker_check`` or
    ``run_check`` (I-48: it used to run here as well, a second identical statement per row). ``mode``: the feed mode;
    anything but in-process shows the worker's stored check only."""
    from ofo_app.adjustment_readers import read_market  # noqa: PLC0415 - imports routes.adjustment
    own = checks_itself(mode)
    # Lane J2: the one price budget (ofo_app/price_budget.py); ``run_check`` times its own price reads
    market_reader, rest_reader = price_budget.budgeted(
        market_reader if own else step_timing.timed("price", market_reader),
        rest_reader if own else step_timing.timed("price", rest_reader), not_live_market=read_market)
    shown, run = None, None
    try:
        if own:
            run = await run_check(strategy_id, db=db, user_ref=user_ref, tracked_reader=tracked_reader,
                                  market_reader=market_reader, rest_reader=rest_reader, margin_of=margin_of, ctx=ctx,
                                  rates=rates, prefs=prefs, user_values=user_values)
        else:
            shown = await worker_check(strategy_id, db=db, user_ref=user_ref, tracked_reader=tracked_reader, ctx=ctx,
                                       rates=rates, prefs=prefs, user_values=user_values, monitoring=monitoring,
                                       results=results, clock=clock)
    except StrategyRefused as refused:
        if refused.failure is not Failure.NOT_FOUND or not await _is_own(db, user_ref, strategy_id):
            raise  # another user's or a missing strategy stays "not found"
        # issue-list row 3 (27 Nov): an own saved draft is not tracked, nothing is watched: say so, not "not found"
        return PlanWatchOut.model_validate({
            "strategy_id": strategy_id, "as_of": None, "as_of_text": None,  # nothing was checked, so no time of one
            "plan_state": "no_plan", "no_plan_text": render_explanation("plan_sheet_no_plan"),
            "armed_heading": None, "paused": None, "lines": []})
    if run is not None:
        run = await as_in_process(db, user_ref, strategy_id, run)
    out = run.out if shown is None else shown.out
    plan = out.playbook.source != "none"
    pause = out.paused
    armed = await _armed_of(db, strategy_id, reads)
    judged: frozenset[int] | None = frozenset()
    if shown is None:
        if armed[0]:
            judged = await exits(out.as_of)
        # unknown health with a spot is read as the check does; nothing watches a plan line without a worker
        plan_live, unwatched = run.fresh is not False and run.spot is not None, True
    else:
        run, judged = await _worker_run(shown, strategy_id, db=db, armed=bool(armed[0]), ctx=ctx,
                                              market_reader=market_reader, rest_reader=rest_reader, exits=exits)
        # the worker checks fresh prices only, so a shown check's figures are live ones at ITS time
        plan_live, entry = True, shown.entry
        unwatched = entry is not None and entry.status != monitoring_state.ACTIVE
    if reads is not None:  # hand the expiry kind this row read to the next rows of the batch (same rule, same request)
        _remember_kind(reads, run)
    plan_lines = _fired(run, _plan_lines(run, plan_live) if plan and pause is None else [])
    if unwatched:  # REQ-115 AC-6: nothing reads "watching"
        plan_lines = [x | {"state": "paused"} if x["state"] == "watching" else x for x in plan_lines]
    # the user's pause is of the adjustment checks only (REQ-170 AC-5): it never changes what an armed line says
    armed_lines = await _armed_lines(db, strategy_id, run, reads, armed=armed, judged=judged,
                                     feed_ok=check.prices_fresh(ctx) is True)
    return PlanWatchOut.model_validate({
        "strategy_id": strategy_id, "as_of": out.as_of, "as_of_text": out.as_of_text,
        "plan_state": "paused" if plan and pause is not None else "planned" if plan else "no_plan",
        "no_plan_text": None if plan else render_explanation("plan_sheet_no_plan"),
        "armed_heading": render_explanation("plan_watch_armed_heading") if armed_lines else None,
        "paused": pause, "monitoring": out.monitoring, "not_checked_text": out.not_checked_text,
        "lines": plan_lines + armed_lines})


@router.get("/api/strategies/{strategy_id}/plan-watch", response_model=PlanWatchOut)
async def plan_watch(  # noqa: PLR0913 - FastAPI dependencies, one per input
        strategy_id: int, *,
        db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
        market_reader: Annotated[MarketReader, Depends(get_market_reader)],
        rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
        prefs: UserPreferences, user_values: UserValuesIn,
        monitoring: Annotated[Any, Depends(get_reader)],
        results: Annotated[Any, Depends(get_result_reader)],
        clock: Annotated[CheckClock, Depends(get_check_clock)],
        exits: Annotated[ExitReader, Depends(get_exit_reader)],
        margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
        mode: Annotated[str, Depends(get_feed_mode)]) -> PlanWatchOut:
    from ofo_app.adjustment_readers import read_tracked  # noqa: PLC0415 - it imports routes.adjustment
    reads = None
    if isinstance(tracked_reader, functools.partial) and tracked_reader.func is read_tracked:  # a test's reader stays
        reads = BatchReads(expiry_kinds=SINGLE_EXPIRY_KINDS)  # type: ignore[arg-type]
        tracked_reader = functools.partial(tracked_reader, kinds=SINGLE_EXPIRY_KINDS)
    return await watch_of(strategy_id, db=db, user_ref=user_ref, tracked_reader=tracked_reader,
                          market_reader=market_reader, rest_reader=rest_reader, ctx=ctx, rates=rates, prefs=prefs,
                          user_values=user_values, monitoring=monitoring, results=results, clock=clock, exits=exits,
                          margin_of=margin_of, mode=mode, reads=reads)
