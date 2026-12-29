"""The paper stop-loss monitor: a live tick crossing an armed paper trigger records stop orders once (GC-TP step 7a).

Spec basis: REQ-109 AC-8 ("fires each trigger once (also across a restart)"); ADR-207 (5) (Conditional Exit on the
index - exit all legs - and a per-leg stop-loss, Sensibull screens 221-224); ADR-015 (stale is never live); ADR-119
(the market calendar); ADR-003 (decision-support wording); RD-121 (paper trades are stated plainly as not real).

One asyncio task, started by the app lifespan only when the live market is on, stopped on shutdown (the
catalogue_refresh pattern). It never reaches Zerodha: it records PAPER orders only, through paper_store.place
(tests_app/test_paper_order_door.py walks this module's import graph).

- Load: every armed trigger in ONE query (paper_trigger_store.armed), their strategies' orders in ONE query, their
  contracts in one batch; subscribes on the market's fan-out the index of every armed trigger (S-20), the contract of
  each leg stop and every open contract of a strategy with a conditional exit (prices read from the provider).
  Reloads when a route adds or cancels a trigger (``notify``), every ``RELOAD_SECONDS``, and when the market's feed
  object changes (a new login).
- On a quote: per-tick work is the armed triggers watching that instrument. Nothing fires outside market hours (a
  trigger set after hours arms at 09:15) or on a price that is not live (stops.crossed).
- A fire is ONE transaction: the open quantity is re-read; none open -> the strategy's (or the leg's) triggers are
  cancelled; a leg past its expiry waits, open, for its settlement price (ADR-362, proposed); any other open contract
  without a live price -> nothing is written, the trigger stays armed; otherwise ``claim_fire`` (no row -> it already
  fired elsewhere: nothing), then one stop order per contract still trading for its whole open quantity on the opposite
  side at its live price from ONE provider read (a leg stop: the tick's own price), and the alert row. A write that
  fails or times out rolls back and is logged by type; the next crossing tick retries. Never back-dated.
"""
from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import datetime
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

from ofo.engine.legs import Instrument
from ofo.errors.explanations import ExplanationText, render_explanation
from ofo.instruments.models import FUTURE_TYPE
from ofo.marketdata.quote import NormalizedQuote
from ofo.outcome import read_snapshot
from ofo.strategy.definition import display_contract
from ofo.tracking import paper, stops
from ofo.tracking.closing import Close, open_legs_to_close
from ofo.tracking.orderbook import net_positions
from ofo.tracking.paper_alert import ALERT_BODY_TEMPLATES, STOP_LINE_TEMPLATES, alert_body, stop_reason_at

# may_act.market_open is the ONE market-open rule (#740); the settings-reader guard names this file by line number
from ofo_app import actionable_alerts, may_act, monitoring_state, paper_exit, paper_store, tracked_contracts
from ofo_app import expired_legs as expired
from ofo_app import paper_leg_stops as leg_stops
from ofo_app import paper_trigger_store as triggers
from ofo_app.live_push import LiveFeed
from ofo_app.routes.outcome import SettingsReader, feed_scope, with_rate_in_force

log = logging.getLogger(__name__)
# ADR-330 (3)(b): a fired stop is raised through ofo_app.actionable_alerts.inform, never a table write of its own

RELOAD_SECONDS: Final = 60.0
POLL_SECONDS: Final = 0.5
FIRE_TIMEOUT_SECONDS: Final = 10.0

#: A leg-price reader: (feed, underlying, feed keys) -> each key's paper price answer, from ONE provider read.
LegPrices = Callable[[LiveFeed, str, Sequence[str]], Mapping[str, paper.Price]]
Sessions = Callable[[], Any]  # an async_sessionmaker: ``async with sessions() as session``


def provider_prices(feed: LiveFeed, underlying: str, keys: Sequence[str]) -> Mapping[str, paper.Price]:
    """The routes' price rule: one snapshot of the provider, each key's live-P&L price answer (paper.leg_price)."""
    ctx = feed.ctx
    snapshot = read_snapshot(ctx.provider, underlying, list(keys), ctx.clock(), ctx.rate, feed_scope(ctx),
                         quality=ctx.forward_quality)
    return {k: paper.leg_price(snapshot, k) for k in keys}


# Lane FE (28 Nov, review F2) - one judge for every armed exit. ``_exits_with_reading`` compares each exit with ONE
# reading: a feed tick (``on_quote``) or, every pass of ``step``, the newer of this feed's own live quote and the
# reading the worker used to call the trade watched (``monitoring_state.read_index`` / ``read_leg``: feed tick or REST
# stand-in, with its time). No reading within the age -> the exit is NOT evaluated and its trade is reported not run
# (``monitoring_state.ExitsPublisher``: the trade reads "Monitoring paused", never watched). No order is retried.
#: a crossed exit that could not run (no live leg price) is tried again from the polled reading no sooner than this
POLLED_RETRY_SECONDS: Final = 5.0
FIRST_LOAD_RETRY_SECONDS = 5.0  # a monitor that has never loaded its exits retries sooner than the reload period
#: a ``_Reading`` of this monitor's own feed quote (its ticks judge it); the worker's are "feed" / "rest"
OWN_FEED: Final = "own"
#: The kind an "exit could not run" message is stored under: the closest informational kind the alert table's kind
#: check allows (a kind of its own needs a migration).
EXIT_NOT_RUN_KIND: Final = "stop_fired"
#: How long a stop's fire waits for an index value the held feed does not show yet (``market_read``'s own hold)
INDEX_WAIT_SECONDS: Final = 1.0


#: Lane FE3 item 2: a reload that could not read the book (armed triggers, position kinds, orders) is tried again this
#: soon, and the last known watch list is kept for at most ``BOOK_UNREAD_MAX_S`` of failure (the same two minutes as the
#: heartbeat rule, ``monitoring_state.SNAPSHOT_STALE_S``): past it no exit is judged and every trade is reported
#: "not watched: could not read the book".
READ_RETRY_SECONDS: Final = 5.0
BOOK_UNREAD_MAX_S: Final = float(monitoring_state.SNAPSHOT_STALE_S)


def exit_not_run_rule(trigger_id: int) -> str:
    """The ONCE-A-DAY rule of the "exit could not run" message (ADR-330 (44)): one message per exit (trigger) per India
    day, however many blocked ticks that day. The rule is this id: ``actionable_alerts.inform_once_per_day`` writes the
    message only when no stored row of this id falls in the India day of the tick, so a restart cannot repeat it."""
    return f"info:exit_not_run:{trigger_id}"

#: #777 (REQ-100 AC-18, no tight retry): an "exit could not run" message whose write did not succeed is tried again no
#: sooner than this
TELL_RETRY_SECONDS: Final = 60.0
#: #777 (ADR-342, proposed): the contract states in which a price never comes back
_UNLISTED: Final = frozenset({"contract_retired", "contract_delisted", "token_reassigned"})

@dataclass(frozen=True)
class _NoPrice:
    """An exit that cannot run: the first contract without a live price (its price is stale, missing or unreadable)."""

    contract_id: int


@dataclass(frozen=True)
class _AllExpired:
    """An exit that cannot run: every leg it covers has expired and waits for its settlement price (ADR-362)."""

    contract_ids: tuple[int, ...]


_bus: Any = None  # the one Redis client of this process (created at first use)


def _bus_client() -> Any:
    """The bus client (Redis), or None when this process has no bus (in-process feed: no worker, no reading). One
    client per process; a test replaces this function."""
    global _bus  # noqa: PLW0603
    from ofo_app import feed_bus, feed_mode  # noqa: PLC0415 - late: only a bus process needs them
    if feed_mode.feed_mode() != feed_mode.BUS:
        return None
    if _bus is None:
        _bus = feed_bus.new_client(feed_mode.redis_url())
    return _bus


@dataclass(frozen=True)
class _Reading:
    """The one index value an exit is judged on: its quote time and where it came from (``OWN_FEED``, or the worker's
    "feed" tick / "rest" stand-in)."""

    value: Decimal
    at: datetime.datetime
    source: str


def _no_listener(_quote: Any) -> None:
    """The monitor drains its queue itself (fanout.drain); a tick alone calls nothing."""


@dataclass
class _Watch:
    armed: triggers.ArmedTrigger
    key: str


def _contract_text(found: tracked_contracts.TrackedContract) -> ExplanationText:
    """The contract as the messages name it. No stored row (#777, ADR-342): "a contract of this trade", so no message
    is ever lost for want of a name."""
    if found.stored is None:
        return render_explanation("paper_contract_of_this_trade")
    c = found.stored.listed.contract
    strike = None if c.instrument_type == FUTURE_TYPE else c.strike
    return display_contract((c.name, Instrument(c.instrument_type), strike, c.expiry))  # type: ignore[return-value]


#: kind of position -> the report's why for an armed exit this monitor does not judge (any other kind: not run).
#: Lane R1 (ADR-330 (73)): a REAL position's stops are judged like a paper one's (an alert and a record, no order), so
#: only a kind that could not be read is left unjudged.
_NOT_APPLICABLE_WHY: dict[str, str] = {}


