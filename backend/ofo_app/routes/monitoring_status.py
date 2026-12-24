"""GET /api/monitoring-state: whether each running trade is being watched (Lane Y item 1).

Spec basis: REQ-115 AC-4 / AC-6 (no usable price, or no worker heartbeat for 2 minutes: "Monitoring paused"),
REQ-049 line 38 (the badge and the grey "Health unknown" dot), REQ-165 lines 52 and 72, domain-model line 71 (the
strategy state does not change; only its monitoring status shows paused). One computation:
``monitoring_state.read_states`` (Lane J2); this module only words it. Every sentence is built here from the
catalogue; the page prints them. The page asks for the ids it shows (``?ids=1,2``, at most 50); the answer names each.
Answer states: active -> no badge, ``since_text`` only; paused -> badge, health dot word, reason sentence, since;
a running trade the worker does not name, a heartbeat older than 2 minutes, an unreadable snapshot -> paused, "Not being
watched"; an unknown status or reason code -> paused (fail closed, never healthy); no running trades -> empty list.
``watcher_line`` (ADR-340, PROPOSED): one plain line, with the worker's own heartbeat time, ONLY while that beat is
fresh, at least one asked trade is positively watched, none is one the worker does not list, cannot reach or failed to
check, none says the worker or its exit checks cannot be trusted, and no asked id was left out by the cap.
Writes nothing. Suggest-only (ADR-003)."""
from __future__ import annotations

import datetime
import logging
import re
from collections.abc import Mapping
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from ofo.errors import render
from ofo.errors.explanations import EXIT_NAME_TEXT, EXPLANATIONS, join_explanations, render_explanation
from ofo.timeutil import IST
from sqlalchemy import text

from ofo_app import feed_bus, feed_mode, scenario_mode, settings_store
from ofo_app import monitoring_state as ms
from ofo_app.api_models import ApiModel, CatalogueText, Identifier
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute
from ofo_app.routes.broker import current_user_ref

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
_SAFE = re.compile(r"[A-Za-z0-9_]{1,64}")  # ASCII only: the Identifier type's own pattern


class MonitoringOut(ApiModel):
    strategy_id: int
    watch_state: Literal["active", "paused"]
    reason: Identifier
    badge_text: CatalogueText | None
    health_text: CatalogueText | None
    reason_text: CatalogueText | None
    since_at: datetime.datetime | None
    since_text: CatalogueText | None
    #: ADR-362 (6): the exits of this trade that cannot run now, each with its reason; None = none is known
    exits_off_text: CatalogueText | None = None
    #: True: the worker still checks this trade's adjustment rules, although none of its exits can run now
    rules_checked: bool = False


class MonitoringListOut(ApiModel):
    strategies: list[MonitoringOut]
    watcher_line: CatalogueText | None


#: a trade paused for one of these puts the watcher itself in doubt, so no "running" line is said beside it
_DOUBT_REASONS = frozenset({ms.WORKERS_DOWN, ms.NO_BUS, ms.STATE_UNREADABLE, ms.NOT_LISTED, "disconnected",
                            "check_failed"})
_DOUBT_WHYS = frozenset({ms.INDEX_EXITS_NOT_RUN, ms.EXITS_NOT_CHECKED_YET, ms.BOOK_NOT_READ})


async def read_beat(now: datetime.datetime) -> datetime.datetime | None:
    """The worker's own heartbeat time, only while it is fresh (REQ-115 AC-6); None for no bus (no worker), an absent,
    late, unreadable or future stamp, or a store that cannot answer. The seam a test replaces."""
    if feed_mode.feed_mode() != feed_mode.BUS:
        return None
    client = feed_bus.new_client(feed_mode.redis_url())
    try:
        raw = await client.get(feed_bus.heartbeat_key())
    except Exception as exc:  # noqa: BLE001 - cannot read is never "running"
        log.warning("worker heartbeat could not be read: %s", type(exc).__name__)
        return None
    finally:
        await client.aclose()  # type: ignore[attr-defined]
    if feed_bus.judge_heartbeat(raw, now) != feed_bus.FRESH:
        return None
    return datetime.datetime.fromisoformat(raw.decode() if isinstance(raw, bytes) else raw)


