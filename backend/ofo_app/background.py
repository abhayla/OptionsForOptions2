"""ADR-220 (1) role ``background``: ``python -m ofo_app.background`` checks every tracked strategy's playbook with no
screen open (REQ-165, REQ-115 AC-1..AC-5, REQ-166 AC-1..AC-3). Suggest-only (ADR-003, REQ-115 AC-2): nothing here
reaches an order door (``tests_app/test_paper_order_door.py`` walks this module's imports).

One cycle (``Worker.cycle``), each step with its answer state:
1. The settings and speeds are resolved NOW from memory (``settings_cache.SettingsCache.at`` at the worker clock, every
   cycle; no database call: #636 r4; the cache polls ``count(*)`` of ``app_settings`` every
   ``settings_cache.POLL_SECONDS`` on its own task, so a stored change is used within ``settings_cache.LAG_SECONDS``;
   ``calc_speeds.read_speeds``) and the safety valve applied. The
   strategy list and each user's preferences are NOT read by a cycle: ``rebuild`` reads them on its own task every
   ``REBUILD_SECONDS`` (preferences once per user per rebuild); a cycle uses the last good list.
2. Each monitored strategy, in rotation, at most ``max_per_cycle`` per cycle (the rest roll to the next cycle; B4 (a)),
   each check on ITS OWN clock read (a tick that landed while earlier checks ran is never "in the future"):
   - the feed's own answer first (``feed_state``: closed / stale / disconnected), then the tick test
     (``Worker._tick_key``, one held-quote read per leg and the spot, no chain copy): ticked (a leg's or the spot's
     price, time or health changed, or the IST minute did) -> read; not ticked -> not read (counted ``NOT_TICKED``);
     no previous fresh read, legs changed, a quote not held, or a provider with no ``held_quote`` -> read (the full
     read answers, fail closed; a token missing is ``LEG_MISSING``, paused);
   its prices are read from the provider the feed bus feeds (``read_prices``):
   - market closed (``feed_health.market_closed_for``, the one market-state answer) -> nothing recomputed;
   - feed disconnected (provider health not available and not stale) -> paused, no check;
   - stale (provider stale, or any needed quote's own health not ``available``: ``availability.
     strategy_monitoring_status``, the per-strategy availability; staleness is the provider's connection-aware
     health, never a last-change age, finding staleness-by-last-change-age) -> paused, no check;
   - no price for one leg (no quote, or no LTP) -> paused, no check;
   - fresh -> checked, but only when a price it depends on (a leg, the underlying, or the IST minute a clock rule
     reads) changed since its last check, and at most once per background speed (REQ-165 AC-2).
   A paused strategy's state is ``MonitoringStatus.PAUSED`` (shown as "Monitoring paused"); the first check after it
   reads only the fresh snapshot (no crossing during the gap is claimed: nothing from the gap is kept).
3. A fresh check builds ``StrategyState`` through the SCREEN's own builder, ``adjustment_check.state_of``
   (``background_state``; never a copy of it), so a rule on max profit, max loss, ATM IV or the previous close answers
   the same here as on the screen. Its ``MarketInputs`` (``market_inputs``) is the screen reader's shape built from the
   price read: each option's IV and Greeks are the SHARED per-option figures (``FeedScope.call`` over the outcome
   service's public ``solved_iv`` and the chain values' unrounded engine Greeks, REQ-050 AC-3), once per option per
   price update for every holder, never a whole-chain model. They are valued at the snapshot instant (the price's own
   time); the screen values at its clock, so the two are equal when the clock reads the price's time and otherwise
   differ only by the time decay of that gap. ``state_of`` -> ``price_after`` prices the strategy's own legs (payoff
   kinks, breakevens, POP); the full scenario table (``ofo.scenario.views.scenario_values``) is never called
   (REQ-166 AC-2). Margin (T-16, GC-IC1 5b): the strategy's broker margin through the SCREEN's margin reader
   (``routes.adjustment_check.current_margin``, the ``margin_of`` seam), never read in the check path: a per-strategy
   cache (``MarginCache``) refreshed on its own task (``_margin_loop``), at most once per ``MARGIN_REFRESH_S`` per
   strategy and only for a playbook with T-16 on (Kite allows about 1 REST call per second per key, shared with every
   screen). Answer states the check sees: stated and younger than ``MARGIN_STALE_S`` -> the figure; busy (rate limit)
   / failed / Zerodha stated none -> the screen's own non-stated block (``missing_margin``), never the last good
   figure; not refreshed yet, legs changed since the read, or older than ``MARGIN_STALE_S`` -> None
   (``missing_margin``). The day open (T-13): the index's day values read with the spot (``read_prices``), the rule
   ``ofo.marketdata.day_open.index_day_open`` the screen's reader applies too.
4. The playbook is evaluated (``playbook_eval.evaluate``, the rule memory last written for the strategy) and the
   rule memory is written (``record_check``: ``adjustment_check.evaluate_and_remember``) ONLY when it is needed: the
   first check of the process, or a check whose rule memory, flagged rules or clear rules differ from the last write.
   The write itself leaves the check path (#636 r4): the check queues the latest state per strategy (a newer one
   replaces it: coalesced) and ONE writer task writes it under the role's one database gate; rule memory is set only
   after the write succeeded. A queued write of a strategy removed or re-planned at a rebuild is dropped (#636 r5);
   the writer is watched (a dead writer is logged and restarted) and drained on stop.
5. The alert gate (REQ-170, ADR-237 (6): the ONE writer of suggestion records). Each check feeds
   ``gate_readings.readings`` into ``alert_gate.step`` with the strategy's preset (``alert_presets.
   preset_for`` of ``style_for(expiry kind, days left, pin)``); every cycle (the ~1 s wake) also steps every gated
   strategy that was not checked with EMPTY readings, so candle closes are processed with no price change
   (ADR-237 (2)). Only the gate's events touch the database (``GateStore.apply``, one transaction per step's
   events): Opened -> ``open_suggestion(worse=...)``, Held -> ``record_held``, Lapsed -> ``lapse``. The check never
   writes them (#636 r6): each step's events join the strategy's ordered queue (``GateBatch``; never merged, never
   dropped while the strategy is listed), written by the ONE writer task before any rule-memory write; the record id
   is put on the gate state when the write returns. Answer states: written -> ids attached; the write raises ->
   counted (``gate_writes_failed``), kept at the head of its queue in order and retried at the writer's next wake
   (every cycle while anything is queued); the strategy left the list while queued -> dropped with a log line
   (``gate_events_dropped``); the gate held long by the rebuild -> the loop is unaffected (it never awaits the gate).
   The gate state is restored on the first check from the store (``GateStore.load``: last record per rule, today's
   count, today's held crossings, the pin), read on the rebuild task, never per check; a dismissed record read there
   is fed to ``alert_gate.dismiss`` (ADR-236); a changed playbook body (plan change) restores the state again against
   the new ladder. A strategy whose legs all exited has its open records lapsed by the lister (strategy closed).
   Answer states: no gate load (the pin or the store read failed, none kept), no user values, a style that cannot be
   told, or a preset that cannot be built -> that strategy is paused (``CHECK_FAILED``, "Monitoring paused"), never
   checked on a default.
   Risk exits (paper triggers, stop-loss) never pass through here (AC-5).
6. The user's pause (A-38, GC-IC1 step 4a, ``ofo.adjustment.monitor_pause``): the pause end is read with the gate
   load on the rebuild task (``GateLoad.paused_until``, never a database call per check, B4 (a)); each check compares
   it with ITS OWN clock read first: in force -> ``PriceState.USER_PAUSED`` through ``_pause`` (the same path as every
   other pause, so the candle it fell in has no close), no price read, no evaluation, and the close pass skips it;
   expired (end at or before the check's time) or cleared -> checked as normal, with no action needed. Answer states:
   none / cleared -> checked; set and in force -> paused (``user_paused_until`` holds the end for the status); set and
   expired -> checked. Risk exits never read it (``tests_app/test_risk_exit_not_gated.py`` walks the paper path).
7. The user's level watches (A-37, GC-IC1 step 4c, ADR-242, ``ofo.adjustment.level_watch``): read with the gate load
   on the rebuild task (``GateLoad.watches``, never a database call per check, B4 (a)) and put on the check's state;
   the evaluator answers each as a yes/no rule ``watch.level.<direction>`` that reaches the alert gate through
   ``gate_readings`` like every other rule, so the gate is the one writer (one record per crossing episode, re-armed
   at a false close). No spot / withheld -> no reading. A watch set or cleared takes effect at the next rebuild.
   Issue 1013: a rule whose
   limit changed loses its candle sample before any close (``_on_current_limits``), and the writer confirms a watched
   level's crossing (the watch rule or T-20) against the level stored at that moment (``_on_current_levels``), so a
   moved or removed level never alerts before the re-read; the gate forgets a crossing the writer dropped. A failed
   read of the watches holds back only those crossings.
   One strategy's error is logged with its id and does not stop the others
   (REQ-115 AC-9).

Restart (REQ-115 AC-3, REQ-165 AC-5): the monitors are rebuilt from the database on start (``rebuild``); rule memory
lives in ``playbook_store.rule_state``; the gate restores from the stored records and today's held crossings
(ADR-237 (5)), so an open record is never re-opened and a held episode is not held twice.

Heartbeat: each cycle writes its time to the bus (``_beat``). The API process reads it and sends the REQ-115 AC-6
alert (``worker_watch``, ADR-286); which trades are not watched, and why, is published for the screens
(``monitoring_state``).

Not built here (named, not hidden): the screen's
GET reading the worker's latest result (REQ-165 AC-6); per-user feeds beyond the single owner (ADR-051 V1); ``_serve``
does not yet write the monitored legs into the bus's wanted set itself (it prices only what the api role holds on
the feed), so a leg no screen ever opened reads as "no price for one leg" (paused, never a guess).

Wanted tokens (GC-MU step 4c): each cycle, when a Redis client is given (``want_client``), ``_write_wants`` writes ONE
snapshot per feed owner with ``feed_bus.write_background_want``: the tokens of its monitored strategies' legs plus
each underlying's index token, so with no screen open the feed still subscribes them. Written when the set changed
and at least every ``feed_bus.WANT_REFRESH_S`` (the snapshot expires after ``WANT_TTL_MS``). Answer states:
- no monitored strategy: an EMPTY snapshot is written for an owner written before, so its stale wishes lapse within
  one cycle instead of up to ``WANT_TTL_MS``; an owner never written gets nothing (an absent key already wants nothing);
- a leg (or the underlying's index) with no token: that strategy is PAUSED with ``PriceState.LEG_MISSING`` and none of
  its tokens are written; the other strategies are written;
- Redis not answering (any exception): logged, counted in ``errors``, the cycle goes on; retried next cycle;
- more than ``feed_bus.MAX_WANTED_TOKENS``: not written (the relay would refuse it whole), logged and counted in
  ``errors``; never cut silently.
"""
from __future__ import annotations

import argparse
import asyncio
import bisect
import collections
import copy
import dataclasses
import datetime
import enum
import functools
import logging
import sys
import time
from collections.abc import Awaitable, Callable, Coroutine, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Final

from ofo.adjustment import alert_gate, alert_presets, gate_readings, level_watch, monitor_pause, popup_quiet
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.preferences import Preferences
from ofo.adjustment.preferences import from_values as prefs_from_values
from ofo.engine.black_scholes import Greeks, year_fraction
from ofo.engine.legs import Instrument
from ofo.engine.model import expiry_model, iv_price
from ofo.instruments.models import ZERODHA
from ofo.marketdata.availability import MonitoringStatus, strategy_monitoring_status
from ofo.marketdata.day_open import index_day_open
from ofo.marketdata.feed_health import market_closed_for
from ofo.marketdata.forward import parity_forward
from ofo.marketdata.quote import is_live_price
from ofo.marketdata.shared_compute import FeedScope, SharedCompute
from ofo.marketdata.spot_source import (
    REASON_REST_STALE,
    SourceReading,
    SourceState,
    feed_reading,
    resolve_spot,
    rest_problem,
)
from ofo.outcome.service import solved_iv, unit_greeks
from ofo.rules.inputs import DataHealth
from ofo.scenario.spot import spot_reading
from ofo.settings import RISK_FREE_RATE, value_of
from ofo.settings import calc as settings_calc
from ofo.timeutil import IST

from ofo_app import adjustment_check as check
from ofo_app import calc_speeds, check_results, feed_bus, monitoring_state, roles, settings_cache
from ofo_app.db_gate import GATE_POLL, GATE_REBUILD, GATE_WRITER, DbGate, held
from ofo_app.regime_inputs import RegimePerList
from ofo_app.routes.adjustment import MarketInputs

log = logging.getLogger("ofo_app.background")
#: the worker log words of a loss rule that is past its line while nothing is alerted (Lane RA2 item 2)
SILENT_LOSS_RULE: Final = "loss rule true, nothing alerted"

__all__ = ["GATE_POLL", "GATE_REBUILD", "GATE_WRITER", "DbGate"]  # the role's one gate (``db_gate``)

#: J3 item 1: the alert gate's timing style for a trade whose expiry kind is not known (never a stage row: see
#: ``_evaluate_and_gate``); the fastest style, so a stop that needs no kind is never held longer than any other.
UNKNOWN_KIND_TIMING_STYLE: Final = "intraday"
DEFAULT_MAX_PER_CYCLE: Final = 200  # strategies checked in one cycle; the rest roll to the next (B4 (a))
#: the recent checks and errors kept in memory for tests and status (a long-running process must not grow without end:
#: 1,000 strategies checked each second would add ~21.6 million entries in one market day)
RECENT_KEPT: Final = 1000
WAKE_SECONDS: Final = Decimal(1)  # ADR-233 (6): the longest the worker sleeps between cycles
#: Internal refresh cadence, NOT a business number (no figure, threshold or wording a user sees depends on it; it only
#: bounds Kite basket-margin reads to one per strategy per 5 minutes, so it stays in code by decision GC-IC1 step 10).
REST_SPOT_DEADLINE_S: Final = 2.0  # a hung Kite REST index read costs the cycle at most this once per underlying (F5)
MARGIN_REFRESH_S: Final = Decimal(300)
MARGIN_STALE_S: Final = 2 * MARGIN_REFRESH_S  # an entry older than this is not used (a refresh that kept failing)
# the monitor set (and with it a plan the trader just saved) is re-read this often: a newly tracked strategy joins
# (AC-3: 60 s) and a saved stop is watched within this (J3 item 3: it was 30 s, so a stop saved already crossed waited
# up to ~33 s with the old plan; ADR-330 (47))
REBUILD_SECONDS: Final = 10
_MICROS: Final = 1_000_000


class PriceState(enum.Enum):
    FRESH = "fresh"
    STALE = "stale"
    DISCONNECTED = "disconnected"
    LEG_MISSING = "leg_missing"
    MARKET_CLOSED = "market_closed"
    CHECK_FAILED = "check_failed"
    EXPIRY_KIND_UNKNOWN = "expiry_kind_unknown"  # FE2: kind not known and no exit rule can be checked (REQ-115)
    USER_PAUSED = "user_paused"  # A-38: the user paused adjustment checks until a time (module docstring, step 6)


@dataclass(frozen=True)
class PriceRead:
    state: PriceState
    spot: Any = None  # NormalizedQuote of the underlying
    legs: Mapping[int, Any] = field(default_factory=dict)  # position leg index -> NormalizedQuote
    chains: Mapping[datetime.date, tuple] = field(default_factory=dict)  # each leg expiry's chain snapshot
    listed: tuple = ()  # every listed option of the underlying (``adjustment_readers.listed_options``)
    futures: frozenset = frozenset()  # the underlying's future expiries (``adjustment_readers.future_expiries``)
    #: GC-IC1 5b: the index's day values (``latest_day_stats``) read with ``spot`` in the same read (the index is held
    #: by the worker's wanted set, as the screen reads it inside its hold); None = not read
    day: Any = None
    #: why the read is not FRESH when the cause is the REST stand-in ("rest_stale", ADR-330 (39)); "" otherwise
    why: str = ""
    #: the held index quote's own problem ("index quote missing", "index quote stale"; "" = the index quote is fine):
    #: the REST read is asked only when this is set (an option leg missing with the index fine asks nothing)
    cause: str = ""
    #: LEG_MISSING with the index spot itself usable (held or REST stand-in): the missing thing is an option leg
    leg_missing: bool = False

    def signature(self, now: datetime.datetime) -> tuple:
        """What a check depends on: every leg's and the spot's price and time, and the IST minute (clock rules)."""
        def part(q: Any) -> tuple:
            return (q.instrument_id, q.ltp, q.bid, q.ask, q.timestamp)
        return (part(self.spot), tuple(part(self.legs[i]) for i in sorted(self.legs)),
                now.astimezone(IST).strftime("%Y-%m-%d %H:%M"))


@dataclass
class Watched:
    """One monitored strategy: the tracked position, its resolved playbook and the feed it is priced from."""

    user_ref: str
    strategy_id: int
    tracked: Any  # routes.adjustment.Tracked
    body: Mapping
    is_system: bool
    feed_owner: str
    #: ADR-245: the strategy layer of the three-layer settings (``adjustment_check.Resolved.strategy_layer``: the plan
    #: copy's ``settings``; None = no plan; ``layers.Unreadable`` = a plan whose settings cannot be read), read with the
    #: body on the rebuild, never per check. REQUIRED (no default): a lister that forgets it cannot construct a
    #: Watched, so a plan's override is never silently dropped
    strategy_layer: Any
    #: ADR-243: the strategy's stored entry facts (``adjustment_readers.entry_facts_in``: ``EntryFacts``, None = none
    #: stored, ``layers.Unreadable``), read on the rebuild with the plan. REQUIRED (no default), as above: the check
    #: builds every roll on the strategy's basis in force, the same as the Compare
    entry_facts: Any
    #: contract step 3: the strategy's ``adjustment_check.Resolved`` (its stop lines in force come from it through
    #: ``settings_in_force.stops_of``). None = not supplied: every stop answers "not checked", never a pass
    resolved: Any
    #: #661 item 1: the charge rates in force, read ONCE per list by the lister from the screen's own source
    #: (``routes.outcome.load_charge_rates``), never per check; the tracked position's paid charges are read with the
    #: same set. They price the cheapest offered approach as the screen check does, so T-19 is checked in the
    #: background (REQ-165). None = no rates source or none readable: no approach is priced, T-19 is not checked with
    #: that reason (never a guessed cost)
    charge_rates: Any = None
    #: ADR-280: the market-wide inputs (``regime_inputs.RegimeInputs``), read by the lister ONCE per underlying per
    #: list, never per check (the worker checks every minute). None = not read: those triggers answer not checked
    regime: Any = None
    #: ADR-283 (1): basket number -> the market state stored at that basket's fill
    #: (``entry_facts_store.read_baskets``), read on the rebuild with the position (so with its adjustment count).
    #: {} = none stored or unreadable: no rule is held at a starting point, a true rule warns
    basket_facts: Any = dataclasses.field(default_factory=dict)


def _seconds(delta: datetime.timedelta) -> Decimal:
    micros = (delta.days * 86_400 + delta.seconds) * _MICROS + delta.microseconds
    return Decimal(micros) / _MICROS


def _leg_quote(chain: Iterable[Any], leg: Any) -> Any:
    for q in chain:
        if q.instrument_type is not None and q.instrument_type.value == leg.type and q.strike == leg.strike:
            return q
    return None


def feed_state(provider: Any, now: datetime.datetime) -> PriceState | None:
    """The feed's own answer before any price is read: market closed / stale / disconnected; None = available."""
    if market_closed_for(provider, now):
        return PriceState.MARKET_CLOSED
    health = provider.status().health
    if health is DataHealth.STALE:
        return PriceState.STALE
    return None if health is DataHealth.AVAILABLE else PriceState.DISCONNECTED


START_BEAT_S = 10.0  # the heartbeat while a restart reads the strategy list (the readers wait two minutes)
MAX_PUBLISHED_READINGS = 2000  # the worker's published-reading memory is pruned beyond this
REST_INDEX_FEED_ID = "rest-index-quote"  # the feed id of the REST stand-in quote (``rest_index_quote``)


def rest_index_quote(provider: Any, underlying: str, base: Any, rest: SourceReading,  # noqa: PLR0913
                     now: datetime.datetime, windows: Any) -> Any:
    """The index quote the worker's check reads when its own book has no usable tick of the index but the shared REST
    read has one (one source is enough, ADR-330 (39)). ONE age rule (``spot_source.rest_problem``): a REST reading with
    no time, no live price or from the future is not a quote (None); one older than ``index_quote_max_age`` is a quote
    with health STALE (its price and time, never AVAILABLE by force), so the strategy pauses STALE. A held tick is
    replaced only by a NEWER reading; an older (or equal) one leaves the held tick as it is (None). ``windows`` None
    (no settings read): None."""
    from ofo.marketdata.quote import NormalizedQuote, SourceMetadata  # noqa: PLC0415
    if windows is None or rest.at is None:
        return None
    why = rest_problem(rest, now, windows, market_closed=False)  # the caller already read the market as open
    if why is not None and why != REASON_REST_STALE:
        return None  # no time / no live price / from the future / not stated: not a quote
    held = base is not None and base.ltp is not None and base.timestamp is not None
    if held and rest.at <= base.timestamp:
        return None  # never an older reading over a held tick
    health = DataHealth.AVAILABLE if why is None else DataHealth.STALE
    meta = SourceMetadata("kite", REST_INDEX_FEED_ID)
    if base is not None:
        return dataclasses.replace(base, ltp=rest.value, timestamp=rest.at, health=health, source=meta)
    index_id = getattr(provider, "index_id", lambda _u: None)(underlying) or f"REST_INDEX:{underlying}"
    none = None
    return NormalizedQuote(index_id, underlying, "NSE", "INDEX", none, none, none, rest.value, none, none, none, none,
                           none, none, none, none, none, none, rest.at, meta, health)


