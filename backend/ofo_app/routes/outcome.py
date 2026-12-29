# ruff: noqa: E501, PLC0415, RUF003, RUF012
"""POST /api/strategies/outcome (W-063; REQ-034 AC-1, AC-8; ADR-008, ADR-068).

The browser sends a draft strategy (legs with their planned entry and its capture time) and gets back the one table,
the scenario levels, the payoff points, the plain-language summary and the margin state, all from
:func:`ofo.outcome.build_outcome`: the screen does no maths. Every money/points value is a string from the Decimal,
never a JSON float. The market data comes through :func:`get_market_context`, a dependency: tests inject the replay
provider; with no provider configured the response is the "Draft — Live data not connected" state, not an error.
Text is catalogue text and errors go through the error boundary (ofo_app.errors): no exemption from the W-024
guards (W-066, issue #151).
"""
from __future__ import annotations

import asyncio
import dataclasses
import datetime
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Awaitable, Callable, Iterable, Literal, Mapping, Union

from fastapi import APIRouter, Depends
from ofo.adjustment.entry_guide import entry_guide_for
from ofo.adjustment.strategy_type import strike_gap_of, type_of
from ofo.charges import ChargeRates
from ofo.engine.legs import Action, Leg
from ofo.errors import render
from ofo.errors.explanations import EarlierDay, render_explanation
from ofo.errors.slots import INT_ABS_MAX
from ofo.instruments.models import InstrumentId as ContractKey
from ofo.instruments.models import ListedContract
from ofo.limits import INTEGER_MAX
from ofo.marketdata.feed_health import (
    FeedWindows,
    awaiting_first_price_for,
    made_by_the_close,
    market_closed_for,
)
from ofo.marketdata.forward import ForwardQuality
from ofo.marketdata.provider import MarketDataProvider
from ofo.marketdata.quote import NormalizedQuote
from ofo.marketdata.shared_compute import FeedScope, SharedCompute
from ofo.marketdata.spot_source import SOURCE_FEED, SOURCE_REST, SourceReading, SourceState, resolve_spot
from ofo.money import shown_price
from ofo.outcome import (
    OutcomeState,
    PlannedLeg,
    StrategyDefinition,
    build_outcome,
    from_entries,
    not_connected,
    not_live,
    read_snapshot,
)
from ofo.outcome import money as money_module
from ofo.outcome.money import with_funds
from ofo.outcome.price_text import price_text
from ofo.outcome.serialize import outcome_to_dict
from ofo.outcome.service import Margin, Outcome, waiting_first_price, with_placed_worst
from ofo.outcome.target import TargetAsk, with_booked_curves
from ofo.scenario.config import ScenarioConfig, ScenarioSettings
from ofo.scenario.levels import RangeOverride, resolve_range
from ofo.scenario.views import View
from ofo.settings import RISK_FREE_RATE, calc
from ofo.settings import defaults as settings_defaults
from ofo.settings import value_of as registry_value_of
from ofo.timeutil import IST
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

from ofo_app import charge_rates_store, db, settings_store, unchecked_strategy
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, InstrumentId, Money, echo_seq
from ofo_app.errors import ClosedRoute, refuse_request
from ofo_app.outcome_margin import OutcomeMargin, PlannedOrderIn, margin_answer
from ofo_app.strategy_refused import StrategyRefused
from ofo_app.underlying import Underlying

router = APIRouter(route_class=ClosedRoute)
#: The one process-wide cache of market-wide figures (REQ-050); keyed by feed owner, so one user's feed never serves
#: another's. Only market-wide figures go in; strategy maths never does (tests/marketdata/test_scale_classes.py).
SHARED_COMPUTE = SharedCompute()
log = logging.getLogger("ofo_app.outcome")

# A loaded rate set is reused for 300 s (rates change by a dated admin row, so a few minutes of lag is harmless and the
# live push asks every second); a FAILED load (no database, no table, no complete set) is remembered as "no rates" for
# 30 s and then retried, so a database outage costs one attempt per 30 s, not one per push.
_RATES_TTL, _RATES_RETRY = 300.0, 30.0
_rates_cache: dict = {"until": 0.0, "value": None, "flight": None}


async def _load_rates_once() -> ChargeRates | None:
    """The one database read behind the cache: success is remembered for the TTL, a failure as "no rates" for 30 s."""
    try:
        async with db.get_sessionmaker()() as session:
            value = await charge_rates_store.rates_in_force(session)
        _rates_cache.update(until=time.monotonic() + _RATES_TTL, value=value)
    except Exception:  # noqa: BLE001 - no database, table or set gives None (logged, never shown)
        log.warning("charge rates unavailable: outcome sentences stay before charges", exc_info=True)
        _rates_cache.update(until=time.monotonic() + _RATES_RETRY, value=None)
        value = None
    return value


async def load_charge_rates() -> ChargeRates | None:
    """The charge rates in force (ADR-082: the database clock picks the set), or None when none can be read. None is
    never an error here: the outcome then keeps ADR-071's "before charges and taxes" sentence (W-075 decision (b)).
    Works with or without a Zerodha session: the rates do not depend on one.

    Single-flight (GC-6 POOL-BUDGET): callers arriving after the TTL while a load is running wait for that one load
    instead of each opening a session (the role allows 5 connections, ADR-048). The load runs as its own task, so a
    caller that is cancelled does not cancel it for the others."""
    if time.monotonic() < _rates_cache["until"]:
        return _rates_cache["value"]
    loop = asyncio.get_running_loop()
    flight = _rates_cache.get("flight")
    if flight is None or flight.done() or flight.get_loop() is not loop:
        # every user's answer, cached: never refused because one request's strategy marker could not be read (#659)
        flight = loop.create_task(_load_rates_once(), context=unchecked_strategy.unmarked_context())
        _rates_cache["flight"] = flight
    return await asyncio.shield(flight)


#: The longest the no-provider answer waits for the stored catalogue (#259): a hanging database host must not delay the
#: "not connected" answer up to the driver's connect timeout. On timeout the legs stay unnamed, like any unreadable read.
CATALOGUE_READ_TIMEOUT_SECONDS = 2.0

#: A whole number of index points as the browser sends it (a string, never a float).
POINTS_PATTERN = r"^[1-9]\d{0,5}$"

AnswerClock = Callable[[], datetime.datetime]
ContractLookup = Callable[[list[str]], Awaitable[Mapping[str, ListedContract]]]


def server_now() -> datetime.datetime:
    """The moment the server produces an answer (ADR-088): UTC, timezone-aware. The browser's clock is never used."""
    return datetime.datetime.now(datetime.timezone.utc)


def spot_judging_now(ctx: MarketContext | None) -> datetime.datetime:
    """The clock a route judges the spot readings against (GC-IC1 step 9): read at CALL time, so call it only AFTER the
    feed, REST and DB reads arrived. ``market.now`` was taken before them; a request that took 3 s over the database
    tunnel then refused a quote stamped 2.5 s after it began as ``tick_in_future``. The ONE helper every caller of
    ``resolve_spot`` in the routes uses (a repo-scan test holds it). ``ctx`` None: no live context, the server clock."""
    return server_now() if ctx is None else ctx.clock()


def judge_spot(market: Any, rest: Any, ctx: MarketContext | None) -> Any:
    """The spot a route answers (GC-IC1 step 9): feed, else the REST quote, else the last close, ALL judged at ONE
    instant read after the slow reads - the live feed reading is re-stamped at that same instant (``market.feed_at``),
    so a 5 s request neither refuses a fresh quote as future nor ages a live feed past its stale window. The one
    caller of ``resolve_spot`` in the routes (a repo-scan test holds it)."""
    judged = spot_judging_now(ctx)
    return resolve_spot(market.feed_at(judged), rest, market.last_close, now=judged, windows=feed_windows_of(ctx))


async def index_spot_of(market: Any, rest_reader: Any, underlying: str, ctx: MarketContext | None) -> Any:
    """THE one door to an index spot, for every process (REQ-118; ADR-330 (39); findings
    page-poll-calls-vendor-rest-before-tick-store and spot-not-available-while-one-source-had-it): the spot is
    answered whenever EITHER source has one. (1) the feed tick, judged by the feed's age rule at one instant: usable
    -> that answer IS the answer (never re-judged later, so no gap between "the feed can give it" and the real
    resolve, and no REST call). (2) else ONE shared cached REST read (``live_market.index_spot``: TTL, single flight,
    a failure kept for the cooldown; per process, so the worker's own cache is its own) - never skipped on a
    prediction; a reader that raises is a failed REST. (3) judged again at a new instant (feed, REST, last close).
    "Not available" only when all fail, with ONE log line naming the feed and REST reasons."""
    judged = spot_judging_now(ctx)
    first = resolve_spot(market.feed_at(judged), None, None, now=judged, windows=feed_windows_of(ctx))
    if first.available:
        return first
    try:
        rest = await rest_reader(underlying)
    except Exception as exc:  # noqa: BLE001 - a REST failure is "no REST spot", never a failed request
        log.warning("index spot REST read raised %s", type(exc).__name__)
        rest = SourceReading(SourceState.FAILED)
    answer = judge_spot(market, rest, ctx)
    if not answer.available:
        why = dict(answer.reasons)
        log.warning("index spot not available: feed %s; REST %s", why.get(SOURCE_FEED, "not read"),
                    why.get(SOURCE_REST, "not read"))
    return answer


def get_answer_clock() -> AnswerClock:
    """The answer-time seam: tests override this dependency with a fixed clock."""
    return server_now


async def stored_contracts(instrument_ids: list[str]) -> Mapping[str, ListedContract]:
    """#249: the stored catalogue's entry for each leg's contract identity (one lookup per leg), for the no-provider
    answer. An unknown contract is simply absent; a catalogue that cannot be read gives nothing (the legs stay unnamed,
    the page's fixed wording), never an error: this state must always answer. Only the exception class is logged."""
    from ofo_app import catalogue_store
    from ofo_app.db import get_sessionmaker

    found: dict[str, ListedContract] = {}
    try:
        async with get_sessionmaker()() as session:
            conn = await session.connection()
            for iid in dict.fromkeys(instrument_ids):
                segment, _, token = iid.partition(":")
                contract_id = await catalogue_store.live_contract_id(conn, ContractKey(segment, int(token)))
                if contract_id is not None:
                    found[iid] = (await catalogue_store.load_contract(conn, contract_id)).listed
    except Exception as exc:
        log.warning("no-provider leg names: the catalogue could not be read: %s", type(exc).__name__)
        return {}
    return found