class PaperMonitor:
    _held_count: int | None = None  # last logged count (class default: tests skip __init__)
    #: (monotonic time, stops judged: trigger ids) of the last pass's report (class default: tests skip __init__)
    _claim: tuple[float, frozenset[int]] | None = None
    #: trigger id -> (underlying, the contracts it would close), from the last reload (class default too)
    _exit_legs: Mapping[int, tuple[str, tuple[Any, ...]]] | None = None
    _real_strategies: frozenset[int] | set[int] = frozenset()  # class default: tests skip __init__
    def __init__(self, sessions: Sessions, feed: Callable[[], LiveFeed | None], *,  # noqa: PLR0913 - seams
                 read_settings: SettingsReader,
                 leg_prices: LegPrices = provider_prices,
                 reload_seconds: float = RELOAD_SECONDS, monotonic: Callable[[], float] | None = None,
                 index_wait: Any = None) -> None:
        self._sessions = sessions
        self._index_wait = index_wait  # a ``market_read.Wait`` (tests inject the clock); None: INDEX_WAIT_SECONDS
        self._told: dict[int, datetime.date] = {}  # trigger id -> India day it was told (a short cut, not the record)
        self._telling: dict[int, datetime.date] = {}  # written inside the fire now running, not yet committed
        self._tell_after: dict[int, float] = {}  # trigger id -> monotonic time before which no new write is tried
        # REQ-167 AC-4 (GC-SET step 5a): the risk-free rate and forward settings are read at each fire, never the
        # live feed's context captured when the socket started (which holds the registry default)
        self._read_settings = read_settings
        self._feed_source = feed
        self._leg_prices = leg_prices
        self._reload_seconds = reload_seconds
        self._monotonic = monotonic or asyncio.get_running_loop().time
        self._feed: LiveFeed | None = None
        self._feed_asked: LiveFeed | None = None  # the feed the last reload (even a failed one) was made for
        self._handle: int | None = None
        self._standing_feed: LiveFeed | None = None
        self._standing: list[int] = []  # the standing hold's fan-out handles (open paper legs + their indexes)
        self._watch: dict[str, list[_Watch]] = {}
        self._waiting: list[tuple[_Watch, datetime.datetime]] = []  # reached stops to set again
        self._reached_at: dict[int, datetime.datetime] = {}  # when each was reached: no older price sets it again
        self._exits: list[_Watch] = []  # every armed index exit, whether or not a feed holds its index
        self._index_age: datetime.timedelta | None = None  # the index age rule in force
        self._index_age_at: float | None = None  # monotonic time it was last read
        self._retry_at: dict[int, float] = {}  # trigger id -> monotonic time of its next polled attempt
        self._judged: dict[int, tuple[Decimal, datetime.datetime]] = {}  # trigger id -> the reading it last crossed on
        self._blocked: set[int] = set()  # trigger ids crossed on a reading that did not run (reported not run)
        self._worker_open: tuple[bool, datetime.datetime] | None = None  # item 6: the worker's answer and its instant
        self._carried: list[NormalizedQuote] = []  # ticks queued on a handle a reload replaced: judged, never lost
        self._exits_publisher: tuple[Any, monitoring_state.ExitsPublisher] | None = None
        self._dirty = True
        self._loaded_at: float | None = None
        self._real_strategies: set[int] = set()  # Lane R1: armed strategies whose kind read real at the last reload
        self._na_strategies: dict[int, str] = {}  # strategy -> why its armed exits are not judged here (review F2)
        self.not_applicable: dict[int, str] = {}  # trigger id -> the position kind that has no stops here (told once)
        self._ever_loaded = False  # review F3: no armed exit is known until a reload has succeeded; no claim is made
        self.book_unread_since: float | None = None  # FE3 item 2: monotonic time of the first failed reload in a row
        self.read_failures = 0  # reloads that could not read the book (the counter the tests and the log name)
        self.fires = 0
        self.failures = 0

    def notify(self) -> None:
        """A route added or cancelled a trigger: reload before the next quote is handled."""
        self._dirty = True

    def judged_stops(self) -> frozenset[int]:
        """The stops (trigger ids) the last pass judged, for a reader in this process (in-process feed:
        there is no bus to report on). The bus report's freshness rule: a claim older than
        ``monitoring_state.WATCH_FRESH_S`` is no claim. An index exit whose legs are not priced now is left out."""
        if self._claim is None or self._monotonic() - self._claim[0] > monitoring_state.WATCH_FRESH_S:
            return frozenset()
        return self._claim[1] - set(self._cannot_run([w for w in self._exits if w.armed.trigger.id in self._claim[1]]))

    def watched(self) -> dict[str, int]:
        return {k: len(v) for k, v in self._watch.items()}

    def book_unread_too_long(self) -> bool:
        """FE3 item 2: reloads have failed for longer than ``BOOK_UNREAD_MAX_S``: the kept watch list is no longer
        judged (a position kind that cannot be read is never stopped here, ADR-330 (64): fail closed)."""
        return self.book_unread_since is not None and self._monotonic() - self.book_unread_since > BOOK_UNREAD_MAX_S

    async def reload(self) -> None:
        """Armed triggers (one query), their orders (one query), contracts (one batch); resubscribes the fan-out.

        FE3 item 2: a read that fails (the database, ``strategy_store.kinds_of``) never empties the list: the last known
        watch is kept, the failure is counted and logged, and the next try is ``READ_RETRY_SECONDS`` away. The error
        goes on to the caller (``step`` and ``run_forever`` log it); only a failure that lasts longer than
        ``BOOK_UNREAD_MAX_S`` changes what the trades read (``book_unread_too_long``)."""
        self._dirty = False
        self._loaded_at = self._monotonic()
        self._feed_asked = self._feed_source()  # review F2: a failed first load must not look like a new feed
        try:
            await self._reload()
        except asyncio.CancelledError:
            raise
        except Exception:
            self.read_failures += 1
            if self.book_unread_since is None:
                self.book_unread_since = self._monotonic()
                log.warning("paper monitor: the book could not be read; the last watch is kept", exc_info=True)
            due_after = (self._reload_seconds if self._ever_loaded
                         else min(self._reload_seconds, FIRST_LOAD_RETRY_SECONDS))
            self._loaded_at = self._monotonic() - due_after + min(due_after, READ_RETRY_SECONDS)  # review F2
            raise
        self.book_unread_since = None

    async def _reload(self) -> None:
        feed = self._feed_source()
        async with self._sessions() as session:
            armed = await self._paper_only(session, await triggers.armed(session))
            waiting = await self._waiting_stops(session)
            orders = await triggers.orders_of(session, sorted({a.trigger.strategy_id for a in armed}))
            open_ids = {sid: _open(o) for sid, o in orders.items()}
            real = await self._real_legs(session, armed)
            for sid, legs in real.items():  # Lane R1: no paper book
                if not open_ids.get(sid):  # a held position's recorded paper legs win; a sent basket has none
                    open_ids[sid] = legs
            ids = sorted({a.trigger.contract_id for a in armed if a.trigger.contract_id is not None}
                         | {x.armed.trigger.contract_id for x in waiting if x.armed.trigger.contract_id is not None}
                         | {c for a in armed if a.trigger.kind == "conditional_exit"
                            for c in open_ids[a.trigger.strategy_id]}
                         | {c for legs in real.values() for c in legs})
            found = {c.contract_id: c for c in await tracked_contracts.resolve(session, ids)}
            watch: dict[str, list[_Watch]] = {}
            extra: set[str] = set()
            for a in armed:
                t = a.trigger
                if feed is None:
                    break
                index_key = feed.ctx.provider.index_id(a.underlying)  # type: ignore[attr-defined]
                if t.kind == "conditional_exit":
                    key = index_key
                    extra.update(k for k in (found[c].feed_key for c in open_ids[t.strategy_id]) if k is not None)
                else:
                    key = found[t.contract_id].feed_key  # type: ignore[index]
                if index_key is not None:
                    extra.add(index_key)  # S-20: an armed trigger holds its index: a fire's record carries its value
                if key is not None:
                    watch.setdefault(key, []).append(_Watch(a, key))
            self._watch = watch
            # what each exit would close (``_fire``: a leg stop its own contract; an index exit a real position's
            # still-open legs, else the book's)
            self._exit_legs = {a.trigger.id: (a.underlying, tuple(found[c] for c in (
                real.get(a.trigger.strategy_id, open_ids[a.trigger.strategy_id])
                if a.trigger.kind == "conditional_exit" else [a.trigger.contract_id]) if c is not None))
                for a in armed}
            # a waiting stop is priced but never judged as a stop: it makes no trade read "watched"
            # due at once after "continue", else the user's own wait past the fire (ADR-358, ``reset_wait``)
            waits = {u: await self._reset_wait(session, u)
                     for u in {x.armed.user_ref for x in waiting if not x.continued}}
            self._waiting = [] if feed is None else [
                (_Watch(x.armed, self._key_of(feed, x.armed, found)),
                 x.since if x.continued else x.since + waits[x.armed.user_ref]) for x in waiting]
            self._reached_at = {x.armed.trigger.id: x.since for x in waiting}
            extra.update(w.key for w, _ in self._waiting if w.key)
            self._exits = [_Watch(a, self._key_of(feed, a, found)) for a in armed]  # index exits AND leg stops
            live_ids = {w.armed.trigger.id for w in self._exits}
            self._judged = {k: v for k, v in self._judged.items() if k in live_ids}
            self._retry_at = {k: v for k, v in self._retry_at.items() if k in live_ids}
            self._blocked &= live_ids
            self._resubscribe(feed, sorted(set(watch) | extra))
            # hotfix 27 Nov (DB pool 2 on the PC): the hold's two reads use THIS session, not a second checkout
            await self._reload_hold(feed, found, session)  # AFTER the stop watch: a failed hold never unwatches a stop
        self._ever_loaded = True

    async def _real_legs(self, session: Any, armed: Sequence[triggers.ArmedTrigger]) -> dict[int, list[int]]:
        """Lane R1: the contracts of each armed REAL strategy, from its stored plan "as last read" (Q4 interim), for the
        index exits that watch its legs: the legs STILL OPEN by the one rule. A plan that cannot be read leaves its
        strategy out (leg stops still watch)."""
        out: dict[int, list[int]] = {}
        for a in armed:
            sid = a.trigger.strategy_id
            if sid in self._real_strategies and sid not in out:
                try:
                    async with session.begin_nested():  # a database error here must not abort the shared reload
                        out[sid] = list(await self._closing_legs(session, a))  # the ONE still-open rule
                except Exception:  # noqa: BLE001 - one unreadable plan never stops the others being watched
                    log.warning("paper monitor: the plan legs of real strategy %s could not be read", sid)
        return out

    async def _paper_only(self, session: Any, armed: Sequence[triggers.ArmedTrigger]) -> list[triggers.ArmedTrigger]:
        """ADR-330 (64): stops and alerts here cover PAPER trades only; a real position has no stop in this app. An
        armed trigger of a strategy whose position is real, or whose kind could not be read (fail closed), is never
        evaluated or fired: it is left as it is and told once as not applicable. One read for every armed strategy."""
        from ofo_app import position_kind, strategy_store  # noqa: PLC0415 - late: the one kind rule and its reader
        kinds = await strategy_store.kinds_of(session, sorted({a.trigger.strategy_id for a in armed}))
        # Lane RA2 item 8: a failed read RAISES from ``kinds_of`` (Lane FD4) and the last watch is kept
        # (``reload`` catches it). "Every kind unknown" was a guess at a failure: it is also what ONE missing
        # strategy row looks like, and it blinded every reload for ever. A missing row reads unknown for ITS trade
        # only (not watched, not fired, told once); every other trade keeps its watch.
        keep: list[triggers.ArmedTrigger] = []
        self._real_strategies = {sid for sid, k in kinds.items() if position_kind.takes_records(k)}
        self._na_strategies = {}
        for a in armed:
            kind = kinds.get(a.trigger.strategy_id, position_kind.UNKNOWN)
            if position_kind.is_judged(kind):  # Lane R1: a real position is judged too (alert + record)
                keep.append(a)
                self.not_applicable.pop(a.trigger.id, None)  # review F4: it reads paper again
                continue
            self._na_strategies[a.trigger.strategy_id] = _NOT_APPLICABLE_WHY.get(
                kind, monitoring_state.INDEX_EXITS_NOT_RUN)
            if a.trigger.id not in self.not_applicable:
                self.not_applicable[a.trigger.id] = kind
                log.info("paper trigger %s of strategy %s not applicable: the position is %s (ADR-330 (64))",
                         a.trigger.id, a.trigger.strategy_id, kind)
        live = {a.trigger.id for a in armed}
        self.not_applicable = {k: v for k, v in self.not_applicable.items() if k in live}
        return keep

    async def _read_index_age(self) -> None:
        """The index age rule in force (the one the worker's read applies), read at most once per reload period and
        only when a worker reading exists to be judged (a bus). A store that cannot answer leaves the last value; none
        yet means no worker reading is trusted (the exits then rest on this feed's own index)."""
        from ofo.settings import calc as settings_calc  # noqa: PLC0415 - late: read only when a bus holds a reading
        if self._index_age_at is not None and self._monotonic() - self._index_age_at < self._reload_seconds:
            return
        self._index_age_at = self._monotonic()
        try:
            windows = settings_calc.feed_windows(await self._read_settings())
        except Exception as exc:  # noqa: BLE001 - the age stays as it was; the exits are never judged on a guessed age
            log.error("paper monitor: the index age rule could not be read: %s", type(exc).__name__)
            return
        self._index_age = windows.index_quote_max_age

    @staticmethod
    def _key_of(feed: LiveFeed | None, a: triggers.ArmedTrigger,
                found: Mapping[int, tracked_contracts.TrackedContract]) -> str:
        """The feed key an armed trigger is judged on ("" = none: no feed, or the contract has no live feed key)."""
        if feed is None:
            return ""
        if a.trigger.kind == "conditional_exit":
            return feed.ctx.provider.index_id(a.underlying) or ""  # type: ignore[attr-defined]
        contract = found.get(a.trigger.contract_id) if a.trigger.contract_id is not None else None
        return (contract.feed_key if contract is not None else None) or ""

    async def _reload_hold(self, feed: LiveFeed | None, found: Mapping[int, tracked_contracts.TrackedContract],
                           session: Any) -> None:
        """Read (on the reload's own session) and apply the standing hold. A failure is logged and the LAST hold is kept
        (REQ-114, REQ-049)."""
        try:
            open_legs = await triggers.open_legs(session)
            standing = {c.contract_id: c for c in await tracked_contracts.resolve(
                session, sorted({cid for cid, _u in open_legs} - set(found)))}
            self._hold_open_legs(feed, self._standing_keys(feed, open_legs, {**standing, **found}))
        except Exception:  # the stops are already watched; the hold is retried at the next reload
            log.exception("paper monitor: the standing hold of open legs could not be refreshed; keeping the last hold")

    def _resubscribe(self, feed: LiveFeed | None, keys: list[str]) -> None:
        old_feed, old = self._feed, self._handle
        self._feed, self._handle = feed, None
        if feed is not None and keys:
            self._handle = feed.fanout.subscribe(_no_listener, keys)  # new first: no vendor unsubscribe/resubscribe
        if old_feed is not None and old is not None:
            self._carried.extend(old_feed.fanout.drain(old))  # ticks the old handle still holds are judged, not dropped
            old_feed.fanout.unsubscribe(old)

    @staticmethod
    def _standing_keys(feed: LiveFeed | None, open_legs: Sequence[tuple[int, str]],
                       contracts: Mapping[int, tracked_contracts.TrackedContract]) -> list[str]:
        """The feed keys of every open paper leg and its index (the standing hold's set)."""
        if feed is None:
            return []
        keys: set[str] = set()
        for contract_id, underlying in open_legs:
            found = contracts.get(contract_id)
            if found is not None and found.feed_key is not None:
                keys.add(found.feed_key)
            index_key = feed.ctx.provider.index_id(underlying)  # type: ignore[attr-defined]
            if index_key is not None:
                keys.add(index_key)
        return sorted(keys)

    def _hold_open_legs(self, feed: LiveFeed | None, keys: list[str]) -> None:
        """STANDING hold (REQ-133; REQ-118): every open paper leg and its index stay subscribed for as long as the
        strategy is open, not only while a trigger is armed, so a request's own hold-and-read releases only ITS
        reference and never parks the quote (the fan-out unsubscribes the vendor only when the last holder leaves).
        New holds first, old after: no vendor unsubscribe/resubscribe. An id the feed cannot hold (an expired
        contract has no token) is skipped on its own; it never drops the others."""
        old_feed, old = self._standing_feed, self._standing
        new: list[int] = []
        try:
            if feed is not None and keys:
                try:
                    new = [feed.fanout.subscribe(_no_listener, keys, max_queue=1)]  # never drained: keep one quote
                except KeyError:
                    for key in keys:
                        with contextlib.suppress(KeyError):
                            new.append(feed.fanout.subscribe(_no_listener, [key], max_queue=1))
        except BaseException:
            for handle in new:  # a half-made new set is released; the OLD hold stays as it was
                feed.fanout.unsubscribe(handle)  # type: ignore[union-attr]
            raise
        self._standing_feed, self._standing = feed, new
        if len(keys) != self._held_count:  # hotfix 27 Nov: one line per change, not per reload
            self._held_count = len(keys)
            log.info("paper monitor holds %d feed keys (open legs + indexes)", len(keys))
        if old_feed is not None:
            for handle in old:
                with contextlib.suppress(Exception):
                    old_feed.fanout.unsubscribe(handle)

    def close(self) -> None:
        self._resubscribe(None, [])
        self._hold_open_legs(None, [])

    async def step(self) -> int:
        """One pass: reload when due, then handle every queued quote in arrival order. Returns the fires recorded."""
        if self._dirty or self._feed_source() is not self._feed_asked or self._loaded_at is None or \
                self._monotonic() - self._loaded_at >= (self._reload_seconds if self._ever_loaded
                                                        else min(self._reload_seconds, FIRST_LOAD_RETRY_SECONDS)):
            try:
                await self.reload()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - FE3 item 2: the kept watch goes on being judged this pass
                log.error("paper monitor reload failed: %s", type(exc).__name__)
        fired = 0
        await self._read_worker_clock()
        carried, self._carried = self._carried, []
        for quote in carried:
            fired += await self.on_quote(quote)
        if self._feed is not None and self._handle is not None:
            for quote in self._feed.fanout.drain(self._handle):
                fired += await self.on_quote(quote)
        if not self._ever_loaded:  # nothing loaded: no exit is known, so no claim is made (review F3)
            return fired
        return fired + await self._index_pass()

    async def _read_worker_clock(self) -> None:
        """Lane B1b item 6: once per pass, the worker's market answer from its snapshot (None = use only this clock)."""
        client = _bus_client()
        now = self._feed.ctx.clock() if self._feed is not None else datetime.datetime.now(datetime.UTC)
        self._worker_open = await monitoring_state.read_market_open(client, now) if client is not None else None

    def _market_open(self, ctx: Any, now: datetime.datetime) -> bool:
        """The ONE market-open answer of this process (#740 ``may_act.market_open``), at the monitor's fresh instant:
        the close and the open are never delayed by the worker (Opus review F1: a worker "closed" of 09:14:58 must not
        block a stop at 09:15:01). The worker's answer counts only as a real disagreement about ITS OWN instant: it
        said closed while this process's rule says OPEN at that same instant (two calendars: strict side wins)."""
        if not may_act.market_open(ctx, now):
            return False
        worker = self._worker_open
        if worker is None or worker[0]:
            return True
        return not may_act.market_open(ctx, worker[1])

    async def _waiting_stops(self, session: Any) -> list[Any]:
        from ofo_app import real_action_store  # noqa: PLC0415 - late, like the fire
        feed = self._feed_source()  # ADR-358: "until the end of that day" is judged on the market clock
        return await real_action_store.waiting(session, now=None if feed is None else feed.ctx.clock())

    @staticmethod
    async def _reset_wait(session: Any, user_ref: str) -> datetime.timedelta:
        from ofo_app import real_action_store  # noqa: PLC0415 - late, like the fire
        return await real_action_store.reset_wait(session, user_ref)

    async def _set_again(self, a: triggers.ArmedTrigger) -> None:
        """One transaction under the strategy lock; what still waits is read again there."""
        from ofo_app import strategy_store  # noqa: PLC0415 - late, like the fire
        t = a.trigger
        async with self._sessions() as session, session.begin():
            await strategy_store.lock_strategy(session, a.user_ref, t.strategy_id)
            if all(x.armed.trigger.id != t.id for x in await self._waiting_stops(session)):
                return  # answered "exit", closed, replaced or set elsewhere meanwhile
            await triggers.add(session, t.strategy_id, triggers.NewTrigger(
                t.kind, t.direction, t.level, contract_id=t.contract_id, underlying=t.underlying,
                close_wing=t.close_wing))

    async def _rearm_pass(self, feed: LiveFeed, now: datetime.datetime,
                          readings: monitoring_state.Readings | None) -> None:
        """The polled reading of each reached stop whose waiting time is over (a tick is judged in ``on_quote``)."""
        for w, after in tuple(self._waiting):
            if now < after:
                continue
            t = w.armed.trigger
            reading = await (self._index_reading(feed, w.armed.underlying, now, readings)
                             if t.kind == "conditional_exit" else self._leg_reading(feed, w.key, now, readings))
            # the worker's price is used only if it is not older than the fire (this feed's own quote is its latest)
            if reading is not None and (reading.source == OWN_FEED
                                        or reading.at >= self._reached_at.get(t.id, reading.at)):
                await self._rearm_if_back(w, reading.value, now)

    async def _rearm_if_back(self, w: _Watch, value: Decimal, now: datetime.datetime) -> bool:
        """ADR-330 (70), ADR-333 (proposed): set the reached stop again, at the same level, once the waiting time is
        over and the price is back on the safe side (a price still past it would fire at once, over and over).
        True: set."""
        a, t = w.armed, w.armed.trigger
        if stops.crossed(t, paper.Price(w.key, paper.LIVE, value, now)):
            return False
        try:  # bounded like a fire: a held row lock never stalls the judging of every other stop
            await asyncio.wait_for(self._set_again(a), FIRE_TIMEOUT_SECONDS)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - rolled back: still waiting, tried again on the next reading
            log.error("paper trigger %s not set again: %s", t.id, type(exc).__name__)
            return False
        self._waiting = [(x, after) for x, after in self._waiting if x.armed.trigger.id != t.id]
        self._dirty = True
        return True

    async def on_quote(self, quote: NormalizedQuote) -> int:
        watching = self._watch.get(quote.instrument_id) or []
        waiting = [(w, after) for w, after in self._waiting if w.key == quote.instrument_id]
        if not (watching or waiting) or self._feed is None or self.book_unread_too_long():
            return 0
        now = self._feed.ctx.clock()
        if not self._market_open(self._feed.ctx, now):  # the ONE market rule (own clock; see ``_market_open``)
            return 0
        try:
            price = paper.price_of(quote, quote.instrument_id)
        except ValueError:  # a price finer than a paisa is never stored
            return 0
        if price.price is None:  # a stale or missing price is not a reading
            return 0
        again = False
        for w, after in waiting:
            if now >= after:
                again = await self._rearm_if_back(w, price.price, now) or again
        if again:  # the stop just set watches from the NEXT quote, which may be in this same batch
            try:
                await self.reload()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - the next pass reads again
                log.error("paper exits not read after a stop was set again: %s", type(exc).__name__)
                self._dirty = True
            watching = self._watch.get(quote.instrument_id) or []
        # a tick is one reading: the same judge as the polled reading (index exits and leg stops alike)
        return await self._exits_with_reading(watching, _Reading(price.price, quote.timestamp, "feed"), now,
                                              polled=False)

    async def _exits_with_reading(self, watches: Sequence[_Watch], reading: _Reading | None, now: datetime.datetime,
                                  *, polled: bool) -> int:
        """THE one judge of index exits (review F2): each exit is compared with ``reading`` and fires when crossed. No
        reading (None) -> nothing is evaluated; the caller reports the trade as not run. ``polled``: a reading
        that crossed an exit which then did not run (no live leg price: the exit stays armed, the message is told once a
        day) is not judged again by a pass for ``POLLED_RETRY_SECONDS``, so a quiet feed never makes a database
        transaction every pass; a tick is always judged."""
        if reading is None:
            return 0
        fired = 0
        stamp = (reading.value, reading.at)
        for w in tuple(watches):
            tid = w.armed.trigger.id
            if polled and self._judged.get(tid) == stamp and self._retry_at.get(tid, 0.0) > self._monotonic():
                continue  # this very reading was judged (a tick, or an earlier pass) and could not run: not yet again
            price = paper.Price(w.key or w.armed.underlying, paper.LIVE, reading.value, reading.at)
            if not stops.crossed(w.armed.trigger, price):
                self._blocked.discard(tid)  # not crossed on this reading: nothing is waiting to run
                continue
            self._judged[tid] = stamp
            self._retry_at[tid] = self._monotonic() + POLLED_RETRY_SECONDS
            if await self._fire_guarded(w, price, now):
                fired += 1
                self._blocked.discard(tid)
            else:
                self._blocked.add(tid)  # crossed and not run (no live leg price here, a failed write): reported
        return fired

    async def _index_reading(self, feed: LiveFeed, underlying: str, now: datetime.datetime,
                             readings: monitoring_state.Readings | None) -> _Reading | None:
        """The index reading an exit of ``underlying`` is judged on: the newer of this feed's own live index and the
        reading the worker used (never an older one over a newer one; none within the age -> None). Both are live by the
        one age rule: this feed's quote by its health, the worker's by ``index_quote_max_age`` from its own time."""
        own = None
        held = self._index_now(feed, underlying)
        if held is not None and held.price is not None and held.at is not None \
                and held.at - now <= monitoring_state.FUTURE_SKEW:  # a quote stamped in the future is no reading
            own = _Reading(held.price, held.at, OWN_FEED)
        worker = None
        if readings is not None and self._index_age is not None:
            found = readings.index(underlying, now, self._index_age)
            if found is not None and _is_paise(found.value):
                worker = _Reading(found.value, found.at, found.source)
        if own is not None and (worker is None or worker.at <= own.at):
            return own
        return worker

    async def _leg_reading(self, feed: LiveFeed, key: str, now: datetime.datetime,
                           readings: monitoring_state.Readings | None) -> _Reading | None:
        """The reading a leg-price exit on ``key`` is judged on: the newer of this feed's own live quote of that
        contract and the price the worker used (``monitoring_state.read_leg``); none -> None (not evaluated and
        reported)."""
        own = None
        held = getattr(feed.ctx.provider, "held_quote", None)
        if held is not None and key:
            try:
                quote = held(key, now)
                answer = paper.price_of(quote, key)
            except ValueError:
                answer, quote = None, None
            if answer is not None and paper.is_live(answer) and answer.price is not None \
                    and quote.timestamp is not None and quote.timestamp - now <= monitoring_state.FUTURE_SKEW:
                own = _Reading(answer.price, quote.timestamp, OWN_FEED)
        worker = None
        if readings is not None and key:
            found = readings.leg(key, now)
            if found is not None and _is_paise(found.value):
                worker = _Reading(found.value, found.at, found.source)
        if own is not None and (worker is None or worker.at <= own.at):
            return own
        return worker

    async def _index_pass(self) -> int:
        """Every pass: judge every armed exit (index exits and leg stops) on its reading through the one judge
        (``_exits_with_reading``), and report to ``monitoring_state`` which trades' exits were NOT evaluated.
        Market closed: nothing is expected to be evaluated (a trigger set after hours arms at 09:15); the report
        names only the strategies whose stops do not apply here (a real position, a kind not read)."""
        feed = self._feed
        now = feed.ctx.clock() if feed is not None else datetime.datetime.now(datetime.UTC)
        not_run: dict[int, str] = {}
        judged: list[_Watch] = []
        unread: set[int] = set()  # trigger ids with no reading at this pass: not said to be judged
        fired = 0
        if self.book_unread_too_long() or feed is None:  # FE3 item 2: no list that cannot be confirmed is judged
            not_run = self._not_judged()
        elif self._market_open(feed.ctx, now):
            judged = list(self._exits)
            client = _bus_client()
            readings = None
            # the worker's prices: one read of its snapshot per pass
            if client is not None and (judged or self._waiting):
                await self._read_index_age()
                readings = await monitoring_state.read_readings(client, now)
            groups: dict[tuple[str, str], list[_Watch]] = {}
            for w in judged:
                kind = w.armed.trigger.kind
                groups.setdefault((kind, w.armed.underlying if kind == "conditional_exit" else w.key), []).append(w)
            for (kind, subject), group in sorted(groups.items()):
                reading = await (self._index_reading(feed, subject, now, readings) if kind == "conditional_exit"
                                 else self._leg_reading(feed, subject, now, readings))
                if reading is None:
                    not_run.update({w.armed.trigger.strategy_id: _why_of(w) for w in group})
                    unread.update(w.armed.trigger.id for w in group)
                elif reading.source != OWN_FEED:  # this feed's own quote is judged tick by tick (``on_quote``), once
                    fired += await self._exits_with_reading(group, reading, now, polled=True)
            self._report_blocked(judged, not_run)
            await self._rearm_pass(feed, now, readings)
        self._report_not_applicable(not_run)  # FE4 (N3): the one place, whatever the branch (open, closed, no feed)
        await self._report_exits(judged, not_run, unread, now)
        return fired

    def _cannot_run(self, watches: Sequence[_Watch]) -> dict[int, str]:
        """Trigger id -> why, for each exit that could not run if crossed now, by ``_fire``'s own rule: the contracts it
        would close that have not expired (ADR-362: an expired leg waits, it holds nothing back) must be live
        contracts, and an index exit needs a live price here for each. Every contract expired: nothing is left to exit.
        Read only where a claim is told (the words; the trigger is still compared with every reading). A failed read:
        no claim."""
        feed = self._feed
        now = feed.ctx.clock() if feed is not None else datetime.datetime.now(datetime.UTC)
        out: dict[int, str] = {}
        needs: dict[int, tuple[str, set[str]]] = {}
        for w in watches:
            tid = w.armed.trigger.id
            underlying, legs = (self._exit_legs or {}).get(tid, ("", ()))
            live = [c for c in legs if not expired.is_past_expiry(c, now)]
            if legs and not live:
                out[tid] = monitoring_state.LEG_EXPIRED
            elif feed is None or any(c.state != tracked_contracts.LIVE or c.feed_key is None for c in live):
                out[tid] = monitoring_state.EXIT_NOT_PRICED
            elif w.armed.trigger.kind == "conditional_exit":
                needs[tid] = underlying, {c.feed_key for c in live}
        wanted: dict[str, set[str]] = {}
        for underlying, keys in needs.values():
            wanted.setdefault(underlying, set()).update(keys)
        priced: set[str] = set()
        for underlying, keys in wanted.items():
            if not keys:
                continue
            try:
                answers = self._leg_prices(feed, underlying, sorted(keys))
                priced |= {k for k, p in answers.items() if paper.is_live(p) and p.price is not None}
            except Exception as exc:  # noqa: BLE001 - a reader that cannot answer: no claim
                log.warning("paper monitor: the exit legs' prices could not be read: %s", type(exc).__name__)
        out.update((tid, monitoring_state.EXIT_NOT_PRICED) for tid, (_u, keys) in needs.items() if keys - priced)
        return out

    def _not_judged(self) -> dict[int, str]:
        """Every exit of the list is reported not run: no feed, or the book unread for longer than allowed (the real
        positions' old stops are added by ``_index_pass``, never left to the worker's "watched")."""
        unread = self.book_unread_too_long()
        return {w.armed.trigger.strategy_id: monitoring_state.BOOK_NOT_READ if unread else _why_of(w)
                for w in self._exits}

    def _report_blocked(self, judged: Sequence[_Watch], not_run: dict[int, str]) -> None:
        """Crossed on a reading but not run: the trade is not being checked through to the exit."""
        for w in judged:
            if w.armed.trigger.id in self._blocked:
                not_run.setdefault(w.armed.trigger.strategy_id, monitoring_state.EXIT_NOT_PRICED)

    def _report_not_applicable(self, not_run: dict[int, str]) -> None:
        """Review F2: a strategy whose armed exit is not judged here (a real position, or a kind that could not be read)
        is named in the report, so the trade never reads "watched" because of silence."""
        for sid, why in self._na_strategies.items():
            not_run.setdefault(sid, why)

    async def _report_exits(self, judged: Sequence[_Watch], not_run: Mapping[int, str], unread: set[int],
                            now: datetime.datetime) -> None:
        """The monitor's one write of which trades' exits it is (or is not) judging; never raises. ``not_run`` answers
        per trade (the badge); the stops claimed answer per stop: loaded, with a reading this pass (an index exit:
        a price for every leg it closes too), not crossed and left unrun, and of a trade whose exits are judged here."""
        watching = {w.armed.trigger.strategy_id for w in judged}
        stops_judged = frozenset(
            w.armed.trigger.id for w in judged
            if w.armed.trigger.id not in unread and w.armed.trigger.id not in self._blocked
            and w.armed.trigger.strategy_id not in self._na_strategies)
        self._claim = (self._monotonic(), stops_judged)
        client = _bus_client()
        if client is None:
            return
        if self._exits_publisher is None or self._exits_publisher[0] is not client:
            self._exits_publisher = (client, monitoring_state.ExitsPublisher(client))
        why = self._cannot_run(judged)
        await self._exits_publisher[1].publish(watching, not_run, now, armed={
            w.armed.trigger.id: monitoring_state.Armed(
                w.armed.trigger.strategy_id,
                monitoring_state.INDEX_EXIT if w.armed.trigger.kind == "conditional_exit"
                else monitoring_state.LEG_STOP,
                self._why_not(w, unread, why.get(w.armed.trigger.id, ""))) for w in judged})

    def _why_not(self, w: _Watch, unread: set[int], cannot: str) -> str:
        """Why a loaded exit is not claimed; "" = it is judged now and could run (the same rule as ``stops_judged``)."""
        a = w.armed.trigger
        if a.strategy_id in self._na_strategies:
            return self._na_strategies[a.strategy_id]
        if cannot == monitoring_state.LEG_EXPIRED:
            return cannot  # it has no price BECAUSE it expired: that is the reason said
        return _why_of(w) if a.id in unread else cannot or (
            monitoring_state.EXIT_NOT_PRICED if a.id in self._blocked else "")

    async def _fire_guarded(self, w: _Watch, price: paper.Price, now: datetime.datetime) -> bool:
        self._telling = {}
        try:
            done = await asyncio.wait_for(self._fire(w, price, now), FIRE_TIMEOUT_SECONDS)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - a database failure or timeout; rolled back, retried on the next tick
            self.failures += 1
            log.error("paper trigger %s not fired: %s", w.armed.trigger.id, type(exc).__name__)
            return False
        self._told.update(self._telling)  # the fire's transaction committed: its message is stored (#777)
        for tid in self._telling:
            self._tell_after.pop(tid, None)  # the retry wait is for a write that did not succeed
        if done is None:
            return False
        fired, cancelled = done["fired"], done["cancelled"]
        finished = fired | cancelled  # fired, already fired, or cancelled: never watched again
        for key, items in tuple(self._watch.items()):
            self._watch[key] = [i for i in items if i.armed.trigger.id not in finished]
        self._exits = [i for i in self._exits if i.armed.trigger.id not in finished]
        self._dirty = True
        return w.armed.trigger.id in fired

    async def _fire(self, w: _Watch, price: paper.Price,  # noqa: C901, PLR0911 - one answer per way a fire can end
                    now: datetime.datetime) -> dict[str, set[int]] | None:
        """One transaction (module docstring). None = keep armed; else the ids now fired or cancelled."""
        a, t = w.armed, w.armed.trigger
        feed = self._feed
        if feed is None:
            return None
        # the settings in force at THIS tick (one read; a store that cannot answer raises: the fire is not recorded
        # and the next crossing tick retries, never priced on a held or default rate)
        feed = LiveFeed(await with_rate_in_force(feed.ctx, self._read_settings), feed.fanout)
        from ofo_app import position_kind  # noqa: PLC0415 - late: the one kind rule
        async with self._sessions() as session, session.begin():
            kind = await self._kind_in_fire(session, t.strategy_id)
            if position_kind.takes_records(kind):  # Lane R1: no paper order, no broker call: alert + record
                return await self._fire_real(session, w, price, now, feed)
            if not position_kind.is_paper(kind):
                self._skipped_not_paper(a)  # RA (Z2 T1): left armed, and said: never a silent skip
                return None  # review F5: the kind is read again in the fire; unreadable = left armed
            book = await self._book_in_fire(session, a)
            open_net = {int(p.instrument_id): p.net_quantity
                        for p in net_positions([o.order.as_paper() for o in book], {}).positions if p.net_quantity}
            if not open_net:
                return {"cancelled": set(await triggers.cancel(session, t.strategy_id)), "fired": set()}
            if t.kind == "leg_stop" and t.contract_id not in open_net:
                return {"cancelled": set(await triggers.cancel(session, t.strategy_id, t.id)), "fired": set()}
            asked = [t.contract_id] if t.kind == "leg_stop" else sorted(open_net)
            found = {c.contract_id: c for c in await tracked_contracts.resolve(
                session, sorted(open_net) if t.close_wing else asked)}
            targets, gone = expired.split(asked, found, now)  # ADR-362: an expired leg waits for its settlement
            # ADR-257: resolved at FIRE time from the open book; ``kept``: a wing another sold leg needs (ADR-345 (2))
            wing, wing_quantity, kept = self._wing_now(t, open_net, found) if targets else (None, 0, False)
            worker: dict[int, _Reading] = {}
            if wing is not None:
                targets.append(wing)
                asked = [*asked, wing]
                worker = await self._worker_leg_reading(wing, found, now)
            prices = (self._exit_prices(feed, a, w, price, targets, found, worker) if targets
                      else _AllExpired(tuple(gone)))
            if not isinstance(prices, dict):  # a contract without a live price: not yet, the trigger stays armed
                return await self._not_run(session, a, prices, found, now)  # #732: told once a day, never blocks
            texts = {c: _contract_text(found[c]) for c in asked}
            reason = stop_reason_at(self._reason(t, texts), a.underlying, await self._index_at_fire(feed, a, price))
            # the door: the strategy lock FIRST, the net read under it (a lot added since the look above is closed
            # too), then the claim, then the write (a stop: never a first fill)
            done = await paper_exit.exit_strategy(
                session, user_ref=a.user_ref, strategy_id=t.strategy_id, kind="stop", prices=prices, placed_at=now,
                only=[t.contract_id] if t.kind == "leg_stop" else (
                    lambda net: sorted(c for c in net if c not in gone)), reason=str(reason), trigger_id=t.id,
                closes="locked" if wing is None else self._wing_closes(t.contract_id, wing, open_net, wing_quantity),
                before_write=lambda: triggers.claim_fire(session, t.id),
                write=lambda orders: paper_store.place(session, a.user_ref, t.strategy_id, orders, entry=None))
            if not isinstance(done, paper_exit.Exited):
                return await self._not_written(session, t, done)
            stored = done.book
            # D-02: the stored (buys first) order
            recorded = [o.order.contract_id for o in stored if o.order.trigger_id == t.id]
            body = alert_body(reason, [(texts[c], prices[c]) for c in recorded], names_contract=t.kind == "leg_stop")
            # #757: judged on the book the door exited (read under the lock), not on the look before it
            held_then = [o for o in done.book if o.order.trigger_id != t.id]
            net_then = {int(p.instrument_id): p.net_quantity
                        for p in net_positions([o.order.as_paper() for o in held_then], {}).positions if p.net_quantity}
            # judged on the same locked book: a leg settled since the look above no longer waits
            line = expired.exit_line(net_then, found, ([c for c in targets if c in net_then],
                                                       [c for c in gone if c in net_then]), texts, exited=True)
            # ADR-257: the one-leg max-loss figure is not true once the wing went too, so no line then
            if line is None and wing is None:
                line = await self._max_loss_line(session, a, t, held_then, net_then, prices, now, texts)
            if t.close_wing and wing is None:  # ADR-257: the message says why only the sold leg closed
                why = "paper_stop_wing_kept" if kept else "paper_stop_wing_gone"
                line = (render_explanation(why) if line is None
                        else render_explanation(f"{why}_with_line", line=line))
            # ADR-330 (3b), owner Q2: the fired exit is an informational message (History + pop-up, never the bell),
            # raised through the one alert module in this same transaction
            values: dict[str, Any] = {"body": body} if line is None else {"body": body, "line": line}
            await actionable_alerts.inform(
                session, a.user_ref, t.strategy_id, "stop_fired",
                "stop_fired_note" if line is None else "stop_fired_note_with_line", values, at=now,
                restore={"body": ALERT_BODY_TEMPLATES, "line": STOP_LINE_TEMPLATES})
            # ADR-362: only expired legs are left, and no exit can act on them: the other triggers go, as they do when
            # an exit leaves the strategy flat (ADR-317 (4))
            rest = set(await triggers.cancel(session, t.strategy_id)) if gone else set()
        self.fires += 1
        return {"fired": {t.id}, "cancelled": rest}

    @staticmethod
    async def _book_in_fire(session: Any, a: triggers.ArmedTrigger) -> Any:
        if a.trigger.close_wing:  # ADR-257: the wing and both quantities are read and closed under the strategy lock
            from ofo_app import strategy_store  # noqa: PLC0415 - late, like the kind reader
            await strategy_store.lock_strategy(session, a.user_ref, a.trigger.strategy_id)
        return await paper_store.load(session, a.trigger.strategy_id)

    def _skipped_not_paper(self, a: triggers.ArmedTrigger) -> None:
        """RA (Z2 review T1): the fire's own kind read said "not paper" (or could not answer) for a crossed stop. It
        stays armed; it is logged ONCE, listed as not applicable and its trade is named in the next report (the badge
        says why), instead of the trade reading watched while its stop is skipped."""
        sid, tid = a.trigger.strategy_id, a.trigger.id
        self._na_strategies[sid] = _NOT_APPLICABLE_WHY.get("unknown", monitoring_state.INDEX_EXITS_NOT_RUN)
        if tid not in self.not_applicable:
            self.not_applicable[tid] = "unknown"
            log.warning("paper trigger %s of strategy %s not fired: its position kind did not read paper at the "
                        "crossing (left armed, ADR-330 (64))", tid, sid)

    async def _fire_real(self, session: Any, w: _Watch, price: paper.Price, now: datetime.datetime,
                         feed: LiveFeed) -> dict[str, set[int]] | None:
        """Lane R1 (ADR-330 (73), ADR-281): a stop reached on a REAL position raises its alert ONCE and stores ONE
        ``stop_fired`` record. It writes no paper order and calls no broker endpoint: the position, its quantity and its
        P&L stay the broker's figure. The legs are the stored plan's, "as last read" (Q4 interim). The claim is the
        paper path's (``claim_fire``: once per trigger); a stop another process claimed first stores nothing."""
        from ofo_app import real_action_store, strategy_store  # noqa: PLC0415 - late, like the kind reader
        a, t = w.armed, w.armed.trigger
        # the strategy row lock FIRST, as the paper door (``paper_exit.exit_strategy``): the legs and records are read
        # under it, so an exit or a roll in flight is seen whole, and no trigger row is claimed before the lock
        await strategy_store.lock_strategy(session, a.user_ref, t.strategy_id)
        legs = await self._closing_legs(session, a)  # the legs STILL OPEN, by the one rule
        asked = [t.contract_id] if t.kind == "leg_stop" else sorted(legs)
        if not legs or (t.kind == "leg_stop" and t.contract_id not in legs):
            # nothing this stop covers is open any more (the user exited it, or another stop closed it): no record, no
            # alert; every stop that no longer applies is disarmed, never left to alert for a closed position
            gone = await real_action_store.disarm_closed(session, t.strategy_id, legs)
            return {"cancelled": {x.id for x in gone} | {t.id}, "fired": set()}
        found = {c.contract_id: c for c in await tracked_contracts.resolve(session, asked)}
        targets, waiting = expired.split(asked, found, now)  # ADR-362, as the paper path
        prices = (self._exit_prices(feed, w.armed, w, price, targets, found) if targets
                  else _AllExpired(tuple(waiting)))
        if not isinstance(prices, dict):  # a contract without a live price: not yet, the trigger stays armed
            return await self._not_run(session, a, prices, found, now)
        texts = {c: _contract_text(found[c]) for c in asked}
        reason = stop_reason_at(self._reason(t, texts), a.underlying, await self._index_at_fire(feed, a, price))
        if not await triggers.claim_fire(session, t.id):
            return {"fired": {t.id}, "cancelled": set()}  # already fired elsewhere: nothing stored, never watched again
        await real_action_store.record(
            session, user_ref=a.user_ref, strategy_id=t.strategy_id, action="stop_fired",
            legs=[real_action_store.Leg(c, legs[c][0], legs[c][1], prices[c]) for c in targets],
            stored_at=now, reason=str(reason), trigger_id=t.id)
        body = real_action_store.alert_body(reason, [(texts[c], prices[c]) for c in targets],
                                            names_contract=t.kind == "leg_stop")
        # ADR-330 (65), (70): nothing was exited, so the alert asks and stays on the bell until the user answers
        line = expired.exit_line(expired.signed(legs), found, (targets, waiting), texts, exited=False)
        await actionable_alerts.raise_stop_reached(
            session, a.user_ref, t.strategy_id, t.id,
            "stop_fired_note_real" if line is None else "stop_fired_note_real_with_line",
            {"body": body} if line is None else {"body": body, "line": line}, at=now,
            restore={"body": real_action_store.REAL_ALERT_BODY_TEMPLATES, "line": STOP_LINE_TEMPLATES})
        self.fires += 1
        # ADR-336 (proposed): after a LEG stop the legs are read again with the record stored. A held book still lists
        # every leg (nothing was sent), so the other stops keep watching; a sent basket has no book, and what the record
        # closed is disarmed. An index exit names the whole position: its fire disarms every stop, as before
        rest = await self._closing_legs(session, a) if t.kind == "leg_stop" else {}
        gone = await real_action_store.disarm_closed(session, t.strategy_id, rest)
        return {"fired": {t.id}, "cancelled": {x.id for x in gone}}  # a fire disarms what it closed

    @staticmethod
    async def _closing_legs(session: Any, a: triggers.ArmedTrigger) -> dict[int, tuple[str, int]]:
        """Lane R1: contract id -> (the closing side, the units STILL OPEN) of a REAL position, by the ONE rule the
        order door uses too (``real_action_store.still_open``): a held position's own recorded paper legs when it has
        any, else the stored plan's legs "as last read" (Q4 interim), minus every exit and fired-stop record."""
        from ofo_app import real_action_store, strategy_store  # noqa: PLC0415 - late: the plan reader, the one rule
        saved = (await strategy_store.load(session, a.user_ref, a.trigger.strategy_id)).saved
        return await real_action_store.still_open(session, a.trigger.strategy_id, saved)

    @staticmethod
    async def _kind_in_fire(session: Any, strategy_id: int) -> str:
        """The strategy's kind NOW (one read inside the fire's own transaction, before anything is claimed). An
        unreadable kind answers "unknown": nothing is written."""
        from ofo_app import strategy_store  # noqa: PLC0415 - late: the one kind reader
        try:
            return (await strategy_store.kinds_of(session, [strategy_id])).get(strategy_id, "unknown")
        except Exception:  # noqa: BLE001 - fail closed
            return "unknown"

    @staticmethod
    async def _still_paper(session: Any, strategy_id: int) -> bool:
        """ADR-330 (64), review F5: whether the strategy is a paper position NOW (one read inside the fire's own
        transaction, before anything is claimed). A real or unreadable kind: no stop is written."""
        from ofo_app import position_kind, strategy_store  # noqa: PLC0415 - late: the one kind rule and its reader
        try:
            return (await strategy_store.kinds_of(session, [strategy_id])).get(strategy_id) == position_kind.PAPER
        except Exception:  # noqa: BLE001 - fail closed
            return False

    async def _not_run(self, session: Any, a: triggers.ArmedTrigger, blocked: _NoPrice | _AllExpired,
                       found: Mapping[int, tracked_contracts.TrackedContract],
                       now: datetime.datetime) -> dict[str, set[int]] | None:
        """A crossed exit that cannot run. The watch list can be older than the exit: one that another process fired, or
        the user cancelled, is read as such first, is told nothing about and is never watched again. None = it is still
        set: it stays armed and is told once a day."""
        if self._told.get(a.trigger.id) != now.astimezone(paper.IST).date() \
                and not await triggers.is_armed(session, a.trigger.id):
            return {"cancelled": {a.trigger.id}, "fired": set()}
        await self._tell_exit_not_run(session, a, blocked, found, now)
        return None

    async def _tell_exit_not_run(self, session: Any, a: triggers.ArmedTrigger, blocked: _NoPrice | _AllExpired,
                                found: Mapping[int, tracked_contracts.TrackedContract],
                                now: datetime.datetime) -> None:
        """#732 (ADR-330 (44), (39)): the exit is set, a tick crossed it, and a contract has no live price (the price
        reader's verdict: missing, stale, not live, or the leg's own price absent). ONE informational message per exit
        per India day ("Your exit at 26,100.00 could not run: <contract> has no live price. It is still set."): History
        row + pop-up, never the bell, through the one alert module. A contract that is no longer listed (retired,
        delisted, token reassigned; ADR-342, proposed) is said as such: its price never comes back. ``_AllExpired``
        (ADR-362): nothing the exit covers still trades, and the legs wait for their settlement. The exit stays armed
        either way; no order is placed. The answer is the stored rows (``exit_not_run_rule``); ``_told`` only saves a
        query per tick and is set only after the fire's transaction commits (``_fire_guarded``). A write that fails is
        logged by type and tried again no sooner than ``TELL_RETRY_SECONDS`` (REQ-100 AC-18); the exit path is
        untouched."""
        t = a.trigger
        day = now.astimezone(paper.IST).date()
        if self._told.get(t.id) == day or self._monotonic() < self._tell_after.get(t.id, float("-inf")):
            return
        self._told = {k: v for k, v in self._told.items() if v == day}
        self._tell_after[t.id] = self._monotonic() + TELL_RETRY_SECONDS  # set before: covers every way it can fail
        values: dict[str, Any] = {"level": t.level}
        if isinstance(blocked, _AllExpired):
            template = "exit_not_run_expired"
            values["waiting"] = expired.waiting_line([_contract_text(found[c]) for c in blocked.contract_ids])
        else:
            contract = found[blocked.contract_id]
            template = "exit_not_run_not_listed" if contract.state in _UNLISTED else "exit_not_run_no_price"
            values["contract"] = _contract_text(contract)
        try:
            await actionable_alerts.inform_once_per_day(
                session, a.user_ref, t.strategy_id, EXIT_NOT_RUN_KIND, exit_not_run_rule(t.id), template,
                values, at=now, restore={"contract": ("contract_display", "paper_contract_of_this_trade"),
                                         "waiting": expired.WAITING_TEMPLATES})
        except Exception as exc:  # noqa: BLE001 - the message is a courtesy: the exit stays armed whatever happens here
            log.error("exit-not-run message of trigger %s not written: %s", t.id, type(exc).__name__)
            return
        self._telling[t.id] = day

    async def _index_at_fire(self, feed: LiveFeed, a: triggers.ArmedTrigger, price: paper.Price) -> Decimal | None:
        """#734: the index value the fire's reason carries. A conditional exit: always the crossing tick itself, the
        value the decision was made on (Lane M item 2). A leg stop (decided on the leg's own tick, quoted as the exit
        price): the held index reading; when it is not there yet (a fire in the first second after ``reload``), the one
        market reader (``market_read.read_market``, a short hold). Truly unknown -> None, and the reason says "not
        available" (never a made-up value)."""
        if a.trigger.kind == "conditional_exit":  # a missing value is "not available", never the held reading
            # Lane M item 2 (PC #196, 27 Nov): the tick that fired it IS the index value the decision was made on
            # (on_quote: live, market open); a held reading is another reading and may sit on the other side of the
            # level ("crossed above 25,800.00; NIFTY was at 25,796.75"), so it is never quoted for an index exit
            return price.price
        held = self._index_now(feed, a.underlying)
        if held is not None:
            return held.price
        from ofo_app import market_read  # noqa: PLC0415 - late: market_read imports the live feed
        try:
            wait = self._index_wait or market_read.Wait(INDEX_WAIT_SECONDS)
            read = await market_read.read_market(feed.ctx, feed, a.underlying, [], True, "stop_fire", wait=wait)
        except Exception as exc:  # noqa: BLE001 - the value is a record detail: never block a stop on it
            log.error("index value of fired trigger %s not read: %s", a.trigger.id, type(exc).__name__)
            return None
        index = read.index
        return index.price if index is not None and index.state == paper.LIVE else None

    @staticmethod
    async def _max_loss_line(session: Any, a: Any, t: stops.Trigger, book: Sequence[Any],  # noqa: PLR0913
                             open_net: Mapping[int, int], prices: Mapping[int, Any], now: datetime.datetime,
                             texts: Mapping[int, ExplanationText] | None = None) -> ExplanationText | None:
        """UX-A03 (27 Nov), Lane FE3 item 6 (PC note 27 Nov 09:43): a stop that has ALREADY FIRED never carries the
        preview's "If this stop fires, max loss becomes ... (now ...)": that is a future case and its "now" figure is
        the one from before the fire. It says what happened, in the past tense, with the figure at the fill:

        - a LEG stop: "Stop fired: <leg> reached <level>; max loss at that point Rs <figure>" (or "there was no fixed
          maximum loss at that point"; "the maximum loss at that point was not worked out" when the engine answered yes
          with no figure). The figure is the engine's answer for the book after this leg's exit at the FILL price (the
          one ``routes.paper.leg_stop_answer`` the Stops panel uses, on the book BEFORE the exit was written); a book
          left with no loss (a profit) or an answer of no / cannot_tell writes no line.
        - an index exit (closes every open leg): a line only when the exit confirmation's own check says yes.

        The exit and its record never wait on it (the exit already happened): the read runs in a savepoint so a failed
        statement cannot poison the fire; any failure is logged and the message is written without the line."""
        from ofo_app.routes import paper as paper_routes  # noqa: PLC0415 - the routes import this module
        try:
            async with session.begin_nested():
                names, terms = await paper_routes.names_and_terms(session, a.underlying, book)
                if t.kind == "leg_stop":
                    answer = paper_routes.leg_stop_answer(book, open_net[t.contract_id], t.contract_id,
                                                          prices[t.contract_id], names, terms, now, a.underlying)
                else:
                    answer = paper_routes.index_exit_answer(book, {c: prices[c] for c in sorted(open_net)}, terms,
                                                            names, now)
            if answer.state != "yes":
                return None
            if t.kind != "leg_stop":
                return answer.warning_text
            return _fired_leg_line(t, (texts or {}).get(t.contract_id), answer)  # review F9: inside the guard
        except Exception as exc:  # noqa: BLE001 - the message is written without the line, never not at all
            log.error("max-loss line of fired trigger %s left out: %s", t.id, type(exc).__name__)
            return None

    @staticmethod
    async def _not_written(session: Any, t: stops.Trigger, done: Any) -> dict[str, set[int]] | None:
        """The door wrote nothing: flat since the look (cancel), no live price (not yet: stays armed), or the trigger
        fired before (another tick, monitor or run)."""
        if isinstance(done, paper_exit.Flat):
            gone = None if done.strategy_flat or t.kind != "leg_stop" else t.id
            return {"cancelled": set(await triggers.cancel(session, t.strategy_id, gone)), "fired": set()}
        if isinstance(done, paper_exit.NotYet):
            return None
        return {"fired": set(), "cancelled": {t.id}}

    @staticmethod
    def _wing_now(t: stops.Trigger, open_net: Mapping[int, int],
                  found: Mapping[int, tracked_contracts.TrackedContract]) -> tuple[int | None, int, bool]:
        """(the wing to close, its units, a wing is open but another sold leg needs it)."""
        if not t.close_wing:
            return None, 0, False
        legs = {cid: (Instrument(c.stored.listed.contract.instrument_type), c.stored.listed.contract.strike,
                      c.stored.listed.contract.expiry) for cid, c in found.items() if c.stored is not None}
        sold = t.contract_id
        wing = leg_stops.wing_of(sold, open_net, legs)  # type: ignore[arg-type]
        if wing is None:
            return None, 0, leg_stops.nearest_wing(sold, open_net, legs) is not None  # type: ignore[arg-type]
        return wing, leg_stops.wing_close_quantity(sold, wing, open_net, legs), False  # type: ignore[arg-type]

    @staticmethod
    def _wing_closes(sold: int, wing: int, open_net: Mapping[int, int], units: int) -> list[Close]:
        """The sold leg whole, the wing by its spare units only (ADR-345 (2))."""
        whole = open_legs_to_close(open_net, [sold, wing])
        return [whole[0], dataclasses.replace(whole[1], quantity=units)]

    async def _worker_leg_reading(self, contract: int, found: Mapping[int, tracked_contracts.TrackedContract],
                                  now: datetime.datetime) -> dict[int, _Reading]:
        """The worker's reading of one leg, as the sold leg may be judged on (``_leg_reading``); none: empty."""
        client = _bus_client()
        key = found[contract].feed_key
        if client is None or key is None:
            return {}
        readings = await monitoring_state.read_readings(client, now)
        held = None if readings is None else readings.leg(key, now)
        if held is None or not _is_paise(held.value):
            return {}
        return {contract: _Reading(held.value, held.at, held.source)}

    def _exit_prices(self, feed: LiveFeed, a: triggers.ArmedTrigger, w: _Watch,  # noqa: PLR0913
                     price: paper.Price, targets: list[int],
                     found: dict[int, tracked_contracts.TrackedContract],
                     worker: Mapping[int, _Reading] | None = None) -> dict[int, Decimal] | _NoPrice:
        given: dict[int, Decimal] = {}
        if a.trigger.kind == "leg_stop":  # the stop's own leg at the tick; its wing (ADR-257) read below
            # the tick of an old key can be ANOTHER contract's once the token passes on (W-122): state first
            if found[targets[0]].state != tracked_contracts.LIVE or price.price is None:
                return _NoPrice(targets[0])
            given, targets = {targets[0]: price.price}, targets[1:]
            if not targets:
                return given
        keys = {c: found[c].feed_key for c in targets}
        for c, k in keys.items():
            if found[c].state != tracked_contracts.LIVE or k is None:
                return _NoPrice(c)
        answers = self._leg_prices(feed, a.underlying, [k for k in keys.values() if k is not None])
        out: dict[int, Decimal] = {}
        for c, k in keys.items():
            p = answers.get(k)  # type: ignore[arg-type]
            own = p is not None and paper.is_live(p) and p.price is not None
            other = (worker or {}).get(c)
            # the newer of the two, as for the sold leg
            if other is not None and (not own or p.at is None or other.at > p.at):  # type: ignore[union-attr]
                out[c] = other.value
            elif own:
                out[c] = p.price  # type: ignore[union-attr, assignment]
            else:
                return _NoPrice(c)
        return {**given, **out}

    @staticmethod
    def _index_now(feed: LiveFeed, underlying: str) -> paper.Price | None:
        """D-22: the index's live price answer at this moment (the provider's spot quote, with its time); None when
        it has no live price."""
        try:
            key = feed.ctx.provider.index_id(underlying)  # type: ignore[attr-defined]
            quote = feed.ctx.provider.underlying_quote(underlying)  # type: ignore[attr-defined]
            answer = paper.price_of(quote, key or underlying)
        except Exception:  # noqa: BLE001 - the value is a record detail: never block a stop on it
            return None
        return answer if paper.is_live(answer) else None

    @staticmethod
    def _reason(t: stops.Trigger, texts: Mapping[int, ExplanationText]) -> ExplanationText:
        if t.kind == "conditional_exit":
            return render_explanation("paper_stop_reason_index", underlying=t.underlying, direction=t.direction,
                                      level=t.level)
        return render_explanation("paper_stop_reason_leg", contract=texts[t.contract_id],  # type: ignore[index]
                                  direction=t.direction, level=t.level)

    async def run_forever(self, sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep,
                          poll: float = POLL_SECONDS) -> None:
        try:
            while True:
                try:
                    await self.step()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # noqa: BLE001 - a failed reload keeps the last watch; type only
                    log.error("paper monitor step failed: %s", type(exc).__name__)
                await sleep(poll)
        finally:
            self.close()