def _index_quote_problem(spot: Any) -> str | None:
    """None when the held index quote is usable, else why not (the cause the log line names)."""
    if spot is None or spot.ltp is None:
        return "index quote missing"
    return None if spot.health is DataHealth.AVAILABLE else f"index quote {spot.health.name.lower()}"


def read_prices(provider: Any, watched: Watched, now: datetime.datetime,  # noqa: PLR0913
                known: tuple[tuple, frozenset] | None = None, rest: SourceReading | None = None,
                windows: Any = None) -> PriceRead:
    """The price read of one strategy, one answer state each (module docstring, step 2). ``known``: (the provider's
    listed options, the future expiries) of the underlying when the caller already holds them (the worker keeps them
    per provider and underlying); None reads them from the provider. ``rest``/``windows``: the shared REST index read
    and the feed windows in force, used only when the held index quote is missing or not AVAILABLE."""
    state = feed_state(provider, now)
    if state is not None:
        return PriceRead(state)
    position = watched.tracked.position
    if known is None:
        known = catalogue_of(provider, position.underlying)
    expiries = {x.expiry for x in position.legs} | {_later_expiry(known[0], position)} - {None}
    chains = {e: tuple(provider.option_chain_snapshot(position.underlying, e)) for e in expiries}
    spot = provider.underlying_quote(position.underlying)
    why, cause = "", _index_quote_problem(spot) or ""
    if rest is not None and cause:
        stand_in = rest_index_quote(provider, position.underlying, spot, rest, now, windows)  # REST stands in
        if stand_in is not None:
            spot = stand_in
            why = "" if stand_in.health is DataHealth.AVAILABLE else REASON_REST_STALE
    legs = {i: _leg_quote(chains[x.expiry], x) for i, x in enumerate(position.legs)}
    if spot is None or spot.ltp is None or any(q is None or q.ltp is None for q in legs.values()):
        return PriceRead(PriceState.LEG_MISSING, cause=cause,
                         leg_missing=spot is not None and spot.ltp is not None)
    needed = {"spot": spot, **{str(i): q for i, q in legs.items()}}
    if strategy_monitoring_status(needed) is MonitoringStatus.PAUSED:
        return PriceRead(PriceState.STALE, why=why, cause=cause)
    return PriceRead(PriceState.FRESH, spot, legs, chains, *known, provider.latest_day_stats(spot.instrument_id, now))


def catalogue_of(provider: Any, underlying: str) -> tuple[tuple, frozenset]:
    """(listed options, future expiries) of ``underlying``: the screen's own two listings (``adjustment_readers``)."""
    from ofo_app.adjustment_readers import future_expiries, listed_options  # noqa: PLC0415 - the screen's listings
    return tuple(listed_options(provider, underlying)), future_expiries(provider, underlying)


def primary_expiry(position: Any) -> datetime.date:
    """The ONE expiry a trade's chain, forward, ATM IV and expiry kind are read for: its NEAREST leg (FE2 item 2, issue
    #863; the kind was always read for the nearest leg, the chain for the first listed one: a calendar trade listed far
    leg first priced its market from the far chain)."""
    return min(x.expiry for x in position.legs)


def _later_expiry(listed: Iterable[Any], position: Any) -> datetime.date | None:
    """The next expiry A-04 rolls into, the screen's own rule (#642); None = none listed."""
    from ofo_app.adjustment_readers import next_expiry  # noqa: PLC0415 - the screen's rule
    return next_expiry(listed, position.underlying, primary_expiry(position))


def _expiry_model(shared: FeedScope, read: PriceRead, expiry: datetime.date,
                  values: Mapping[str, Decimal]) -> tuple[Any, Any, Any, datetime.datetime]:
    """(chain, model, forward, snapshot instant) of one expiry; no forward (spot or chain refused) -> None, None."""
    chain = tuple(sorted(read.chains.get(expiry, ()), key=lambda q: q.instrument_id))
    instant = _snapshot_instant(read, expiry)
    rate, quality = value_of(values, RISK_FREE_RATE), settings_calc.forward_quality(values)  # in force
    try:
        fwd = shared.call((read.spot.underlying, expiry, instant, None), parity_forward, chain, read.spot, expiry,
                          instant, rate, quality)
        return chain, expiry_model(spot_reading(read.spot), fwd), fwd, instant
    except (ValueError, ArithmeticError):  # ForwardUnavailable / SpotRefused are ValueErrors: no model figures
        return chain, None, None, instant


def _snapshot_instant(read: PriceRead, expiry: datetime.date) -> datetime.datetime:
    return max([read.spot.timestamp, *(q.timestamp for q in read.chains.get(expiry, ()))])


def _option_greeks(em: Any, kind: Instrument, strike: Decimal, iv: Decimal) -> Greeks | None:
    """One option's per-unit UNROUNDED Greeks, as the screen's ``chain_values.chain_model`` carries them for the
    position's sums (ADR-008: rounded once, on the answer); None when the engine refuses the inputs."""
    try:
        return unit_greeks(em, kind, strike, iv)
    except (ValueError, ArithmeticError):
        return None


def _figures(shared: FeedScope, at: tuple, quote: Any, em: Any) -> tuple[Decimal | None, Greeks | None]:
    """(IV, Greeks) of one option through the SHARED per-option figures (REQ-050 AC-3, REQ-166 AC-2): each computed
    once per (feed owner, underlying, expiry, snapshot instant, instrument id, exact inputs) for every holder. The
    quote refusals are the chain values' own (no live price, no IV price -> no figure). ``at`` = (underlying, expiry,
    snapshot instant)."""
    if quote.instrument_type not in (Instrument.CE, Instrument.PE) or quote.strike is None \
            or not is_live_price(quote.ltp):
        return None, None
    price = iv_price(quote)
    if price is None:
        return None, None
    where = (*at, quote.instrument_id)
    iv = shared.call(where, solved_iv, em, quote.instrument_type, price, quote.strike)
    if iv is None:
        return None, None
    return iv, shared.call(where, _option_greeks, em, quote.instrument_type, quote.strike, iv)


def feed_spot(read: PriceRead, now: datetime.datetime) -> SourceReading:
    """The feed spot of a FRESH read stamped ``now`` (finding staleness-by-last-change-age).

    ``read_prices`` already judged freshness by the provider's connection-aware health; the quote's own timestamp is
    its LAST CHANGE, and Kite sends a packet only on a change, so a quiet contract on a live feed is current; the
    exception is an index quote older than ``detection.index_quote_max_age_seconds`` in market hours, which the
    provider's health already reports as not AVAILABLE (ADR-330 (39)), so it is not FRESH here. Stamping its last
    change instead made ``resolve_spot``'s feed-age window (3 s) answer "no spot" for every check more than 3 s after
    the last tick, the evaluation was withheld, and a rule whose value cleared its band was never read (round 2 RCA:
    the 23000 frame arrived inside the 10 s check interval and was 9 s old at the next check). A timestamp in the
    future, or none, is kept so ``resolve_spot`` still refuses it (fail closed); a read that is not FRESH raises."""
    if read.state is not PriceState.FRESH or read.spot is None:
        raise ValueError(f"feed_spot needs a fresh read, got {read.state}")
    # FRESH = the feed was AVAILABLE (connected, current) and the market open at this read (``feed_state``): live.
    # The ONE rule the screen applies too (``spot_source.feed_reading``, #639 item 1).
    return feed_reading(read.spot, now, feed_live=True)


#: the most (feed owner, underlying, expiry) row sets kept; a memory bound, not a business number (beyond it the least
#: recently used is dropped and built again when asked)
CHAIN_ROWS_KEPT: Final = 64


class ChainRowsStore:
    """The last chain rows built for each (feed owner, underlying, expiry). The screen's row builder reads the listed
    contracts, the chain's quotes, the expiry's model and instant and the scenario's rows, never the strategy, so every
    strategy on one market reads one build. An entry is reused only while ALL of those are EQUAL to what it was built
    from (compared, never hashed; a quote can change without moving the newest time). The feed owner is in the key: one
    user's feed never serves another's (ADR-053). Kept by the worker; used on its event loop only."""

    def __init__(self) -> None:
        #: (feed owner, underlying, expiry) -> (inputs, the build from them)
        self._entries: collections.OrderedDict[tuple, tuple[tuple, tuple]] = collections.OrderedDict()

    def __len__(self) -> int:
        return len(self._entries)

    def rows(self, key: tuple[str, str, datetime.date], inputs: tuple,
             build: Callable[[], tuple[tuple, dict, dict]]) -> tuple[tuple, dict, dict]:
        """(rows, ids, per-unit Greeks) for ``inputs``; the two mappings are the caller's own copies (rows, each row
        and each Greeks are immutable). ``inputs``' last item is the scenario's rows (None = no scenario), which can
        change in place, so it is copied when kept."""
        kept = self._entries.get(key)
        if kept is None or kept[0] != inputs:
            kept = self._entries[key] = ((*inputs[:-1], copy.deepcopy(inputs[-1])), build())
            while len(self._entries) > CHAIN_ROWS_KEPT:
                self._entries.popitem(last=False)
        self._entries.move_to_end(key)
        rows, ids, leg_greeks = kept[1]
        return rows, dict(ids), dict(leg_greeks)


def _rows_of(shared: FeedScope, read: PriceRead, at: tuple, chain: tuple, em: Any,  # noqa: PLR0913
             kept: ChainRowsStore | None) -> tuple[tuple, dict, dict]:
    """The chain rows of one expiry (``at`` = underlying, expiry, snapshot instant), from ``kept`` when its inputs are
    the ones an earlier check built from."""
    from ofo_app import scenario_mode  # noqa: PLC0415 - read at check time (the screen's own scenario switch)
    from ofo_app.adjustment_readers import chain_rows  # noqa: PLC0415 - the screen's own row builder
    underlying, expiry, instant = at
    scn = scenario_mode.current()

    def shared_greeks(_iid: str, q: Any) -> Greeks | None:  # the shared per-option figures (REQ-166 AC-2)
        return None if em is None or q is None else _figures(shared, at, q, em)[1]

    def build() -> tuple[tuple, dict, dict]:
        # the screen's own row builder over every listed contract of the expiry (the screen: see RESULTS-lane-fe2)
        return chain_rows(read.listed, expiry, {q.instrument_id: q for q in chain}, shared_greeks, scn)
    if kept is None:
        return build()
    inputs = (read.listed, chain, None if em is None else em.key_fields(), instant,
              None if scn is None else scn.rows_by_id)
    return kept.rows((shared.feed_owner, underlying, expiry), inputs, build)


def market_inputs(watched: Watched, read: PriceRead, shared: FeedScope, now: datetime.datetime,  # noqa: PLR0913
                  values: Mapping[str, Decimal], *, kept: ChainRowsStore | None = None) -> MarketInputs:
    """The screen's ``MarketInputs`` (``adjustment_readers.read_market``) from a fresh price read, every per-option
    figure from the shared cache instead of a whole-chain model: the nearest leg's expiry, the legs' rows, the same ATM
    IV rule (the IV of the call nearest the forward that the model prices), the same last close. Valued at the
    snapshot instant (the price's own time), so a figure is shared per price update; the screen values at its clock,
    so the two agree exactly when the clock reads the price's time (named in the module docstring).
    Not available -> None, as on the screen: no forward (spot or chain refused) -> no Greeks, no ATM IV, no forward.
    ``kept``: the worker's ``ChainRowsStore``; None = the rows are built for this call."""
    from ofo_app import scenario_mode  # noqa: PLC0415 - read at check time (the screen's own scenario switch)
    from ofo_app.adjustment_readers import (  # noqa: PLC0415 - the screen's own kind and last close
        expiry_kind_of,
        read_last_close,
    )
    position = watched.tracked.position
    expiry = primary_expiry(position)
    chain, em, fwd, instant = _expiry_model(shared, read, expiry, values)
    at = (read.spot.underlying, expiry, instant)

    rows, ids, leg_greeks = _rows_of(shared, read, at, chain, em, kept)
    later = _later_expiry(read.listed, position)  # A-04's expiry, read as the screen reads it (#642)
    later_model: tuple = ((), None, None)
    later_rows: tuple = ()
    if later is not None:  # that expiry's OWN forward and time
        later_chain, later_em, _fwd, later_instant = _expiry_model(shared, read, later, values)
        later_model = (later_chain, later_em, (read.spot.underlying, later, later_instant))
        later_rows, later_ids, later_greeks = _rows_of(shared, read, later_model[2], later_chain, later_em, kept)
        ids, leg_greeks = {**ids, **later_ids}, {**later_greeks, **leg_greeks}
    vol = None
    if em is not None and fwd is not None:
        calls = sorted((q for q in chain if q.instrument_type is Instrument.CE and q.strike is not None),
                       key=lambda q: (abs(q.strike - fwd.forward), -q.strike))
        for q in calls:  # read_market's _atm_vol: the call nearest the forward among those the model prices
            iv, g = _figures(shared, at, q, em)
            if iv is not None and g is not None:
                vol = iv
                break
    try:
        years = year_fraction(instant, expiry)
    except ValueError:
        years = None
    feed = feed_spot(read, now)
    last = read_last_close(read.spot, False, scenario_mode.current(), now)  # a check runs only with the market open
    own = {x.tradingsymbol for x in position.legs}
    by_id = {q.instrument_id: q for q in chain}
    by_id |= {q.instrument_id: q for q in later_model[0]}
    leg_ivs = {}  # GC-IC1 1b: each own leg's IV, the same shared per-option figure as its Greeks
    later_at = {q.instrument_id for q in later_model[0]}
    for sym, iid in ids.items():
        where, model = (later_model[2], later_model[1]) if iid in later_at else (at, em)
        if model is not None and sym in own and iid in by_id \
                and (iv := _figures(shared, where, by_id[iid], model)[0]) is not None:
            leg_ivs[sym] = iv
    return MarketInputs(tuple(rows) + tuple(later_rows), ids, None if fwd is None else fwd.forward, years, vol, feed,
                        last, now,
                        expiry_kind_of(expiry, read.listed, read.futures,
                                       scenario_mode.current()), leg_greeks,
                        fwd, leg_ivs, index_day_open(read.day, now),
                        carry_gap_pct=values.get(settings_calc.CARRY_GAP_PERCENT),  # absent -> no figures, named reason
                        s02_delta_per_lot=values.get(settings_calc.SITUATION_NET_DELTA_PER_LOT),  # absent: not checked
                        s12_percent=values.get(settings_calc.SITUATION_BIG_WIN_PERCENT), regime=watched.regime)


def background_state(watched: Watched, read: PriceRead, shared: FeedScope, now: datetime.datetime,  # noqa: PLR0913
                     values: Mapping[str, Decimal], prefs: Preferences,
                     margin: Mapping | None = None, *,
                     user_values: Mapping[str, Decimal] | None, rates: Any = None) -> pe.StrategyState:
    """The check's state through the SCREEN's own builder (``adjustment_check.state_of``), never a copy of it; the
    carry gap in force is resolved there (ADR-245) from ``user_values`` (required: the store's own-values record, or
    None for no user read path) and ``watched.strategy_layer``."""
    return state_from_market(watched, market_inputs(watched, read, shared, now, values), now, values, prefs, margin,
                             user_values=user_values, rates=rates)


def state_from_market(watched: Watched, market: MarketInputs, now: datetime.datetime,  # noqa: PLR0913
                      values: Mapping[str, Decimal], prefs: Preferences,
                      margin: Mapping | None, *, user_values: Mapping[str, Decimal] | None,
                      rates: Any) -> pe.StrategyState:
    """``background_state`` from an already built market. Margin: the cached block of the screen's margin reader
    (``MarginCache.block_for``; None = not known: ``missing_margin``). ``rates`` (REQUIRED, #661 item 1): the charge
    rates in force from the screen's own source (``routes.outcome.load_charge_rates``, read on the rebuild, never per
    check); they price the cheapest offered approach exactly as the screen check does, so T-19 is checked in the
    background (REQ-165). None = not readable / no seam: no approach is priced and T-19 is not checked, with that
    reason (never a guess). The REST spot is not read (a check runs only on a fresh feed). ``values``: the settings in
    force this cycle (rate, forward settings, feed windows, REQ-167); ``prefs``: the strategy owner's preferences (the
    approach config, REQ-168), as the screen passes them."""
    spot = resolve_spot(market.feed, None, market.last_close, now=now, windows=settings_calc.feed_windows(values))
    return check.state_of(watched.tracked, market, spot, margin, rates, fresh=True, body=watched.body,
                          config=prefs.approach, user_values=user_values, strategy_layer=watched.strategy_layer,
                          entry_facts=watched.entry_facts, resolved=watched.resolved)


#: the worker's margin seam: the strategy and the market of its last check -> the screen's margin block (``state``
#: ``stated`` with ``value``, or a non-stated block, or None for a failed read)
MarginOf = Callable[["Watched", MarketInputs], Awaitable[Mapping | None]]


def carry_rule_on(body: Mapping | None) -> bool:
    """A playbook with a switched-on carry day rule (its record carries the stated margin, REQ-159 AC-4)."""
    rules = body.get("day_rules") if isinstance(body, Mapping) else None
    return any(isinstance(r, Mapping) and r.get("on") is True and r.get("when") in pe.CARRY_WHENS
               and r.get("action") == pe.DAY_ACTION_CARRY_CHECK for r in rules) if isinstance(rules, list) else False


def margin_needed(body: Mapping | None, resolved: Any = None) -> bool:
    """The strategies whose margin is read: an ACTIVE % of margin stop line in force (``settings_in_force``, contract
    step 3: never the body's T-16 directly) OR a carry day rule on OR T-14 on in scenario mode (B2).
    ``resolved``: the strategy's
    ``adjustment_check.Resolved`` (a pre-ADR-247 plan's own T-16); None -> the body as a followed playbook."""
    from ofo_app import settings_in_force as sif  # noqa: PLC0415 - it imports adjustment_check, as this module does

    if body is None:
        return False
    r = resolved if resolved is not None else check.Resolved("active", body, None, None, False,
                                                             saved_before_adr247=False)
    return sif.margin_line_on(r) or carry_rule_on(body) or t14_on(body)


def t14_on(body: Mapping | None) -> bool:
    """T-14 (ic-e2e-paper design decision 8) on, in live and test-data mode alike (ADR-278): its value is a % of the
    margin blocked, so it needs the margin read."""
    t = ((body.get("triggers") if isinstance(body, Mapping) else None) or {}).get("T-14")
    return isinstance(t, Mapping) and t.get("on") is True


@dataclass(frozen=True)
class MarginEntry:
    legs: tuple  # the position's legs the block was read for (a changed position is not refreshed yet)
    block: Mapping | None  # the screen's margin block; None = the read failed
    read_at: datetime.datetime


class MarginCache:
    """Per strategy: the last margin read and its time (module docstring, step 3). The check only reads it."""

    def __init__(self, margin_of: MarginOf | None) -> None:
        self._margin_of = margin_of
        self._entries: dict[int, MarginEntry] = {}
        self._markets: dict[int, tuple[tuple, MarketInputs]] = {}  # strategy -> (its legs, its last check's market)
        self.calls: dict[int, int] = {}  # strategy -> margin reads made (status and tests)

    def seen(self, w: Watched, market: MarketInputs) -> None:
        """A check's market (its instrument ids are the margin basket's keys); read by the next refresh."""
        if margin_needed(w.body, w.resolved):
            self._markets[w.strategy_id] = (w.tracked.position.legs, market)

    def block_for(self, w: Watched, now: datetime.datetime) -> Mapping | None:
        """The block a check uses: the entry for the current legs younger than ``MARGIN_STALE_S``, else None."""
        e = self._entries.get(w.strategy_id)
        if e is None or e.legs != w.tracked.position.legs or _seconds(now - e.read_at) > MARGIN_STALE_S:
            return None
        return e.block

    def due(self, w: Watched, now: datetime.datetime) -> bool:
        if self._margin_of is None or not margin_needed(w.body, w.resolved) or w.strategy_id not in self._markets:
            return False
        e = self._entries.get(w.strategy_id)
        return e is None or e.legs != w.tracked.position.legs or _seconds(now - e.read_at) >= MARGIN_REFRESH_S

    async def refresh(self, monitors: Iterable[Watched], clock: Callable[[], datetime.datetime]) -> list[int]:
        """One pass: each due strategy read once (one strategy's failure is its own ``None``, never the old figure).
        Returns the strategies whose margin is now STATED for legs that had none (first read or new legs; k16): the
        worker re-checks them at the next cycle. A failed read, or a plain re-read of the same legs, is not returned."""
        live = set()
        fresh: list[int] = []
        for w in monitors:
            sid = w.strategy_id
            live.add(sid)
            now = clock()
            if not self.due(w, now):
                continue
            legs, market = self._markets[sid]
            if legs != w.tracked.position.legs:
                continue  # the position changed since its last check: refreshed after the next check
            self.calls[sid] = self.calls.get(sid, 0) + 1
            old = self._entries.get(sid)
            try:
                block = await self._margin_of(w, market)  # type: ignore[misc]
            except Exception as exc:  # noqa: BLE001 - a failed read is "margin not known", retried next window
                log.warning("background: margin of strategy %s unreadable: %s", sid, type(exc).__name__)
                block = None
            self._entries[sid] = MarginEntry(legs, block, now)
            if block is not None and (old is None or old.legs != legs):
                fresh.append(sid)
        for gone in [k for k in self._entries if k not in live]:
            self._entries.pop(gone, None)
            self._markets.pop(gone, None)
        return fresh