def get_contract_lookup() -> ContractLookup:
    return stored_contracts



@dataclass(frozen=True)
class MarketContext:
    """What the outcome needs from the running app: a provider, the valuation clock and the risk-free rate."""

    provider: MarketDataProvider
    clock: Callable[[], datetime.datetime]
    rate: Decimal
    #: whose Zerodha feed this is (ADR-053): part of every shared-cache key, so two users' feeds never share. None (a
    #: test or replay context with no owner) means nothing is shared: every reader computes for itself.
    feed_owner: str | None = None
    #: REQ-167 AC-5: the three forward settings in force (``get_market_context`` replaces this per request, like the
    #: rate). The default is the registry's, for the live feed's own context and tests, never for a priced route.
    forward_quality: ForwardQuality = dataclasses.field(
        default_factory=lambda: calc.forward_quality(settings_defaults()))
    #: REQ-167 AC-5: the feed stale and reconnect windows in force, replaced with the same single read; the feed itself
    #: is told the same windows (``ctx_in_force``). The default is the registry's, as for ``forward_quality``.
    feed_windows: FeedWindows = dataclasses.field(
        default_factory=lambda: calc.feed_windows(settings_defaults()))
    #: ``limits.chain_strikes_each_side`` in force: the near-the-money window the adjustment check holds (one rule with
    #: the background's, ``chain_push.window_strikes``). Replaced with the same single read; the default is the registry's.
    chain_strikes_each_side: int = dataclasses.field(
        default_factory=lambda: calc.chain_strikes_each_side(settings_defaults()))
    #: ``other.carry_gap_percent`` in force (the carry check's gap), replaced with the same single read
    carry_gap_pct: Decimal = dataclasses.field(
        default_factory=lambda: calc.carry_gap_percent(settings_defaults()))
    #: the S-02 / S-12 situation settings in force, replaced with the same single read
    s02_delta_per_lot: Decimal = dataclasses.field(
        default_factory=lambda: calc.situation_net_delta_per_lot(settings_defaults()))
    s12_percent: Decimal = dataclasses.field(
        default_factory=lambda: calc.situation_big_win_percent(settings_defaults()))


@dataclass(frozen=True)
class MarketState:
    """REQ-114 AC-7 / ADR-177: what every price answer carries about the market. ``closed``: the ADR-119 calendar says
    the market is not open at the answer's time (a date it cannot answer reads closed); ``last_price_at``: when the
    feed's last PRICE frame arrived (never a heartbeat), the time the market-closed and reconnecting texts show."""

    closed: bool
    last_price_at: datetime.datetime | None


def market_state(ctx: MarketContext | None, at: datetime.datetime) -> MarketState:
    """The ONE market-state read behind the outcome, chain and index answers (class market-state-decided-per-surface):
    the provider's own feed answers (``FeedState.market_closed``, which also sets every quote's health); a provider
    with no feed state, or no context at all, gets the same calendar function the feed defaults to (fail closed)."""
    provider = None if ctx is None else ctx.provider
    return MarketState(closed=market_closed_for(provider, at),
                       last_price_at=getattr(getattr(provider, "feed", None), "last_price_at", None))


def label_time(state: MarketState, quote_times: Iterable[datetime.datetime | None]) -> datetime.datetime | None:
    """ADR-200 (4): the time a market-closed answer is labelled with ("Market closed. Prices are from <time>.") is the
    quotes' OWN last-price time, the latest ``at`` among the quotes the answer used, never the feed's last frame time (a
    21:05 reconnect frame is not a price from the session that closed). An older-session price (a holiday before) is
    kept and labelled with its own time. No usable quote time: None (no time is invented). In market hours the
    answer's ``last_price_at`` stays the feed's last price frame, unchanged (the reconnecting text reads it)."""
    if not state.closed:
        return state.last_price_at
    times = [t for t in quote_times if isinstance(t, datetime.datetime) and t.utcoffset() is not None]
    return max(times) if times else None


@dataclass(frozen=True)
class ClosedLabel:
    """The market-closed banner of one answer: ``last_price_at`` (the time the banner prints) and ``text`` (the
    catalogue sentence when the trade is mixed, else None: the browser then prints its own one-time sentence)."""

    last_price_at: datetime.datetime | None
    text: Any = None


def _aware(t: object) -> bool:
    return isinstance(t, datetime.datetime) and t.utcoffset() is not None


def closed_label(state: MarketState, leg_quotes: Iterable[NormalizedQuote | None],
                 spot: NormalizedQuote | None = None) -> ClosedLabel:
    """ADR-330 (36) (LR-Q18): the ONE banner function of every after-close answer that covers several legs (the
    builder's outcome reply and the leg picker). After the close, legs frozen at the close (made by it) and legs first
    priced after it, or last priced on an older day, carry different times; only then the banner reads "Prices are from
    <frozen time>; 1 leg as of <time>" (plural for 2 or more; one "as of" clause per day). The frozen time is the latest
    own time of the leading legs and the index spot (never counted as a leg). In market hours, or with one kind only,
    ``last_price_at`` is :func:`label_time` and no text is built."""
    legs = [q for q in leg_quotes if q is not None and _aware(q.price_at)]
    all_times = [*(q.price_at for q in legs), *([spot.price_at] if spot is not None else [])]
    if not state.closed:
        return ClosedLabel(label_time(state, all_times))
    later = [q.price_at for q in legs if not made_by_the_close(q)]
    closed_legs = [q.price_at for q in legs if made_by_the_close(q)]
    # The leading group: the legs made by the close on the NEWEST day that has one. Every other leg (an older day, or
    # first priced after the close) is named with its own time, one clause per day, so no leg is ever printed under
    # another day's date (Lane N review M3, #817).
    lead_day = max((t.astimezone(IST).date() for t in closed_legs), default=None)
    lead = [t for t in closed_legs if t.astimezone(IST).date() == lead_day]
    if lead:
        rest = [*later, *(t for t in closed_legs if t.astimezone(IST).date() != lead_day)]
        if spot is not None and _aware(spot.price_at) and made_by_the_close(spot) \
                and spot.price_at.astimezone(IST).date() == lead_day:
            lead.append(spot.price_at)
        frozen_at = max(lead)
        if not rest:  # the legs' own day, even when the index is from a newer one
            return ClosedLabel(frozen_at)
    else:  # every leg first priced after the close: the earliest time labels the group, only newer legs are "as of"
        frozen_at = min(later, default=None)
        rest = [t for t in later if t > frozen_at]
        if not rest:  # the legs' one shared time; with no leg at all, the index's
            return ClosedLabel(label_time(state, all_times) if frozen_at is None else frozen_at)
    by_day: dict[datetime.date, list[datetime.datetime]] = {}
    for t in rest:
        by_day.setdefault(t.astimezone(IST).date(), []).append(t)
    seen = [*all_times, *([state.last_price_at] if _aware(state.last_price_at) else [])]
    newest_day = max(t.astimezone(IST).date() for t in seen)

    def shown(t: datetime.datetime) -> datetime.datetime | EarlierDay:
        return EarlierDay(t) if t.astimezone(IST).date() < newest_day else t

    # each clause carries the EARLIEST time of its day: every leg it counts is at least as new as the time printed
    groups = tuple((len(ts), shown(min(ts))) for _day, ts in sorted(by_day.items(), reverse=True))
    if len(groups) > 1:
        text = render_explanation("closed_prices_mixed_groups", frozen=shown(frozen_at), groups=groups)
    elif groups[0][0] == 1:
        text = render_explanation("closed_prices_mixed_one", frozen=shown(frozen_at), later=groups[0][1])
    else:
        text = render_explanation("closed_prices_mixed_many", frozen=shown(frozen_at), later=groups[0][1],
                                  count=groups[0][0])
    return ClosedLabel(frozen_at, text)


def feed_scope(ctx: MarketContext) -> FeedScope | None:
    """The shared-cache scope of ``ctx``'s feed (REQ-050 AC-1/AC-3, ADR-053), or None when there is no feed owner. Every
    route that reads a market snapshot takes its scope here, so none bypasses the shared cache."""
    return FeedScope(SHARED_COMPUTE, ctx.feed_owner) if ctx.feed_owner else None


SettingsReader = Callable[..., Awaitable[Mapping[str, Decimal]]]  # optional argument: the request's own session


async def _settings_in_force_now(session: Any = None) -> Mapping[str, Decimal]:
    """Every registry setting in force NOW (the database clock, ADR-023), read in its own short session that is
    closed before the route body runs. A route handler that already holds its request session passes it as ``session``
    (a request uses ONE connection, #682). SettingsError (a stored value the registry refuses) and any database error
    propagate: the caller fails closed."""
    if session is not None:
        return await settings_store.settings_in_force(session)
    async with db.get_sessionmaker()() as own:
        return await settings_store.settings_in_force(own)


def get_settings_reader() -> SettingsReader:
    """The settings read behind :func:`get_market_context`; the database tests override it to read through their
    rolled-back connection."""
    return _settings_in_force_now


async def with_rate_in_force(ctx: MarketContext, read_settings: SettingsReader) -> MarketContext:
    """``ctx`` with its rate replaced by the ``pricing.risk_free_rate`` setting in force now (an exact Decimal). The one
    rate-reading path: the live dependency and the scenario mode's dependency both use it. A store that cannot answer
    raises (fail closed). The three forward settings (REQ-167 AC-5) are replaced from the same single read."""
    return ctx_in_force(ctx, await read_settings())