def _fired_leg_line(t: stops.Trigger, leg: ExplanationText | None, answer: Any) -> ExplanationText | None:
    """FE3 item 6: the past-tense line of a fired leg stop from the engine's answer (``ExitRiskOut``): a loss figure
    -> the figure (a loss is negative in the answer, said as a size, as the Stops panel does); "unlimited" -> no fixed
    maximum; no figure at all -> "not worked out"; a figure that is not a loss (the book is left in profit) -> no
    line (never "Rs 0" for a loss that was not computed that way). No leg text -> no line."""
    if leg is None:
        return None
    after = answer.max_loss_after
    if after == "unlimited":
        return render_explanation("paper_leg_stop_fired_unlimited", leg=leg, level=t.level)
    if after is None:
        return render_explanation("paper_leg_stop_fired_unknown", leg=leg, level=t.level)
    figure = Decimal(str(after))
    if figure >= 0:
        return None
    return render_explanation("paper_leg_stop_fired", leg=leg, level=t.level, figure=-figure)


def _is_paise(value: Decimal) -> bool:
    """True when ``value`` is a price that can be stored exactly (a paisa or coarser); an absurd value is not."""
    try:
        return value == value.quantize(paper.PAISE)
    except ArithmeticError:
        return False


def _why_of(w: _Watch) -> str:
    """The why a trade's exit is not judged: its index (or its leg's price) has no live reading."""
    if w.armed.trigger.kind == "conditional_exit":
        return monitoring_state.INDEX_NOT_LIVE
    return monitoring_state.LEG_NOT_LIVE


