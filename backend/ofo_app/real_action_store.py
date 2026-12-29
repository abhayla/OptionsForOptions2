"""The record book of a REAL position (Lane R1; ADR-330 (73), ADR-281, ADR-016 to ADR-019). Schema: migration 0065.

What a user stores for a real position (open, add, exit, stop) and what the worker stores when a stop is reached
(stop_fired) is one append-only row here, NEVER a paper order: the position, its quantity and its P&L stay the
broker's figure (ADR-016 to ADR-019), so no reader of the paper book, the P&L or the adjustments ever sees a record.
Nothing here is sent to a broker; there is no broker column and no broker call in this module.

- record: one row per (request, action), legs as JSON with every price as Decimal text. A repeated request key stores
  nothing a second time (unique (user_ref, request_key, action)). A stop_fired is claimed once per trigger (unique).
- load / latest: read back, oldest first / the newest of a strategy.
Answer states of ``latest``: no record -> None; a read that fails PROPAGATES (the caller never reads it as "none").
"""
from __future__ import annotations

import dataclasses
import datetime
import json
import logging
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, Final, Literal

from ofo.errors.explanations import ExplanationText, render_explanation
from ofo.outcome.price_text import price_text
from sqlalchemy import text

from ofo_app.api_models import ApiModel, CatalogueText, Money

ACTIONS: Final = ("open", "add", "exit", "stop", "stop_fired")
#: the order kinds a user door can store as a record (the others are the server's own kinds)
USER_ACTIONS: Final = frozenset({"open", "add", "exit"})
#: ADR-330 (70): the wait of an unanswered reached stop when the user's own value (``reset_wait``) cannot be read
DEFAULT_RESET_WAIT: Final = datetime.timedelta(minutes=5)
_LOG = logging.getLogger(__name__)

_INSERT = text(
    "INSERT INTO public.real_action_records (user_ref, strategy_id, action, legs, reason, trigger_id, request_key, "
    "stored_at) VALUES (:user_ref, :strategy_id, :action, CAST(:legs AS JSONB), :reason, :trigger_id, "
    "CAST(:request_key AS UUID), :stored_at)")
_SELECT = text(
    "SELECT id, strategy_id, action, legs, reason, trigger_id, stored_at FROM public.real_action_records "
    "WHERE strategy_id = :strategy_id ORDER BY id")
_SELECT_KEY = text(
    "SELECT id, strategy_id, action, legs, reason, trigger_id, stored_at FROM public.real_action_records "
    "WHERE user_ref = :user_ref AND request_key = CAST(:request_key AS UUID) ORDER BY id")


@dataclasses.dataclass(frozen=True)
class Leg:
    """One leg of a stored action: the contract, the side, the quantity in units and the price as the user's door gave
    it (the server's live exit price for an exit). Money exact: ``price`` is a Decimal."""

    contract_id: int
    side: str
    quantity: int
    price: Decimal


@dataclasses.dataclass(frozen=True)
class Draft:
    """One order of a real position's basket as the door read it (the size checks read these fields): NOT a paper
    order (``paper_store.NewOrder`` is built only at the paper door), and never stored as one."""

    contract_id: int
    side: str
    quantity: int
    price: Decimal
    kind: str
    placed_at: datetime.datetime


@dataclasses.dataclass(frozen=True)
class StoredRecord:
    id: int
    strategy_id: int
    action: str
    legs: tuple[Leg, ...]
    reason: str | None
    trigger_id: int | None
    stored_at: datetime.datetime

    @property
    def price(self) -> Decimal | None:
        """The one price the contract's ``record.price`` carries: the first leg's (a stop has one leg; a basket's
        record shows its first leg, the legs are in the list)."""
        return self.legs[0].price if self.legs else None


_CLOSING: Final = {"BUY": "SELL", "SELL": "BUY"}


def closing_side(side: str) -> str:
    """The side that closes a leg bought (BUY) or sold (SELL) at entry; an unknown side raises (never guessed)."""
    return _CLOSING[side]


def closing_side_of_net(net_quantity: int) -> str:
    """The side that closes a signed net quantity: a long (positive) is closed by a SELL, a short by a BUY."""
    if net_quantity > 0:
        return "SELL"
    return "BUY"