def screen_margin_reader(margin_of: Any) -> MarginOf:
    """The worker's margin seam over the SCREEN's own margin read (``routes.adjustment_check.current_margin`` with an
    ``ApproachMargin``, ``routes.adjustment.get_approach_margin``): the same legs, the same block."""
    from ofo_app.routes.adjustment_check import current_margin  # noqa: PLC0415 - the route module, at run time

    async def read(w: Watched, market: MarketInputs) -> Mapping | None:
        return await current_margin(margin_of, w.tracked, market)
    return read


def worker_margin_of(login: StoredLogin, ctx: Any, source: Any) -> MarginOf:
    """The worker's T-16 margin seam. D-36 round 2: every read gets its OWN ``ApproachMargin`` (``get_approach_margin``
    makes the unit of work's one ``RequestFunds``), so no failed or stale funds read of that holder is reused by the
    next read. #723: that holder is marked ``fresh``, so the plan cache of the planning screen (ADR-099, kept until the
    plan changes) never answers the worker: each refresh reads Zerodha, and a failed read gives the non-stated block,
    never an earlier figure."""
    from ofo_app.routes.adjustment import get_approach_margin  # noqa: PLC0415
    from ofo_app.routes.adjustment_check import current_margin  # noqa: PLC0415 - the route module, at run time

    async def read(w: Watched, market: MarketInputs) -> Mapping | None:
        margin_of = get_approach_margin(ctx, source)
        margin_of.funds.fresh = True  # #723: never the screen's kept figure
        return await current_margin(margin_of, w.tracked, market)
    return login.reading(read)


class StoredLogin:
    """The day's stored broker login as this process's margin read needs it (#627). The process holds no live Kite
    session (``live_market.current_session`` is None here), so the stored one is read again at the start of each margin
    read: a login that arrives later, a re-login and an expiry are each seen with no restart. Memory only, never the
    token in a log, a repr or a return value."""

    def __init__(self, read_session: Callable[[str], Awaitable[Any]], clock: Callable[[], datetime.datetime]) -> None:
        self._read = read_session
        self._clock = clock
        self._found: Any = None  # the StoredSession read this round, or None

    def __repr__(self) -> str:
        return "StoredLogin()"

    async def reload(self) -> None:
        from ofo_app.live_market import OWNER_REF  # noqa: PLC0415
        try:
            found = await self._read(OWNER_REF)
            if found is not None and found.expires_at is not None and found.expires_at <= self._clock():
                found = None
        except Exception as exc:  # noqa: BLE001 - no readable login = not checked; the message may carry secrets
            log.warning("background: the stored broker login is unreadable: %s", type(exc).__name__)
            found = None
        self._found = found

    def session(self) -> tuple[str, bytes] | None:
        from ofo_app.live_market import OWNER_REF  # noqa: PLC0415
        return None if self._found is None else (OWNER_REF, self._found.fingerprint)

    async def open_client(self) -> Any:
        from ofo_app.live_market import margin_client  # noqa: PLC0415
        from ofo_app.outcome_margin import READ_TIMEOUT_SECONDS  # noqa: PLC0415
        found = self._found  # this client only serves the outcome read, whose two calls run together (issue 807)
        return None if found is None else margin_client(found.api_key, found.access_token, READ_TIMEOUT_SECONDS)

    async def open_reads(self) -> Any:
        """The Kite read client of the stored login (read again just now), or None with no usable login."""
        from ofo_app.live_market import reads_client  # noqa: PLC0415
        await self.reload()
        found = self._found
        return None if found is None else reads_client(found.api_key, found.access_token)

    def reading(self, margin_of: MarginOf) -> MarginOf:
        """``margin_of`` preceded by one fresh read of the stored login (each strategy's read is at most every
        ``MARGIN_REFRESH_S``)."""
        async def read(w: Watched, market: MarketInputs) -> Mapping | None:
            await self.reload()
            return await margin_of(w, market)
        return read


def worker_rest_spot(login: StoredLogin) -> Callable[[str], Awaitable[SourceReading]]:
    """The worker's REST index read: this process's ONE shared cached read (``live_market.index_spot_from``) on the
    stored login. Rate: the worker asks only when its book has no usable index tick; the TTL (5 s) and single flight
    hold it to at most one call per 5 s per index for ALL strategies (REQ-118)."""
    async def read(underlying: str) -> SourceReading:
        from ofo_app.adjustment_readers import index_name  # noqa: PLC0415
        from ofo_app.live_market import index_spot_from  # noqa: PLC0415
        name = index_name(underlying)
        return SourceReading(SourceState.NOT_FOUND) if name is None else await index_spot_from(name, login.open_reads)
    return read


def stored_login(clock: Callable[[], datetime.datetime]) -> StoredLogin:
    """The worker's login reader. Broker settings that cannot be loaded mean no login (T-16 "not checked"), never a
    worker that stops: every other rule check keeps running."""
    from ofo_app.broker_config import BrokerConfigError, load_broker_config  # noqa: PLC0415
    from ofo_app.broker_crypto import TokenCipher  # noqa: PLC0415
    from ofo_app.db import get_engine  # noqa: PLC0415
    from ofo_app.feed_main import store_readers  # noqa: PLC0415

    async def no_session(_user: str) -> None:
        return None

    try:
        broker = load_broker_config()
    except BrokerConfigError as exc:  # the message may carry secrets: the type only
        log.warning("background: the broker settings are unusable, T-16 is not checked: %s", type(exc).__name__)
        return StoredLogin(no_session, clock)
    _users, read_session = store_readers(lambda: get_engine().connect(), TokenCipher(broker.token_key), broker.api_key)
    return StoredLogin(read_session, clock)


@dataclass(frozen=True)
class Recorded:
    """What ``record_check`` wrote: rule id -> open record id of each flagged rule, and the evaluation it stored (its
    memory is the worker's rule memory until the next write)."""

    opened: Mapping[str, int]
    evaluation: pe.Evaluation


def _write_key(ev: pe.Evaluation) -> tuple:
    """What a write changes: the rule memory, the flagged rules and the clear rules (a clear rule lapses its record)."""
    memory = tuple(sorted((rid, tuple(sorted(m.items()))) for rid, m in ev.memory.items()))
    return memory, frozenset(r.rule_id for r in ev.results if isinstance(r, pe.Flag)), frozenset(ev.clear)


async def record_check(watched: Watched, state: pe.StrategyState, prefs: Preferences,
                       scn: Any = None) -> Recorded:
    """The check's rule memory in one transaction, through the screen's own function (REQ-165 AC-5). Opens no record:
    records are the alert gate's (``DbGateStore.apply``, ADR-237 (6)). ``opened`` is empty. No ``scn`` -> the
    process's scenario (``scenario_mode.current()``, None live), as the worker's own check reads it (issue 65: the
    stored entry baseline and the worker's must be the same one; scn=None here once stored the CURRENT state)."""
    from ofo_app import scenario_mode  # noqa: PLC0415 - read at check time
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415 - the database layer only when a check runs
    scn = scenario_mode.current() if scn is None else scn
    async with get_sessionmaker()() as db:
        ev = await check.evaluate_and_remember(db, watched.user_ref, watched.strategy_id, watched.body, state, scn,
                                               watched.tracked.position, gap_until=prefs.gap_until)
        await db.commit()
    return Recorded({}, ev)


@dataclass(frozen=True)
class GateLoad:
    """What the rebuild task read for one strategy's gate (ADR-237 (5)): the last record per rule and today's count,
    today's held crossings (``playbook_store.HeldToday``, oldest first), the pinned style (None = automatic), the
    end of the user's pause (A-38; None = never paused or cleared; compared with each check's own time)."""

    rows: alert_gate.GateRows
    held: tuple = ()
    pin: str | None = None
    paused_until: datetime.datetime | None = None
    watches: tuple = ()  # A-37 (GC-IC1 4c): the user's active level watches (``level_watch.LevelWatch``)
    #: issue 65: the stored F-71 rule memory (``playbook_store.rule_states``: starting point -> rule id ->
    #: (held_at_entry, seen_clear)), so a restarted worker's first check reads the memory, never a fresh baseline
    rule_memory: Mapping = dataclasses.field(default_factory=dict)


@dataclass(frozen=True)
class GateContext:
    """One check's evaluation, state and strategy. It rides on each rule's sample (``RuleSpec.sample``) through the
    gate, so an event takes its words from the check whose sample confirmed it, never from a later one (#709 item 7)."""

    evaluation: pe.Evaluation
    state: pe.StrategyState
    watched: Watched


@dataclass(frozen=True)
class GateBatch:
    """One gate step's events for one strategy, queued for the writer in step order (#636 r6). Each event carries its
    own check (``event.sample``)."""

    watched: Watched
    events: tuple
    queued_at: datetime.datetime | None = None  # the worker clock at the step (the oldest one's age is logged)


@dataclass(frozen=True)
class Unplanned:
    """A tracked strategy with NO plan: nothing of it is watched (ADR-330 (11)), but the side-closed question is still
    asked (ADR-330 (46)). It holds only what that question and the expiry lapse read."""

    user_ref: str
    strategy_id: int
    tracked: Any  # routes.adjustment.Tracked


class Listed(list):
    """The lister's answer (#636 r6 review): the strategies listed, and ``unread`` = the ids whose read RAISED (the
    database down, a bad row). An unread strategy did not leave the list: its queued gate events are kept.
    ``unplanned`` = the tracked strategies with no plan: not monitored, only asked about a closed side."""

    def __init__(self, items: Iterable[Watched] = (), unread: Iterable[int] = (),
                 unplanned: Iterable[Unplanned] = ()) -> None:
        super().__init__(items)
        self.unread = frozenset(unread)
        self.unplanned = tuple(unplanned)


#: ADR-237 (3) promises an intraday record within 10 s of its close: a queued event older than this is logged once
#: RA (issue 876): the loss rules and guards whose silent outcome the worker names in its log (rule id or trigger id)
_LOSS_RULES: Final = frozenset({sl.TRIGGER_MAX_LOSS, sl.RUPEE_LOSS_RULE, sl.CREDIT_RULE})
GATE_EVENT_AGE_WARN_S: Final = 10
#: while one strategy's event writes keep failing, a count line (no traceback) every this many failures
GATE_FAIL_COUNT_EVERY: Final = 10


#: a day rule record names its approaches in the one approach slot, in order: "A-28,A-27" (GC-IC1 1a)
DAY_APPROACH_SEPARATOR = ","


def _quantized(v: object) -> Decimal | None:
    from ofo_app.routes.adjustment_check import SHOWN_PLACES  # noqa: PLC0415 - the screen's shown scale
    return v.quantize(SHOWN_PLACES) if isinstance(v, Decimal) else None


def gate_group(strategy_id: int, at: datetime.datetime) -> str:
    """The record group of one candle close: every record opened at that close shares it. Letters and digits only
    (the inbox keys a group as ``<strategy>-<group>`` in an ``Identifier``, ``^[A-Za-z0-9_\\-.]{1,64}$``): the close
    in IST to the microsecond, e.g. ``7-20261102T100000000000``; never an isoformat (':' and '+' made the inbox 500)."""
    return f"{strategy_id}-{at.astimezone(IST):%Y%m%dT%H%M%S%f}"


@dataclass(frozen=True)
class RecordFields:
    """Every snapshot field of a stored record, from ONE check (the event's own sample); all None without one."""

    trigger: str | None = None
    stage_name: str | None = None
    stage: str | None = None
    cmp: str | None = None
    label: str | None = None
    unit: str | None = None
    beyond: tuple | None = None
    adjustments: int | None = None
    extra: Mapping = dataclasses.field(default_factory=dict)  # approach / cost / unpriced, carry, target


def record_fields(e: alert_gate.Opened | alert_gate.Escalated | alert_gate.Held) -> RecordFields:
    """#709 item 7: the record's words and figures from ``e.sample`` alone, the check whose sample confirmed it. A
    sample that is not a ``GateContext`` (an event built with none) gives NO fields, never a guess from a later check:
    a record with no condition words is visible, a record with another check's figures is wrong and looks right."""
    from ofo_app.routes.adjustment_check import (  # noqa: PLC0415 - the screen's T-19 and target words
        cheapest,
        t19_record,
        target_record,
    )
    ctx = e.sample
    if not isinstance(ctx, GateContext):
        log.warning("background: the %s event of %s carries no check; its record fields are left empty",
                    type(e).__name__, e.rule_id)
        return RecordFields()
    ev, w = ctx.evaluation, ctx.watched
    rv = next((v for v in ev.values if v.rule_id == e.rule_id), None)
    flag = next((r for r in ev.results if isinstance(r, pe.Flag) and r.rule_id == e.rule_id), None)
    trigger, cmp, label, unit = check.record_words(w.body, e.rule_id, rv)
    t19 = t19_record(trigger or "", cheapest(ctx.state))
    if not t19 and rv is not None and rv.approaches:  # a day rule names its approaches (GC-IC1 1a)
        t19 = {"approach": DAY_APPROACH_SEPARATOR.join(rv.approaches)}
    if rv is not None and rv.carry is not None:  # the carry check's content (GC-IC1 1b)
        t19 = {**t19, "carry": check.carry_record(rv.carry)}
    if flag is not None and (passed := check.passed_time_exit_line(w.body, flag)) is not None:
        label = str(passed)  # ADR-351: a time-rule record's line is its label, so it says the date has passed
    return RecordFields(trigger, ev.stage_name, flag.stage_name if flag is not None else ev.stage_name, cmp, label,
                        unit, None if rv is None else rv.beyond, _count_of(w.tracked),
                        {**t19, **target_record(trigger or "", ctx.state)})


def _trigger_of_kind(rule_id: str, trigger: str | None) -> str:
    """What ``kind_of`` reads: a watched level is known by its rule id; every other record by its trigger."""
    return rule_id if rule_id.startswith(level_watch.RULE_PREFIX) else trigger or rule_id


class Applied(dict):
    """``DbGateStore.apply``'s answer: rule id -> id of each alert raised; ``dropped``: events never written because
    their level is no longer watched; ``retry``: events not written because the watches could not be read."""

    dropped: tuple = ()
    retry: tuple = ()


_CROSSINGS = (alert_gate.Opened, alert_gate.Escalated, alert_gate.Held)


def _reads_watches(e: Any) -> bool:
    """A crossing that a watched level made: a watch rule's own, or a rule whose trigger T-20 fired."""
    if not isinstance(e, _CROSSINGS):
        return False
    if e.rule_id.startswith(level_watch.RULE_PREFIX):
        return True
    return any(h.fired and h.trigger_id == "T-20" for h in _sample_hits(e))


def _sample_hits(e: Any) -> tuple:
    ctx = e.sample
    values = ctx.evaluation.values if isinstance(ctx, GateContext) else ()
    return next((v.hits for v in values if v.rule_id == e.rule_id), ())


def _still_watched(e: Any, now: Mapping[str, Decimal]) -> bool:
    """Is the level ``e`` crossed still stored? A T-20 rule stands while one level its sample had reached is, and an
    any-of rule also while another of its triggers fired."""
    if e.rule_id.startswith(level_watch.RULE_PREFIX):
        return now.get(e.rule_id) == e.shown_threshold
    ctx = e.sample
    if any(r["id"] == e.rule_id and "any_of" in r for r in ctx.watched.body.get("rules", ())) \
            and any(h.fired and h.trigger_id != "T-20" for h in _sample_hits(e)):
        return True
    return any(level_watch.answer(x, ctx.state.spot) and now.get(level_watch.rule_id(x.direction)) == x.level
               for x in ctx.state.watches)


async def _on_current_levels(db: Any, w: Watched, events: tuple) -> tuple[tuple, tuple, tuple]:
    """Issue 1013: a watched level moved or removed after the check that took the sample, and not yet re-read by the
    worker, never alerts: each crossing of a watched level is confirmed against the level stored NOW, in the writing
    transaction. -> (to write, dropped, to retry). A failed read (inside its own savepoint) holds back only those
    crossings and the later events of their rules. (A Lapsed / TrueAgain raises nothing and passes through.)"""
    watched = tuple(e for e in events if _reads_watches(e))
    if not watched:
        return events, (), ()
    from ofo_app import strategy_level_watch_store  # noqa: PLC0415 - database layer at run time
    try:
        async with db.begin_nested():
            stored = await strategy_level_watch_store.watches_of(db, w.user_ref, w.strategy_id)
    except Exception as exc:  # noqa: BLE001 - contained: the other alerts are written, these are retried
        log.warning("background: strategy %s: the level watches could not be read (%s); its watch alerts are retried",
                    w.strategy_id, type(exc).__name__)
        held_rules: set[str] = set()
        keep, retry = [], []
        for e in events:
            if _reads_watches(e):
                held_rules.add(e.rule_id)
            (retry if e.rule_id in held_rules else keep).append(e)
        return tuple(keep), (), tuple(retry)
    now = {level_watch.rule_id(x.direction): x.level for x in stored}
    dropped = tuple(e for e in watched if not _still_watched(e, now))
    if dropped:
        log.info("background: strategy %s: a watched level changed before its crossing was written; no alert",
                 w.strategy_id)
    return tuple(e for e in events if not any(e is d for d in dropped)), dropped, ()


class DbGateStore:
    """The real gate store: ``playbook_store`` and the pin store, one session per call."""

    async def load(self, w: Watched, today: datetime.date) -> GateLoad:
        from ofo_app import (  # noqa: PLC0415 - database layer at run time
            playbook_store,
            strategy_alert_style_store,
            strategy_level_watch_store,
            strategy_pause_store,
        )
        from ofo_app.db import get_sessionmaker  # noqa: PLC0415
        async with get_sessionmaker()() as db:
            rows = await playbook_store.gate_rows(db, w.user_ref, w.strategy_id, today,
                                                  stops=sl.plan_exit_rule_ids(w.body))
            held = await playbook_store.held_today(db, w.user_ref, w.strategy_id, today)
            pin = await strategy_alert_style_store.pin_of(db, w.user_ref, w.strategy_id)
            until = await strategy_pause_store.pause_of(db, w.user_ref, w.strategy_id)
            watches = await strategy_level_watch_store.watches_of(db, w.user_ref, w.strategy_id)
            memory = await playbook_store.rule_states(db, w.user_ref, w.strategy_id)
        return GateLoad(rows, held, pin.style, until, watches, memory)

    async def apply(self, w: Watched, events: Iterable[alert_gate.Event]) -> Applied:
        """The gate's events in ONE transaction, every write through ``actionable_alerts`` (ADR-330: the one module);
        rule id -> id of each alert raised. A closed candle that clears the line (Lapsed) only notes "no longer true
        since" on the open alert: it stays in Active until the user answers (ADR-330 (3)). A worse close
        (``Escalated``) updates the same open row and marks it escalated (one open alert per rule, REQ-112); the first
        close past the line again (``TrueAgain``) clears the note at once and opens no second row.
        Every field of a record's snapshot is from the event's own sample (``record_fields``)."""
        from ofo.alerts import kind_of  # noqa: PLC0415

        from ofo_app import actionable_alerts, playbook_store  # noqa: PLC0415 - database layer at run time
        from ofo_app.db import get_sessionmaker  # noqa: PLC0415
        source = playbook_store.SOURCE_SYSTEM if w.is_system else playbook_store.SOURCE_OWN
        opened = Applied()
        events = tuple(events)
        async with get_sessionmaker()() as db:
            # TR-006: the worker's list can still hold a trade that was just exited. Asked (and share-locked) FIRST, so
            # the whole step waits for a running exit and takes no lock in the other order
            if await actionable_alerts.trade_closed(db, w.user_ref, w.strategy_id):
                return opened
            events, opened.dropped, opened.retry = await _on_current_levels(db, w, events)
            for e in events:
                if isinstance(e, alert_gate.Lapsed) and e.rule_id.startswith(level_watch.RULE_PREFIX):
                    # ADR-242 (3): the level cleared at a close: that episode's watch record closes (lapsed)
                    await actionable_alerts.close_level_watch(db, w.user_ref, w.strategy_id, e.rule_id, at=e.at)
                    continue
                if isinstance(e, (alert_gate.Lapsed, alert_gate.TrueAgain)):  # "no longer true" / "true again"
                    await actionable_alerts.note_rule_condition(
                        db, w.user_ref, w.strategy_id, e.rule_id, still_true=isinstance(e, alert_gate.TrueAgain),
                        at=e.at)
                    continue
                f = record_fields(e)
                # GC-ICFIX: the event's own numbers (the confirming sample's), never the latest check's
                value = _quantized(e.value if isinstance(e.value, Decimal) else e.shown_value)
                threshold = _quantized(getattr(e, "threshold", None))
                if threshold is None:  # 0 is a real threshold (T-02), so no `or`
                    threshold = _quantized(e.shown_threshold)
                if isinstance(e, alert_gate.Held):
                    await actionable_alerts.record_held(db, w.user_ref, w.strategy_id, e.rule_id,
                                                        trigger_id=f.trigger, stage=f.stage_name, value=value,
                                                        threshold=threshold, reason=e.reason)
                    continue
                kind = kind_of(_trigger_of_kind(e.rule_id, f.trigger))
                # ADR-351: only the time exit's OWN rule is told by date-time. A combined rule led by the time exit
                # takes the same path as every other rule, so what was told before never silences its loss stop
                own_exit = kind == "plan_time_exit" and e.rule_id in sl.time_exit_rule_ids(w.body)
                since = check.time_exit_since(w.body) if own_exit else None
                raise_it = (functools.partial(actionable_alerts.raise_actionable, kind=kind) if since is None
                            else functools.partial(actionable_alerts.raise_time_exit, since=since,
                                                   words=f.label,
                                                   combined=sl.combined_time_exit_rule_ids(w.body)))  # ADR-351
                rec = await raise_it(
                    db, w.user_ref, w.strategy_id, e.rule_id, at=e.at, value=value,
                    threshold=threshold, trigger_id=f.trigger, stage=f.stage, group=gate_group(w.strategy_id, e.at),
                    source=source, cmp=f.cmp, label=f.label, unit=f.unit, worse=e.worse, beyond=f.beyond,
                    limit=_quantized(e.limit),
                    adjustments=_count_of(w.tracked) if f.adjustments is None else f.adjustments, **f.extra)
                if rec is not None:
                    opened[e.rule_id] = rec.id
            await db.commit()
        return opened

    async def lapse_expired(self, w: Watched, today: datetime.date) -> bool:
        """D-30: the open records of a strategy whose last expiry is before ``today`` lapse as contract_expired
        (``playbook_store.lapse_expired``); True when any did. A failure raises (the rebuild contains it per
        strategy)."""
        from ofo_app import actionable_alerts  # noqa: PLC0415 - database layer at run time
        from ofo_app.db import get_sessionmaker  # noqa: PLC0415
        expiry = _last_expiry(w)
        async with get_sessionmaker()() as db:
            lapsed = await actionable_alerts.close_expired(db, w.user_ref, w.strategy_id, expiry, today)
            await db.commit()
        return bool(lapsed)

    async def raise_side_closed(self, w: Watched, at: datetime.datetime) -> int | None:
        """ADR-330 (2): when one side of the entry condor is closed, ONE side_closed alert through the one alert module
        (``side_closed.raise_if_closed``); the id, or None when nothing is closed or it was raised before."""
        from ofo_app import side_closed  # noqa: PLC0415 - database layer at run time
        from ofo_app.db import get_sessionmaker  # noqa: PLC0415
        async with get_sessionmaker()() as db:  # no source: the notice is not an adjustment flag
            found = await side_closed.raise_if_closed(db, w.user_ref, w.strategy_id, w.tracked, at=at, source=None)
            await db.commit()
        return found