def _open(orders: Sequence[paper_store.StoredOrder]) -> list[int]:
    if not orders:
        return []  # net_positions refuses an empty book (a real position has none)
    return [int(p.instrument_id) for p in net_positions([o.order.as_paper() for o in orders], {}).positions
            if p.net_quantity != 0]


_current: PaperMonitor | None = None


def notify() -> None:
    """Called by the trigger routes after a commit: the running monitor reloads (nothing when none runs)."""
    if _current is not None:
        _current.notify()


def judged_stops() -> frozenset[int]:
    """``PaperMonitor.judged_stops`` of this process's running monitor; nothing when none runs (no live market)."""
    return frozenset() if _current is None else _current.judged_stops()


def start() -> asyncio.Task[None]:
    """The lifespan's entry: the real session maker and the live market's current feed, as one task."""
    from ofo_app import live_market  # noqa: PLC0415 - late: live_market imports the routes
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415
    from ofo_app.routes.outcome import get_settings_reader  # noqa: PLC0415

    global _current  # noqa: PLW0603
    _current = PaperMonitor(get_sessionmaker(), live_market.current_feed, read_settings=get_settings_reader())
    return asyncio.get_running_loop().create_task(_current.run_forever(), name="paper-monitor")


async def stop(task: asyncio.Task[None] | None) -> None:
    global _current  # noqa: PLW0603
    _current = None
    if task is None:
        return
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