def _legs_json(legs: Sequence[Leg]) -> str:
    return json.dumps([{"contract_id": leg.contract_id, "side": leg.side, "quantity": leg.quantity,
                        "price": format(leg.price, "f")} for leg in legs])


def _row(r: Any) -> StoredRecord:
    raw = r.legs if isinstance(r.legs, list) else json.loads(r.legs)
    legs = tuple(Leg(int(x["contract_id"]), str(x["side"]), int(x["quantity"]), Decimal(str(x["price"]))) for x in raw)
    return StoredRecord(int(r.id), int(r.strategy_id), str(r.action), legs, r.reason,
                        None if r.trigger_id is None else int(r.trigger_id), r.stored_at)


async def record(conn: Any, *, user_ref: str, strategy_id: int, action: str, legs: Sequence[Leg],  # noqa: PLR0913
                 stored_at: datetime.datetime, reason: str | None = None, trigger_id: int | None = None,
                 request_key: str | None = None) -> None:
    """Stores one record in the caller's transaction (the caller commits or rolls back). A bad action or an empty leg
    list raises ValueError before any write (never a guessed default). A duplicate (request key + action, or a second
    ``stop_fired`` of one trigger) is refused by the table and raises the database's integrity error."""
    if action not in ACTIONS:
        raise ValueError(f"unknown record action {action!r}")
    if not legs:
        raise ValueError("a record needs at least one leg")
    if stored_at.tzinfo is None:
        raise ValueError("a record's time must be timezone-aware")
    for leg in legs:
        if type(leg.quantity) is not int or leg.quantity <= 0 or leg.side not in _CLOSING:
            raise ValueError("a record's leg has a whole positive quantity and the side BUY or SELL")
        if not isinstance(leg.price, Decimal) or not leg.price.is_finite() or leg.price <= 0:
            raise ValueError("a record's price is a positive Decimal")
    await conn.execute(_INSERT, {
        "user_ref": user_ref, "strategy_id": strategy_id, "action": action, "legs": _legs_json(legs),
        "reason": reason, "trigger_id": trigger_id, "request_key": request_key, "stored_at": stored_at})


async def load(conn: Any, strategy_id: int) -> tuple[StoredRecord, ...]:
    return tuple(_row(r) for r in (await conn.execute(_SELECT, {"strategy_id": strategy_id})).all())


async def latest(conn: Any, strategy_id: int) -> StoredRecord | None:
    return (await latest_many(conn, [strategy_id])).get(strategy_id)


async def for_key(conn: Any, user_ref: str, request_key: str) -> tuple[StoredRecord, ...]:
    """The records a request key stored (a repeat answers these, never stores again)."""
    return tuple(_row(r) for r in (await conn.execute(
        _SELECT_KEY, {"user_ref": user_ref, "request_key": request_key})).all())


def record_out(rec: StoredRecord | None) -> Mapping[str, Any] | None:
    """The frozen field contract's ``record`` object: {action, stored_at, price} (price as Decimal text)."""
    if rec is None:
        return None
    return {"action": rec.action, "stored_at": rec.stored_at, "price": rec.price, "text": record_text(rec)}


def record_text(rec: StoredRecord) -> ExplanationText:
    """The one line a record carries (pending owner read): what was stored, when, at what price; never a fill."""
    if rec.price == 0:  # ADR-362 (4): only an expired leg is recorded at 0.00
        return render_explanation("real_record_expired_zero")
    price = price_text(rec.price)  # type: ignore[arg-type] - a record always has a leg
    return render_explanation(f"real_record_{rec.action}", time=rec.stored_at, price=price)


#: every wording a stored real alert body can have (the store keeps the text only, a read tries each)
REAL_ALERT_BODY_TEMPLATES: Final = ("real_alert_body_one", "real_alert_body_one_named", "real_alert_body")


def alert_body(what: ExplanationText | str, exits: Sequence[tuple[ExplanationText | str, Decimal]], *,
               names_contract: bool) -> ExplanationText:
    """The reached-stop alert of a REAL position: the paper body's three shapes with "nothing exited" and "Not sent to
    Zerodha. Place it in Kite." instead of "A paper exit only"."""
    legs = [render_explanation("paper_alert_leg", contract=c, price=price_text(price)) for c, price in exits]
    if len(legs) == 1:
        if names_contract:
            return render_explanation("real_alert_body_one", what=what, price=price_text(exits[0][1]))
        return render_explanation("real_alert_body_one_named", what=what, leg=legs[0])
    joined = legs[0]
    for leg in legs[1:]:
        joined = render_explanation("paper_alert_legs", rest=joined, leg=leg)
    return render_explanation("real_alert_body", what=what, count=len(legs), prices=joined)