def ctx_in_force(ctx: MarketContext, values: Mapping[str, Decimal]) -> MarketContext:
    """``ctx`` with the rate and the three forward settings taken from ``values`` (one settings read the caller already
    holds): a socket tick that read the settings for its push prices with the SAME read (REQ-167 AC-4, GC-SET 5a)."""
    windows = calc.feed_windows(values)
    feed = getattr(ctx.provider, "feed", None)
    if feed is not None and hasattr(feed, "apply_windows"):
        feed.apply_windows(windows)  # the feed's next verdict (quote health, phase) uses the windows in force
    return dataclasses.replace(ctx, rate=registry_value_of(values, RISK_FREE_RATE),
                               forward_quality=calc.forward_quality(values), feed_windows=windows,
                               chain_strikes_each_side=calc.chain_strikes_each_side(values),
                               carry_gap_pct=calc.carry_gap_percent(values),
                               s02_delta_per_lot=calc.situation_net_delta_per_lot(values),
                               s12_percent=calc.situation_big_win_percent(values))


def feed_windows_of(ctx: MarketContext | None) -> FeedWindows:
    """The feed windows in force for a route with the per-request context (None: no live context, the registry's)."""
    return calc.feed_windows(settings_defaults()) if ctx is None else ctx.feed_windows


async def get_request_settings_reader(
        read_settings: Annotated[SettingsReader, Depends(get_settings_reader)]) -> SettingsReader:
    """The ONE settings read of a request (REQ-167 AC-4, step 3 review): FastAPI resolves this dependency once per
    request, so :func:`get_calc_settings` and :func:`get_market_context` share the one store read (the first caller
    reads, the other gets the same values), and one request can never mix two reads. A request that needs no settings
    (no live context, no calculation) reads nothing."""
    memo: list[Mapping[str, Decimal]] = []

    async def once() -> Mapping[str, Decimal]:
        if not memo:
            memo.append(await read_settings())
        return memo[0]

    return once


async def get_calc_settings(
        read_settings: Annotated[SettingsReader, Depends(get_request_settings_reader)]) -> Mapping[str, Decimal]:
    """REQ-167 AC-4: every setting in force NOW, read once per request, handed to the calculations that take their
    numbers as parameters (scenario columns, payoff steps, SD horizon, what-if span, quick picks). A store that cannot
    answer raises: the route answers the internal-error response, never a figure on a default."""
    return await read_settings()


async def get_market_context(
        read_settings: Annotated[SettingsReader, Depends(get_request_settings_reader)]) -> MarketContext | None:
    """The live context (W-065) when LIVE_MARKET is on and the owner has an active session, else None: the route
    answers "not connected". Tests, the replay mode and the scenario mode override this dependency.

    REQ-167 AC-1 / ADR-222 (1), (9): the risk-free rate is the ``pricing.risk_free_rate`` setting in force NOW, read on
    every request that gets a context, so an admin change applies to the next request with no restart. Technical
    decision (GC-SET core, 2026-10-31):
    - The live feed's own context (``live_market.current_context()``) is built with the registry default; this
      dependency returns ``dataclasses.replace(ctx, rate=<setting in force>)`` for the request, so every priced REST
      route (outcome, chain, indices, leg picker, planned entry, tracking, paper, adjustment) reads the stored rate.
      The paper monitor and the live sockets read ``feed.ctx`` directly and are wired separately (a later step).
    - A context injected through ``app.dependency_overrides[get_market_context]`` keeps its own rate: unit tests and
      the replay mode (``main.create_app``) pass test data. The scenario mode (a dev stand-in for live) does NOT:
      ``scenario_mode.overrides`` installs an async dependency that calls :func:`with_rate_in_force` on the scenario
      context, so it prices with the setting in force at each request like live (orchestrator decision, 2026-11-01).
    - No context: no read (the "not connected" answer never waits on the database).
    - The store cannot answer (``SettingsError``: a stored value the registry now refuses; or a database error): the
      exception propagates and the route answers the internal-error response. Never a price with the default (fail
      closed, no silent substitution, ADR-016..019 spirit)."""
    from ofo_app import live_market  # late: live_market imports MarketContext from this module
    ctx = live_market.current_context()
    if ctx is None:
        return None
    return await with_rate_in_force(ctx, read_settings)


# ---- request --------------------------------------------------------------------------------------------------------

class LegIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    instrument_id: InstrumentId = Field(examples=["NSE_FO:44624"])
    action: Literal["BUY", "SELL"]
    # the business cap is the limits.max_lots setting, checked by check_lots; le= is only the type sanity bound
    lots: int = Field(strict=True, gt=0, le=INT_ABS_MAX)  # true, 1.0 and "2" are a malformed request, never coerced
    planned_entry: str = Field(pattern=r"^\d+(\.\d{1,2})?$", examples=["104.65"],
                               description="the planned entry price, a decimal string (never a float)")
    captured_at: AwareDatetime = Field(description="when the planned entry was captured (ADR-068)")


#: the one request key a client may still send after ADR-168; it is dropped, never read
RETIRED_LEVEL_KEY = "ux_level"

#: REQ-119 AC-1: a builder-screen request's sequence id, echoed unchanged as ``seq`` in its reply (absent in the request
#: -> absent in the reply). Strict: a bool, a string or a float is a malformed request, never coerced.
RequestSeq = Annotated[int, Field(strict=True, ge=0, le=INTEGER_MAX,
                                  description="the request's sequence id; the reply echoes it unchanged as seq")]


@dataclasses.dataclass(frozen=True)
class Booked:
    """ADR-209: the booked P&L of the paper strategy a what-if request names (amount None, unreadable False: nothing to add)."""

    amount: Decimal | None = None
    unreadable: bool = False
    #: D-15: the paper book's open positions (instrument id -> (signed net quantity, average)); None with no paper id or an
    #: unreadable book. ``paper``: the request names a paper strategy at all.
    fills: Mapping[str, tuple[int, Decimal]] | None = None
    paper: bool = False
    #: D-15: the plan the SERVER stored for that paper strategy: instrument id -> (action, units, plan entry price); None
    #: when none is stored or it cannot be read. Never a client-sent figure.
    plan: Mapping[str, tuple[str, int, Decimal]] | None = None


BookedReader = Callable[[int], Awaitable[Decimal | None]]  # strategy id -> booked P&L; None: the book could not be read


async def read_booked(strategy_id: int) -> Decimal | None:
    """The strategy's booked P&L from the paper order book (the one engine's net_positions, the figure GET
    /paper/strategies/{id} returns). None for a strategy that is not this user's, has no orders, or a read that fails."""
    from ofo.tracking.orderbook import (
        net_positions,  # late: the DB-free outcome route imports nothing of tracking at load
    )

    from ofo_app import paper_book  # not paper_store: that one reaches order code (REQ-073 AC-6)
    from ofo_app.db import get_sessionmaker
    from ofo_app.routes.broker import current_user_ref
    try:
        async with get_sessionmaker()() as db:
            orders = await paper_book.load_owned(db, current_user_ref(), strategy_id)  # owner check in the query
    except Exception:  # noqa: BLE001 - any read failure is the one answer "could not be read", never a 0
        return None
    return net_positions([o.order.as_paper() for o in orders], {}).booked if orders else None


def get_booked_reader() -> BookedReader:
    return read_booked


FillsReader = Callable[[int], Awaitable[Mapping[str, tuple[int, Decimal]] | None]]


async def read_fills(strategy_id: int) -> Mapping[str, tuple[int, Decimal]] | None:
    """D-15: the paper book's OPEN positions by exchange identity ("NSE_FO:44624") with signed net quantity and average,
    from the same owner-checked read as the booked P&L. None: not this user's, no orders, or a read that fails."""
    from ofo.engine.orderbook import net_positions as engine_net

    from ofo_app import catalogue_store, paper_book
    from ofo_app.db import get_sessionmaker
    from ofo_app.routes.broker import current_user_ref
    try:
        async with get_sessionmaker()() as db:
            orders = await paper_book.load_owned(db, current_user_ref(), strategy_id)
            if not orders:
                return None
            view = engine_net([o.order.as_paper() for o in orders], {})
            open_ = [p for p in view.positions if p.net_quantity != 0]
            conn = await db.connection()
            found = await catalogue_store.load_contracts(conn, [int(p.instrument_id) for p in open_])
            out: dict[str, tuple[int, Decimal]] = {}
            for p in open_:
                c = found.get(int(p.instrument_id))
                if c is None or isinstance(c, Exception) or p.average is None:
                    return None
                key = c.listed.contract
                out[f"{key.exchange_segment}:{key.exchange_token}"] = (p.net_quantity, p.average)
            return out
    except Exception:  # noqa: BLE001 - any read failure is the one answer "could not be read"
        return None


def get_fills_reader() -> FillsReader:
    return read_fills


PlanReader = Callable[[int], Awaitable[Mapping[str, tuple[str, int, Decimal]] | None]]


def _book_holds_plan(orders: Iterable[Any], legs: list[dict[str, Any]]) -> bool:
    """D-15: True only when the paper book's orders are on exactly the plan's contracts, every order of a contract is on
    the plan's side (no leg was ever reduced, exited, moved or settled, so a definition saved again as the held subset
    cannot pass for the plan) and each contract's units add up to the plan's."""
    units: dict[int, int] = {}
    sides: dict[int, set[str]] = {}
    for o in orders:
        units[o.order.contract_id] = units.get(o.order.contract_id, 0) + o.order.quantity
        sides.setdefault(o.order.contract_id, set()).add(o.order.side)
    planned = {int(leg["contract_id"]): (str(leg["action"]), int(leg["quantity"])) for leg in legs}
    return units.keys() == planned.keys() and all(
        sides[c] == {side} and units[c] == quantity for c, (side, quantity) in planned.items())