def watcher_line(beat: datetime.datetime | None, found: Mapping[int, ms.Entry]) -> str | None:
    # a fresh beat alone says nothing about any trade: one must be positively watched (an empty answer has none)
    if beat is None or not any(e.status == ms.ACTIVE for e in found.values()) \
            or any(e.reason in _DOUBT_REASONS or e.why in _DOUBT_WHYS for e in found.values()):
        return None
    return render_explanation("monitoring_watcher_running", time=beat)


def _exit_off(x: ms.ExitOff, names: tuple[str, ...]) -> Any:
    """``names``: every exit that has this one's reason."""
    name = tuple(dict.fromkeys(n if n in EXIT_NAME_TEXT else "other" for n in names))
    if x.code.startswith("adjust_trigger_"):
        try:
            return render_explanation("monitoring_exit_off", exit=name, reason=render(x.code, **dict(x.slots)))
        except (KeyError, TypeError, ValueError):  # a reason this catalogue does not hold: still named, never dropped
            log.warning("monitoring state: the reason of an exit could not be worded: %s", x.code[:64])
    known = f"monitoring_exit_off_{x.code}"
    return render_explanation(known if known in EXPLANATIONS else "monitoring_exit_off_unknown", exit=name)


def exits_off_text(e: ms.Entry) -> Any:
    """ADR-362 (6): every exit that cannot run now, by name and with its reason. Said while the trade is being checked;
    a pause of everything (no price, market closed, no worker) has its own one reason and no list."""
    if not e.exits_off or not (e.status == ms.ACTIVE or e.worker_active or e.reason in ms.NO_EXIT_REASONS):
        return None
    names: dict[tuple, list[ms.ExitOff]] = {}
    for x in e.exits_off:  # one sentence per reason, with every exit it holds for
        names.setdefault((x.code, x.slots), []).append(x)
    lines = [_exit_off(xs[0], tuple(x.name for x in xs)) for xs in names.values()]
    return render_explanation("monitoring_exits_off", exits=join_explanations(lines, " "))


def compose(found: Mapping[int, ms.Entry], ids: list[int], now: datetime.datetime,
            unplanned: frozenset[int] = frozenset()) -> list[MonitoringOut]:
    """One answer per asked id, in order; an id with no entry, or an entry not clearly active, is paused. ``unplanned``:
    the asked ids with no plan; one the worker does not list reads the no-plan line (ADR-330 (11), (78)(d))."""
    out = []
    for sid in ids:
        e = found.get(sid) or ms.Entry(sid, ms.PAUSED, ms.NOT_LISTED, "", None)
        since = e.since.astimezone(IST) if e.since is not None else None
        clock = None if since is None else since.time().replace(second=0, microsecond=0)
        since_text = None if clock is None else render_explanation("monitoring_since", time=clock)
        if e.status == ms.ACTIVE:
            out.append(MonitoringOut(strategy_id=sid, watch_state="active", reason="active", badge_text=None,
                                     health_text=None, reason_text=None, since_at=since, since_text=since_text,
                                     exits_off_text=exits_off_text(e), rules_checked=True))
            continue
        code = ms.sentence_code(e)  # RA item 2 (N2): the why, else the reason, else unknown
        if f"monitoring_why_{code}" not in EXPLANATIONS:  # FD2 item 4: a code with no catalogue sentence yet
            code = "unknown"
        if code == ms.NOT_LISTED and sid in unplanned:
            code = "no_plan"
        reason = e.reason if _SAFE.fullmatch(e.reason or "") else "unknown"
        out.append(MonitoringOut(strategy_id=sid, watch_state="paused", reason=reason,
                                 badge_text=render_explanation("monitoring_badge"),
                                 health_text=render_explanation("monitoring_health_unknown"),
                                 reason_text=render_explanation(f"monitoring_why_{code}"),
                                 since_at=since, since_text=since_text, exits_off_text=exits_off_text(e),
                                 rules_checked=e.reason in ms.NO_EXIT_REASONS))
    return out