#: the newest record of each strategy, and the newest expired leg a user recorded at 0.00 (ADR-362 (4): a ``settle``
#: order of the position's own book, no row here). One stored in one transaction with a leg that still trades (the same
#: ``xmin``), or before a later order, gives way to that order's own record.
_LATEST_MANY = text(
    "(SELECT DISTINCT ON (strategy_id) id, strategy_id, action, legs, reason, trigger_id, stored_at "
    "FROM public.real_action_records WHERE strategy_id = ANY(:ids) ORDER BY strategy_id, id DESC) "
    "UNION ALL "
    "(SELECT DISTINCT ON (o.strategy_id) 0, o.strategy_id, 'exit', jsonb_build_array(jsonb_build_object("
    "'contract_id', o.contract_id, 'side', o.side, 'quantity', o.quantity, 'price', '0.00')), o.reason, NULL, "
    "o.created_at FROM public.paper_orders o WHERE o.strategy_id = ANY(:ids) AND o.kind = 'settle' AND o.price = 0 "
    "AND o.reason = :typed AND NOT EXISTS (SELECT 1 FROM public.paper_orders l WHERE l.strategy_id = o.strategy_id "
    "AND l.kind <> 'settle' AND (l.id > o.id OR l.xmin = o.xmin)) ORDER BY o.strategy_id, o.id DESC)")


async def latest_many(conn: Any, strategy_ids: Sequence[int]) -> dict[int, StoredRecord]:
    """strategy id -> its newest record, one read; a strategy with none is absent. A failed read PROPAGATES. An expired
    leg recorded at 0.00 reads as an exit at 0.00 (``record_text`` words it: nothing to place)."""
    ids = sorted(set(strategy_ids))
    if not ids:
        return {}
    typed = str(render_explanation("paper_settle_reason_typed"))
    out: dict[int, StoredRecord] = {}
    for r in (await conn.execute(_LATEST_MANY, {"ids": ids, "typed": typed})).all():
        rec = _row(r)
        if rec.strategy_id not in out or rec.stored_at > out[rec.strategy_id].stored_at:
            out[rec.strategy_id] = rec
    return out


_REACHED_MANY = text(
    "SELECT id, strategy_id, action, legs, reason, trigger_id, stored_at FROM public.real_action_records "
    "WHERE strategy_id = ANY(:ids) AND action = 'stop_fired' AND trigger_id IS NOT NULL ORDER BY strategy_id, id")


async def reached_many(conn: Any, strategy_ids: Sequence[int]) -> dict[int, StoredRecord]:
    """stop id -> the record of that stop being reached (an alert shows its own line, never the position's newest).
    One read whatever the number of trades (#1018). A failed read PROPAGATES."""
    ids = sorted(set(strategy_ids))
    if not ids:
        return {}
    rows = (await conn.execute(_REACHED_MANY, {"ids": ids})).all()
    return {int(r.trigger_id): _row(r) for r in rows}


class RecordOut(ApiModel):
    """Lane R1: the stored record of a real position's action (ADR-330 (73)): what was stored, when and at what price.
    Nothing was sent to the broker; the price is a reminder, never a fill."""
    action: Literal["open", "add", "exit", "stop", "stop_fired"]
    stored_at: datetime.datetime
    price: Money
    text: CatalogueText  # the record's one line, e.g. "Exit stored 10:05 at 39.15. Not sent to Zerodha. ..."


def open_quantities(base: Mapping[int, tuple[str, int]], records: Sequence[StoredRecord]) -> dict[int, tuple[str, int]]:
    """THE "still open" rule of a REAL position (review blockers, 29 Nov; ADR-330 (73)), pure: contract id -> (the side
    that closes it, the units still open), for every contract with units left. ``base`` is the position as the app last
    read it (``still_open`` builds it). Every ``exit`` and every ``stop_fired`` record takes its units off (never below
    zero); every ``add`` and ``open`` puts its units on; an armed ``stop`` record changes nothing. The door and the
    worker both ask this, so a stop never disagrees with an exit."""
    left = {cid: [side, units] for cid, (side, units) in base.items()}
    for rec in records:
        for leg in rec.legs:
            if rec.action in ("exit", "stop_fired") and leg.contract_id in left:
                left[leg.contract_id][1] = max(0, left[leg.contract_id][1] - leg.quantity)
            elif rec.action in ("add", "open"):
                entry = left.setdefault(leg.contract_id, [closing_side(leg.side), 0])
                entry[1] += leg.quantity
    return {cid: (side, units) for cid, (side, units) in left.items() if units > 0}