def _last_expiry(w: Watched | Unplanned) -> datetime.date | None:
    return max((x.expiry for x in w.tracked.position.legs), default=None)


Lister = Callable[[], Awaitable[list[Watched]]]
Recorder = Callable[[Watched, pe.StrategyState, Preferences], Awaitable[Any]]
#: (underlying, IST trading day, expiry, ATM IV) -> stored (ADR-277 (4)); ``record_daily_iv`` is the real one
DailyIvRecorder = Callable[[str, datetime.date, datetime.date, Decimal], Awaitable[Any]]


async def record_daily_iv(underlying: str, day: datetime.date, expiry: datetime.date, atm_iv: Decimal) -> bool:
    """ADR-277 (4): the app's own ATM IV of the day (``daily_atm_iv_store.record``: the first value of the day kept)."""
    from ofo_app import daily_atm_iv_store  # noqa: PLC0415 - the database layer only when a write runs
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415
    async with get_sessionmaker()() as db:
        stored = await daily_atm_iv_store.record(db, underlying, day, expiry, atm_iv)
        await db.commit()
    return stored


def daily_iv_of(w: Watched, read: PriceRead, market: MarketInputs,
                now: datetime.datetime) -> tuple[str, datetime.date, datetime.date, Decimal] | None:
    """ADR-277 (4): what today's ATM IV row of the strategy's underlying would be from this check, or None. Only LIVE
    mode (scenario data never enters the real history), only a fresh read (the market is open: ``_check_unpaused``
    checks nothing else), only when the check's ATM IV (``market.vol``) is stated and its expiry is the NEAREST listed
    option expiry of the underlying (one tenor per day, whichever strategy gives it first)."""
    from ofo_app import scenario_mode  # noqa: PLC0415 - read at check time (the screen's own scenario switch)
    if scenario_mode.current() is not None or market.vol is None or read.state is not PriceState.FRESH:
        return None
    day = now.astimezone(IST).date()
    position = w.tracked.position
    expiry = primary_expiry(position)
    listed = [lc.contract.expiry for lc in read.listed
              if lc.contract.expiry is not None and lc.contract.expiry >= day]
    if not listed or expiry != min(listed):
        return None
    return position.underlying, day, expiry, market.vol
#: every registry setting in force at the worker clock, from MEMORY (``settings_cache.SettingsCache.at``; #636 r4)
SettingsAt = Callable[[datetime.datetime], Mapping[str, Decimal]]
PreferencesRead = Callable[[str], Awaitable[Preferences]]  # one user's preferences in force now (REQ-168)
Observer = Callable[[Watched, pe.StrategyState], None]  # every state a check built (tests and status)
UserValuesRead = Callable[[str], Awaitable[Mapping[str, Decimal]]]  # one user's preference values in force (REQ-168)