async def read_found(ids: list[int], now: datetime.datetime) -> dict[int, ms.Entry]:
    """The seam a test replaces: the Redis read. No bus (in-process feed) = no worker = every trade paused."""
    if feed_mode.feed_mode() != feed_mode.BUS:
        return {i: ms.Entry(i, ms.PAUSED, ms.NO_BUS, "", None) for i in ids}  # RA (TG): not "no worker": unknown
    client = feed_bus.new_client(feed_mode.redis_url())
    try:
        return await ms.read_states(client, ids, now)
    finally:
        await client.aclose()  # type: ignore[attr-defined]


Reader = Any


async def get_reader() -> Reader:
    return read_found


async def get_beat() -> Reader:
    return read_beat


async def reader_now(db: Any) -> datetime.datetime:
    """The clock the worker's stamps are judged on: the database's, or in scenario mode the scenario's own (the scenario
    worker stamps its heartbeat, state and results with it)."""
    scn = scenario_mode.current()
    if scn is None:
        return await settings_store.database_now(db)
    await scenario_mode.sync_frame(db, scn)
    return scn.clock()


MAX_IDS = 50


def asked_ids(raw: str) -> list[int]:
    """Every asked id: positive integers only, no repeats, in order; anything else is dropped."""
    out: list[int] = []
    for piece in raw.split(","):
        part = piece.strip()
        if part.isascii() and part.isdigit() and int(part) > 0 and int(part) not in out:
            out.append(int(part))
    return sorted(out)


def parse_ids(raw: str) -> list[int]:
    """The ids that are answered: at most MAX_IDS (the page treats an id the answer does not name as paused)."""
    return asked_ids(raw)[:MAX_IDS]


# Read here, not through playbook_store: it reaches the order code, which this route must not.
_HAS_PLAN = text("SELECT 1 FROM public.strategy_adjustment_plans p JOIN public.strategies s ON s.id = p.strategy_id "
                 "WHERE p.strategy_id = :strategy_id AND s.user_ref = :user_ref AND s.deleted_at IS NULL")


async def has_plan(db: Any, user_ref: str, strategy_id: int) -> bool:
    return (await db.execute(_HAS_PLAN, {"strategy_id": strategy_id, "user_ref": user_ref})).first() is not None


async def unplanned_of(db: Any, user_ref: str, found: Mapping[int, ms.Entry], ids: list[int]) -> frozenset[int]:
    """Of the ids the worker does not list, those with no plan. A failed read names none: the sentence then stays
    "the worker does not list this trade", never a guessed "No plan"."""
    out = set()
    try:
        for sid in ids:
            e = found.get(sid)
            if (e is None or e.reason == ms.NOT_LISTED) and not await has_plan(db, user_ref, sid):
                out.add(sid)
    except Exception:  # noqa: BLE001 - any failed read: claim nothing about a plan
        log.warning("monitoring state: the plans could not be read", exc_info=True)
        return frozenset()
    return frozenset(out)


@router.get("/api/monitoring-state", response_model=MonitoringListOut)
async def monitoring_state(db: Annotated[Any, Depends(get_db)], reader: Annotated[Reader, Depends(get_reader)],
                           beat_of: Annotated[Reader, Depends(get_beat)],
                           user_ref: Annotated[str, Depends(current_user_ref)],
                           ids: str = "") -> MonitoringListOut:
    ask = parse_ids(ids)
    if not ask:
        return MonitoringListOut(strategies=[], watcher_line=None)
    now = await reader_now(db)
    found = await reader(ask, now)
    # a trade past the cap was not looked at, so nothing is said about the watcher (ADR-340)
    line = None if len(asked_ids(ids)) > len(ask) else watcher_line(await beat_of(now), found)
    return MonitoringListOut(strategies=compose(found, ask, now, await unplanned_of(db, user_ref, found, ask)),
                             watcher_line=line)