async def still_open(conn: Any, strategy_id: int, saved: Any, *,
                     by_user: bool = False) -> dict[int, tuple[str, int]]:
    """The legs of a real position that are still open, by the one rule (``open_quantities``). A held position has its
    own book (ADR-292 (4)/(5): the user records each broker change with the paper forms): what is open is the book's
    net. A fired stop sends nothing, so it takes nothing off that book and a new stop covers every leg still in it (a
    fired trigger is claimed once and never fires again). An empty net means nothing is open. A sent basket has no
    book: the stored plan's legs "as last read" (Q4 interim: the Zerodha snapshot is not read here) under every
    record. ``by_user`` leaves the reached stops' records out: the legs the USER has not closed (a reached stop asks
    about its leg, so it does not close it for that question). A read that fails PROPAGATES: the caller never reads it
    as "nothing open"."""
    from ofo.tracking.orderbook import net_positions  # noqa: PLC0415 - late: keeps this module's import light

    from ofo_app import paper_store  # noqa: PLC0415
    book = await paper_store.load(conn, strategy_id)
    records: Sequence[StoredRecord] = await load(conn, strategy_id)
    if book:
        net = {int(p.instrument_id): p.net_quantity
               for p in net_positions([o.order.as_paper() for o in book], {}).positions if p.net_quantity}
        base = {cid: (closing_side_of_net(q), abs(q)) for cid, q in net.items()}
        records = ()  # the book already holds every user action
    else:
        base = {cid: (closing_side(leg.action.value), leg.quantity)
                for cid, leg in zip(saved.contract_ids, saved.definition.legs, strict=True)}
        if by_user:
            records = tuple(r for r in records if r.action != "stop_fired")
    return open_quantities(base, records)


#: ADR-330 (70), ADR-333, ADR-355 (proposed): the reached stops to be set again, read from what is already stored (no
#: column of its own). ``f`` = a fired stop; ``t`` = that stop, and any the same fire disarmed (``_USED``: cancelled
#: within seconds of it: an index exit does, and so did a leg stop, on its own leg, before ADR-336, so those still come
#: back; the window is longer than a fire may take, ``paper_monitor.FIRE_TIMEOUT_SECONDS``). NO answer ends a wait:
#: "exit" of part of a leg leaves lots that stay protected (ADR-317 (4): a stop goes only when no quantity is open). A
#: wait ends when the leg (for an index exit, every leg) is closed, or a stop at the same kind, leg, direction and LEVEL
#: is stored after the fire: saved again by the user, set again, or cancelled. A save at another level ends nothing.
#: ``since`` is the record's time, the monitor's own clock.
_USED = ("(t.id = f.id OR ((f.kind = 'conditional_exit' OR t.contract_id = f.contract_id) "
         "AND t.cancelled_at BETWEEN f.fired_at AND f.fired_at + INTERVAL '15 seconds'))")
_SAME = ("{n}.strategy_id = t.strategy_id AND {n}.kind = t.kind AND {n}.direction = t.direction "
         "AND {n}.contract_id IS NOT DISTINCT FROM t.contract_id")