class Worker:
    """The background role's monitors and their cycle. Every seam is injected; ``main`` wires the real ones."""

    def __init__(self, *, provider_for: Callable[[str], Any], lister: Lister,  # noqa: PLR0913, PLR0915
                 clock: Callable[[], datetime.datetime], settings: SettingsAt, preferences: PreferencesRead,
                 recorder: Recorder = record_check,
                 cache: SharedCompute | None = None, max_per_cycle: int = DEFAULT_MAX_PER_CYCLE,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep, want_client: Any = None,
                 observe: Observer | None = None,
                 rebuild_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
                 db_gate: DbGate | asyncio.Lock | None = None,
                 side_tasks: tuple[Callable[[], Coroutine[Any, Any, None]], ...] = (),
                 gate_store: Any = None, user_values: UserValuesRead | None = None,
                 margin_of: MarginOf | None = None,
                 before_cycle: Callable[[], Awaitable[None]] | None = None,
                 daily_iv: DailyIvRecorder | None = None,
                 rest_spot: Callable[[str], Awaitable[SourceReading]] | None = None, bus: Any = None,
                 kinds: dict[tuple[str, datetime.date], Any] | None = None) -> None:
        if max_per_cycle < 1:
            raise ValueError("max_per_cycle must be at least 1")
        self._provider_for, self._lister, self._clock = provider_for, lister, clock
        #: the shared cached REST index read of THIS process (``live_market.index_spot`` via ``read_rest_spot``); None =
        #: no REST door (scenario / tests): the index tick of the book is the only source, as before
        self._rest_spot = rest_spot
        self._rest_deadline = REST_SPOT_DEADLINE_S
        #: slot -> (the reading a FRESH check used, when it was noted): written with the monitoring snapshot (Lane FE)
        self._readings: dict[str, tuple[monitoring_state.IndexReading, datetime.datetime]] = {}
        self._rest_cycle: dict[str, SourceReading] = {}  # underlying -> this cycle's ONE REST answer (F4/F5)
        self.paused_why: dict[int, str] = {}  # strategy -> the REST stand-in's reason that paused it ("rest_stale")
        self._spot_logged: set[tuple[str, str]] = set()  # (IST minute, underlying) of the not-available lines written
        self._settings, self._preferences = settings, preferences
        self._values: Mapping[str, Decimal] | None = None  # the last good settings read (a failed read keeps it)
        self._recorder, self._max, self._sleep = recorder, max_per_cycle, sleep
        self.cache = cache if cache is not None else SharedCompute()
        self.chain_rows = ChainRowsStore()  # each owner's rows of an expiry, built once for all its strategies
        self.valve = calc_speeds.Valve()
        self.monitors: list[Watched] = []
        self.status: dict[int, MonitoringStatus] = {}
        self.paused_reason: dict[int, PriceState] = {}
        # Lane FE3 (Opus review F1): a check that is OWED. A trade whose last check failed (``CHECK_FAILED``) or found
        # no exit that can run (``EXPIRY_KIND_UNKNOWN``) is paused until a check has passed; the fact lives HERE, not in
        # ``paused_reason``, which any later pause (stale, disconnected) overwrites
        self._owed: dict[int, PriceState] = {}
        self._no_token: set[int] = set()  # strategies whose leg has no feed token (``_write_wants``): a fact
        self.checks: list[tuple[int, datetime.datetime]] = []  # (strategy id, when) of every check run
        self.errors: list[tuple[int, str]] = []
        self._signature: dict[int, tuple] = {}
        self._last_check: dict[int, datetime.datetime] = {}
        self._checked_body: dict[int, Any] = {}  # J3: the plan body each strategy's last check ran with
        #: FE2 (FD2 hand-over): strategy -> rule id -> value of each rule its last check evaluated (``rule_readings``)
        self._rule_values: dict[int, dict[str, Decimal]] = {}
        self._rule_values_sent: tuple[Any, datetime.datetime | None] = ((), None)
        #: FE2 item 7 (#864): the expiry kind of each (underlying, nearest expiry) the checks use; the lister gives it
        #: the reader (``reader_kinds_kwargs``) so the catalogue is not read per strategy on every re-read
        self.kinds: dict[tuple[str, datetime.date], Any] = {} if kinds is None else kinds
        self._cursor = 0
        self._rebuilt_at: datetime.datetime | None = None
        self._stop = False
        self._speed: Mapping[str, Decimal] | None = None  # the last good speeds per style (a failed read keeps it)
        self._steps: tuple[Decimal, ...] | None = None  # the last good safety-valve steps
        self._want_client = want_client  # a Redis client (the feed bus); None = no wanted-set write
        self._first_report_pending = True  # W-34: until the first cycle ends, the snapshot is written after EACH check
        #: where the heartbeat, the monitoring state, the rule readings and each check's result are published; by
        #: default the want client. The scenario worker gives a bus with NO want client (its feed is its own file)
        self._bus = want_client if bus is None else bus
        self._monitoring = monitoring_state.Publisher(self._bus)  # which trades are not watched, why, since when
        #: REQ-165 AC-6: strategy -> the fingerprint of the inputs its last check was worked out from
        self._checked_fp: dict[int, str] = {}
        self._fp_kept: dict[int, tuple[tuple, str | None]] = {}  # strategy -> (the inputs hashed, their fingerprint)
        self._listed: dict[tuple[int, str], tuple] = {}  # (id(provider), underlying) -> (provider, known listings)
        self._token_maps: dict[int, tuple] = {}  # id(provider) -> (provider, option tokens, id -> token)
        self._wants_written: dict[str, tuple[list[int], datetime.datetime]] = {}  # owner -> (tokens, when)
        self._held: dict[int, tuple[Any, set[str]]] = {}  # id(provider) -> (provider, instrument ids it holds)
        self._minute: str | None = None  # the IST wall-clock minute (YYYY-MM-DD HH:MM) the counters below belong to
        self._read_states: dict[str, int] = {}  # price-read answer state -> count this minute (why nothing was checked)
        self._cycles = 0  # cycles run in that minute
        self._rebuilds = 0  # state builds in that minute, all strategies (the sum of the per-strategy counts)
        self._recomputes: dict[int, int] = {}  # strategy id -> state builds (real recomputes) in that minute
        self._legs: dict[int, int] = {}  # strategy id -> its leg count, so per-option = recomputes x legs
        self._logged_records: set[tuple[int, str, int]] = set()  # (strategy, rule, record id) already logged
        self._observe, self._rebuild_sleep = observe, rebuild_sleep
        self._rebuild_tried = False  # the first rebuild runs in the first cycle (or ``run``); later ones on a task
        self._prefs_of: dict[str, Preferences] = {}  # user -> preferences, read once per rebuild (last good kept)
        self._leg_ids: dict[int, tuple[tuple, tuple[str, ...]]] = {}  # strategy -> (its legs, spot + leg ids read)
        self._tick: dict[int, tuple | None] = {}  # strategy -> tick key at its last check (``_tick_key``)
        #: strategy -> (starting point, rule memory) of its last successful write (ADR-258 starting point)
        self._memory: dict[int, tuple[int, dict]] = {}
        self._written: dict[int, tuple] = {}  # strategy -> ``_write_key`` of its last write
        self._grids: dict[tuple, tuple] = {}  # (id(provider), underlying, expiry) -> (provider, strike grid)
        self._later_tokens: dict[int, tuple[tuple, set[int]]] = {}  # strategy -> (key, next-expiry tokens)
        self._outcomes: dict[str, int] = {}  # evaluation outcome (withheld / not checked reason) -> count this minute
        self._loss_seen: dict[tuple[int, str], str] = {}  # RA 876: (strategy, loss rule) -> its last silent outcome
        #: the ONE database gate of the role: rebuild, writer and settings poll hold it, so the role opens at
        #: most one connection at a time (ADR-048 limit 5 = API 2 + background 1 + feed 1); the cycle path never
        #: names it (#636 r6, ``tests_app/test_background_db_gate.py``); served writer, poll, rebuild (``db_gate``)
        self.db_gate = db_gate if db_gate is not None else DbGate()
        self._before_cycle = before_cycle  # scenario mode: the shared frame index is read before every cycle
        self._side_tasks = side_tasks  # e.g. the settings cache's poll loop, started and stopped with ``run``
        #: the writer queue (#636 r4 item 4): strategy -> the latest (watched, state, prefs) to write; a newer check
        #: for the same strategy replaces its entry (coalesced: one write of the latest state)
        self._pending: dict[int, tuple[Watched, pe.StrategyState, Preferences, pe.Evaluation]] = {}
        self._write_wake = asyncio.Event()
        self.writes_failed = 0
        self.writes_dropped = 0  # queued writes dropped at a rebuild (#636 r5 finding 2)
        self._writer: asyncio.Task | None = None  # the writer task, watched by ``_watch_writer`` (#636 r5 finding 3)
        self.writer_restarts = 0
        #: #636 r6: strategy -> its gate steps' events not yet written, oldest first (the writer writes them first)
        self._gate_events: dict[int, collections.deque[GateBatch]] = {}
        self.gate_writes_failed = 0
        self.gate_events_dropped = 0
        self._gate_fails: dict[int, int] = {}  # strategy -> event writes failed in a row (this outage)
        self._aged_warned: GateBatch | None = None  # the oldest batch whose age was already logged
        # the alert gate (module docstring, step 5)
        self._gate_store = gate_store if gate_store is not None else DbGateStore()
        self._user_values_read = user_values  # None: the user's alert values are the admin values in force (named)
        self._user_values: dict[str, Mapping[str, Decimal]] = {}  # user -> alert values, read once per rebuild
        self._gate: dict[int, alert_gate.GateState] = {}  # strategy -> gate state (restored on its first check)
        self._gate_load: dict[int, GateLoad] = {}  # strategy -> the last good store read (rebuild task)
        self._gate_body: dict[int, Mapping] = {}  # strategy -> the body its gate state was restored against
        self._gate_limits: dict[int, tuple] = {}  # strategy -> ``_limits`` its gate's samples were taken against
        self._gate_ctx: dict[int, GateContext] = {}  # strategy -> its last check's evaluation and state
        self._preset: dict[int, alert_gate.Preset] = {}  # strategy -> the preset of its last check
        # strategy -> its latest pause not yet given to its gate (applied at the next gate step, ``_gate_step``)
        self._paused_at: dict[int, datetime.datetime] = {}
        self._last_skip: dict[int, str] = {}  # strategy -> reason of its last LOGGED skip (log on change only)
        self._style: dict[int, str] = {}  # strategy -> the trading style of its last check (its check interval)
        self.user_paused_until: dict[int, datetime.datetime] = {}  # strategy -> the end of its user pause in force
        self.margins = MarginCache(margin_of)  # T-16's margin, refreshed on its own task (module docstring, step 3)
        #: ADR-277 (4): the day's ATM IV per underlying, written by the writer once per IST day (``daily_iv_of``);
        #: None = no daily write (only the live role wires ``record_daily_iv``: scenario data never enters the history)
        self._daily_iv_recorder = daily_iv
        self._daily_iv_done: set[tuple[str, datetime.date]] = set()  # (underlying, day) stored or already there
        self._daily_iv_pending: dict[tuple[str, datetime.date], tuple[datetime.date, Decimal]] = {}

    async def rebuild(self) -> None:
        """REQ-115 AC-3: the monitors from the database (the lister); a strategy's memory stays in the store."""
        # #636 r6: no hold around the list; the lister holds the gate per strategy's reads (``owner_lister(gate=)``)
        monitors = await self._lister()
        before = {w.strategy_id: w.body for w in self.monitors}
        for w in monitors:  # a changed plan is rechecked at the next cycle, with no price tick (#636 r4 item 3)
            if w.strategy_id in before and before[w.strategy_id] != w.body:
                self._signature.pop(w.strategy_id, None)
                self._tick.pop(w.strategy_id, None)
                self._last_check.pop(w.strategy_id, None)  # J3: the style's interval (30 s weekly, 120 s monthly)
                # must not hold the first check with the NEW plan: a stop saved already crossed alerts at once (47)
        old = {w.strategy_id: w for w in self.monitors}
        today = self._clock().astimezone(IST).date()
        for past in [k for k in self.kinds if k[1] < today]:  # FE2 item 7: no record of an expiry that has gone by
            del self.kinds[past]
        asked = [*monitors, *getattr(monitors, "unplanned", ())]  # ADR-330 (46): with or without a plan
        await self._lapse_expired_all(asked, today)
        await self._raise_side_closed_all(asked, today)
        for w in monitors:
            if _position_changed(old.get(w.strategy_id), w):
                # ADR-330 (3): an adjustment basket closes no open alert (only the user's answer, the trade closing or
                # its expiry does); the gate memory and queued events of the old position are dropped and the gate
                # restores from the store (open records included) at the next check
                self._gate.pop(w.strategy_id, None)
                self._forget_silence(w.strategy_id)
                self._gate_events.pop(w.strategy_id, None)
        self._drop_stale_writes(monitors)
        for user in dict.fromkeys(w.user_ref for w in monitors):  # once per user, never per check (finding 3)
            try:
                async with held(self.db_gate, GATE_REBUILD):  # one user's reads per hold
                    self._prefs_of[user] = await self._preferences(user)
                    if self._user_values_read is not None:
                        self._user_values[user] = await self._user_values_read(user)
            except Exception as exc:  # the last good read stays; none yet -> that user's strategies are paused
                log.exception("background: reading the preferences of %s failed; keeping the last good read", user)
                _keep_recent(self.errors, (0, type(exc).__name__))
        await self._load_gates(monitors)
        # k23: published only now, so a check in the awaits above never meets a listed strategy without its gate (it was
        # paused silently and its candle lost); a NEW strategy whose gate read failed waits for the next rebuild
        self.monitors = [w for w in monitors if w.strategy_id in old or w.strategy_id in self._gate_load]
        self._rebuilt_at = self._clock()
        # RA2 item 3 (F8): the list was read (a failed read raised above): a kept pause start of a strategy that is not
        # in it (deleted while the worker was down) is dropped; strategies whose own read failed did not leave the list
        self._monitoring.forget_unlisted({w.strategy_id for w in monitors} | set(getattr(monitors, "unread", ())))
        log.info("background: %s strategies monitored", len(self.monitors))

    async def _lapse_expired_all(self, monitors: list[Watched | Unplanned], today: datetime.date) -> None:
        """D-30: records of expired contracts lapse (the one writer, ADR-237 (6)); a failure is contained per strategy,
        logged and retried at the next re-list (as ``_lapse_exited``), so the others and the rebuild go on."""
        for w in monitors:
            try:
                async with held(self.db_gate, GATE_REBUILD):
                    await self._gate_store.lapse_expired(w, today)
            except Exception as exc:
                log.exception("background: lapsing the expired records of strategy %s failed; the others go on",
                              w.strategy_id)
                _keep_recent(self.errors, (w.strategy_id, type(exc).__name__))

    async def _raise_side_closed_all(self, monitors: list[Watched | Unplanned], today: datetime.date) -> None:
        """ADR-330 (2), (46): each tracked strategy, with or without a plan, that lost one side of its entry condor gets
        its one side_closed alert. A trade the expiry lapse closes is not asked (it would be closed and raised again
        at every re-list until settlement). A
        failure is contained per strategy and retried at the next re-list. A gate store without the method (a test
        double) raises nothing."""
        raiser = getattr(self._gate_store, "raise_side_closed", None)
        if raiser is None:
            return
        from ofo_app.actionable_alerts import expired_by  # noqa: PLC0415 - database layer at run time
        for w in monitors:
            try:
                if expired_by(_last_expiry(w), today):
                    continue
                async with held(self.db_gate, GATE_REBUILD):
                    await raiser(w, self._clock())
            except Exception as exc:
                log.exception("background: the side-closed check of strategy %s failed; the others go on",
                              w.strategy_id)
                _keep_recent(self.errors, (w.strategy_id, type(exc).__name__))

    def _drop_stale_writes(self, monitors: list[Watched]) -> None:
        """#636 r5 finding 2: a queued write whose strategy left the list (exited, deleted, no playbook) or whose plan
        changed is dropped, never written: it was evaluated against a strategy or a ladder that no longer holds. A
        re-planned strategy is checked again at the next cycle (its signature was forgotten above) and queues anew."""
        body = {w.strategy_id: w.body for w in monitors}
        stale = [sid for sid, item in self._pending.items() if body.get(sid, _GONE) != item[0].body]
        for sid in stale:
            self._pending.pop(sid, None)
            self.writes_dropped += 1
            log.info("background: the queued write of strategy %s was dropped (%s)", sid,
                     "no longer listed" if sid not in body else "plan changed")
        unread = getattr(monitors, "unread", frozenset())  # a failed read is not a strategy leaving (r6 review)
        for sid in [k for k in self._checked_body if k not in body and k not in unread]:  # FE2 #867: no entry for ever
            del self._checked_body[sid]
        for sid in [k for k in self._rule_values if k not in body and k not in unread]:
            del self._rule_values[sid]
        for sid in [k for k in (*self._checked_fp, *self._fp_kept) if k not in body and k not in unread]:
            self._checked_fp.pop(sid, None)
            self._fp_kept.pop(sid, None)
        for sid in [k for k in self.status if k not in body and k not in unread]:
            # FE2 #878: a strategy that left the list is not watched: no ACTIVE entry stays published for it
            for kept in (self.status, self.paused_reason, self.paused_why, self.user_paused_until, self._owed):
                kept.pop(sid, None)
        for sid in [k for k in self._gate_events if k not in body and k not in unread]:  # a plan change keeps them
            gone = self._gate_events.pop(sid)
            self.gate_events_dropped += len(gone)
            log.info("background: %s queued alert events of strategy %s were dropped (no longer listed)",
                     sum(len(b.events) for b in gone), sid)

    async def _load_gates(self, monitors: list[Watched]) -> None:
        """Step 5's store read, on the rebuild task: per strategy the gate rows, today's held crossings and the pin.
        A failed read keeps the last good one (none yet -> that strategy is paused at its check). A strategy gone
        from the list drops its gate; a changed body restores again against the new ladder; a dismissed record
        silences its rule (ADR-236)."""
        today = self._clock().astimezone(IST).date()
        ids = {w.strategy_id for w in monitors}
        for sid in [k for k in self._gate_load if k not in ids]:
            for kept in (self._gate, self._gate_load, self._gate_body, self._gate_limits, self._gate_ctx,
                         self._preset, self._style, self._paused_at):
                kept.pop(sid, None)
        for w in monitors:
            sid = w.strategy_id
            try:
                async with held(self.db_gate, GATE_REBUILD):  # one strategy per hold (#636 r4, r6)
                    load = await self._gate_store.load(w, today)
            except Exception as exc:  # contained: the last good read stays
                log.exception("background: reading the alert gate of strategy %s failed", sid)
                _keep_recent(self.errors, (sid, type(exc).__name__))
                continue
            self._gate_load[sid] = load
            if sid in self._gate and self._gate_body.get(sid) != w.body:
                self._gate.pop(sid, None)  # plan change: restored at the next check against the new ladder
                self._forget_silence(sid)
            state = self._gate.get(sid)
            if state is None:
                continue
            for row in load.rows.last:
                if row.dismissed and alert_gate.is_dismissed(state, row.rule_id) is False and row.id is not None:
                    state = alert_gate.dismiss(state, row.rule_id, row.id)  # by record, never by rule (#639 item 2)
                if not row.open and row.id is not None:  # answered (exit) or closed: it re-arms as before
                    state = alert_gate.answered(state, row.rule_id, row.id)
            self._gate[sid] = state

    async def _rebuild_loop(self) -> None:
        """The re-read on its own task, off the checks' path (finding 3): every ``REBUILD_SECONDS``."""
        while not self._stop:
            await self._rebuild_sleep(REBUILD_SECONDS)
            await self._rebuild_safely()

    async def _rebuild_safely(self) -> None:
        """A failed re-read keeps the last good list and is retried at the next re-read (REQ-115 AC-9)."""
        self._rebuild_tried = True
        try:
            await self.rebuild()
        except Exception as exc:  # contained to this step: the previous list stays
            log.exception("background: re-reading the strategy list failed; keeping the last list")
            _keep_recent(self.errors, (0, type(exc).__name__))

    def _settings_safely(self, now: datetime.datetime) -> Mapping[str, Decimal] | None:
        """The settings in force at ``now``, resolved ONCE per cycle from memory (no database call: #636 r4; a stored
        change is used within ``settings_cache.LAG_SECONDS``, REQ-166 AC-1, REQ-167 AC-4); a failed resolve keeps the
        last good one, None when there is none yet (the cycle then checks nothing, REQ-115 AC-9)."""
        try:
            self._values = self._settings(now)
        except Exception as exc:  # contained to this step
            log.exception("background: reading the settings in force failed; keeping the last good read")
            _keep_recent(self.errors, (0, type(exc).__name__))
        return self._values

    def background_seconds(self) -> Mapping[str, Decimal]:
        """Trading style -> its background check interval with the valve applied (ADR-235 (1)), from the last good
        settings read."""
        if self._values is None:
            raise calc_speeds.SpeedSettingRefused("no settings have been read yet")
        steps = calc_speeds.valve_steps(self._values)
        speeds = {k: self.valve.slowed(v, steps) for k, v in calc_speeds.read_speeds(self._values).background.items()}
        self._steps = steps
        return speeds

    def _speed_safely(self) -> Mapping[str, Decimal] | None:
        """The speed now; a failed read keeps the last good one, None when there is none yet (REQ-115 AC-9)."""
        try:
            self._speed = self.background_seconds()
        except Exception as exc:  # contained to this step
            log.exception("background: reading the background speed failed")
            _keep_recent(self.errors, (0, type(exc).__name__))
        return self._speed

    def _known_of(self, provider: Any, underlying: str) -> tuple[tuple, frozenset]:
        """(listed options, future expiries) of ``underlying``, read once per provider and underlying (as
        ``_tokens_of``)."""
        key = (id(provider), underlying)
        kept = self._listed.get(key)
        if kept is None or kept[0] is not provider:
            kept = (provider, catalogue_of(provider, underlying))
            self._listed[key] = kept
        return kept[1]

    def _tokens_of(self, provider: Any) -> tuple[dict, dict]:
        """(option key -> token, instrument id -> token) from the provider's instrument master, built once per provider
        (the one list the API side maps from; no second lookup table)."""
        kept = self._token_maps.get(id(provider))
        if kept is None or kept[0] is not provider:
            options: dict[tuple, int] = {}
            by_id: dict[str, int] = {}
            for lc in provider.instrument_master():
                c = lc.contract
                token = int(lc.ref(ZERODHA).broker_token)
                by_id[f"{c.exchange_segment}:{c.exchange_token}"] = token
                options[(c.name, c.expiry, c.strike, c.instrument_type)] = token
            kept = (provider, options, by_id)
            self._token_maps[id(provider)] = kept
        return kept[1], kept[2]

    def _strategy_tokens(self, w: Watched) -> set[int] | None:
        """The tokens one strategy needs (every leg and the underlying index); None when any has no token."""
        provider = self._provider_for(w.feed_owner)
        options, by_id = self._tokens_of(provider)
        position = w.tracked.position
        tokens = {options.get((position.underlying, x.expiry, x.strike, x.type)) for x in position.legs}
        index_id = provider.index_id(position.underlying)
        tokens.add(None if index_id is None else by_id.get(index_id))
        return None if None in tokens else tokens

    def _grid_of(self, provider: Any, options: Mapping, underlying: str, expiry: datetime.date) -> list[Decimal]:
        key = (id(provider), underlying, expiry)
        kept = self._grids.get(key)
        if kept is None or kept[0] is not provider:
            grid = sorted({k[2] for k in options if k[0] == underlying and k[1] == expiry and k[2] is not None})
            kept = (provider, grid)
            self._grids[key] = kept
        return kept[1]

    def _window_tokens(self, w: Watched) -> set[int]:
        """Never raises: a window that cannot be read is no window (logged, counted); the legs are held anyway."""
        try:
            return self._window_tokens_of(w)
        except Exception as exc:  # contained: legs and index only for this strategy
            log.exception("background: reading the strike window of strategy %s failed", w.strategy_id)
            _keep_recent(self.errors, (w.strategy_id, type(exc).__name__))
            return set()

    def _window_tokens_of(self, w: Watched) -> set[int]:
        """The next expiry's window and roll strikes (A-04, #642) plus the calls and puts of the strike window of
        the strategy's nearest leg expiry (``primary_expiry``, the expiry
        the forward and ATM IV are read from; the SCREEN's ``read_market`` reads the first leg's until the owner lane
        makes it the same, RESULTS-lane-fe2): ``chain_push.strike_window`` around
        ``chain_push.atm_strike`` of the live spot, ``limits.chain_strikes_each_side`` (the chain screen's default)
        each side (finding 2). Empty when not known: no settings read yet, no live spot, the expiry not listed."""
        from ofo_app.chain_push import window_strikes  # noqa: PLC0415 - the ONE window rule, shared with the screen
        if self._values is None:
            return set()
        provider = self._provider_for(w.feed_owner)
        options, by_id = self._tokens_of(provider)
        position = w.tracked.position
        expiry = primary_expiry(position)
        spot = provider.underlying_quote(position.underlying)
        grid = self._grid_of(provider, options, position.underlying, expiry)
        each = settings_calc.chain_strikes_each_side(self._values)
        ltp = None if spot is None else spot.ltp
        window = window_strikes(grid, ltp, each)
        tokens = {t for k in window for side in ("CE", "PE")
                  if (t := options.get((position.underlying, expiry, k, side))) is not None}
        if not tokens:
            return tokens  # no window (no live spot, not listed): legs and index only, for either expiry
        # #642: the same contracts change only when the window moves or spot crosses a strike, so they are rebuilt
        # only then (this runs for every strategy on every wake)
        key = (provider, position.legs, frozenset(window), bisect.bisect_left(grid, ltp), bisect.bisect(grid, ltp))
        kept = self._later_tokens.get(w.strategy_id)
        if kept is None or kept[0] != key:
            from ofo_app.adjustment_readers import later_ids  # noqa: PLC0415 - A-04's contracts, as the screen
            listed = self._known_of(provider, position.underlying)[0]
            wanted = later_ids(listed, position, ltp, _later_expiry(listed, position), each)
            kept = self._later_tokens[w.strategy_id] = (key, {by_id[i] for i in wanted if i in by_id})
        return tokens | kept[1]

    def _hold(self, wanted: dict[str, set[int]]) -> None:
        """The provider holds exactly the wanted tokens (its own subscription, as the API's provider does): only a
        held token counts as data for the feed's health, so without this every frame is a bare heartbeat and every
        read answers STALE. Tokens no longer wanted are released. Never raises (a failure is kept in ``errors``)."""
        per_provider: dict[int, tuple[Any, set[int]]] = {}
        for owner, tokens in wanted.items():
            provider = self._provider_for(owner)
            per_provider.setdefault(id(provider), (provider, set()))[1].update(tokens)
        for key in self._held.keys() - per_provider.keys():
            per_provider[key] = (self._held[key][0], set())  # no owner left on that provider: release all it holds
        for key, (provider, tokens) in per_provider.items():
            try:
                _options, by_id = self._tokens_of(provider)
                id_of = {token: iid for iid, token in by_id.items()}
                want = {id_of[t] for t in tokens if t in id_of}
                have = self._held.get(key, (provider, set()))[1]
                if want - have:
                    provider.subscribe(sorted(want - have))
                if have - want:
                    provider.unsubscribe(sorted(have - want))
                self._held[key] = (provider, want)
            except Exception as exc:  # contained: the other providers are held, the next cycle retries
                log.exception("background: holding the wanted tokens failed")
                _keep_recent(self.errors, (0, type(exc).__name__))

    def _merge_windows(self, wanted: dict[str, set[int]], windows: dict[str, set[int]]) -> None:
        """B4: an owner's strike windows join its wanted set only when the whole set stays within the cap (the relay
        refuses an over-cap snapshot whole), so a window never pushes the legs and the index out."""
        for owner, extra in windows.items():
            if len(wanted.get(owner, set()) | extra) <= feed_bus.MAX_WANTED_TOKENS:
                wanted.setdefault(owner, set()).update(extra)
            else:
                log.error("background: the strike windows of %s exceed the cap of %s; legs and index only", owner,
                          feed_bus.MAX_WANTED_TOKENS)
                _keep_recent(self.errors, (0, "WindowTooLarge"))

    async def _beat_while_starting(self) -> None:
        """Lane B1b (W-34): a restart's first list read can take minutes on a slow link (about 34 statements per trade
        at 134 ms each), and the heartbeat was written only at the start of the first cycle AFTER it, so the readers'
        two minutes could run out on a worker that IS up ("no worker has reported"). Beat now and every
        ``START_BEAT_S`` until the list is read; the cycle's own beat takes over."""
        while True:
            await self._beat(self._clock())
            await asyncio.sleep(START_BEAT_S)

    async def _beat(self, now: datetime.datetime) -> None:
        """ADR-286 / REQ-115 AC-6: the cycle time, for the API's once-a-minute watcher; never raises."""
        if self._bus is None:
            return
        try:
            await feed_bus.write_heartbeat(self._bus, now)
        except Exception as exc:  # noqa: BLE001 - the watcher then reads stale, which is the point; the cycle goes on
            log.warning("background: writing the heartbeat failed: %s", type(exc).__name__)
            _keep_recent(self.errors, (0, type(exc).__name__))

    async def _write_wants(self, now: datetime.datetime) -> None:
        """Step 4c: one snapshot per feed owner (module docstring); never raises."""
        if self._want_client is None:
            return
        wanted: dict[str, set[int]] = {}
        windows: dict[str, set[int]] = {}
        for w in self.monitors:
            try:
                tokens = self._strategy_tokens(w)
            except Exception as exc:  # contained: this strategy is paused, the others are written
                log.exception("background: finding the tokens of strategy %s failed", w.strategy_id)
                _keep_recent(self.errors, (w.strategy_id, type(exc).__name__))
                tokens = None
            if tokens is None:
                self._no_token.add(w.strategy_id)
                self._pause(w.strategy_id, PriceState.LEG_MISSING, now)
                wanted.setdefault(w.feed_owner, set())
                continue
            self._no_token.discard(w.strategy_id)
            wanted.setdefault(w.feed_owner, set()).update(tokens)
            windows.setdefault(w.feed_owner, set()).update(self._window_tokens(w))
        self._merge_windows(wanted, windows)
        self._hold(wanted)
        for owner in self._wants_written.keys() - wanted.keys():
            wanted[owner] = set()  # no monitored strategy left for this owner: an empty snapshot
        for owner, tokens in wanted.items():
            listed = sorted(tokens)
            before = self._wants_written.get(owner)
            if before is not None and before[0] == listed \
                    and _seconds(now - before[1]) < Decimal(str(feed_bus.WANT_REFRESH_S)):
                continue
            if len(listed) > feed_bus.MAX_WANTED_TOKENS:
                log.error("background: %s wanted tokens for %s exceed the cap of %s; not written", len(listed),
                          owner, feed_bus.MAX_WANTED_TOKENS)
                _keep_recent(self.errors, (0, "WantTooLarge"))
                continue
            try:
                await feed_bus.write_background_want(self._want_client, owner, listed)
            except Exception as exc:  # Redis not answering: the cycle goes on, retried next cycle
                log.exception("background: writing the wanted tokens for %s failed", owner)
                _keep_recent(self.errors, (0, type(exc).__name__))
                continue
            self._wants_written[owner] = (listed, now)

    def _tick_key(self, provider: Any, w: Watched, now: datetime.datetime) -> tuple | None:
        """What a tick changes, read cheaply (one held quote per leg and the spot, no chain copy): each quote's id,
        price, time and health, and the IST minute (clock rules). None = cannot say (no previous fresh read, the legs
        changed, a quote not held, a provider with no ``held_quote``): the caller reads in full (fail closed)."""
        held = getattr(provider, "held_quote", None)
        kept = self._leg_ids.get(w.strategy_id)
        if held is None or kept is None or kept[0] != w.tracked.position.legs:
            return None
        quotes = [held(i, now) for i in kept[1]]
        if any(q is None for q in quotes):
            return None
        return (tuple((q.instrument_id, q.ltp, q.bid, q.ask, q.timestamp, getattr(q, "health", None))
                      for q in quotes), now.astimezone(IST).strftime("%Y-%m-%d %H:%M"))

    def _pause(self, sid: int, reason: PriceState, now: datetime.datetime) -> None:
        """Every pause goes through here (review round 2, finding 2): the candle running at ``now`` was not fully
        watched, so the gate gets ``alert_gate.pause`` at its next step and that candle has no close."""
        self.status[sid] = MonitoringStatus.PAUSED
        self.paused_reason[sid] = reason
        if reason is PriceState.CHECK_FAILED:
            self._owed[sid] = reason  # FE3 F1: only a check that has run and passed ends it
        self._signature.pop(sid, None)  # the first check after the gap reads the fresh snapshot
        self._tick.pop(sid, None)
        kept = self._paused_at.get(sid)
        self._paused_at[sid] = now if kept is None else max(kept, now)
        self.paused_why.pop(sid, None)  # a pause that names a reason sets it AFTER this call; any other pause has none

    def _interval_style(self, sid: int) -> str:
        """The style whose interval gates this check (ADR-235 (1)). #639 item 3: the pin the last rebuild read wins, so
        after a style change (monthly -> intraday) the NEXT check already uses the new interval, never the old style's
        once; no pin (automatic) -> the style of the last check (it needs this check's expiry and days left); none
        yet -> "" (no interval: the first check runs)."""
        load = self._gate_load.get(sid)
        pin = None if load is None else load.pin
        return pin if pin is not None else self._style.get(sid, "")

    async def _check_one(self, w: Watched, speeds: Mapping[str, Decimal]) -> bool:
        """True when a check ran (counted against the cycle's cap)."""
        now = self._clock()  # finding 1: THIS check's clock, never the cycle's start
        if self._user_paused(w.strategy_id, now):
            # A-38: no read, no evaluation until the end (module docstring, step 6)
            return self._skipped(w.strategy_id, "user_paused")
        ran = await self._check_unpaused(w, speeds, now)
        if ran:
            self._checked(w.strategy_id)
        return ran

    def _skipped(self, sid: int, reason: str) -> bool:
        """Lane J 2026-11-27 (#207: 19 minutes, no row, no skipped line): ONE log line per strategy per cycle when its
        check is skipped, with the reason; False (no check ran). Round 2: the worker wakes every second, so the line is
        logged only when the strategy's reason CHANGES (``_checked`` resets it, so the next skip logs again)."""
        if self._last_skip.get(sid) != reason:
            self._last_skip[sid] = reason
            log.info("background: strategy %s check skipped: %s", sid, reason)
        return False

    def _checked(self, sid: int) -> None:
        """A check ran for ``sid``: forget its last skip reason, so the next skip is logged."""
        self._last_skip.pop(sid, None)

    def _fresh_read(self, sid: int) -> None:
        """A fresh price read makes a trade watched again, except a trade that OWES a check (``_owed``): one whose last
        check FAILED (its write raised, or no preferences / gate read / alert values / preset / a raising check) or one
        paused for its unknown expiry kind. Only a check that has run to its end clears it (``_check_passed``,
        ``_note_rules``); a stale or disconnected cycle in between does not make it forget (Opus review F1)."""
        owed = self._owed.get(sid)
        if owed is not None:
            self.status[sid] = MonitoringStatus.PAUSED
            self.paused_reason[sid] = owed
            if owed is not PriceState.CHECK_FAILED:
                self.paused_why.pop(sid, None)
            return
        self.status[sid] = MonitoringStatus.ACTIVE
        self.paused_reason.pop(sid, None)
        self.paused_why.pop(sid, None)

    def _market_closed(self, sid: int) -> None:
        """W-34 (the PC's round 1: with the market closed all nine running trades read "the worker does not list this
        trade"): the worker lists the trade and runs, so its status is recorded with the true reason ``market_closed``
        ("The market is closed."), never left out of the snapshot (a trade missing from it reads ``not_listed``, the
        reader's word for a trade the worker really does not list). A trade that owes a check, or whose leg has no
        token, keeps that reason. Not
        ``_pause``: nothing was lost, so no candle gap and no forgotten signature; the first check after the open reads
        the fresh price as usual (``_fresh_read`` makes the trade watched again)."""
        owed = self._owed.get(sid)
        no_token = sid in self._no_token and self.paused_reason.get(sid) is PriceState.LEG_MISSING
        keep = PriceState.LEG_MISSING if no_token else None
        self.status[sid] = MonitoringStatus.PAUSED
        # a debt, or a leg with no token (a fact about the trade, set by the want writer; a one-off missing quote is
        # not: review F2), outranks the hour
        self.paused_reason[sid] = owed or keep or PriceState.MARKET_CLOSED
        self.paused_why.pop(sid, None)

    def _record_kind(self, w: Watched, market: MarketInputs) -> None:
        """FE2 item 7: the kind this check uses (``state_of``'s rule) is kept for the lister; a kind that is not known
        ("") is never recorded (the reader then reads the catalogue)."""
        known = market.expiry_kind or w.tracked.position.expiry_kind
        if known:
            self.kinds[(w.tracked.position.underlying, primary_expiry(w.tracked.position))] = known

    def _plan_changed(self, w: Watched) -> bool:
        """J3 item 3: the plan in the list is not the one this strategy's last check ran with (saved since). Such a
        strategy's first check with the new plan is never held by the tick, signature or style interval holds, whatever
        a check with the old plan left behind meanwhile (the re-read awaits the database before it publishes)."""
        kept = self._checked_body.get(w.strategy_id, _GONE)
        return kept is not _GONE and kept != w.body

    def _fingerprint_of(self, w: Watched) -> str | None:
        """REQ-165 AC-6: the fingerprint of the inputs a check of ``w`` would use now (``check_results.fingerprint``),
        from the last good reads; None while one of them is not read yet or cannot be hashed. Hashed again only when an
        input is another object (the list, the reads) or an admin value changed."""
        prefs, load = self._prefs_of.get(w.user_ref), self._gate_load.get(w.strategy_id)
        if prefs is None or load is None or self._values is None:
            return None
        values = None if self._user_values_read is None else self._user_values.get(w.user_ref)
        if values is None and self._user_values_read is not None:
            return None
        admin = tuple(self._values.get(k) for k in check_results.ADMIN_KEYS)
        inputs = (w, prefs, load.watches, values)
        kept = self._fp_kept.get(w.strategy_id)
        if kept is not None and kept[0][1] == admin and all(a is b for a, b in zip(kept[0][0], inputs, strict=True)):
            return kept[1]
        found = check_results.safe_fingerprint(
            resolved=w.resolved, tracked=w.tracked, entry_facts=w.entry_facts, user_values=values, prefs=prefs,
            admin=self._values, watches=load.watches, rates=w.charge_rates)
        self._fp_kept[w.strategy_id] = ((inputs, admin), found)
        return found

    async def _publish_result(self, sid: int, now: datetime.datetime, speeds: Mapping[str, Decimal],
                              fingerprint: str | None) -> None:
        """REQ-165 AC-6: the check just evaluated, stored for the screen to read (never raises)."""
        if fingerprint is None:
            return
        self._checked_fp[sid] = fingerprint
        ctx = self._gate_ctx[sid]
        await check_results.write(self._bus, sid, at=now, every=speeds.get(self._style.get(sid, ""), Decimal(0)),
                                  fingerprint=fingerprint, evaluation=ctx.evaluation, state=ctx.state)

    async def _check_unpaused(self, w: Watched, speeds: Mapping[str, Decimal],  # noqa: PLR0911, PLR0915, C901
                              now: datetime.datetime) -> bool:
        """One check at ``now`` of a strategy the user has not paused."""
        sid = w.strategy_id
        provider = self._provider_for(w.feed_owner)
        early = feed_state(provider, now) or (PriceState.LEG_MISSING if w.tracked.contract_gone else None)  # #126
        fingerprint = self._fingerprint_of(w)
        # J3 / REQ-165 AC-6: a saved plan, or any other input of the verdict that changed since the last check, is
        # checked at once, with unchanged prices and inside the style's interval
        changed = self._plan_changed(w) or (fingerprint is not None and sid in self._checked_fp
                                            and fingerprint != self._checked_fp[sid])
        if early is None:
            tick = self._tick_key(provider, w, now)
            if tick is not None and tick == self._tick.get(sid) and not changed:
                self._read_states["NOT_TICKED"] = self._read_states.get("NOT_TICKED", 0) + 1
                return self._skipped(sid, "not_ticked")  # nothing it depends on ticked: no read, no check (item c)
            read = await self._read_with_either_spot(provider, w, now)  # feed index first, Zerodha's quote second
        else:
            read = PriceRead(early)
        self._read_states[read.state.name] = self._read_states.get(read.state.name, 0) + 1  # the minute line's reads
        if read.state is PriceState.MARKET_CLOSED:
            self._market_closed(sid)
            return self._skipped(sid, "market_closed")  # nothing is recomputed while the market is closed
        if read.state is not PriceState.FRESH:
            self._pause(sid, read.state, now)
            self.paused_why[sid] = read.why  # the REST stand-in's reason (set after _pause, which clears it)
            return self._skipped(sid, f"prices_{read.state.name.lower()}")  # never silent: one line with the reason
        self._fresh_read(sid)
        self._leg_ids[sid] = (w.tracked.position.legs,
                              (read.spot.instrument_id, *(read.legs[i].instrument_id for i in sorted(read.legs))))
        # read with the prices, before any await (a later tick is new). #829: a REST stand-in is not in the held
        # quotes the key is made of, so it keeps no key and is read again next cycle (the shared read caps calls)
        stand_in = read.spot.source.feed_id == REST_INDEX_FEED_ID
        tick = None if stand_in else self._tick_key(provider, w, now)
        sig = read.signature(now)
        self._note_index(w, read, now)  # Lane FE: the reading that made it watched is the exits' reading
        if sig == self._signature.get(sid) and not changed:
            self._tick[sid] = tick
            return self._skipped(sid, "unchanged")
        last = self._last_check.get(sid)
        every = speeds.get(self._interval_style(sid), Decimal(0))
        if last is not None and _seconds(now - last) < every and not changed:
            # changed, but too soon: the tick key stays old, so it is read again next cycle
            return self._skipped(sid, "interval")
        if self._values is None:
            return self._skipped(sid, "no_settings")  # no settings read yet: nothing is checked on a guessed setting
        prefs = self._prefs_of.get(w.user_ref)
        if prefs is None:  # no preferences read for this user yet: paused, never checked on a guess
            self._pause(sid, PriceState.CHECK_FAILED, now)
            return self._skipped(sid, "no_preferences")
        load = self._gate_load.get(sid)
        user_values = self._values if self._user_values_read is None else self._user_values.get(w.user_ref)
        if load is None or user_values is None:  # no gate read / no alert values: paused, never a default preset
            self._pause(sid, PriceState.CHECK_FAILED, now)
            return self._skipped(sid, "no_gate_read" if load is None else "no_alert_values")
        market = market_inputs(w, read, FeedScope(self.cache, w.feed_owner), now, self._values, kept=self.chain_rows)
        self._record_kind(w, market)
        self._queue_daily_iv(daily_iv_of(w, read, market, now))
        # ADR-245: the carry gap in force (plan, else the user's own, else the admin default) is resolved inside
        # state_of; with no user read path there is no user layer (None), never the admin values posing as the user's
        own = None if self._user_values_read is None else user_values
        state = state_from_market(w, market, now, self._values, prefs, self.margins.block_for(w, now),
                                  user_values=own, rates=w.charge_rates)
        state = dataclasses.replace(state, watches=load.watches)  # A-37: read on the rebuild (step 7), never per check
        self.margins.seen(w, market)
        self._recomputes[sid] = self._recomputes.get(sid, 0) + 1  # a real recompute (REQ-166)
        self._rebuilds += 1
        self._legs[sid] = len(w.tracked.position.legs)
        if self._observe is not None:
            self._observe(w, state)
        if not await self._evaluate_and_gate(w, now, state, prefs, (load.pin, user_values)):
            return self._skipped(sid, "no_preset")
        self._signature[sid] = sig
        self._tick[sid] = tick
        self._last_check[sid] = now
        self._checked_body[sid] = w.body
        _keep_recent(self.checks, (sid, now))
        self._check_passed(sid)
        await self._publish_result(sid, now, speeds, fingerprint)
        return True

    def _check_passed(self, sid: int) -> None:
        """Lane FE3 item 1: a check ran through to its end: a ``CHECK_FAILED`` pause ends here and nowhere else. A write
        that fails after this point pauses the trade again (``_write_one``). An unknown-kind pause set by this very
        check (``_note_rules``) stays."""
        if self._owed.get(sid) is PriceState.CHECK_FAILED:
            del self._owed[sid]
            if self.paused_reason.get(sid) in (None, PriceState.CHECK_FAILED):
                self.status[sid] = MonitoringStatus.ACTIVE
                self.paused_reason.pop(sid, None)
                self.paused_why.pop(sid, None)

    def _note_index(self, w: Watched, read: PriceRead, now: datetime.datetime) -> None:
        """Lane FE (review F2): the index value this FRESH read used (the feed tick or the REST stand-in, with the time
        of that quote) and each leg's price are noted for the monitoring snapshot, which carries them in the SAME write
        as "watched" (``monitoring_state.Publisher``); the paper monitor judges its exits on them, so a trade is called
        watched only on readings the exits can use. No await here: nothing can tick between the read and its note."""
        spot = read.spot
        if self._bus is None or spot is None:
            return
        source = "rest" if getattr(spot.source, "feed_id", "") == REST_INDEX_FEED_ID else "feed"
        underlying = w.tracked.position.underlying
        self._note(f"index:{underlying}", underlying, spot, source, now)
        for quote in read.legs.values():  # item 2: the option legs' prices, for the leg-price exits
            self._note(f"leg:{quote.instrument_id}", quote.instrument_id, quote, "feed", now)

    def _note(self, slot: str, key: str, quote: Any, source: str, now: datetime.datetime) -> None:
        if quote.ltp is not None and quote.timestamp is not None:
            self._readings[slot] = (monitoring_state.IndexReading(key, quote.ltp, quote.timestamp, source), now)
        if len(self._readings) > MAX_PUBLISHED_READINGS:  # forget what was not re-read for a while
            keep_after = now - datetime.timedelta(seconds=monitoring_state.INDEX_READING_TTL_S)
            self._readings = {k: v for k, v in self._readings.items() if v[1] >= keep_after}

    async def _read_with_either_spot(self, provider: Any, w: Watched, now: datetime.datetime) -> PriceRead:
        """The price read; when THIS book's index quote is missing or not AVAILABLE, the shared REST read stands in for
        it. An option leg missing with the index fine asks nothing (F3: never a Kite call for a leg)."""
        underlying = w.tracked.position.underlying
        known = self._known_of(provider, underlying)
        read = read_prices(provider, w, now, known)
        if read.state in (PriceState.LEG_MISSING, PriceState.STALE) and read.cause and self._rest_spot is not None:
            return await self._with_rest_spot(provider, w, now, known, read, read.cause)
        return read

    async def _rest_once(self, underlying: str) -> SourceReading:
        """This cycle's ONE REST index answer of ``underlying`` (never one per strategy: F4), bounded by its own short
        deadline (F5: a hung call costs the cycle at most ``REST_SPOT_DEADLINE_S`` once; the shared flight goes on and
        its answer is kept by the shared reading). Raised, timed out or cancelled-by-deadline: FAILED."""
        kept = self._rest_cycle.get(underlying)
        if kept is not None:
            return kept
        try:
            rest = await asyncio.wait_for(self._rest_spot(underlying), timeout=self._rest_deadline)
        except TimeoutError:
            log.warning("background: the index REST read exceeded %s s", self._rest_deadline)
            rest = SourceReading(SourceState.FAILED)
        except Exception as exc:  # noqa: BLE001 - a REST failure is "no REST spot", never a failed cycle
            log.warning("background: the index REST read raised %s", type(exc).__name__)
            rest = SourceReading(SourceState.FAILED)
        self._rest_cycle[underlying] = rest
        return rest

    async def _with_rest_spot(self, provider: Any, w: Watched, now: datetime.datetime,  # noqa: PLR0913
                              known: Any, read: PriceRead, cause: str) -> PriceRead:
        """The index quote of this process's book is missing or old (``cause``): one source is enough (ADR-330 (39)), so
        the shared cached REST read stands in for it, if it passes the one age rule (a reading older than the index age
        limit pauses the strategy STALE with reason ``rest_stale``; one with no time is not a spot). Only the index is
        replaced - a missing leg stays missing. Not usable either way: the read as it was, and ONE log line per minute
        and underlying naming the cause and the REST reason (never silently unchecked)."""
        underlying = w.tracked.position.underlying
        rest = await self._rest_once(underlying)
        windows = None if self._values is None else settings_calc.feed_windows(self._values)
        again = read_prices(provider, w, now, known, rest, windows)
        if again.state is PriceState.FRESH:
            return again
        key = (now.astimezone(IST).strftime("%Y-%m-%d %H:%M"), underlying)
        if key not in self._spot_logged:
            self._spot_logged = {k for k in self._spot_logged if k[0] == key[0]} | {key}
            if again.leg_missing:  # the index spot is usable (REST stood in): the missing thing is an option leg
                log.warning("option leg quote missing (the index spot itself is usable)")
            else:
                rest_why = (again.why or "not usable") if rest.state is SourceState.STATED else rest.state.name.lower()
                log.warning("index spot not available: %s; REST %s", cause, rest_why)
        return again if again.why else read

    def _user_paused(self, sid: int, now: datetime.datetime) -> bool:
        """Step 6: the user's pause compared with THIS check's time; in force -> paused through ``_pause``."""
        load = self._gate_load.get(sid)
        until = None if load is None else load.paused_until
        if until is None or not monitor_pause.in_force(until, now):
            self.user_paused_until.pop(sid, None)
            return False
        self._pause(sid, PriceState.USER_PAUSED, now)
        self.user_paused_until[sid] = until
        return True

    async def _evaluate_and_write(self, w: Watched, state: pe.StrategyState, prefs: Preferences) -> pe.Evaluation:
        """Module docstring, step 4: evaluated with the rule memory of the current starting point (ADR-258): this
        process's last successful write, else the stored memory the rebuild read (``GateLoad.rule_memory``, issue 65:
        a restart never takes a fresh baseline); a rule with no memory takes ``check.entry_baseline`` (the same
        function as the screen and the recorder). Written only when the write key (rule memory, flagged rule ids,
        clear rule ids) changed from this process's last successful write; a repeated identical flag makes no call
        (round 3). The memory holds only two booleans per rule, no timestamp, so it is stable between checks."""
        sid = w.strategy_id
        load = self._gate_load.get(sid)
        stored = {} if load is None else load.rule_memory
        marker = check.rule_marker(check.starting_point(state), stored)
        last = self._memory.get(sid)
        memory = last[1] if last is not None and last[0] == marker else None
        known = memory if memory is not None else {
            k: {"held_at_entry": h, "seen_clear": c} for k, (h, c) in stored.get(marker, {}).items()}
        from ofo_app import scenario_mode  # noqa: PLC0415 - read at check time (the screen's own scenario switch)
        scn = scenario_mode.current()
        state = check.with_entry_iv(scn, state, w.tracked.position, w.entry_facts)  # T-11, same choice as the baseline
        base = check.entry_baseline(scn, state, w.tracked.position, w.entry_facts, marker,
                                    w.basket_facts.get(marker))
        ev = pe.evaluate(w.body, state, known, base, gap_until=prefs.gap_until)
        self._count_outcomes(ev, sid)
        if memory is not None and _write_key(ev) == self._written.get(sid):
            return ev  # nothing a write would change (rule memory, flagged ids, clear ids): no DB call
        self._written.pop(sid, None)  # fail closed: until this write succeeds the next check writes again
        self._pending.pop(sid, None)  # re-inserted last: the latest state replaces an older one (coalesced)
        self._pending[sid] = (w, state, prefs, ev)
        self._write_wake.set()  # the writer task writes it; the check never waits for the database
        return ev

    async def _write_one(self, sid: int) -> None:
        """One queued write, holding the database gate. Rule memory is set only after the write succeeded and only
        when no newer state for the strategy was queued meanwhile (that one is written next). A raising recorder
        leaves the memory unset and forgets the strategy's signature and tick, so its next cycle checks and queues
        again (fail closed, no automatic retry of the same call)."""
        item = self._pending[sid]
        w, state, prefs, ev = item
        try:
            async with held(self.db_gate, GATE_WRITER):
                recorded = await self._recorder(w, state, prefs)
        except Exception as exc:  # contained: the other strategies' writes go on
            if self._pending.get(sid) is item:
                del self._pending[sid]
            log.exception("background: writing the check of strategy %s failed", sid)
            _keep_recent(self.errors, (sid, type(exc).__name__))
            self.writes_failed += 1
            self.status[sid] = MonitoringStatus.PAUSED  # its last check is not stored: never shown as active
            self.paused_reason[sid] = PriceState.CHECK_FAILED
            self._owed[sid] = PriceState.CHECK_FAILED  # FE3 F1
            self._signature.pop(sid, None)
            self._tick.pop(sid, None)
            return
        newer = self._pending.get(sid) is not item  # a newer state queued meanwhile, or dropped at a rebuild
        if not newer:
            del self._pending[sid]
        if isinstance(recorded, Recorded):
            opened, ev = recorded.opened, recorded.evaluation
        else:
            opened = recorded
        self._log_opportunities(w, opened)
        if newer:
            return  # the memory stays unknown until the newer one is written (a dropped one: re-checked anew)
        load = self._gate_load.get(sid)
        # a state with no count (None) keeps the newest stored starting point, as the check (rule_marker), never a crash
        self._memory[sid] = (check.rule_marker(check.starting_point(state),
                                               {} if load is None else load.rule_memory),
                             dict(ev.memory))
        self._written[sid] = _write_key(ev)

    async def _evaluate_and_gate(self, w: Watched, now: datetime.datetime, state: pe.StrategyState,
                                 prefs: Preferences, style_in: tuple[str | None, Mapping[str, Decimal]]) -> bool:
        """The style and preset of this check (pin + expiry kind + days left; user values + admin values), the
        evaluation and its rule-memory write, then the gate step. False = no preset (paused, never a default)."""
        sid = w.strategy_id
        pin, user_values = style_in
        try:
            try:
                style = alert_presets.style_for(state.expiry_kind, state.days_left, pin)
            except alert_presets.StyleRefused:
                if state.days_left is not None or pin is not None:  # a refused pin is never replaced
                    raise
                # J3 item 1: the expiry kind is not known (a far-month leg, R3): the fact only the percent stop and
                # the stage rows need. The gate's TIMING takes the fastest style; every rule that needs the kind is
                # answered "not checked" by the evaluation itself, and the rupee stop and time exit still run.
                style = UNKNOWN_KIND_TIMING_STYLE
            preset = alert_presets.preset_for(style, user_values, self._values or {})
        except (ValueError, KeyError) as exc:  # StyleRefused is a ValueError: paused, never a guessed preset
            log.warning("background: strategy %s has no alert preset: %s", sid, exc)
            self._pause(sid, PriceState.CHECK_FAILED, now)
            return False
        ev = await self._evaluate_and_write(w, state, prefs)
        self._style[sid], self._preset[sid] = style, preset
        ctx = self._gate_ctx[sid] = GateContext(ev, state, w)
        # the check travels with each rule's sample: the event it confirms takes its words from it (#709 item 7)
        sampled = {rid: (dataclasses.replace(spec, sample=ctx), v)
                   for rid, (spec, v) in gate_readings.readings(ev, stops=sl.plan_exit_rule_ids(w.body)).items()}
        self._note_rules(w, state, sampled)
        await self._gate_step(w, now, preset, sampled)
        return True

    def _note_rules(self, w: Watched, state: pe.StrategyState,
                    sampled: Mapping[str, Any]) -> None:
        """FE2 (FD2 hand-over): keep this check's rule values for ``rule_readings``; and when the expiry kind is not
        known and NO exit rule of the plan could be checked (every one answers "not checked"), the trade is published
        paused with ``expiry_kind_unknown``: never shown as watched with no exit that can run (REQ-115 AC-4)."""
        sid = w.strategy_id
        self._rule_values[sid] = {rid: v for rid, (_spec, v) in sampled.items()
                                  if isinstance(v, Decimal) and v.is_finite()}
        checked = {rid for rid, (_spec, v) in sampled.items() if v is not None}
        if state.days_left is None and not checked & sl.plan_exit_rule_ids(w.body):
            self.status[sid] = MonitoringStatus.PAUSED
            self.paused_reason[sid] = PriceState.EXPIRY_KIND_UNKNOWN
            self._owed[sid] = PriceState.EXPIRY_KIND_UNKNOWN  # FE3 F1: kept until a check finds an exit that can run
            self.paused_why.pop(sid, None)
        elif self._owed.get(sid) is PriceState.EXPIRY_KIND_UNKNOWN:  # this check found an exit that can run
            del self._owed[sid]
            self.status[sid] = MonitoringStatus.ACTIVE
            self.paused_reason.pop(sid, None)

    async def _publish_rule_values(self) -> None:
        """Once per cycle (FD2 item 4): every monitored strategy's rule values, when they changed or 10 s have passed
        (the store expires them after an hour); never raises."""
        if self._bus is None:
            return
        from ofo_app import rule_readings  # noqa: PLC0415 - the bus is optional
        now = self._clock()
        monitored = {w.strategy_id for w in self.monitors}
        values = {(sid, rid): v for sid, d in self._rule_values.items()  # a trade not watched has no current value
                  if sid in monitored and self.status.get(sid) is MonitoringStatus.ACTIVE for rid, v in d.items()}
        shown = tuple(sorted((k, str(v)) for k, v in values.items()))
        last, sent_at = self._rule_values_sent
        if shown == last and sent_at is not None and (now - sent_at).total_seconds() < monitoring_state.REFRESH_S:
            return
        try:
            await rule_readings.publish(self._bus, values, now)
        except Exception as exc:  # noqa: BLE001 - never stops a cycle; the screens then show no reading
            log.warning("background: publishing the rule values failed: %s", type(exc).__name__)
            return
        self._rule_values_sent = (shown, now)

    async def _gate_step(self, w: Watched, now: datetime.datetime, preset: alert_gate.Preset,
                         readings: Mapping[str, gate_readings.Reading]) -> None:
        """One gate step (module docstring, step 5); the database only when the gate gives events. A failed write
        keeps the previous state, so the same close is processed again at the next step."""
        sid = w.strategy_id
        state = self._gate.get(sid)
        if state is not None and sid in self._gate_body and self._gate_body[sid] != w.body:
            # a plan change met while the list was being re-read: a gate never runs against another body's samples
            del self._gate[sid]
            self._forget_silence(sid)
            state = None
        if state is None:
            if not readings:
                return  # not restored yet: restored at the first check (its readings carry the ladders)
            state = self._restored(sid, now, readings)
            self._gate_body[sid] = w.body
            self._gate_limits[sid] = self._limits(w)
        else:
            state = self._gate[sid] = self._on_current_limits(w, state)
        paused = self._paused_at.pop(sid, None)
        if paused is not None:  # a pause since the last step: the candle it fell in has no close (finding 2)
            state = alert_gate.pause(state, paused)
            self._gate[sid] = state  # kept even when the step below fails to write
        since = check.time_exit_since(w.body)
        if since is not None and now >= since:  # ADR-351: the date-time is the alert's identity, never the rule
            for rule_id in sl.time_exit_rule_ids(w.body):
                # ADR-358 "Stay quiet": the passed day is never a new mark, so an open row is left as it was
                own = None if self._user_values_read is None else self._user_values.get(w.user_ref)
                tells = not check.missed_exit_quiet(own, w.strategy_layer)
                mark = f"{since.isoformat()} {tells and now.astimezone(IST).date() > since.date()}"
                state = alert_gate.rearm_for(state, rule_id, mark)
        # ADR-330 (47), ADR-358: the gate holds only plan exits, so never longer than 5 minutes after entry
        own = getattr(self, "_user_values", {}).get(getattr(w, "user_ref", None))
        hold = alert_gate.entry_period_end(getattr(w.tracked, "entered_at", None), popup_quiet.hold_period(
            popup_quiet.quiet_period(own), plan_exit=True))
        new, events = alert_gate.step(state, now=now, preset=preset, readings=readings, entry_hold_until=hold)
        self._gate[sid] = new
        if events:  # #636 r6: queued in step order for the ONE writer; the check never waits for the database
            self._gate_events.setdefault(sid, collections.deque()).append(
                GateBatch(w, tuple(events), now))
            self._write_wake.set()
        try:  # the log line never affects an alert: after the events are queued, and never raises into the check
            self._note_silent_loss_rules(w, new, events, readings, now, hold, preset.cooldown)
        except Exception as exc:  # noqa: BLE001 - a log helper
            log.warning("background: the silence note of strategy %s failed: %s", sid, type(exc).__name__)

    def _limits(self, w: Watched) -> tuple[dict, tuple]:
        """Every level or limit of a rule that can change outside the plan body, from memory: the watched levels per
        rule id; the S-02 / S-12 settings and the user's gap time."""
        load = self._gate_load.get(w.strategy_id)
        watches = {} if load is None else {level_watch.rule_id(x.direction): x.level for x in load.watches}
        values, prefs = self._values or {}, self._prefs_of.get(w.user_ref)
        return watches, (values.get(settings_calc.SITUATION_NET_DELTA_PER_LOT),
                         values.get(settings_calc.SITUATION_BIG_WIN_PERCENT),
                         None if prefs is None else prefs.gap_until)

    def _on_current_limits(self, w: Watched, state: alert_gate.GateState) -> alert_gate.GateState:
        """Issue 1013: the one seam every check and candle close passes. A rule whose limit changed loses its sample
        (``alert_gate.limit_changed``), and the strategy is checked again with no new price tick."""
        sid = w.strategy_id
        current, before = self._limits(w), self._gate_limits.get(sid)
        self._gate_limits[sid] = current
        if before is None or before == current:
            return state
        (levels, settings), (new_levels, new_settings) = before, current
        changed: set[str] = {r for r in levels.keys() | new_levels.keys() if levels.get(r) != new_levels.get(r)}
        if changed:
            changed |= pe.rules_using(w.body, "T-20")  # reads the same watches
        readers = ({pe.situation_rule_id(pe.TRENDING_DAY)}, {pe.situation_rule_id(pe.BIG_WIN_EARLY)},
                   pe.rules_using(w.body, "T-13"))  # who reads each of ``_limits``' settings, in its order
        for old, new, rules in zip(settings, new_settings, readers, strict=True):
            if old != new:
                changed |= rules
        state = alert_gate.limit_changed(state, changed)
        for kept in (self._signature, self._tick, self._last_check):
            kept.pop(sid, None)
        return state

    _silence_told: dict[int, dict[str, str]] | None = None  # strategy -> rule -> the reason already logged

    def _forget_silence(self, sid: int) -> None:
        """The gate of ``sid`` was reset (position or plan changed): its next silence is told afresh."""
        if self._silence_told is not None:
            self._silence_told.pop(sid, None)

    #: loss rules the silence log names besides the plan's own loss stops: T-14 (the repricing loss risk, ic-e2e-paper)
    _SILENCE_EXTRA_RULES: Final = frozenset({"T-14"})

    def _note_silent_loss_rules(self, w: Watched, state: alert_gate.GateState, events: Sequence[Any],  # noqa: PLR0913
                                readings: Mapping[str, gate_readings.Reading], now: datetime.datetime,
                                hold: datetime.datetime | None,
                                cooldown: datetime.timedelta | None = None) -> None:
        """Lane RA2 item 2 (issue 876: a loss past its line for 22 minutes and no alert, and the log said nothing
        per strategy and rule): whenever a loss rule or guard is past its line at this check and this step raised
        nothing for it, ONE line names the strategy, the rule and why (``alert_gate.silent_reason``). Said again only
        when the reason changes; said afresh once the rule is back inside its line. No price and no figure of a feed
        is in it."""
        sid = w.strategy_id
        if self._silence_told is None:  # lazy: some tests build the worker without __init__
            self._silence_told = {}
        told = self._silence_told.setdefault(sid, {})  # rule -> the reason already logged
        loss = sl.loss_stop_rule_ids(w.body) | self._SILENCE_EXTRA_RULES
        spoken = {e.rule_id for e in events if hasattr(e, "rule_id")}
        for rule_id in sorted(loss & readings.keys()):
            spec, value = readings[rule_id]
            why = None if rule_id in spoken else alert_gate.silent_reason(
                state, rule_id, spec, value, now=now, cooldown=cooldown, entry_hold_until=hold)
            if why is None:
                told.pop(rule_id, None)
            elif told.get(rule_id) != why:
                told[rule_id] = why
                log.info("background: strategy %s %s: %s %s", sid, SILENT_LOSS_RULE, rule_id, why)

    async def _write_gate_batch(self, sid: int) -> bool:
        """The oldest queued gate step of ``sid`` in one transaction, holding the gate first in its order of service.
        True = written (removed, its record ids put on the gate state, logged); False = the write raised (kept at the
        head of the queue, in order, for the next wake)."""
        queue = self._gate_events[sid]
        batch = queue[0]
        try:
            async with held(self.db_gate, GATE_WRITER):
                opened = await self._gate_store.apply(batch.watched, batch.events)
        except Exception as exc:  # contained: retried in order at the next wake, never dropped, never merged
            fails = self._gate_fails[sid] = self._gate_fails.get(sid, 0) + 1
            if fails == 1:  # one traceback per strategy per outage; the retries every wake are counted
                log.exception("background: writing the alert events of strategy %s failed; kept in order", sid)
            elif fails % GATE_FAIL_COUNT_EVERY == 0:
                log.error("background: the alert events of strategy %s: %s failed writes so far (%s), %s steps queued",
                          sid, fails, type(exc).__name__, len(queue))
            _keep_recent(self.errors, (sid, type(exc).__name__))
            self.gate_writes_failed += 1
            return False
        progressed = self._after_write(sid, queue, batch, getattr(opened, "retry", ()))
        self._forget_unwritten(sid, getattr(opened, "dropped", ()))
        self._log_opportunities(batch.watched, opened)
        later = {e.rule_id for b in self._gate_events.get(sid, ()) for e in b.events
                 if isinstance(e, alert_gate.Opened)}
        state = self._gate.get(sid)
        # the gate's record carries its stored id, so a later dismiss matches by record (#639 item 2); a rule whose
        # newer record is still queued gets that one's id when it is written
        for rid, rec_id in (opened.items() if isinstance(opened, Mapping) else ()):
            if state is not None and rid not in later:
                state = alert_gate.with_record_id(state, rid, rec_id)
        if state is not None:
            self._gate[sid] = state
        return progressed

    def _after_write(self, sid: int, queue: collections.deque[GateBatch], batch: GateBatch, retry: tuple) -> bool:
        """The written batch leaves its queue; ``retry`` events (the watches could not be read) stay queued. False =
        only they are left, so this pass stops here for the strategy."""
        progressed = True
        if retry:  # the watches were not read: the rest was written; only these wait, ahead of the later events
            self._gate_fails[sid] = self._gate_fails.get(sid, 0) + 1
            self.gate_writes_failed += 1
            _keep_recent(self.errors, (sid, "watch_read_failed"))
        else:
            fails = self._gate_fails.pop(sid, 0)
            if fails:
                log.warning("background: the alert events of strategy %s were written again after %s failed writes",
                            sid, fails)
        if self._gate_events.get(sid) is queue and queue and queue[0] is batch:
            queue.popleft()
            if retry and queue:  # one step with the next, so nothing behind them is held back
                queue[0] = GateBatch(queue[0].watched, retry + queue[0].events, batch.queued_at)
            elif retry:
                queue.append(GateBatch(batch.watched, retry, batch.queued_at))
                progressed = False
            elif not queue:
                del self._gate_events[sid]
        return progressed

    def _forget_unwritten(self, sid: int, dropped: Sequence[Any]) -> None:
        """Issue 1013: the gate forgets what the writer dropped, and the strategy is checked again with no new price
        tick, so a watch that is back before the re-read can still alert."""
        state = self._gate.get(sid)
        if state is None or not dropped:
            return
        for e in dropped:
            state = alert_gate.unwritten(state, e)
        self._gate[sid] = state
        for kept in (self._signature, self._tick, self._last_check):
            kept.pop(sid, None)

    def _restored(self, sid: int, now: datetime.datetime,
                  readings: Mapping[str, gate_readings.Reading]) -> alert_gate.GateState:
        """ADR-237 (5) from the rebuild's store read, plus today's held crossings newer than the rule's last record."""
        load = self._gate_load[sid]
        specs = {rid: spec for rid, (spec, _v) in readings.items()}
        state = alert_gate.restore(load.rows, now.astimezone(IST).date(), specs)
        last_at = {r.rule_id: r.at for r in load.rows.last}
        latest: dict[str, Any] = {}
        for h in load.held:
            if last_at.get(h.rule_id) is None or h.held_at > last_at[h.rule_id]:
                latest[h.rule_id] = h
        for rid, h in latest.items():
            state = alert_gate.restore_held(state, rid, h.reason, h.threshold, specs.get(rid))
        return state

    async def _close_pass(self, checked: set[int]) -> None:
        """ADR-237 (2): every gated strategy not checked this cycle is stepped with EMPTY readings, so a candle close
        is processed with no price change. In memory only (no read, no recompute); the database only on an event."""
        for w in self.monitors:
            sid = w.strategy_id
            if sid in checked or sid not in self._gate or sid not in self._preset:
                continue
            if sid in self.user_paused_until and self._user_paused(sid, self._clock()):
                continue  # A-38: no close is processed while the user's pause holds
            try:
                await self._gate_step(w, self._clock(), self._preset[sid], {})
            except Exception as exc:  # REQ-115 AC-9: contained to this strategy, retried next wake
                log.exception("background: strategy %s alert close failed", sid)
                _keep_recent(self.errors, (sid, type(exc).__name__))

    def _queue_daily_iv(self, row: tuple[str, datetime.date, datetime.date, Decimal] | None) -> None:
        """Queues today's ATM IV row for the writer unless the day is done or already queued (no DB call per minute)."""
        if row is None or self._daily_iv_recorder is None:
            return
        key = (row[0], row[1])
        if key in self._daily_iv_done or key in self._daily_iv_pending:
            return
        self._daily_iv_pending[key] = (row[2], row[3])
        self._write_wake.set()

    async def _write_daily_ivs(self) -> None:
        """Each queued day's ATM IV, holding the gate. Stored, or the day already stored -> done for the day; a failing
        write is logged and dropped (the next check queues it again: no retry of the same call)."""
        recorder = self._daily_iv_recorder
        for key in list(self._daily_iv_pending) if recorder is not None else ():
            expiry, atm_iv = self._daily_iv_pending.pop(key)
            try:
                async with held(self.db_gate, GATE_WRITER):
                    await recorder(key[0], key[1], expiry, atm_iv)
            except Exception as exc:  # contained: the checks' writes go on
                log.exception("background: writing the daily ATM IV of %s %s failed", *key)
                _keep_recent(self.errors, (0, type(exc).__name__))
                continue
            self._daily_iv_done.add(key)

    async def drain_writes(self) -> None:
        """The writer's pass (tests call it after a cycle): every queued gate event first, each strategy's in step
        order; then every queued rule-memory state, oldest strategy first. A strategy whose event write raised is not
        retried in this pass (its next events wait behind it: order kept); the next wake retries it."""
        self._log_oldest_event()
        failed: set[int] = set()
        while True:
            ready = [sid for sid in self._gate_events if sid not in failed]
            if ready:
                if not await self._write_gate_batch(ready[0]):
                    failed.add(ready[0])
                continue
            if not self._pending:
                await self._write_daily_ivs()
                return
            await self._write_one(next(iter(self._pending)))

    def _log_oldest_event(self) -> None:
        """The age of the oldest queued gate event, logged once per batch when it passes ``GATE_EVENT_AGE_WARN_S``."""
        heads = [q[0] for q in self._gate_events.values() if q and q[0].queued_at is not None]
        if not heads:
            return
        oldest = min(heads, key=lambda b: b.queued_at)
        age = int((self._clock() - oldest.queued_at).total_seconds())
        if age > GATE_EVENT_AGE_WARN_S and oldest is not self._aged_warned:
            self._aged_warned = oldest
            log.warning("background: the oldest queued alert event of strategy %s has been queued %s s (promise %s s)",
                        oldest.watched.strategy_id, age, GATE_EVENT_AGE_WARN_S)

    async def _writer_loop(self) -> None:
        """The ONE writer, on its own task: wakes when a check queues a state."""
        while not self._stop:
            await self._write_wake.wait()
            self._write_wake.clear()
            await self.drain_writes()

    def _watch_writer(self) -> None:
        """#636 r5 finding 3, every cycle: the writer task is started, and a writer that ended (it raised, or returned
        while the role runs) is logged by name with its error and restarted; a write it held stays queued and is
        written by the new writer. Answer states: alive -> nothing; died -> logged + restarted (``writer_restarts``);
        stopping -> never restarted (``run`` drains what is queued instead)."""
        if self._stop:
            return
        task = self._writer
        if task is not None and not task.done():
            return
        if task is not None:
            why = "cancelled" if task.cancelled() else repr(task.exception())
            self.writer_restarts += 1
            log.error("background: the writer task (background-writer) ended (%s); restarted, %s writes queued",
                      why, len(self._pending))
            _keep_recent(self.errors, (0, "writer_restarted"))
        self._writer = asyncio.create_task(self._writer_loop(), name="background-writer")
        if self._pending or self._gate_events:  # a failed event write is retried each cycle until it lands
            self._write_wake.set()

    async def _drain_on_stop(self) -> None:
        """A normal stop writes what is queued; one failing write is logged and dropped, never blocks the stop."""
        for sid in list(self._gate_events):
            while sid in self._gate_events:
                if not await self._write_gate_batch(sid):
                    lost = self._gate_events.pop(sid)
                    log.error("background: %s queued alert steps of strategy %s were not written at stop", len(lost),
                              sid)
        while self._pending:
            sid = next(iter(self._pending))
            item = self._pending[sid]
            try:
                await self._write_one(sid)
            except Exception:  # contained: the rest still drains
                log.exception("background: the queued write of strategy %s failed at stop", sid)
                if self._pending.get(sid) is item:
                    del self._pending[sid]

    def _count_outcomes(self, ev: pe.Evaluation, strategy_id: int) -> None:
        """Item g: why rules gave no flag this minute (withheld / not checked with the reason code), and flags.

        RA (issue 876): the counter above is summed over strategies, so a loss rule that was true and sent nothing left
        no trace naming it. A loss rule or guard (``_LOSS_RULES``) that is evaluated and does NOT alert now writes one
        INFO line with the strategy, the rule and the outcome code (never a price), when its outcome is new or
        changed; a Flag writes none (its alert row is the record)."""
        names = [f"not_checked {r.code}" if isinstance(r, pe.NotChecked) else
                 "flag" if isinstance(r, pe.Flag) else "already_true" for r in ev.results]
        if ev.withheld is not None:
            names.append(f"withheld {ev.withheld}")
        for name in names:
            self._outcomes[name] = self._outcomes.get(name, 0) + 1
        for r, name in zip(ev.results, names, strict=False):
            rule = next((x for x in (r.rule_id, r.trigger_id) if x in _LOSS_RULES), None)
            if rule is None:
                continue
            key = (strategy_id, rule)
            if name == "flag":
                self._loss_seen.pop(key, None)  # it alerted: a later silence is a new event
            elif self._loss_seen.get(key) != name:
                self._loss_seen[key] = name
                log.info("background: loss rule evaluated, no alert: strategy=%s rule=%s outcome=%s", strategy_id, rule,
                         name)

    def _log_opportunities(self, w: Watched, recorded: Any) -> None:
        """One INFO line the first time this process sees an open opportunity record of a rule (``record_check``
        returns rule id -> record id; a record still open on later checks is not logged again). ``written_at`` is the
        worker's clock when the record's transaction had committed; a record already open before a restart is logged
        once as first seen, not as newly written (the store's return does not say which)."""
        if not isinstance(recorded, Mapping):  # a recorder that returns nothing logs nothing
            return
        for rule_id, record_id in recorded.items():
            key = (w.strategy_id, rule_id, record_id)
            if key in self._logged_records:
                continue
            self._logged_records.add(key)
            # "written <date> <time>" with a space, never "written_at=2026-11-06T11:..": the log redactor blanks a
            # 20+ character run holding letters and numbers (ofo_app.redaction), which that form is
            log.info("background: opportunity strategy=%s rule=%s record=%s written %s", w.strategy_id, rule_id,
                     record_id, self._clock().astimezone(IST).isoformat(sep=" ", timespec="seconds"))

    def _roll_minute(self, now: datetime.datetime) -> None:
        """ONE summary line per wall-clock minute (not per cycle), written when the next minute's first cycle starts."""
        minute = now.astimezone(IST).strftime("%Y-%m-%d %H:%M")
        if minute != self._minute:
            self.flush_minute()
            self._minute = minute

    def flush_minute(self) -> None:
        """Write the summary of the minute counted so far (also called when the role stops) and reset the counters."""
        if self._minute is None:
            return
        log.info("background: minute %s cycles=%s checks=%s recomputes %s legs %s valve_step=%s speed=%ss reads %s "
                 "outcomes %s", self._minute[-5:], self._cycles, self._rebuilds,
                 dict(sorted(self._recomputes.items())),
                 {k: self._legs[k] for k in sorted(self._recomputes)}, self.valve.step + 1, self._speed,
                 dict(sorted(self._read_states.items())), dict(sorted(self._outcomes.items())))
        self._cycles, self._rebuilds = 0, 0
        self._recomputes, self._legs, self._read_states, self._outcomes = {}, {}, {}, {}

    async def cycle(self) -> None:
        if self._before_cycle is not None:
            try:
                await self._before_cycle()  # e.g. move the scenario feed to the stored frame (IC e2e decision 2)
            except Exception as exc:  # fail closed: no check on a market the worker could not move to
                log.exception("background: the pre-cycle step failed; this cycle is skipped")
                _keep_recent(self.errors, (0, type(exc).__name__))
                return
        now = self._clock()
        await self._beat(now)
        self._roll_minute(now)
        self._cycles += 1
        if not self._rebuild_tried:  # the first list only; every later re-read runs on its own task (``run``)
            await self._rebuild_safely()
        self._settings_safely(now)  # ONE resolve per cycle, from memory: speeds, valve, rate, forward, windows
        await self._write_wants(now)  # not behind the speed: the feed is wanted whatever the checks do
        every = self._speed_safely()  # read on EVERY cycle (REQ-166 AC-1)
        if every is None:
            log.error("background: no background speed has been read yet; this cycle is skipped")
            return
        self._rest_cycle = {}  # a new cycle asks the shared REST read again (its TTL/cooldown still bound the vendor)
        n = len(self.monitors)
        ran, slowest, visited = 0, Decimal(0), 0
        checked: set[int] = set()
        while visited < n and ran < self._max:
            w = self.monitors[(self._cursor + visited) % n]
            visited += 1
            started = self._clock()
            try:
                did = await self._check_one(w, every)
                ran += did
                if did:
                    checked.add(w.strategy_id)
                if self._first_report_pending:  # W-34: a badge returns when ITS check ends, not the cycle's
                    await self._publish_status()
            except Exception as exc:  # REQ-115 AC-9: one strategy's failure never stops the others
                log.exception("background: strategy %s check failed", w.strategy_id)
                _keep_recent(self.errors, (w.strategy_id, type(exc).__name__))
                self._pause(w.strategy_id, PriceState.CHECK_FAILED, self._clock())  # never shown as active
            slowest = max(slowest, _seconds(self._clock() - started))
        self._cursor = (self._cursor + visited) % n if n else 0
        await self._close_pass(checked)
        await self._publish_rule_values()
        await self._publish_status()
        self._first_report_pending = False
        if self._steps is not None:
            self.valve.observe(self._clock(), slowest, n - visited, self._steps)

    async def _publish_status(self) -> None:
        """The monitoring snapshot of this moment (never raises; unchanged = not rewritten, ``Publisher.publish``)."""
        monitored = {w.strategy_id for w in self.monitors}  # FE2 review F2: what is not monitored is never published
        await self._monitoring.publish({k: v for k, v in self.status.items() if k in monitored},
                                       self.paused_reason, self.paused_why, self._clock(),
                                       self._readings, self._market_open_now())

    def _market_open_now(self) -> bool | None:
        """Lane B1b item 6 (FE4 F7): the worker's ONE market answer of this cycle, carried by the snapshot (its ``at``
        is the instant): open only when no monitored trade's provider says closed (the strict side); None = no trade
        or a provider that cannot answer (the monitor then uses its own clock)."""
        now = self._clock()
        try:
            owners = {w.feed_owner for w in self.monitors}
            if not owners:
                return None
            return not any(market_closed_for(self._provider_for(o), now) for o in owners)
        except Exception:  # noqa: BLE001 - the snapshot is still written; no answer is not "open"
            return None

    def stop(self) -> None:
        self._stop = True

    async def run(self) -> None:
        await self._monitoring.restore(self._clock())  # FE2 item 4: a restart leaves no old "watched" standing
        began, queries = time.monotonic(), _queries_sent()
        starting = asyncio.create_task(self._beat_while_starting(), name="background-start-beat")
        try:
            if not self._rebuild_tried:
                await self._rebuild_safely()
        finally:
            starting.cancel()
        log.info("background: start-up: the strategy list was read in %.1f s (%d statements)",
                 time.monotonic() - began, _queries_sent() - queries)
        rebuilder = asyncio.create_task(self._rebuild_loop(), name="background-rebuild")
        self._watch_writer()
        others = [asyncio.create_task(t(), name=f"background-side-{i}") for i, t in enumerate(self._side_tasks)]
        margins = asyncio.create_task(self._margin_loop(), name="background-margin")
        try:
            while not self._stop:
                self._watch_writer()
                await self._monitoring.retry_restore(self._clock())  # FE3 item 3 (F6); never raises
                try:
                    await self.cycle()
                except Exception as exc:  # one cycle's failure never ends the role (CancelledError is not one)
                    log.exception("background: a cycle failed; the next cycle runs")
                    _keep_recent(self.errors, (0, type(exc).__name__))
                if began is not None:  # once: how long a restart took until the first report could be written
                    log.info("background: start-up: the first cycle ended %.1f s after the start (%d statements)",
                             time.monotonic() - began, _queries_sent() - queries)
                    began = None
                # ADR-233 (6): wake about once a second whatever the setting; ``_check_one`` keeps each strategy to
                # one check per setting interval. No good speed yet -> 1 s.
                speeds = self._speed_safely()
                wait = min(min(speeds.values()) if speeds else Decimal(1), WAKE_SECONDS)
                await self._sleep(float(wait))  # float-ok: asyncio.sleep takes seconds as float
        finally:
            rebuilder.cancel()
            margins.cancel()
            for t in others:
                t.cancel()
            if self._writer is not None:
                self._writer.cancel()  # a write it held stays queued (``_write_one``) and is drained below
                await asyncio.gather(self._writer, return_exceptions=True)
                self._writer = None
        await self._drain_on_stop()  # a normal stop writes what was queued (a cancellation does not get here)
        self.flush_minute()

    async def refresh_margins(self) -> None:
        """One margin refresh pass (``MarginCache.refresh``); never inside a check (B4 (a))."""
        for sid in await self.margins.refresh(list(self.monitors), self._clock):
            # k16: its first check had no margin; check again at the next cycle, not after one own-speed interval
            self._signature.pop(sid, None)
            self._tick.pop(sid, None)
            self._last_check.pop(sid, None)

    async def _margin_loop(self) -> None:
        while not self._stop:
            try:
                await self.refresh_margins()
            except Exception as exc:  # one failed pass never ends the loop; the checks see no margin meanwhile
                log.exception("background: a margin refresh pass failed")
                _keep_recent(self.errors, (0, type(exc).__name__))
            await self._rebuild_sleep(float(WAKE_SECONDS))  # float-ok: asyncio.sleep takes seconds as float