async def read_plan(strategy_id: int) -> Mapping[str, tuple[str, int, Decimal]] | None:
    """D-15: the plan this paper strategy was saved with, by exchange identity: (action, units, plan entry price) per
    leg, from the owner-checked read of the stored definition. None: not this user's, nothing stored, a leg without a
    price, a paper book that no longer holds every plan leg as planned (``_book_holds_plan``), or a read that fails (no
    plan line is made up)."""
    from ofo_app import catalogue_store, paper_book
    from ofo_app.db import get_sessionmaker
    from ofo_app.routes.broker import current_user_ref
    try:
        async with get_sessionmaker()() as db:
            legs = await paper_book.load_plan_owned(db, current_user_ref(), strategy_id)
            if not legs or any("planned_entry" not in leg for leg in legs):
                return None
            if not _book_holds_plan(await paper_book.load_owned(db, current_user_ref(), strategy_id), legs):
                return None
            conn = await db.connection()
            found = await catalogue_store.load_contracts(conn, [int(leg["contract_id"]) for leg in legs])
            out: dict[str, tuple[str, int, Decimal]] = {}
            for leg in legs:
                c = found.get(int(leg["contract_id"]))
                if c is None or isinstance(c, Exception):
                    return None
                key = c.listed.contract
                ident = f"{key.exchange_segment}:{key.exchange_token}"
                if ident in out:  # one contract on two legs has no single plan price
                    return None
                out[ident] = (str(leg["action"]), int(leg["quantity"]), Decimal(str(leg["planned_entry"])))
            return out
    except Exception:  # noqa: BLE001 - any read failure is the one answer "no plan shown"
        return None


def get_plan_reader() -> PlanReader:
    return read_plan


async def get_booked(req: OutcomeRequest, reader: Annotated[BookedReader, Depends(get_booked_reader)],
                     fills_reader: Annotated[FillsReader, Depends(get_fills_reader)] = read_fills,
                     plan_reader: Annotated[PlanReader, Depends(get_plan_reader)] = read_plan) -> Booked:
    """ADR-209: nothing for a plan or the switch off; else the paper strategy's booked P&L or "could not be read".
    D-15: with a paper strategy id it also carries the book's open positions, whatever the switch (the basis label)."""
    if req.paper_strategy_id is None:
        return Booked()
    fills = await (fills_reader if callable(fills_reader) else read_fills)(req.paper_strategy_id)
    plan = await (plan_reader if callable(plan_reader) else read_plan)(req.paper_strategy_id)
    if not req.include_booked:
        return Booked(fills=fills, paper=True, plan=plan)
    amount = await reader(req.paper_strategy_id)
    return Booked(None, True, fills, True, plan) if amount is None else Booked(amount, False, fills, True, plan)


class OutcomeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _ignore_retired_level(cls, data):
        """ADR-168: there is one level. A client still sending the retired `level` key is not refused; the key is
        dropped here (the only key ever dropped), every other unknown key still fails."""
        if isinstance(data, dict) and RETIRED_LEVEL_KEY in data:
            return {k: v for k, v in data.items() if k != RETIRED_LEVEL_KEY}
        return data
    underlying: Underlying
    legs: list[LegIn] = Field(min_length=1, max_length=20)
    view: Literal["at_expiry", "estimated_now"] = "at_expiry"
    range_start: str | None = Field(default=None, pattern=POINTS_PATTERN, examples=["22800"],
                                    description="the first scenario level in index points; sent with range_end")
    range_end: str | None = Field(default=None, pattern=POINTS_PATTERN, examples=["23600"],
                                  description="the last scenario level in index points; sent with range_start")
    fallback: StrictBool = Field(
        default=False,
        description="true when this is the REST refresh of a screen whose own live socket dropped (ADR-077): the answer "
                    "is then the not-live state whoever else subscribes to the same contracts")
    seq: RequestSeq | None = None  # REQ-119 AC-1 (REST) / REQ-133 AC-2 (the live push): echoed unchanged
    both_views: StrictBool = Field(
        default=False,
        description="REQ-083 AC-1: true asks for both curves (At Expiry and Estimated Now) over the same levels in "
                    "`curves`, and the other view's totals in `scenario.other`; false keeps today's reply exactly")
    payoff_step: StrictInt | None = Field(
        default=None, examples=[50],
        description="REQ-137 AC-1: the payoff table's interval in index points, one of 10, 25, 50, 100; the reply then "
                    "carries `payoff_table` (also sent with both_views; absent: the strike step, NIFTY 50, SENSEX 100)")
    sd_bands: StrictBool = Field(
        default=False,
        description="REQ-083 AC-4 / REQ-137 AC-3: true adds `standard_deviation` (1 SD and 2 SD on a fixed 7-day "
                    "horizon, the days to expiry when fewer)")
    open_interest: StrictBool = Field(
        default=False,
        description="REQ-083 AC-5 / AC-6: true adds `open_interest`: each listed strike inside the reply's scenario "
                    "range with its call and put OI for the strategy's expiry (a calendar: the nearest) and the time "
                    "read, or the reason OI is not available; false keeps today's reply exactly. Today's OI change "
                    "is not offered (D-B18, Later)")
    target_level: str | None = Field(
        default=None, pattern=POINTS_PATTERN, examples=["23000"],
        description="REQ-084 AC-1: the what-if index level in points; the server clamps it to `target.limits` (spot "
                    "-10% .. +10%, snapped to the strike step). Analysis only: never saved, never feeds margin (AC-6)")
    target_at: AwareDatetime | None = Field(
        default=None,
        description="REQ-084 AC-2: the what-if date-time; the server clamps it between now and the strategy's first "
                    "expiry at 15:30 IST (`target.at_clamped`, `target.clamp`). Analysis only (AC-6)")
    paper_strategy_id: StrictInt | None = Field(
        default=None, ge=1, le=INTEGER_MAX,
        description="ADR-209: the paper strategy these legs are the net position of (Drafts Mode); the server reads its "
                    "booked P&L from the paper order book. Absent: a plan, nothing is added")
    include_booked: StrictBool = Field(
        default=True,
        description="ADR-209: the chart card's Add Booked P&L switch. true (default) adds the paper strategy's booked P&L "
                    "to the target P&L, the badge and the target curve; false shows the open legs only")

    @model_validator(mode="after")
    def _choice_is_allowed(self) -> OutcomeRequest:
        """REQ-034 AC-4: refuse a range off the allow-list (ofo.scenario.levels.resolve_range) before any
        computation; the error boundary answers 422 with the catalogue text and logs no value."""
        # the range and the payoff step are checked against the settings in force when the answer is computed
        # (:func:`checked_choice`), not here: the allowed values are settings (REQ-167 AC-4)
        return self

    def target_ask(self, booked: Booked | None = None) -> TargetAsk | None:
        """REQ-084 AC-4: the what-if inputs (None when neither was sent: today's reply exactly). ``booked`` is the paper
        strategy's booked P&L the route read (ADR-209); None: a plan, or the switch off."""
        if self.target_level is None and self.target_at is None:
            return None
        booked = booked or Booked()
        return TargetAsk(None if self.target_level is None else Decimal(self.target_level), self.target_at,
                         booked.amount, booked.unreadable)

    def table_step(self) -> Decimal | None:
        """REQ-137 AC-1: the payoff table's interval as index points (None: the underlying's strike step)."""
        return None if self.payoff_step is None else Decimal(self.payoff_step)

    def scenario_choice(self, settings: Mapping[str, Decimal]) -> tuple[ScenarioConfig, RangeOverride | None]:
        """The ONE config (Admin step and anchor) and the range override this request asks for (None: the computed
        default range). The same pair is checked here and handed to build_outcome."""
        base = self.scenario_base(settings)
        return base, self.range_override(base)

    def scenario_base(self, settings: Mapping[str, Decimal]) -> ScenarioConfig:
        """The index's config from the settings in force. A stored combination the config refuses (step not a multiple
        of the anchor) is a server fault, never the user's: it raises ValueError and is NOT turned into a 422."""
        return ScenarioSettings.from_values(settings).for_index(self.underlying)

    def range_override(self, base: ScenarioConfig) -> RangeOverride | None:
        pick = [None if v is None else Decimal(v) for v in (self.range_start, self.range_end)]
        return resolve_range(base, *pick)