_WAITING_SQL = (
    "SELECT DISTINCT t.id, t.strategy_id, t.kind, t.direction, "  # noqa: S608 - constants only; values are bound
    "t.level, t.contract_id, t.underlying, "
    "s.user_ref, s.name, s.underlying AS strategy_underlying, "
    "f.id AS fired_id, "
    "r.stored_at AS since, COALESCE(g.answer IN ('continue', 'exit'), FALSE) AS continued "
    "FROM public.paper_triggers AS f "
    "JOIN public.real_action_records AS r ON r.trigger_id = f.id AND r.action = 'stop_fired' "
    "JOIN public.adjustment_suggestions AS g ON g.strategy_id = f.strategy_id "
    "AND g.kind = 'real_stop_fired' AND g.rule_id = 'stop.' || f.id "
    f"JOIN public.paper_triggers AS t ON t.strategy_id = f.strategy_id AND {_USED} "
    "JOIN public.strategies AS s ON s.id = f.strategy_id "
    "WHERE f.fired_at IS NOT NULL AND s.deleted_at IS NULL "
    "AND (g.answer IS NULL OR g.answer IN ('continue', 'exit')) "
    "{open}"
    "AND NOT EXISTS (SELECT 1 FROM public.paper_triggers AS n WHERE " + _SAME.format(n="n") + " "
    "AND n.created_at > f.fired_at AND n.level = t.level) "
    "AND (CAST(:sid AS BIGINT) IS NULL OR f.strategy_id = :sid) "
    "AND {scope} ORDER BY t.id")
#: the leg (for an index exit, any leg) still has units
_OPEN_LEG = (
    "AND EXISTS (SELECT 1 FROM public.paper_orders AS o WHERE o.strategy_id = f.strategy_id "
    "AND (t.contract_id IS NULL OR o.contract_id = t.contract_id) GROUP BY o.contract_id "
    "HAVING SUM(CASE o.side WHEN 'BUY' THEN o.quantity ELSE -o.quantity END) <> 0) ")


@dataclasses.dataclass(frozen=True)
class WaitingTrigger:
    armed: Any  # paper_trigger_store.ArmedTrigger
    since: datetime.datetime  # when it was reached
    continued: bool  # the user answered the alert: only the price is waited for


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


async def _day_over(conn: Any, rows: Any, now: datetime.datetime) -> list[Any]:
    """ADR-358, ADR-355: without the reached stops whose wait ended with their day. A stop the reach only switched off
    (``fired_id`` is another stop) was never reached, so it is always kept. A user who chose "Until the end of that day"
    waits only on the IST day the stop was reached. The value in force when that day ended decides, so a later change
    neither ends a wait that was kept nor brings an ended one back. A value that cannot be read keeps the wait."""
    from ofo.adjustment.preferences import REACHED_STOP_WATCH, WATCH_END_OF_DAY  # noqa: PLC0415
    from ofo.timeutil import IST  # noqa: PLC0415

    from ofo_app import user_preferences_store  # noqa: PLC0415

    ends: dict[tuple[str, datetime.datetime], bool] = {}
    ended: set[int] = set()
    for r in rows:
        day_after = r.since.astimezone(IST).date() + datetime.timedelta(days=1)
        over_at = datetime.datetime.combine(day_after, datetime.time(), IST)
        if r.id == r.fired_id and now >= over_at:
            asked = (r.user_ref, over_at)
            if asked not in ends:
                ends[asked] = await user_preferences_store.value_or_default(
                    conn, r.user_ref, REACHED_STOP_WATCH, over_at) == WATCH_END_OF_DAY
            if ends[asked]:
                ended.add(r.id)
    # by stop, not by row: a reached stop another fire also switched off ends with its day too
    return [r for r in rows if r.id not in ended]


async def waiting(conn: Any, strategy_id: int | None = None, *, closed_too: bool = False,
                  now: datetime.datetime | None = None) -> list[WaitingTrigger]:
    """The reached stops to be set again (the record store's read: it names the record table; no quantity or price)."""
    from ofo.tracking.stops import Trigger  # noqa: PLC0415

    from ofo_app import paper_trigger_store  # noqa: PLC0415
    from ofo_app.scenario_mode import scope_clause  # noqa: PLC0415 - the one isolation helper
    clause, params = scope_clause("s")
    sql = _WAITING_SQL.format(scope=clause, open="" if closed_too else _OPEN_LEG)
    found: dict[int, WaitingTrigger] = {}
    rows = (await conn.execute(text(sql), {**params, "sid": strategy_id})).all()
    for r in await _day_over(conn, rows, now or _now()):
        # one stop may be reached by two fires (its own leg's and the index exit's): one row, "continue" only when both
        # alerts say so, and the waiting time from the later one
        seen = found.get(int(r.id))
        found[int(r.id)] = WaitingTrigger(paper_trigger_store.ArmedTrigger(
            Trigger(int(r.id), int(r.strategy_id), r.kind, r.direction, Decimal(r.level),
                    None if r.contract_id is None else int(r.contract_id), r.underlying),
            r.user_ref, r.name, r.strategy_underlying),
            r.since if seen is None else max(seen.since, r.since),
            bool(r.continued) and (seen is None or seen.continued))
    return list(found.values())