def _queries_sent() -> int:
    from ofo_app import db  # noqa: PLC0415 - late: a test worker has no engine
    return db.QUERIES_SENT[0]


def _keep_recent(kept: list, item: object) -> None:
    """Append ``item`` and drop the oldest entries beyond ``RECENT_KEPT``."""
    kept.append(item)
    if len(kept) > RECENT_KEPT:
        del kept[:-RECENT_KEPT]


_GONE = object()  # a strategy no longer listed (``_drop_stale_writes``)


def _count_of(tracked: Any) -> int | None:
    """The strategy's adjustment count when readable, else None (never a guess)."""
    n = getattr(tracked, "adjustments_used", None)
    return n if isinstance(n, int) and not isinstance(n, bool) else None


def _position_changed(old: Watched | None, new: Watched) -> bool:
    """A basket was booked since ``old`` was read, seen in this process: it resets the strategy's gate memory even
    when no record was open (open alerts stay: ADR-330 (3))."""
    def baskets(w: Watched | None) -> int | None:  # ADR-358: a part exit that does not count still changed the legs
        found = getattr(w and w.tracked, "basket_count", None)
        return _count_of(w and w.tracked) if found is None else found

    a, b = baskets(old), baskets(new)
    return a is not None and b is not None and a != b


class _NothingTraded(Exception):
    """``read_tracked`` answered None: the strategy has no order at all (#652); lapses as not_monitored."""

    lapse_reason = "not_monitored"  # = playbook_store.LAPSE_NOT_MONITORED (a test asserts it)