async def stored_legs_for(req: OutcomeRequest, ctx: MarketContext | None,
                          lookup: ContractLookup) -> Mapping[str, ListedContract] | None:
    """The stored catalogue entries for the legs, read ONLY when there is no provider (the no-provider answer, #249).
    The ONE helper behind both delivery paths (REST and the live socket, #259), so a field filled on one is filled on the
    other. The read is bounded by CATALOGUE_READ_TIMEOUT_SECONDS; a timeout gives no names (unnamed legs), never a hang."""
    if ctx is not None:
        return None
    try:
        return await asyncio.wait_for(lookup([leg.instrument_id for leg in req.legs]), CATALOGUE_READ_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        log.warning("no-provider leg names: the catalogue read timed out after %ss", CATALOGUE_READ_TIMEOUT_SECONDS)
        return {}


async def get_stored_legs(req: OutcomeRequest, ctx: MarketContext | None = Depends(get_market_context),
                          lookup: ContractLookup = Depends(get_contract_lookup)) -> Mapping[str, ListedContract] | None:
    return await stored_legs_for(req, ctx, lookup)


# ---- response (typed, W-066): text is catalogue text, numbers are Money strings, codes are closed ----------------------
#: Closed codes: Literals of the domain enums' values (W-069 door: an Enum is not a closed leaf). A test pins each to its
#: enum (tests_app/test_outcome_split_loss.py), so a new enum member cannot drift away from the response.
CellKindCode = Literal["money", "points", "percent", "greek", "iv", "quantity", "text"]
ViewCode = Literal["at_expiry", "estimated_now"]
HealthCode = Literal["available", "stale", "delayed", "unhealthy", "unavailable"]
#: A scenario column's marker as a closed code (the column's own label already reads "CURRENT 23,047" / "0-P&L 22,909");
#: an unknown marker is a KeyError, answered by the error boundary, never passed through.
MARKER_CODES = {"CURRENT": "CURRENT", "0-P&L": "ZERO_PNL"}


class CellOut(ApiModel):
    value: Union[Money, CatalogueText] | None
    display: CatalogueText
    kind: CellKindCode
    reason: CatalogueText | None
    side: Literal["Cr", "Dr"] | None
    per_unit: Money | None
    per_unit_display: CatalogueText | None
    vendor: Money | None


class ColumnOut(ApiModel):
    id: Identifier
    label: CatalogueText
    kind: CellKindCode
    is_scenario_level: bool
    markers: list[Literal["CURRENT", "ZERO_PNL"]]
    visible: bool


class RowOut(ApiModel):
    row_id: Identifier
    cells: dict[Identifier, CellOut]


class TableOut(ApiModel):
    underlying: Underlying
    spot_level: Money | None
    spot_at: datetime.datetime | None
    output_label: CatalogueText | None
    scenario_heading: list[CatalogueText]  # AC-7: [left, right]
    columns: list[ColumnOut]
    rows: list[RowOut]


class LevelOut(ApiModel):
    level: Money
    current: bool
    zero_pnl: bool


class ScenarioOtherOut(ApiModel):
    """REQ-083 AC-1 (both views asked for): the other view's totals on the scenario table's own levels."""
    view: ViewCode
    label: CatalogueText
    kind: Literal["exact", "estimate"]
    available: bool
    unavailable_reason: CatalogueText | None
    output_label: CatalogueText | None
    totals: list[Money] | None



class ScenarioOut(ApiModel):
    view: ViewCode
    label: CatalogueText
    kind: Literal["exact", "estimate"]
    available: bool
    unavailable_reason: CatalogueText | None
    output_label: CatalogueText | None
    levels: list[LevelOut]
    totals: list[Money] | None
    step: Money
    start: Money
    end: Money
    customised: bool  # true when the user's range was used, false for the computed default range
    other: ScenarioOtherOut | None = None  # both_views only (absent otherwise)


class PointOut(ApiModel):
    level: Money
    pnl: Money
    display: CatalogueText  # GC-BM F-8: the point's rupee text, in the table cells' format (e.g. "₹6,366.75")


class PayoffOut(ApiModel):
    view: ViewCode
    points: list[PointOut]


class CurveOut(ApiModel):
    """REQ-083 AC-1/AC-3: one view's curve over the shared levels; unavailable -> no points and the reason."""
    view: ViewCode
    label: CatalogueText
    kind: Literal["exact", "estimate"]
    available: bool
    unavailable_reason: CatalogueText | None
    output_label: CatalogueText | None
    points: list[PointOut]


class CurvesOut(ApiModel):
    """REQ-083 AC-1: both curves of one answer, on the same levels (``both_views``)."""
    at_expiry: CurveOut
    estimated_now: CurveOut


class PayoffCellOut(ApiModel):
    pnl: Money
    display: CatalogueText


class PayoffRowOut(ApiModel):
    level: Money
    level_display: CatalogueText
    nearest_spot: bool
    move_pct: Money | None  # D-B26 / REQ-137 AC-2: (level - spot) x 100 / spot; None without a live index price
    move_pct_display: CatalogueText | None  # "+2.1%" (signed, one decimal; a true zero "0.0%"), from the server
    estimated_now: PayoffCellOut | None  # None: that view is unavailable (its column carries the reason)
    at_expiry: PayoffCellOut | None


class PayoffColumnOut(ApiModel):
    view: ViewCode
    label: CatalogueText
    kind: Literal["exact", "estimate"]
    available: bool
    unavailable_reason: CatalogueText | None


class PayoffTableOut(ApiModel):
    step: Money
    available: bool
    unavailable_reason: CatalogueText | None
    columns: list[PayoffColumnOut]
    rows: list[PayoffRowOut]


class SdRowOut(ApiModel):
    sd: Literal[1, 2]
    label: CatalogueText
    move: Money
    percent: Money
    lower: Money
    upper: Money
    move_display: CatalogueText
    lower_display: CatalogueText
    upper_display: CatalogueText


class SdBandOut(ApiModel):
    sd: Literal[-2, -1, 1, 2]
    label: CatalogueText
    level: Money
    display: CatalogueText


class StandardDeviationOut(ApiModel):
    available: bool
    reason: CatalogueText | None
    horizon_days: int | None
    iv: Money | None
    spot: Money | None
    rows: list[SdRowOut]
    bands: list[SdBandOut]


class NetPremiumOut(ApiModel):
    """REQ-081 AC-1: the net premium at the planned entries. ``amount`` / ``side`` are null (with a ``reason``) when a
    leg has no planned price or a leg is a future; ``side`` is null for exactly zero; ``per_unit`` is null when the
    legs' quantities differ."""
    amount: Money | None
    amount_display: CatalogueText | None = None  # REQ-152: whole rupees, Indian grouping, no sign ("5,707"); null = absent
    side: Literal["get", "pay"] | None
    per_unit: Money | None
    per_unit_display: CatalogueText | None = None  # GC-UI D-PX (REQ-152 AC-2): "1.50", two decimals; null = absent
    text: CatalogueText | None
    reason: CatalogueText | None


class FundsShareOut(ApiModel):
    """REQ-081 AC-9/AC-10 (ADR-207 (8)): max profit / max loss as a percent, one decimal, of the margin needed the Funds &
    Margins block shows. The whole block is null (never estimated, never of available funds) unless the margin read is
    CHECKED with a positive margin needed; a side that is Unlimited has null percent/text."""
    margin_needed: Money
    read_at: datetime.datetime
    max_profit_percent: Money | None
    max_loss_percent: Money | None
    max_profit_text: CatalogueText | None
    max_loss_text: CatalogueText | None


class ChargesBreakdownOut(ApiModel):
    """ADR-167 (2): the round trip by component, from the engine (Decimal strings); null on the outcome if unpriced."""
    brokerage: Money
    stt: Money
    exchange_transaction: Money
    gst: Money
    stamp: Money
    sebi: Money
    total: Money
    rates_read_on: datetime.date
    label: CatalogueText
    exercise_stt_rate: Money | None = None  # ADR-167 (4): only with a bought option; rate and condition, no amount
    exercise_stt_note: CatalogueText | None = None


class SummaryOut(ApiModel):
    what_can_i_lose: CatalogueText
    what_can_i_make: CatalogueText
    where_do_i_start_losing: CatalogueText
    max_profit: Money | None
    max_loss: Money | None
    # REQ-152 AC-1/AC-3/AC-4: the server's whole-rupee text (half-up, Indian grouping, "+" profit, U+2212 loss); null =
    # absent/unlimited (the reason or the unlimited flag is beside it); the exact value stays in the field above
    max_profit_display: CatalogueText | None = None
    max_loss_display: CatalogueText | None = None
    max_profit_note_text: CatalogueText | None = None  # #713 (ADR-346 proposed): why Max Profit is not above zero
    breakevens_display: list[CatalogueText] = []  # REQ-153 AC-1: "22,688 (−0.1%)", same order as ``breakevens``
    max_profit_unlimited: bool
    max_loss_unlimited: bool
    max_profit_at_zero: bool = False  # #692 item 1: max_profit is the value with the index at 0 only
    worst_result_text: CatalogueText | None = None  # ADR-341: "+702.29", only on a placed trade's worst result above zero
    no_cover_text: CatalogueText | None = None  # ADR-364 (5): units with no cover
    breakevens: list[Money]
    lower_be: Money | None
    upper_be: Money | None
    risk_boundaries: list[Money]
    charges: Money | None = None  # W-075: the round-trip charges inside max_profit / max_loss
    charges_unavailable: bool = False
    # REQ-135 AC-4: present for a strategy of one futures leg (and the reason for any unlimited side); else null
    reward_risk: Money | None = None
    reward_risk_reason: CatalogueText | None = None
    time_value: Money | None = None
    time_value_display: CatalogueText | None = None
    intrinsic_value: Money | None = None
    intrinsic_value_display: CatalogueText | None = None
    # REQ-081 (W-154): null = absent; the reason text says why (never "0.00" for an absent figure)
    risk_reward: Money | None = None
    value_label: CatalogueText | None = None
    value_reason: CatalogueText | None = None
    net_premium: NetPremiumOut | None = None
    funds_share: FundsShareOut | None = None
    # GC-ICLIVE-B D-15/D-17: the prices the Get / time value use, and a paper trade's plan credit as one line
    price_basis_text: CatalogueText | None = None
    time_value_basis_text: CatalogueText | None = None  # D-17 (ADR-322 point 2): "at live prices, as of HH:MM:SS"
    plan_line: CatalogueText | None = None


class MarginOut(ApiModel):
    """ADR-099: Zerodha's margin for the planned orders. The figures are present only in the CHECKED state."""
    state: Literal["NOT_AVAILABLE_YET", "CHECKED", "UNREADABLE", "NO_BASKET"]
    reason: CatalogueText
    needed: Money | None = None  # OUR figure: Zerodha's basket figure + the ADR-094 top-up, to the paisa
    broker_needed: Money | None = None  # Zerodha's own final.total (0 for a closing basket); only when CHECKED
    available: Money | None = None  # Zerodha's available funds, to the paisa
    # REQ-152 AC-1: whole rupees, Indian grouping, unsigned; null whenever the matching figure is null
    needed_display: CatalogueText | None = None
    broker_needed_display: CatalogueText | None = None
    available_display: CatalogueText | None = None
    checked_at: datetime.datetime | None = None  # when Zerodha was read (ADR-088)
    shortfall: bool = False  # available < needed, compared as Decimal on the server (the browser never compares money)
    shortfall_reason: CatalogueText | None = None  # REQ-055 AC-4: only when CHECKED and short, with the ways forward


class LegOut(ApiModel):
    instrument_id: InstrumentId
    symbol: Identifier | None
    action: Literal["BUY", "SELL"]
    instrument: Literal["CE", "PE", "FUT"] | None
    strike: Money | None
    expiry: datetime.date | None
    days_to_expiry: int | None = None  # REQ-135 AC-2: days left from the answer's IST date (0 on expiry day)
    lots: int
    lot_size: int | None
    quantity: int | None
    planned_entry: Money | None  # None only for a leg saved without a price (ADR-085)
    planned_entry_display: CatalogueText | None = None  # GC-UI D-PX (REQ-152 AC-2): two-decimal text, null = absent
    captured_at: datetime.datetime
    ltp: Money | None
    ltp_display: CatalogueText | None = None  # GC-UI D-PX: "99.80" for an ltp of 99.8
    iv: Money | None
    health: HealthCode | None
    label: CatalogueText | None


class LegQuoteOut(ApiModel):
    """REQ-035 AC-5 / ADR-168 (5): Bid/Ask for everyone, in the leg quotes. Taken from the same snapshot as the table (one read)."""
    instrument_id: InstrumentId
    symbol: Identifier | None
    bid: Money | None
    ask: Money | None
    bid_display: CatalogueText | None = None  # GC-UI D-PX: two-decimal text
    ask_display: CatalogueText | None = None
    health: HealthCode | None
    quote_at: datetime.datetime | None = None  # GC-ICLIVE-B D-18: when THIS leg's quote was made (its own time)


class OiRowOut(ApiModel):
    """One strike's bars: a side with no usable OI is null with a dash, never 0; a real 0 is 0 / "0"."""
    strike: Money
    call_oi: int | None
    call_oi_display: CatalogueText
    put_oi: int | None
    put_oi_display: CatalogueText


class OpenInterestOut(ApiModel):
    """REQ-083 AC-5 / AC-6 (``open_interest``): the OI bars for ``expiry`` over the scenario range, or ONE reason."""
    available: bool
    unavailable_reason: CatalogueText | None  # "OI not available for this expiry: ..." (AC-6); None when available
    expiry: datetime.date | None
    expiry_note: CatalogueText | None  # a calendar: which expiry the bars are for (the nearest); None otherwise
    read_at: datetime.datetime | None  # the oldest time among the quotes used
    read_at_display: CatalogueText | None  # "OI data at 09:20 IST"
    contracts: int  # the contracts the bars read (two per listed strike in range)
    rows: list[OiRowOut]


class TargetLimitsOut(ApiModel):
    min: Money
    max: Money
    step: Money
    at_min: datetime.datetime | None  # the date range: now ..
    at_max: datetime.datetime | None  # .. the first expiry's 15:30 IST (null: no estimate, see ``at_refused_reason``)


class TargetPnlOut(ApiModel):
    value: Money
    display: CatalogueText


class GreeksOut(ApiModel):
    delta: Money
    gamma: Money
    theta: Money
    vega: Money


class TargetGreeksOut(ApiModel):
    """Position Greeks at the target, one row per leg in leg order (null: that leg has no time left) and the total
    (null unless every leg has a value; ``unavailable`` names why)."""
    legs: list[GreeksOut | None]
    total: GreeksOut | None
    unavailable: Literal["no_time_left"] | None
    unavailable_text: CatalogueText | None  # REQ-084 AC-2: "No Greeks at expiry: the options have no time left."
    basis_text: CatalogueText  # u507: "Per position, 65 units" ("Per position": legs differ)
    total_display: dict[Identifier, CatalogueText] | None = None  # u507: total as text: 2 places, gamma 4
    decay_left_today_text: CatalogueText | None = None  # D-12: expiry day "Decay left today: Rs X"
    dividend_yields: dict[Identifier, Money] = {}  # expiry date -> the q the engine priced it with (checker input, not shown)


class TargetBadgeOut(ApiModel):
    """GC-TP R-19a (REQ-144 AC-1..AC-4): the Projected profit / loss badge. ``state`` profit (above 0), loss (below 0),
    zero (exactly 0) or unavailable (``reason`` says why). The amount is the absolute value in ``amount_display``; the
    signed exact figure is ``amount``. The percent is of margin needed (REQ-081 AC-9); absent with ``percent_reason``."""
    state: Literal["profit", "loss", "zero", "unavailable"]
    label: CatalogueText
    reason: CatalogueText | None = None
    amount: Money | None = None
    amount_display: CatalogueText | None = None
    percent: Money | None = None
    percent_text: CatalogueText | None = None
    percent_reason: CatalogueText | None = None
    output_label: CatalogueText | None = None


class TargetOut(ApiModel):
    """REQ-084 AC-1/AC-2/AC-4/AC-7 (``target_level`` / ``target_at``): the clamped inputs and every engine figure at
    the target. ``kind`` "estimate" (the pricing model, ``model``) or "exact" (At Expiry only: no IV or no live data,
    the time refused with ``at_refused_reason``). With no target asked the block is ``limits`` alone (and
    ``at_refused_reason`` when the date range cannot be offered): every other key is absent, nothing is computed."""
    limits: TargetLimitsOut
    level: Money | None = None
    level_clamped: bool = False
    level_clamp_text: CatalogueText | None = None  # REQ-084 AC-2: "Target moved to the nearest allowed value: <level>."
    at: datetime.datetime | None = None
    at_clamped: bool = False
    clamp: Literal["before_now", "after_first_expiry"] | None = None
    at_clamp_text: CatalogueText | None = None  # REQ-084 AC-2: "Target moved to the nearest allowed value: <IST date-time>."
    at_refused_reason: CatalogueText | None = None
    kind: Literal["estimate", "exact"] | None = None
    model: CatalogueText | None = None
    output_label: CatalogueText | None = None
    pnl: TargetPnlOut | None = None
    breakevens: list[Money] | None = None
    breakevens_display: list[CatalogueText] | None = None  # GC-TPD R-33: "22,578 (+0.1%)", same order as ``breakevens``
    breakevens_reason: CatalogueText | None = None
    stale_text: CatalogueText | None = None  # ADR-210 (7): the sentence for these figures if they go stale
    curve: CurveOut | None = None
    greeks: TargetGreeksOut | None = None
    #: R-19a (Sensibull 020): the level's move from the live spot ("+6.1%"), absent with its reason when no spot is known
    move_pct: Money | None = None
    move_pct_display: CatalogueText | None = None
    move_pct_reason: CatalogueText | None = None
    #: R-19a: whole IST calendar days from the target date to the first expiry ("4D to expiry"), 0 on expiry day
    days_to_expiry: int | None = None
    days_to_expiry_display: CatalogueText | None = None
    badge: TargetBadgeOut | None = None  # REQ-144 AC-1..AC-4
    #: GC-TP R-18 (ADR-209): present only when a paper strategy's booked P&L is in ``pnl``, ``badge`` and ``curve``
    booked: Money | None = None
    booked_display: CatalogueText | None = None  # "+962.00"
    includes_booked_text: CatalogueText | None = None  # "includes +Rs 962.00 booked"
    booked_unreadable_text: CatalogueText | None = None  # the book could not be read: open legs only


class OutcomeResponse(ApiModel):
    state: Literal["COMPUTED", "FROM_ENTRIES", "NOT_CONNECTED", "REFUSED"]
    underlying: Underlying
    status_label: CatalogueText | None
    reason: CatalogueText | None
    output_label: CatalogueText | None
    valuation: datetime.datetime | None
    #: ADR-088: when the server produced THIS answer (aware, UTC) in every state; the page shows it as "Checked at"
    answered_at: datetime.datetime
    #: REQ-114 AC-7 / ADR-177: the market is closed at ``answered_at`` (the page shows the one market-closed banner)
    market_closed: bool
    #: when the feed's last price frame arrived (None: none yet); the market-closed and reconnecting texts show it
    last_price_at: datetime.datetime | None
    #: ADR-330 (36) (LR-Q18): after the close, a trade with legs frozen at the close AND legs first priced later: the
    #: banner's whole sentence (the browser prints it as sent); None otherwise (the one-time banner is unchanged)
    closed_prices_text: CatalogueText | None = None
    spot_level: Money | None
    spot_at: datetime.datetime | None
    legs: list[LegOut]
    margin: MarginOut
    table: TableOut | None
    scenario: ScenarioOut | None
    payoff: PayoffOut | None
    summary: SummaryOut | None
    #: present whenever a snapshot was read and the answer is live (absent, not empty, when not connected or not live)
    leg_quotes: list[LegQuoteOut] | None = None
    #: D-18: the oldest of the leg quotes' own times, picked here so the screen does no date arithmetic; None when any leg
    #: quote has no time (the screen says "time not given") or there are no leg quotes
    oldest_quote_at: datetime.datetime | None = None
    #: GC-LIVE: the dividend yield q each option expiry was priced with (expiry date -> q); a read-only echo for the checker
    dividend_yields: dict[Identifier, Money] | None = None
    #: FROM_ENTRIES only (REQ-077 AC-9): where the level grid is centred when there is no live index price, and why
    centre_label: CatalogueText | None = None
    charges_breakdown: ChargesBreakdownOut | None = None  # REQ-081 AC-2 / ADR-167 (2)
    #: GC-UI step 4 (REQ-083 AC-1): both curves on the same levels, keyed by view; absent unless ``both_views``
    curves: CurvesOut | None = None
    payoff_table: PayoffTableOut | None = None  # REQ-137 AC-1: absent unless payoff_step or both_views
    standard_deviation: StandardDeviationOut | None = None  # REQ-083 AC-4 / REQ-137 AC-3: absent unless sd_bands
    #: D-11 (ADR-209): present only when the Add Booked P&L switch is ON for a paper strategy with booked P&L: the curves
    #: (payoff line, At Expiry, Estimated Now) include it, and this is the sentence saying so ("includes +Rs 962.00 booked")
    curve_includes_booked_text: CatalogueText | None = None
    #: #957 (ADR-209): the switch is ON but the paper book could not be read: the curves are the open legs only
    curve_booked_unreadable_text: CatalogueText | None = None
    open_interest: OpenInterestOut | None = None  # REQ-083 AC-5 / AC-6: absent unless open_interest
    target: TargetOut | None = None  # REQ-084 AC-1/AC-4: limits alone unless target_level or target_at
    #: D-37: present only when this reply's prices are not live: the sentence beside a "-" Target / Date readout
    target_not_live_text: CatalogueText | None = None
    #: REQ-119 AC-1 / REQ-133 AC-2: the request's (or the socket follow message's) ``seq``, unchanged; absent when none
    seq: int | None = None
    #: ADR-300: present only for a computed answer with a sold option leg. ``breaks`` / ``within`` / ``cannot_tell``;
    #: the line is the server's own sentence (null when within the guide). Absent otherwise: the guide speaks of shorts.
    entry_guide_state: Literal["breaks", "within", "cannot_tell"] | None = None
    entry_guide_line: CatalogueText | None = None


def entry_guide_fields(out: Outcome, ctx: MarketContext | None) -> dict:
    """ADR-300: the entry-guide state and line of a computed answer (``ofo.adjustment.entry_guide``, the one function),
    from the sold legs' delta this answer's model holds and the default rule set of the legs' shape. A shape that cannot
    be read (no listing, no spot) is an unknown shape: no line."""
    if out.state is not OutcomeState.COMPUTED or not out.sold_deltas:
        return {}
    stype = None
    try:
        if ctx is not None and out.spot_level is not None:
            legs = tuple(Leg(x.action, x.instrument, x.strike, x.expiry, x.quantity, x.planned_entry, exact_entry=True)
                         for x in out.legs)
            gap = strike_gap_of(ctx.provider.instrument_master(), out.underlying, {x.expiry for x in out.legs})
            stype = type_of(legs, out.spot_level, gap, counts=[x.lots for x in out.legs])
    except (AttributeError, ArithmeticError, TypeError, ValueError):
        stype = None  # the shape could not be read: the line says it could not check
    found = entry_guide_for(out.sold_deltas, stype)
    if found is None:  # a shape the guide does not suit, or an unknown one: no line, no state
        return {}
    return {"entry_guide_state": found.state, "entry_guide_line": found.line}


def _oldest_quote_at(rows: list[dict]) -> datetime.datetime | None:
    """D-18: the oldest leg quote time; None when a leg quote has no time (no other leg's time stands in for it)."""
    times = [r["quote_at"] for r in rows]
    return None if not times or any(t is None for t in times) else min(times)


def _time_value_as_of(rows: list[dict], spot: NormalizedQuote | None) -> datetime.datetime | None:
    """D-17: the time value is the leg prices minus intrinsic AT THE SPOT, so its time is the oldest of the leg quote
    times and the spot's price time; None when any of them is missing (no other time stands in for it)."""
    times = [*(r["quote_at"] for r in rows), None if spot is None else spot.price_at]
    return None if not rows or any(t is None for t in times) else min(times)


def _with_time_value_basis(summary: dict | None, as_of: datetime.datetime | None, closed: bool = False) -> dict | None:
    """D-17 (ADR-322 point 2): the sentence names the time the figure's prices are from (no clock is read here). On a
    closed market the figure is on last-close prices, so it says that, not "live". No time value, no sentence."""
    if summary is None or summary.get("time_value") is None:
        return summary
    if closed:
        text = (render_explanation("money_time_value_closed", time=as_of) if as_of is not None
                else render_explanation("money_time_value_closed_untimed"))
    else:
        text = (render_explanation("money_time_value_live", time=as_of) if as_of is not None
                else render_explanation("money_time_value_live_untimed"))
    return {**summary, "time_value_basis_text": text}


def _leg_quotes(snapshot, definition: StrategyDefinition, symbols: dict[str, str | None]) -> list[dict]:
    rows = []
    for leg in definition.legs:
        lm = snapshot.legs.get(leg.instrument_id)
        q = None if lm is None else lm.quote
        rows.append({"instrument_id": leg.instrument_id,
                     "symbol": symbols.get(leg.instrument_id),
                     "bid": None if q is None or q.bid is None else f"{q.bid:f}",
                     "ask": None if q is None or q.ask is None else f"{q.ask:f}",
                     "bid_display": None if q is None else price_text(q.bid),
                     "ask_display": None if q is None else price_text(q.ask),
                     "health": None if q is None else q.health.value,
                     "quote_at": None if q is None else q.price_at})
    return rows


def _definition(req: OutcomeRequest) -> StrategyDefinition:
    """The domain definition. Every value was validated by the request model (decimal pattern, aware datetime); a
    request the model refuses is answered by the error boundary (ofo_app.errors), never by a message built here."""
    legs = [PlannedLeg(leg.instrument_id, Action(leg.action), leg.lots, Decimal(leg.planned_entry), leg.captured_at)
            for leg in req.legs]
    return StrategyDefinition(req.underlying, tuple(legs))


def get_streaming() -> Callable[[str], bool] | None:
    """Issue #206: in the running app with live market data, "is this instrument streaming?" = it has a subscriber on
    the ONE shared fan-out (only a strategy socket subscribes). None when there is no live feed (not connected, the test
    replay, a test's own context): then every input the provider holds is used as it is."""
    from ofo_app import live_market  # late: live_market imports MarketContext from this module
    feed = live_market.current_feed()
    if feed is None:
        return None
    return lambda instrument_id: feed.fanout.subscriber_count(instrument_id) > 0


def same_feed(ctx: MarketContext, feed_ctx: MarketContext | None) -> bool:
    """True when ``ctx`` is ``feed_ctx`` or the per-request copy ``get_market_context`` made of it with only the rate
    replaced (GC-SET: the stored risk-free rate); an identity test alone would treat every live request as "another
    context" and skip issue #206's streaming rule."""
    if feed_ctx is None:
        return False
    return ctx is feed_ctx or (ctx.provider is feed_ctx.provider and ctx.clock is feed_ctx.clock
                               and ctx.feed_owner == feed_ctx.feed_owner)


def inputs_streaming(ctx: MarketContext, streaming: Callable[[str], bool] | None, ids: Iterable[str]) -> bool:
    """Issue #206's rule for any REST read of live inputs: True when every id is held by a socket on the shared feed.
    No predicate (no live feed: a test's own context) or a predicate of another context: the provider's quotes are used
    as they are. The chain read (ofo_app.routes.chain) uses it too."""
    if streaming is None:
        return True
    owner = getattr(streaming, "ctx", None)  # the replay's predicate names its own context (ofo_app.replay_mode)
    if not same_feed(ctx, owner if owner is not None else live_context()):
        return True
    return all(streaming(i) for i in ids)


def _not_streaming(req: OutcomeRequest, ctx: MarketContext, streaming: Callable[[str], bool] | None) -> bool:
    index_id = getattr(ctx.provider, "index_id", lambda _u: None)(req.underlying)
    ids = [leg.instrument_id for leg in req.legs] + ([index_id] if index_id else [])
    return not inputs_streaming(ctx, streaming, ids)


def _live_market():
    """The live market module, imported late: it imports MarketContext from this module."""
    from ofo_app import live_market
    return live_market


def live_context() -> MarketContext | None:
    return _live_market().current_context()


def check_lots(lots: Iterable[int], settings: Mapping[str, Decimal]) -> None:
    """REQ-167 AC-5: the one check every lots-accepting route passes. A leg above the ``limits.max_lots`` setting in
    force (read for THIS request) is a 422 with the reason; the schema's own bound is only a type sanity limit."""
    top = calc.max_lots(settings)
    for n in lots:
        if n > top:
            raise StrategyRefused("leg_lots_above_limit", message=render("leg_lots_above_limit", lots=n, max_lots=top))


def checked_choice(req: OutcomeRequest, settings: Mapping[str, Decimal]) -> tuple[ScenarioConfig, RangeOverride | None]:
    """The range and the payoff step this request asks for, checked against the settings in force (REQ-034 AC-4,
    REQ-137 AC-1): a value off the allow-list is the same 422 the request validator gave. Also the lots cap."""
    check_lots((leg.lots for leg in req.legs), settings)  # limits.max_lots, before any answer state
    base = req.scenario_base(settings)  # outside the try: a bad stored combination is an internal error, not a 422
    try:
        if req.payoff_step is not None and Decimal(req.payoff_step) not in calc.payoff_steps(settings):
            raise ValueError("payoff_step")  # off the allow-list: the same 422 as a range the override refuses
        return base, req.range_override(base)
    except ValueError:
        refuse_request(("body",), "value_error")  # the ValueError's text is never shown (the 422 shows no msg)


def _at_exact_fills(definition: StrategyDefinition, booked: Booked | None) -> StrategyDefinition:
    """A leg at the paper book's average as SHOWN (rounded to the paisa) is priced at the exact average the book itself
    computes with, so the open legs' figures are those of the real fills. A leg the book does not hold on that side at
    that shown price keeps the price sent."""
    if booked is None or not booked.fills:
        return definition

    def one(leg: PlannedLeg) -> PlannedLeg:
        net, average = booked.fills.get(leg.instrument_id, (0, None))
        same = net != 0 and (net > 0) == (leg.action is Action.BUY) and shown_price(average) == leg.planned_entry
        return dataclasses.replace(leg, exact_entry=average) if same and average != leg.planned_entry else leg

    return dataclasses.replace(definition, legs=tuple(one(x) for x in definition.legs))


def _is_fill(leg: Any, fills: Mapping[str, tuple[int, Decimal]]) -> bool:
    """D-15: a leg is a paper fill only when the paper book holds that contract OPEN on the same side, for the same
    quantity, at exactly this entry price (the book's average as the paper reply SHOWS it, rounded half up to the paisa). The client's say-so is never read."""
    held = fills.get(leg.instrument_id)
    if held is None or leg.quantity is None or leg.planned_entry is None:
        return False
    net, average = held
    side_ok = (net > 0) == (leg.action is Action.BUY)
    return side_ok and abs(net) == leg.quantity and shown_price(average) == leg.planned_entry


def _is_whole_book(legs: Any, booked: Booked) -> bool:
    """ADR-341, ADR-354: the legs shown are exactly the paper book's open positions: the same contracts, each
    once, with the same signed quantity (a repeated leg never stands in for one not shown). False when the switch asked
    for the booked P&L and it could not be read: the open legs' profit is then not known to be the trade's."""
    if booked.fills is None or booked.unreadable:
        return False
    shown = sorted((x.instrument_id, x.quantity if x.action is Action.BUY else -x.quantity) for x in legs)
    return shown == sorted((i, net) for i, (net, _) in booked.fills.items())


def _is_running(booked: Booked | None) -> bool:
    """I-202: the strategy has open paper orders (a paper id and a readable book with an open position): not a draft."""
    return booked is not None and booked.paper and bool(booked.fills)


def _with_price_basis(out: Outcome, booked: Booked | None) -> Outcome:
    """GC-ICLIVE-B D-15: the summary names the prices its Get uses, DERIVED from the paper book (no client claim): plan
    prices with no paper strategy; paper fill prices when every leg matches the book's open position; else which legs
    are not fills. A paper trade whose legs are all fills also carries the plan's credit as one line (ADR-321 (8)), only
    while every plan leg is still held (``_plan_line_of``)."""
    if out.summary is None:
        return out
    held = out.legs
    line, text = None, money_module.basis_text(money_module.PLAN)
    if booked is not None and booked.paper:
        if booked.fills is None:
            text = money_module.basis_text(money_module.UNREAD)
        else:
            fills = sum(1 for x in held if _is_fill(x, booked.fills))
            text = money_module.basis_text(money_module.PAPER_FILLS, fills=fills, total=len(held))
            if fills == len(held):
                line = _plan_line_of(held, booked)
                if _is_whole_book(held, booked):
                    out = with_placed_worst(out)
    summary = dataclasses.replace(out.summary, price_basis_text=text, plan_line=line)
    return dataclasses.replace(out, summary=summary)


def _unread_booked(booked: Booked | None, out: Outcome) -> dict[str, Any]:
    """#957: the switch is ON and the paper book could not be read: the drawn curves are the open legs only, said so."""
    if booked is None or not booked.unreadable or out.summary is None:
        return {}
    return {"curve_booked_unreadable_text": render_explanation("target_booked_unreadable")}


def _plan_line_of(held: Any, booked: Booked) -> Any:
    """The plan's credit of a paper trade, from the plan the SERVER stored (never a client figure). Fails closed: a line
    only when the plan, the book's open positions and the priced legs name exactly the same contracts, each on the
    plan's side for the plan's units. Anything else (no plan, an exited, moved, added or left-out leg, other units) is
    no line: the plan is never priced on a subset. ``booked.plan`` is already None once the book has reduced a leg."""
    plan = booked.plan
    ids = [x.instrument_id for x in held]
    if not plan or set(plan) != set(booked.fills or ()) or len(ids) != len(plan) or set(ids) != set(plan):
        return None
    if any(plan[x.instrument_id][:2] != (x.action.value, x.quantity) for x in held):
        return None
    engine_legs = [Leg(x.action, x.instrument, x.strike, x.expiry, x.quantity, x.planned_entry) for x in held]
    return money_module.plan_line(engine_legs, {i: p[2] for i, p in plan.items()}, ids)


def outcome_response(req: OutcomeRequest, ctx: MarketContext | None,  # noqa: PLR0913 - one shared computation; rates is the sixth input
                     streaming: Callable[[str], bool] | None = None, *, now: AnswerClock = server_now,
                     stored: Mapping[str, ListedContract] | None = None,
                     rates: ChargeRates | None = None, margin: Margin | None = None,
                     seq: int | None = None, booked: Booked | None = None,
                     settings: Mapping[str, Decimal]) -> OutcomeResponse:
    """The one computation behind the REST route and the live push (W-065): both send exactly this. ``streaming``
    (REST only, issue #206): when the live market's inputs for this strategy are not all streaming, the answer is the
    not-live state (REQ-049 AC-5's message, no numbers shown as live; ADR-068 (2)), not a computation on missing or
    frozen quotes. ``now`` stamps the answer time (ADR-088); ``stored`` names the legs when there is no provider (#249)."""
    definition = _at_exact_fills(_definition(req), booked)
    ask = req.target_ask(booked)  # ADR-209: the paper strategy's booked P&L rides on the what-if ask
    live_blocked = False
    used_quotes: list[NormalizedQuote | None] = []  # the quotes this answer used (ADR-200 (4): the closed label's time)
    config, override = checked_choice(req, settings)  # before any branch: every answer state refuses a bad range
    if ctx is None:
        answered_at = now()
        out = (from_entries(definition, None, stored, answered_at, view=View(req.view), rates=rates, config=config,
                            override=override, both_views=req.both_views, payoff_step=req.table_step(),
                            sd_bands=req.sd_bands, target=ask, settings=settings)  # REQ-077 AC-9: every leg priced -> At Expiry from the user's prices
               or not_connected(definition, None, stored, running=_is_running(booked)))
    else:
        answered_at = ctx.clock()  # one clock reading: the push and the REST answer of one snapshot are equal
        shared = feed_scope(ctx)
        snapshot = read_snapshot(ctx.provider, req.underlying, [leg.instrument_id for leg in definition.legs],
                                 answered_at, ctx.rate, shared, quality=ctx.forward_quality)
        used_quotes = [snapshot.spot, *(leg.quote for leg in snapshot.legs.values())]
        # ADR-077: the not-live answer follows the browser's OWN socket. A fallback request says this page's socket is
        # down, so it is not live even if another socket still holds every contract (shared fan-out count > 0).
        live_blocked = (req.fallback or _not_streaming(req, ctx, streaming)) and not snapshot.status.session_ended
        if not live_blocked and awaiting_first_price_for(ctx.provider, answered_at):
            out = waiting_first_price(definition, snapshot)  # REQ-133 AC-3: no number until the first price frame
        elif live_blocked:
            out = (from_entries(definition, snapshot, None, snapshot.valuation, view=View(req.view), rates=rates,
                                config=config, override=override, both_views=req.both_views,
                                payoff_step=req.table_step(), sd_bands=req.sd_bands, target=ask, settings=settings)
                   or not_live(definition, snapshot))
        else:
            out = build_outcome(definition, snapshot, snapshot.valuation, view=View(req.view), rates=rates,
                                config=config, override=override, shared=shared, both_views=req.both_views,
                                payoff_step=req.table_step(), sd_bands=req.sd_bands, target=ask, settings=settings)
    curve_booked = None  # D-11 (ADR-209): the Add Booked switch ON also moves the drawn curves
    if booked is not None and booked.amount not in (None, 0) and out.state in (OutcomeState.COMPUTED, OutcomeState.FROM_ENTRIES):
        out, curve_booked = with_booked_curves(out, booked.amount), booked.amount
    if ctx is not None and margin is not None:  # ADR-099: read by the caller (async, off the loop); no context = login
        out = dataclasses.replace(out, margin=margin, summary=with_funds(out.summary, margin))  # REQ-081 AC-9, AC-10
    out = _with_price_basis(out, booked)  # GC-ICLIVE-B D-15
    body = outcome_to_dict(out, today=answered_at.astimezone(IST).date())  # REQ-135 AC-2
    body["answered_at"] = answered_at
    if curve_booked is not None:
        body["curve_includes_booked_text"] = render_explanation("target_includes_booked", amount=curve_booked)
    body.update(_unread_booked(booked, out))
    body.update(entry_guide_fields(out, ctx))  # ADR-300
    state = market_state(ctx, answered_at)
    body["market_closed"] = state.closed
    label = closed_label(state, used_quotes[1:], used_quotes[0] if used_quotes else None)  # [spot, *legs]
    body["last_price_at"] = label.last_price_at
    body["closed_prices_text"] = label.text
    for column in (body.get("table") or {}).get("columns", ()):
        column["markers"] = [MARKER_CODES[m] for m in column["markers"]]
    if req.open_interest:  # REQ-083 AC-5 / AC-6: the bars, or the one reason (never a 0 in a missing place)
        from ofo_app.outcome_oi import oi_block  # late: outcome_oi's readers import this module
        body["open_interest"] = oi_block(
            None if ctx is None else ctx.provider, req.underlying, [leg.instrument_id for leg in req.legs], body,
            closed=state.closed, live_blocked=live_blocked,
            streams=None if ctx is None else (lambda ids: inputs_streaming(ctx, streaming, ids)))
    if out.state is OutcomeState.COMPUTED:  # only a live computed answer: never a held, refused or not-live one
        body["leg_quotes"] = _leg_quotes(snapshot, definition, {l["instrument_id"]: l["symbol"] for l in body["legs"]})
        body["oldest_quote_at"] = _oldest_quote_at(body["leg_quotes"])
        body["summary"] = _with_time_value_basis(
            body.get("summary"), _time_value_as_of(body["leg_quotes"], snapshot.spot), state.closed)
    # REQ-119 AC-1 / REQ-133 AC-2: the REST route and the live push pass the seq they were sent; none -> no key
    return echo_seq(OutcomeResponse.model_validate(body), seq)


def get_margin_source() -> OutcomeMargin | None:
    """ADR-099: the running app's margin reader (one plan-keyed cache). Tests override it with a fake transport."""
    return _live_market().margin_source()


def margin_legs(req: OutcomeRequest) -> list[PlannedOrderIn]:
    """The plan as the margin cache keys it: instrument, side, lots, planned price (never a live price)."""
    return [PlannedOrderIn(leg.instrument_id, leg.action, leg.lots, Decimal(leg.planned_entry)) for leg in req.legs]


async def margin_for_request(req: OutcomeRequest, ctx: MarketContext | None,
                             source: OutcomeMargin | None) -> Margin:
    """The ONE margin step of both delivery paths (REST and the live push), so both show the same block."""
    return await margin_answer(source, ctx, margin_legs(req))


async def get_outcome_margin(req: OutcomeRequest,
                             ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                             source: Annotated[OutcomeMargin | None, Depends(get_margin_source)]) -> Margin:
    return await margin_for_request(req, ctx, source)


@router.post("/api/strategies/outcome", response_model=OutcomeResponse, response_model_exclude_unset=True)
def strategy_outcome(req: OutcomeRequest,  # noqa: PLR0913 - FastAPI dependencies, one per input
                     ctx: MarketContext | None = Depends(get_market_context),
                     streaming: Callable[[str], bool] | None = Depends(get_streaming),
                     now: AnswerClock = Depends(get_answer_clock),
                     stored: Mapping[str, ListedContract] | None = Depends(get_stored_legs),
                     rates: ChargeRates | None = Depends(load_charge_rates), *,
                     margin: Annotated[Margin | None, Depends(get_outcome_margin)] = None,
                     booked: Annotated[Booked | None, Depends(get_booked)] = None,
                     calc_settings: Annotated[Mapping[str, Decimal], Depends(get_calc_settings)]) -> OutcomeResponse:
    # a direct call (a test, another module) skips dependency resolution and leaves the Depends marker here: no rates
    return outcome_response(req, ctx, streaming, now=now, stored=stored,
                            rates=rates if isinstance(rates, ChargeRates) else None,
                            margin=margin if isinstance(margin, Margin) else None, seq=req.seq,
                            booked=booked if isinstance(booked, Booked) else None,
                            settings=calc_settings)