async def reset_wait(conn: Any, user_ref: str) -> datetime.timedelta:
    """ADR-358: this user's ``adjustments.stop_reset_wait_minutes`` (own value, else the admin default): how long an
    UNANSWERED reached stop waits before it can be set again. A value that is missing, refused or unreadable is
    ``DEFAULT_RESET_WAIT`` (today's 5 minutes). The savepoint keeps a failed read from spoiling the caller's
    transaction: it never stops the reload that watches every other stop."""
    from ofo.adjustment.preferences import STOP_RESET_WAIT_MINUTES  # noqa: PLC0415

    from ofo_app import user_preferences_store  # noqa: PLC0415
    try:
        async with conn.begin_nested():
            values = await user_preferences_store.values_for(conn, user_ref)
        return datetime.timedelta(minutes=int(values[STOP_RESET_WAIT_MINUTES]))
    except Exception:  # noqa: BLE001 - any unreadable value is the default, and is said in the log
        _LOG.warning("the stop reset wait could not be read; the default is used", exc_info=True)
        return DEFAULT_RESET_WAIT


async def disarm_closed(conn: Any, strategy_id: int, still: Mapping[int, tuple[str, int]]) -> list[Any]:
    """Disarms every armed stop of the strategy that no longer applies, in the caller's transaction: with no leg open,
    every stop (index exits too); otherwise the leg stops of legs that are no longer open. A stop on a leg with units
    left stays armed. Returns EVERY trigger cancelled (the order answer lists the leg stops, as paper's does)."""
    from ofo_app import paper_trigger_store  # noqa: PLC0415
    gone = [r.trigger for r in await paper_trigger_store.list_for(conn, strategy_id)
            if r.fired_at is None and r.cancelled_at is None
            and (not still or (r.trigger.kind == "leg_stop" and r.trigger.contract_id not in still))]
    for trigger in gone:
        await paper_trigger_store.cancel(conn, strategy_id, trigger.id)
    return gone


async def end_closed_waits(conn: Any, strategy_id: int, still: Mapping[int, tuple[str, int]]) -> list[Any]:
    """ADR-333 (proposed), after a USER's order: a leg closed (or everything closed) ends its wait for good. Not part of
    ``disarm_closed``: a fire calls that with the fired leg left out, and that leg is still open. Returns the triggers
    whose wait ended, so the order's reply names them with the stops it cancelled."""
    from ofo_app import paper_trigger_store  # noqa: PLC0415
    ended = [w.armed.trigger for w in await waiting(conn, strategy_id, closed_too=True)
             if not still or (w.armed.trigger.kind == "leg_stop" and w.armed.trigger.contract_id not in still)]
    for t in ended:
        await paper_trigger_store.end_wait(conn, t)
    return ended


async def set_again_copies(conn: Any, strategy_id: int, old: Any, rows: Any) -> list[int]:
    """ADR-333, ADR-355 (proposed): the later copies of a reached or disarmed stop that was set again, armed or reached
    again and waiting, so a Cancel pressed on an out-of-date panel reaches the stop that stands now. A stop the USER
    saved later at the same level (it has a "stop" record) is a new stop, and so is everything after it. Only where a
    reached stop sent nothing (it left a "stop_fired" record); elsewhere there is none."""
    if old.fired_at is None and old.cancelled_at is None:
        return []
    records = await load(conn, strategy_id)
    if all(r.action != "stop_fired" for r in records):
        return []
    saved = {r.trigger_id for r in records if r.action == "stop"}
    held = {w.armed.trigger.id for w in await waiting(conn, strategy_id, closed_too=True)}
    later = sorted((r for r in rows if r.trigger.id > old.trigger.id
                    and dataclasses.replace(r.trigger, id=old.trigger.id) == old.trigger), key=lambda r: r.trigger.id)
    copies: list[int] = []
    for r in later:
        if r.trigger.id in saved:
            break
        if (r.fired_at is None and r.cancelled_at is None) or r.trigger.id in held:
            copies.append(r.trigger.id)
    return copies