#: Review round 2, finding 4: how many exited strategies' lapse writes failed in this process (each logged once).
LISTER_LAPSE_FAILURES: dict[int, int] = {}


async def _lapse_exited(db: Any, user_ref: str, sid: int, reason: str | None = None, **when: Any) -> None:
    """Lapse an exited strategy's open records (``reason`` default strategy_closed; #652 not_monitored for a strategy
    that dropped out of the list for good; ``at``: the trade's own close time when known, M5), contained to that
    strategy: a failing write (a record no longer open, the database refusing) is rolled back, counted and logged
    once per strategy, and never drops the other strategies
    from the list or skips their gate read (the whole lister failing kept the old list; at start-up 0 monitored)."""
    from ofo_app import actionable_alerts, playbook_store  # noqa: PLC0415 - database layer at run time only
    try:
        if await playbook_store.open_suggestions(db, user_ref, sid):
            await actionable_alerts.close_by_system(db, user_ref, sid, reason or playbook_store.LAPSE_STRATEGY_CLOSED,
                                                    **when)
            await db.commit()
    except Exception:  # contained per strategy; retried at the next re-list
        await db.rollback()
        LISTER_LAPSE_FAILURES[sid] = LISTER_LAPSE_FAILURES.get(sid, 0) + 1
        if LISTER_LAPSE_FAILURES[sid] == 1:
            log.exception("background: lapsing the records of exited strategy %s failed; the others are listed", sid)


def listable(marker: str | None, mode: str | None) -> bool:
    """Isolation both ways (IC e2e decision 4): live mode (``mode`` None) lists only real strategies (marker None);
    scenario mode lists only the strategies of the current scenario."""
    from ofo_app import scenario_mode  # noqa: PLC0415 - the one isolation helper
    return scenario_mode.in_scope(marker, mode)


#: FE2 item 7 (#864): True once ``adjustment_readers.read_tracked`` takes the keyword ``kinds`` (the owner lane's half:
#: RESULTS-lane-fe2 "For the owner lane" 2). Until then the lister calls the reader exactly as before: a keyword the
#: reader does not know would fail every strategy's read. (No reflection on the reader: the door-names guard forbids)
READER_TAKES_KINDS: Final = True


def reader_kinds_kwargs(kinds: Mapping | None, takes: bool = READER_TAKES_KINDS) -> dict[str, Any]:
    """FE2 item 7 (#864): the worker's record of expiry kinds as the reader's keyword, only when the reader takes it."""
    return {"kinds": kinds} if takes and kinds is not None else {}


async def owner_lister(provider: Any, gate: Any = None,
                       rates_of: Callable[[], Awaitable[Any]] | None = None,
                       kinds: Mapping | None = None) -> Listed:
    """Every strategy of the V1 owner (ADR-051) that is tracked (open paper legs, or real Zerodha trades and adopted
    holdings when it has no paper order: ADR-276) and has a playbook; its type is read
    against the provider's instrument list and spot (as the screen's check). ``gate`` (the role's ``db_gate``) is held
    for the list read, then once per strategy's reads, never for the whole list (#636 r6): a write waits one hold.
    ``rates_of`` (#661 item 1): the charge rates source, read once per list (None: no rates, T-19 not checked); a
    read that raises is logged and taken as no rates (the list still runs)."""
    from ofo_app import strategy_store  # noqa: PLC0415 - database layer at run time only
    from ofo_app.adjustment_readers import (  # noqa: PLC0415
        TrackedExited,
        TrackedUnreadable,
        entry_facts_in,
        read_tracked,
    )
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415
    from ofo_app.live_market import OWNER_REF  # noqa: PLC0415
    out, unread, unplanned = Listed(), set(), []
    # one session at a time (#636 r4 connection budget): ``read_tracked`` opens its own session, so the list's session
    # is closed before it and the playbook lookup gets a fresh one after it (never two connections held at once)
    async with held(gate, GATE_REBUILD), get_sessionmaker()() as db:
        strategies = await strategy_store.list_strategies(db, OWNER_REF)
    rates = None
    if rates_of is not None:
        try:
            async with held(gate, GATE_REBUILD):
                rates = await rates_of()
        except Exception:  # the list still runs: no approach is priced, T-19 says why
            log.exception("background: reading the charge rates failed; T-19 is not checked this list")
    from ofo_app import scenario_mode  # noqa: PLC0415 - the process mode, read at list time
    mode = scenario_mode.current_id()
    regimes = RegimePerList()
    for s in strategies:
        if not listable(getattr(s, "scenario_id", None), mode):  # a row read without the column is a real one
            continue  # IC e2e decision 4: a live worker never checks a scenario strategy, and the reverse
        try:
            async with held(gate, GATE_REBUILD):  # one strategy's reads per hold
                tracked = await read_tracked(s.id, rates, **reader_kinds_kwargs(kinds))
                if tracked is None:  # nothing traded: a definite answer, not a failed read (those raise below)
                    raise _NothingTraded  # handled outside the hold (the lapse takes its own)
                stype = check.entry_type(tracked, provider.instrument_master())  # D-04
                async with get_sessionmaker()() as db:
                    resolved = await check.resolve(db, OWNER_REF, s.id, stype)
                    facts = await entry_facts_in(db, s.id) if resolved.body is not None else None
                    baskets = await _baskets_in(db, s.id) if resolved.body is not None else {}
        except (TrackedExited, _NothingTraded) as gone:  # all legs exited (REQ-112 AC-2; one writer, ADR-237 (6))
            async with held(gate, GATE_REBUILD), get_sessionmaker()() as db:  # one session at a time (#636 r4)
                closed_at = getattr(gone, "closed_at", None)  # the trade's own time, not when this worker noticed
                await _lapse_exited(db, OWNER_REF, s.id, getattr(gone, "lapse_reason", None),
                                    **({} if closed_at is None else {"at": closed_at}))
            continue
        except TrackedUnreadable:
            unread.add(s.id)
            continue
        except Exception:  # REQ-115 AC-9: one strategy's lookup failing never drops the others from the list
            log.exception("background: listing strategy %s failed; it is skipped", s.id)
            unread.add(s.id)  # not read is not gone: its queued alert events stay (#636 r6 review)
            continue
        if resolved.body is None:  # ADR-330 (11): no plan = nothing watched; a DEFINITE answer (a failed read raised)
            async with held(gate, GATE_REBUILD), get_sessionmaker()() as db:  # its open alerts close: not_monitored
                await _lapse_exited(db, OWNER_REF, s.id, "not_monitored")  # the side-closed question stays (46)
            unplanned.append(Unplanned(OWNER_REF, s.id, tracked))
            continue
        out.append(Watched(OWNER_REF, s.id, tracked, resolved.body, resolved.is_system, OWNER_REF,
                           resolved.strategy_layer, facts, resolved=resolved, charge_rates=rates,
                           regime=await regimes.read(tracked.position.underlying), basket_facts=baskets))
    return Listed(out, unread, unplanned)


async def _baskets_in(db: Any, sid: int) -> dict:
    """ADR-283: the strategy's stored basket facts; unreadable -> {} (logged: no rule held, never a guessed start)."""
    from ofo_app import entry_facts_store  # noqa: PLC0415 - read path only
    try:
        return await entry_facts_store.read_baskets(db, sid)
    except entry_facts_store.EntryFactsUnreadable as exc:
        log.warning("background: %s: no rule held", exc)
        return {}


async def _lapse_not_monitored(gate: Any, sid: int) -> None:
    """#652: a strategy that left the list for good lapses its open records as "no longer monitored". Leave reasons:
    every leg exited -> strategy_closed (above); nothing traded -> this. NOT a leave, nothing lapsed: a
    read failure (TrackedUnreadable / any exception), a spot or type not read this cycle (no playbook resolved), and
    a strategy of the other mode (scenario vs live), which this worker never lists."""
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415
    from ofo_app.live_market import OWNER_REF  # noqa: PLC0415
    from ofo_app.playbook_store import LAPSE_NOT_MONITORED  # noqa: PLC0415
    async with held(gate, GATE_REBUILD), get_sessionmaker()() as db:
        await _lapse_exited(db, OWNER_REF, sid, LAPSE_NOT_MONITORED)


async def _serve()-> int:  # pragma: no cover - the process wiring; each part is tested on its own
    from ofo_app import scenario_mode  # noqa: PLC0415
    from ofo_app.db import close_db  # noqa: PLC0415
    try:
        if scenario_mode.scenario_requested():  # provider by PROCESS mode only (IC e2e decision 7)
            return await _serve_scenario()
        return await _serve_live()
    finally:
        await close_db()  # waits for the cancel requests of the statements given up on the way out


async def _settings_reads():  # pragma: no cover - the process wiring
    from ofo_app import user_preferences_store  # noqa: PLC0415
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415

    async def user_values(user_ref: str) -> Mapping[str, Decimal]:
        async with get_sessionmaker()() as db:
            return await user_preferences_store.values_for(db, user_ref)

    async def preferences(user_ref: str) -> Preferences:
        return prefs_from_values(await user_values(user_ref))
    return user_values, preferences


def scenario_worker_parts(scn: Any, session: Callable[[], Any]) -> tuple[Any, Callable[[], Awaitable[None]]]:
    """The scenario worker's provider and pre-cycle step: the scenario's own fed provider (no Kite, no feed bus) and a
    read of the shared frame index before every cycle (``scenario_mode.sync_frame``)."""
    from ofo_app import scenario_mode  # noqa: PLC0415

    async def before_cycle() -> None:
        async with session() as db:
            await scenario_mode.sync_frame(db, scn)
    return scn.provider, before_cycle


async def _serve_scenario() -> int:  # pragma: no cover - the process wiring; each part is tested on its own
    from ofo_app import scenario_mode  # noqa: PLC0415
    from ofo_app.config import app_env  # noqa: PLC0415
    from ofo_app.db import get_engine, get_sessionmaker  # noqa: PLC0415
    from ofo_app.live_market import OWNER_REF  # noqa: PLC0415
    from ofo_app.routes.outcome import load_charge_rates  # noqa: PLC0415 - the screen's charge rates source
    scenario_mode.require_dev_or_test(app_env())  # refused outside development/test, before anything runs
    scn = scenario_mode.current()
    provider, before_cycle = scenario_worker_parts(scn, get_sessionmaker())
    user_values, preferences = await _settings_reads()
    gate = DbGate()
    cache = settings_cache.SettingsCache(lambda: get_engine().connect(), gate=gate)
    if not await cache.refresh():
        log.error("background: the first settings load failed; no check runs until a poll loads them")
    log.info("background: scenario %s (test data, no Kite) for %s", scn.scenario_id, OWNER_REF)
    kinds: dict[tuple[str, datetime.date], Any] = {}  # the worker's record of expiry kinds, shared with its lister
    lister = functools.partial(owner_lister, provider, gate=gate, rates_of=load_charge_rates, kinds=kinds)
    bus = scenario_bus()  # the screen reads the worker's heartbeat, state and results from the bus (REQ-165 AC-6)
    worker = Worker(kinds=kinds, provider_for=lambda _owner: provider, lister=lister, bus=bus,
                    clock=scn.clock, settings=cache.at, preferences=preferences, db_gate=gate,
                    side_tasks=(cache.poll_loop,), user_values=user_values, before_cycle=before_cycle)
    try:
        await worker.run()
    finally:
        if bus is not None:
            await bus.aclose()
    return 0


def scenario_bus() -> Any:
    """The scenario worker's bus client when the feed mode is ``bus``; None otherwise (no screen can then read it)."""
    from ofo_app import feed_mode  # noqa: PLC0415
    return feed_bus.new_client(feed_mode.redis_url()) if feed_mode.feed_mode() == feed_mode.BUS else None


async def _serve_live() -> int:  # pragma: no cover - the process wiring; each part is tested on its own
    from ofo_app import feed_mode, user_preferences_store  # noqa: PLC0415

    # live rows by key only (the provider's instrument list); each leg's stored id reached its terms through
    # tracked_contracts.resolve in read_tracked, never through the catalogue store here
    from ofo_app.catalogue_store import load_catalogue  # noqa: PLC0415
    from ofo_app.db import get_engine, get_sessionmaker  # noqa: PLC0415
    from ofo_app.feed_bus import BusSocket  # noqa: PLC0415
    from ofo_app.live_market import OWNER_REF, KiteProvider, listed_for_kite  # noqa: PLC0415
    async with get_engine().connect() as conn:
        catalogue = await load_catalogue(conn)

    def clock() -> datetime.datetime:
        return datetime.datetime.now(IST)

    provider = KiteProvider(listed_for_kite(catalogue.all_entries()), clock=clock)
    # publish_want=False: the Worker is the one writer of this role's want key (the ``:bg`` one); the socket would
    # otherwise write the API's own key from the provider's held set
    socket = BusSocket(provider, user_ref=OWNER_REF, clock=clock, redis_url=feed_mode.redis_url(),
                       publish_want=False)
    bus = feed_bus.new_client(feed_mode.redis_url())
    async def user_values(user_ref: str) -> Mapping[str, Decimal]:
        async with get_sessionmaker()() as db:
            return await user_preferences_store.values_for(db, user_ref)

    async def preferences(user_ref: str) -> Preferences:
        return prefs_from_values(await user_values(user_ref))

    # T-16 (GC-IC1 5b): the screen's own margin read (``get_approach_margin``), over the STORED login (``StoredLogin``):
    # this process has no live Kite session, so the app's ``margin_source`` would answer "not checked" for ever (#627).
    from ofo.settings import defaults  # noqa: PLC0415

    from ofo_app.outcome_margin import OutcomeMargin  # noqa: PLC0415
    from ofo_app.routes.outcome import MarketContext, load_charge_rates, server_now  # noqa: PLC0415
    login = stored_login(clock)
    margin_source = OutcomeMargin(login.session, login.open_client, clock=server_now)
    margin_ctx = MarketContext(provider, clock, defaults()[RISK_FREE_RATE], OWNER_REF)
    gate = DbGate()  # the role's one database gate: writer, settings poll and rebuild, served in that order
    cache = settings_cache.SettingsCache(lambda: get_engine().connect(), gate=gate)
    if not await cache.refresh():  # the first load; a failure leaves the worker refusing to check until a poll loads
        log.error("background: the first settings load failed; no check runs until a poll loads them")
    kinds: dict[tuple[str, datetime.date], Any] = {}  # the worker's record of expiry kinds, shared with its lister
    lister = functools.partial(owner_lister, provider, gate=gate, rates_of=load_charge_rates, kinds=kinds)
    worker = Worker(kinds=kinds, provider_for=lambda _owner: provider, lister=lister,
                    clock=clock, settings=cache.at, preferences=preferences, want_client=bus, db_gate=gate,
                    side_tasks=(cache.poll_loop,), user_values=user_values,
                    margin_of=worker_margin_of(login, margin_ctx, margin_source),
                    daily_iv=record_daily_iv,  # ADR-277 (4): the live role only
                    rest_spot=worker_rest_spot(login))  # one source is enough: the shared REST read (ADR-330 (39))
    feed = asyncio.create_task(socket.run(), name="background-feed")
    try:
        await worker.run()
    finally:
        socket.stop()
        feed.cancel()
        await bus.aclose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog=f"python -m {roles.BACKGROUND.start_module}",
        description=f"Start the {roles.BACKGROUND.name} role (REQ-165 playbook checks with no screen open).")
    parser.parse_args(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=logging.INFO)  # as feed_main: without it the INFO lines below never reach the log
    refuse_scenario_outside_dev_or_test()
    from ofo_app import rate_limit_alert  # noqa: PLC0415 - this process calls Kite too (REQ-118 AC-6)
    rate_limit_alert.install()
    return asyncio.run(_serve())


def refuse_scenario_outside_dev_or_test() -> None:
    """Start-up refusal (IC e2e decision 7), before any loop or database: scenario mode outside APP_ENV
    development/test raises ``ScenarioRefused`` (as the API's ``create_app``)."""
    from ofo_app import scenario_mode  # noqa: PLC0415
    from ofo_app.config import app_env  # noqa: PLC0415
    if scenario_mode.scenario_requested():
        scenario_mode.require_dev_or_test(app_env())
        from ofo_app.live_market import live_requested  # noqa: PLC0415
        scenario_mode.require_no_live_market(live_requested())  # never the real feed with test data


if __name__ == "__main__":
    raise SystemExit(main())
