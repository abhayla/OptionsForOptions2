"""The leg picker's server reads (REQ-080 AC-1, AC-2, AC-5, AC-6, AC-7, AC-8; ADR-012, ADR-015, ADR-056, ADR-061).

Reads only: no order, basket, margin or execute call is reachable from here (REQ-080 AC-3 is the browser's part, and the
picker never places an order, ADR-002). Three ``GET`` routes, each a door route minting one response model:

- ``/api/leg-picker/strikes?underlying&expiry&width``: the strikes around the ATM of the live spot (``width`` strikes
  either side, 10 / 20 / 30 / 40, default 10) with each CE and PE cell's LTP and OI from the platform's own feed
  (``chain_push``: the catalogue reader, the ATM pick and the spot read) and IV and delta from the ENGINE
  (``ofo.engine.chain_values.chain_greeks``). A cell without a trustworthy price is null (never a stale or zero price as
  current, ADR-015); the list carries ONE reason code (REQ-049) the screen words.
- ``/api/leg-picker/futures?underlying``: every listed futures expiry with its LTP and, per option expiry, the forward
  the engine prices it with and which one was used (parity or spot fallback, ADR-061: never silent).
- ``/api/leg-picker/depth?instrument_id``: 5 bid and ask levels, the day's open / high / low / previous close and the
  last trade time of one contract, or ``NOT_AVAILABLE`` with a reason code, never an empty or old table.

A GET holds no socket of its own, so each read keeps a short lease on the shared fan-out: one lease per viewer and
window (the viewer from ``current_user_ref``, then the underlying, expiry and width; the futures read keeps its own per
viewer), at most ``2 x (2 x 40 + 1)`` option contracts and the index each. The fan-out counts holders per contract, so
the vendor holds the UNION of every lease and lets a contract go only when no lease holds it: two viewers on different
expiries never swap each other's quotes out (ADR-077: a dropped subscription loses its price). The same request again
reuses its lease and each ends ``LEASE_SECONDS`` (30 s) after its last read, so everything is released 30 s after the
picker's last request. V1 has one fixed owner, so a viewer's window is the lease's identity: a second tab on another
expiry or width holds its own, and a window nobody reads any more ends by its timer. Reading twice never grows the
subscription count (finding liveness-from-shared-subscribers: a quote is live only while a holder streams it).

Without a live spot (REQ-080 AC-5) the list still names its strikes, every price cell null with the reason: centred on
the last known spot while the feed still holds one (``centre`` LAST_KNOWN_SPOT, with ``spot_at``), else on the middle
listed strike of the expiry (``centre`` MIDDLE_STRIKE: "ATM unknown - no live price", no ATM flagged). The platform
keeps no price after a subscription ends (ADR-077), so a spot is "last known" only while its quote is still held.
"""
from __future__ import annotations

import asyncio
import contextlib
import datetime
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from ofo.engine.chain_values import ChainGreeks, chain_greeks
from ofo.marketdata.forward import ExpiryForward, ForwardQuality, ForwardUnavailable, parity_forward
from ofo.marketdata.provider import PACKET_WITHOUT_DAY_FIELDS, DayStatsAnswer, DayStatsReason, NotSupported
from ofo.marketdata.quote import NormalizedQuote, is_live_price, planning_price_usable
from ofo.money import PAISE
from ofo.outcome.snapshot import contract_id, forward_strike_ids
from ofo.rules.inputs import DataHealth
from ofo.settings import RISK_FREE_RATE, calc, defaults
from ofo.timeutil import IST
from sqlalchemy.exc import SQLAlchemyError

from ofo_app import market_read
from ofo_app.api_models import ApiModel, CatalogueText, InstrumentId, Money
from ofo_app.catalogue_picker import PickableContract
from ofo_app.chain_push import (
    ChainCatalogue,
    ChainReader,
    atm_strike,
    index_id_of,
    live_spot,
    stored_chain,
    strike_grid,
)
from ofo_app.errors import ClosedRoute, refuse_request
from ofo_app.live_push import LiveFeed
from ofo_app.outcome_oi import oi_of, price_counts
from ofo_app.read_door import read_lease, read_quotes
from ofo_app.routes import live
from ofo_app.routes.broker import V1_OWNER_REF, current_user_ref
from ofo_app.routes.outcome import (
    AnswerClock,
    HealthCode,
    MarketContext,
    closed_label,
    get_answer_clock,
    get_calc_settings,
    get_market_context,
    market_state,
)
from ofo_app.underlying import Underlying

# only for a caller that passes no rate (a test, or a request with no live context, where nothing is priced); a route
# with a live context passes the setting in force (finding 1, GC-SET round 2)
DEFAULT_RATE = defaults()[RISK_FREE_RATE]
DEFAULT_QUALITY = calc.forward_quality(defaults())  # the same, for the forward settings (REQ-167 AC-5)

STRIKES_PATH = "/api/leg-picker/strikes"
FUTURES_PATH = "/api/leg-picker/futures"
DEPTH_PATH = "/api/leg-picker/depth"
#: REQ-080 AC-1 / REQ-167 AC-5: the widths offered are the ``limits.leg_picker_width_1..4`` settings in force (the route
#: reads them per request and the answer carries them); this is only for a direct caller that passes none (a test)
DEFAULT_WIDTHS = calc.leg_picker_widths(defaults())
#: the same for the strangle quick-pick distances (``scenarios.strangle_quick_pick_<index>_N``, REQ-079 AC-7)
DEFAULT_QUICK_PICKS = calc.quick_pick_distances(defaults())
LEASE_SECONDS = 30.0  # the picker's window is held this long after its last read
_SIDES = ("CE", "PE")
_DELTA_STEP = Decimal("0.0001")
_PERCENT = Decimal(100)

#: Why the list has no usable prices (REQ-049 reason, one per list; None when every cell is priced). Order = priority.
ListReason = Literal["CATALOGUE_UNREADABLE", "CATALOGUE_EMPTY", "EXPIRY_UNKNOWN", "NOT_CONNECTED", "SPOT_MISSING",
                     "FEED_STALE", "WAITING_FOR_PRICES", "SOME_PRICES_MISSING"]
#: Why one contract's depth cannot be shown (REQ-080 AC-8).
DepthReason = Literal["NO_SESSION", "FEED_STALE", "NOT_STREAMING", "NO_DEPTH_RECEIVED", "DEPTH_EMPTY", "MARKET_CLOSED"]
#: What the strikes list is centred on (REQ-080 AC-5).
Centre = Literal["LIVE_SPOT", "LAST_KNOWN_SPOT", "MIDDLE_STRIKE"]
#: Why one future has no price (None when it has one). NOT_OFFERED only for a provider with no futures quote at all.
FutureReason = Literal["NOT_OFFERED", "NOT_STREAMABLE", "NO_QUOTE", "FEED_STALE", "NOT_LIVE"]

router = APIRouter(route_class=ClosedRoute)


def width_in_force(asked: int | None, widths: tuple[int, ...]) -> int:
    """The width the request gets: none asked = the first choice; an allow-list, not a range: only the widths the answer
    offers (the settings in force). Anything else is the same 422 a malformed query gets."""
    if asked is None:
        return widths[0]
    if asked not in widths:
        refuse_request(("query", "width"), "enum", asked)
    return asked


# ---- response models ------------------------------------------------------------------------------------------------

class PickerCellOut(ApiModel):
    instrument_id: InstrumentId
    lot_size: int  # from the catalogue's instrument row, never retyped
    ltp: Money | None  # None: no live price, a stale feed or a zero price (ADR-015)
    oi: int | None
    iv_percent: Money | None  # the engine's implied volatility in percent, 2 decimals; None: not computable now
    delta: Money | None  # the engine's delta, 4 decimals; None: not computable now
    health: HealthCode  # the quote's own health; "unavailable" when no quote is held
    at: datetime.datetime | None  # the quote's own time


class PickerRowOut(ApiModel):
    strike: Money
    is_atm: bool
    ce: PickerCellOut | None  # None: the catalogue lists no call at this strike
    pe: PickerCellOut | None


class StrikesOut(ApiModel):
    state: Literal["LIVE", "NOT_LIVE"]
    reason: ListReason | None
    underlying: Underlying
    expiry: datetime.date
    width: int
    widths: list[int]  # the widths the picker offers and the server accepts (limits.leg_picker_width_1..4), in order
    default_width: int  # the width read when none is asked (the first choice)
    #: the strangle quick-pick distances (points) the server accepts for this underlying, in order: the Strangles tab
    #: offers exactly these (scenarios.strangle_quick_pick_<index>_N, REQ-079 AC-7)
    quick_pick_distances: list[int]
    spot: Money | None  # the live spot, or the last known one while the feed still holds it (``centre``)
    spot_at: datetime.datetime | None  # the time of ``spot`` (always set with it: a last known spot is dated)
    centre: Centre  # what the list is centred on; MIDDLE_STRIKE = "ATM unknown - no live price"
    atm_strike: Money | None  # None unless a spot exists (never guessed)
    rows: list[PickerRowOut]  # ascending strike
    answered_at: datetime.datetime
    market_closed: bool
    #: ADR-200 (2)/(4): with ``market_closed`` the drawer's banner time, the latest own last-price time among the quotes
    #: the cells and the engine spot used (never a reconnect frame's time); None in market hours or with no such quote
    last_price_at: datetime.datetime | None = None
    #: ADR-330 (36) (LR-Q18): legs frozen at the close AND strikes first priced after it: the banner sentence as sent
    closed_prices_text: CatalogueText | None = None
    #: GC-ICLIVE-B D-18: the OLDEST time of the quotes the cells were made from ("prices as of"), not the reply time
    prices_at: datetime.datetime | None = None


class FutureOut(ApiModel):
    expiry: datetime.date
    instrument_id: InstrumentId
    lot_size: int
    ltp: Money | None
    health: HealthCode | None
    ltp_reason: FutureReason | None  # why ``ltp`` is None (None when it is not)


class ForwardOut(ApiModel):
    expiry: datetime.date
    forward: Money | None  # "Forward used for pricing" (REQ-080 AC-6); None: the engine cannot price this expiry now
    source: Literal["parity", "spot_fallback"] | None  # which forward the engine used (ADR-061)
    label: CatalogueText | None  # "estimated from spot" on the fallback
    strikes_used: int
    reason: Literal["SPOT_MISSING", "NOT_PRICEABLE"] | None
    spot_health: HealthCode | None = None  # the index spot's own health the forward was computed from (ADR-015); None: no forward


class FuturesOut(ApiModel):
    state: Literal["LIVE", "NOT_LIVE"]
    reason: Literal["CATALOGUE_UNREADABLE", "CATALOGUE_EMPTY", "NOT_CONNECTED", "SPOT_MISSING"] | None
    underlying: Underlying
    spot: Money | None
    futures: list[FutureOut]
    forwards: list[ForwardOut]
    answered_at: datetime.datetime


class DepthLevelOut(ApiModel):
    price: Money
    quantity: int


class DepthOut(ApiModel):
    state: Literal["AVAILABLE", "NOT_AVAILABLE"]
    reason: DepthReason | None
    instrument_id: InstrumentId
    bids: list[DepthLevelOut]  # best first; empty ONLY with state NOT_AVAILABLE
    asks: list[DepthLevelOut]
    day_open: Money | None
    day_high: Money | None
    day_low: Money | None
    prev_close: Money | None  # where the data carries it (F-47)
    last_trade_at: datetime.datetime | None
    day_stats_reason: DayStatsReason | None  # why the four day values and the time are null (None when they are given)
    read_at: datetime.datetime  # when the server read the depth
    #: ADR-200 (1)/(2): outside market hours the held last depth and day values (read-only), shown under the one
    #: market-closed banner; never an order input (Execute reads ``latest_depth``, live only)
    market_closed: bool = False
    #: ADR-200 (2)/(4): with ``market_closed`` the popup banner's time, the contract quote's own last-price time
    last_price_at: datetime.datetime | None = None


# ---- the window lease -----------------------------------------------------------------------------------------------

def _ignore(_quote: Any) -> None:
    """The fan-out listener: reads take the provider's current quotes (with their health at that moment)."""


@dataclass
class _Lease:
    feed: LiveFeed
    key: tuple[Any, ...]
    ids: tuple[str, ...]
    handle: int | None
    unknown: frozenset[str]


class WindowLease:
    """The leases of the picker's windows, one per viewer and window (see the module docstring). Each lease is its own
    handle on the shared fan-out, which counts holders per contract: the vendor holds the UNION of every lease's
    contracts and lets one go only when no lease holds it."""

    def __init__(self) -> None:
        self._leases: dict[tuple[Any, ...], _Lease] = {}
        self._armed: dict[tuple[Any, ...], object] = {}  # key -> the stamp of its latest timer; an older one is a no-op

    @property
    def held_ids(self) -> frozenset[str]:
        """Every contract any lease streams."""
        return frozenset().union(*(self.ids_of(key) for key in self._leases))

    def ids_of(self, key: tuple[Any, ...]) -> frozenset[str]:
        """The contracts the lease of ``key`` really streams (none when it holds nothing)."""
        lease = self._leases.get(key)
        return frozenset() if lease is None or lease.handle is None else frozenset(lease.ids) - lease.unknown

    def hold(self, feed: LiveFeed, key: tuple[Any, ...], ids: list[str]) -> _Lease:
        """Hold ``ids`` for ``key`` (the viewer's window). The same feed, key and ids again change nothing but the
        timer; the same key with other ids takes the new set first and releases the old after. A contract the provider
        does not know is left out and remembered."""
        current = self._leases.get(key)
        if current is not None and current.feed is feed and current.ids == tuple(ids):
            self._arm(key)
            return current
        handle, unknown = self._subscribe(feed, ids)
        self.release(key)
        self._leases[key] = _Lease(feed, key, tuple(ids), handle, unknown)
        self._arm(key)
        return self._leases[key]

    @staticmethod
    def _subscribe(feed: LiveFeed, ids: list[str]) -> tuple[int | None, frozenset[str]]:
        fanout = feed.fanout
        try:
            return fanout.subscribe(_ignore, ids, max_queue=1), frozenset()
        except KeyError:
            pass
        unknown: set[str] = set()
        singles: list[int] = []  # one id at a time finds the unknown ones; the final handle holds every known id
        try:
            for i in ids:
                try:
                    singles.append(fanout.subscribe(_ignore, [i], max_queue=1))
                except KeyError:
                    unknown.add(i)
            known = [i for i in ids if i not in unknown]
            handle = fanout.subscribe(_ignore, known, max_queue=1) if known else None
        finally:
            for single in singles:  # the final handle holds the known ids, so no vendor unsubscribe happens here
                fanout.unsubscribe(single)
        return handle, frozenset(unknown)

    def release(self, key: tuple[Any, ...] | None = None) -> None:
        """End the lease of ``key``, or every lease when no key is given."""
        for k in list(self._leases) if key is None else [key]:
            lease = self._leases.pop(k, None)
            self._armed.pop(k, None)  # the key's timer, if any, now finds a different stamp and does nothing
            if lease is not None and lease.handle is not None:
                lease.feed.fanout.unsubscribe(lease.handle)

    def _arm(self, key: tuple[Any, ...]) -> None:
        stamp = self._armed[key] = object()  # re-arming replaces the stamp: the earlier timer becomes a no-op
        with contextlib.suppress(RuntimeError):  # a direct call outside the event loop (a test): the route is inside it
            asyncio.get_running_loop().call_later(LEASE_SECONDS, self._expire, key, stamp)

    def _expire(self, key: tuple[Any, ...], stamp: object) -> None:
        """A timer ran out: end the lease only when this timer is still the latest one armed for ``key``. (No timer
        is cancelled: a lease route is not an order route, and the order-route scan reads a ``cancel`` call as one.)"""
        if self._armed.get(key) is stamp:
            self.release(key)


LEASE = WindowLease()  # the strikes window
FUTURES_LEASE = WindowLease()  # the listed futures: the same fan-out and socket, a second holder


# ---- the strikes read -----------------------------------------------------------------------------------------------

_priced = price_counts  # the one rule, shared with the payoff chart's OI bars (ofo_app.outcome_oi)


def _cell(contract: PickableContract, quote: NormalizedQuote | None, greeks: ChainGreeks | None,
          closed: bool = False) -> PickerCellOut:
    if quote is None:
        return PickerCellOut(instrument_id=contract.instrument_id, lot_size=contract.lot_size, ltp=None, oi=None,
                             iv_percent=None, delta=None, health="unavailable", at=None)
    priced = _priced(quote, closed)
    return PickerCellOut(
        instrument_id=contract.instrument_id, lot_size=contract.lot_size,
        ltp=quote.ltp.quantize(PAISE) if priced and quote.ltp is not None else None,
        oi=oi_of(quote, closed),  # the drawer's OI rule, shared with the payoff chart (ofo_app.outcome_oi)
        iv_percent=None if greeks is None or not priced else (greeks.iv * _PERCENT).quantize(PAISE),
        delta=None if greeks is None or not priced else greeks.delta.quantize(_DELTA_STEP),
        health=quote.health.value, at=quote.timestamp)


def _catalogue_reason(catalogue: ChainCatalogue, expiry: datetime.date) -> ListReason | None:
    if catalogue.unreadable:
        return "CATALOGUE_UNREADABLE"
    if not catalogue.expiries or not strike_grid(catalogue):
        return "CATALOGUE_EMPTY"
    return None if expiry in catalogue.expiries else "EXPIRY_UNKNOWN"


def window_of(catalogue: ChainCatalogue, spot: Decimal, width: int) -> tuple[Decimal, ...]:
    """``width`` catalogue strikes either side of the ATM strike and the ATM itself (fewer at the grid's ends). The
    picker's widths go past ``chain_push.MAX_STRIKES_EACH_SIDE``, so this slices the same grid and ATM pick itself."""
    grid = strike_grid(catalogue)
    return window_around(grid, atm_strike(grid, spot), width)


def window_around(grid: list[Decimal], anchor: Decimal, width: int) -> tuple[Decimal, ...]:
    """``width`` grid strikes either side of ``anchor`` (a strike of the grid) and the anchor itself."""
    i = grid.index(anchor)
    return tuple(grid[max(0, i - width): i + width + 1])


def _window_contracts(catalogue: ChainCatalogue, window: tuple[Decimal, ...]) -> list[PickableContract]:
    """The window's CE and PE contracts, ascending strike, CE before PE."""
    wanted = set(window)
    chosen = [c for c in catalogue.contracts if c.instrument_type in _SIDES and c.strike in wanted]
    return sorted(chosen, key=lambda c: (c.strike, _SIDES.index(c.instrument_type)))


def _list_reason(centre: Centre, cells: list[PickerCellOut], closed: bool = False) -> ListReason | None:
    if centre == "MIDDLE_STRIKE":
        return "SPOT_MISSING"
    if centre == "LAST_KNOWN_SPOT" and not closed:  # after the close the last close is the price (ADR-200 (1))
        return "FEED_STALE"
    unpriced = [c for c in cells if c.ltp is None]
    if len(unpriced) == len(cells):
        return "WAITING_FOR_PRICES"
    return "SOME_PRICES_MISSING" if unpriced else None


def _index_quote(ctx: MarketContext, underlying: str) -> NormalizedQuote | None:
    """The index's own quote (never another instrument's) as the provider holds it, with its health."""
    index_id = index_id_of(ctx, underlying)
    quote = None if index_id is None else ctx.provider.underlying_quote(underlying)
    return quote if quote is not None and quote.instrument_id == index_id else None


@dataclass(frozen=True)
class _Centre:
    kind: Centre
    spot: Decimal | None
    spot_at: datetime.datetime | None
    atm: Decimal | None
    anchor: Decimal  # the grid strike the window is cut around


def _centre_of(grid: list[Decimal], spot_quote: NormalizedQuote | None) -> _Centre:
    """A live price centres on the ATM (LIVE_SPOT; LAST_KNOWN_SPOT while the feed is not healthy: the quote is still
    held, dated, never shown as current). No usable price at all: the middle listed strike, no ATM claimed."""
    ltp = None if spot_quote is None else spot_quote.ltp
    if spot_quote is not None and ltp is not None and is_live_price(ltp):
        atm = atm_strike(grid, ltp)
        kind: Centre = "LIVE_SPOT" if spot_quote.health is DataHealth.AVAILABLE else "LAST_KNOWN_SPOT"
        return _Centre(kind, ltp, spot_quote.timestamp, atm, atm)
    return _Centre("MIDDLE_STRIKE", None, None, None, grid[len(grid) // 2])


def _held_quotes(feed: LiveFeed, key: tuple[str, str, datetime.date, int],
                 contracts: list[PickableContract]) -> dict[str, NormalizedQuote]:
    """Hold the window (and the index, so a spot can arrive) and read the quotes the lease really streams."""
    ctx = feed.ctx
    _viewer, underlying, expiry, _width = key  # the viewer's window: its own lease
    index_id = index_id_of(ctx, underlying)
    LEASE.hold(feed, key, [c.instrument_id for c in contracts] + ([index_id] if index_id else []))
    live_ids = LEASE.ids_of(key)
    return {q.instrument_id: q for q in ctx.provider.option_chain_snapshot(underlying, expiry)
            if q.instrument_id in live_ids}


def strikes_answer(feed: LiveFeed | None, underlying: str, expiry: datetime.date, width: int,  # noqa: PLR0913
                   catalogue: ChainCatalogue, now: AnswerClock, viewer: str = V1_OWNER_REF,
                   rate: Decimal = DEFAULT_RATE, quality: ForwardQuality = DEFAULT_QUALITY,
                   widths: tuple[int, ...] = DEFAULT_WIDTHS,
                   quick_picks: Mapping[str, tuple[int, ...]] = DEFAULT_QUICK_PICKS) -> StrikesOut:
    """The strikes read. Every answer state: catalogue unreadable / empty / expiry unknown (no rows), no feed (strikes
    listed, every price '-', NOT_CONNECTED), no live spot (strikes listed around the last known spot or the middle
    strike, every price null, SPOT_MISSING, no ATM claimed), spot stale (rows, no price), a quote missing for some
    contracts (those cells null), a contract the provider does not know (that cell unavailable), every cell priced.
    ``rate`` is the risk-free rate the Greeks are priced with: the route passes the setting in force (its
    ``get_market_context`` dependency); only a direct caller (a test) takes the registry default. ``quality``: the same
    for the three forward settings (``ctx.forward_quality``); ``widths``: the same for the picker's width choices, which
    the answer carries, as does ``quick_picks`` (the distances the quick-pick route accepts, by underlying)."""
    ctx = None if feed is None else feed.ctx
    answered_at = now() if ctx is None else ctx.clock()
    mstate = market_state(ctx, answered_at)
    closed = mstate.closed
    head = {"underlying": underlying, "expiry": expiry, "width": width, "widths": list(widths),
            "default_width": widths[0],
            "quick_pick_distances": list(quick_picks[underlying]), "answered_at": answered_at,
            "market_closed": closed}
    state: Literal["LIVE", "NOT_LIVE"] = "NOT_LIVE" if ctx is None else "LIVE"
    missing = _catalogue_reason(catalogue, expiry)
    if missing is not None:
        return StrikesOut(state=state, reason=missing, spot=None, spot_at=None, centre="MIDDLE_STRIKE",
                          atm_strike=None, rows=[], **head)
    grid = strike_grid(catalogue)
    spot_quote = None if ctx is None else _index_quote(ctx, underlying)
    centre = _centre_of(grid, spot_quote)
    contracts = _window_contracts(catalogue, window_around(grid, centre.anchor, width))
    quotes = {} if feed is None else _held_quotes(feed, (viewer, underlying, expiry, width), contracts)
    if centre.kind == "MIDDLE_STRIKE":
        quotes = {}  # AC-5: without a spot every price cell is '-' with the reason
    usable = [q for q in quotes.values() if _priced(q, closed)]
    # the engine's spot: a live index; after the close (ADR-200 (1)) the index's last close held, labelled by the
    # banner (``market_closed``), never live; in hours a stale index gives no IV or delta (unchanged)
    engine_spot = (spot_quote if centre.kind == "LIVE_SPOT"
                   or (closed and planning_price_usable(spot_quote, market_closed=True)) else None)
    greeks = {} if ctx is None or not usable else chain_greeks(usable, engine_spot, expiry, answered_at, rate, quality)
    cell_of = {c.instrument_id: _cell(c, quotes.get(c.instrument_id), greeks.get(c.instrument_id), closed)
               for c in contracts}
    rows = []
    for strike in sorted({c.strike for c in contracts}):
        sides = {c.instrument_type: cell_of[c.instrument_id] for c in contracts if c.strike == strike}
        rows.append(PickerRowOut(strike=strike.quantize(PAISE), is_atm=strike == centre.atm, ce=sides.get("CE"),
                                 pe=sides.get("PE")))
    reason = "NOT_CONNECTED" if ctx is None else _list_reason(centre.kind, list(cell_of.values()), closed)
    if closed:  # ADR-200 (4): the label time is the used quotes' own time (in hours: no banner, no time)
        label = closed_label(mstate, usable, engine_spot)
        head["last_price_at"], head["closed_prices_text"] = label.last_price_at, label.text
    times = [q.price_at for q in usable]  # a quote may have no price time (no calendar data for its date)
    head["prices_at"] = None if any(t is None for t in times) else min(times, default=None)  # D-18: "time not given"
    return StrikesOut(state=state, reason=reason, spot=None if centre.spot is None else centre.spot.quantize(PAISE),
                      spot_at=centre.spot_at, centre=centre.kind,
                      atm_strike=None if centre.atm is None else centre.atm.quantize(PAISE), rows=rows, **head)


# ---- the futures read -----------------------------------------------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class FuturesCatalogue:
    """The stored catalogue's answer for one underlying: its option expiries and its listed futures."""

    option_expiries: tuple[datetime.date, ...]
    futures: tuple[PickableContract, ...]
    unreadable: bool = False


FuturesReader = Callable[[str], Awaitable[FuturesCatalogue]]


async def stored_futures(underlying: str) -> FuturesCatalogue:
    """Every pickable contract of the underlying, split into option expiries and futures, in ONE short session. A
    catalogue that cannot be read is said so (never an empty list); only the exception class is logged."""
    from ofo_app import catalogue_picker as picker  # noqa: PLC0415 - late, like chain_push.stored_chain
    from ofo_app.db import get_sessionmaker  # noqa: PLC0415

    try:
        async with get_sessionmaker()() as session:
            today = await picker.database_today(session)
            rows = await picker.pickable_contracts(session, underlying, today)
    except (SQLAlchemyError, OSError, RuntimeError):
        return FuturesCatalogue(option_expiries=(), futures=(), unreadable=True)
    expiries = tuple(sorted({r.expiry for r in rows if r.instrument_type in _SIDES}))
    return FuturesCatalogue(option_expiries=expiries, futures=tuple(r for r in rows if r.instrument_type == "FUT"))


def _future_reason(quote: NormalizedQuote | None, closed: bool = False) -> FutureReason | None:
    """Why a held future has no price now: no tick yet, a feed that is not healthy, or a zero price (ADR-015). Outside
    market hours (``closed``) the last close held is a price (ADR-200 (1), ``planning_price_usable``)."""
    if quote is None:
        return "NO_QUOTE"
    if not planning_price_usable(quote, market_closed=closed):
        return "FEED_STALE"
    return None if is_live_price(quote.ltp) else "NO_QUOTE"


def _future_ltp(ctx: MarketContext | None, underlying: str, contract: PickableContract,
                streamed: frozenset[str]) -> FutureOut:
    """One listed future: its LTP from the platform's own feed (the contract is subscribed on the futures lease), or
    the reason it has none. NOT_OFFERED is only a provider with no futures quote; a listed future is never that."""
    head = {"expiry": contract.expiry, "instrument_id": contract.instrument_id, "lot_size": contract.lot_size}
    if ctx is None:
        return FutureOut(**head, ltp=None, health=None, ltp_reason="NOT_LIVE")
    if contract.instrument_id not in streamed:  # the provider has no feed token for it: nothing can ever stream it
        return FutureOut(**head, ltp=None, health=None, ltp_reason="NOT_STREAMABLE")
    try:
        quote = ctx.provider.futures_quote(underlying, contract.expiry)
    except NotSupported:  # a provider that offers no futures quote at all
        return FutureOut(**head, ltp=None, health=None, ltp_reason="NOT_OFFERED")
    reason = _future_reason(quote, market_state(ctx, ctx.clock()).closed)
    if quote is None or quote.ltp is None or reason is not None:
        return FutureOut(**head, ltp=None, health=None if quote is None else quote.health.value, ltp_reason=reason)
    return FutureOut(**head, ltp=quote.ltp.quantize(PAISE), health=quote.health.value, ltp_reason=None)


def _forward(ctx: Any, underlying: str, expiry: datetime.date, spot_quote: NormalizedQuote | None,  # noqa: PLR0913
             valuation: datetime.datetime, rate: Decimal, quality: ForwardQuality) -> ForwardOut:
    """The forward the engine prices ``expiry`` with: ADR-061's own function over this expiry's held quotes (with fewer
    than 3 usable strikes it answers the spot fallback and says so). Refused states carry a reason, never a number."""
    if ctx is None or spot_quote is None:
        return ForwardOut(expiry=expiry, forward=None, source=None, label=None, strikes_used=0, reason="SPOT_MISSING")
    try:
        fwd: ExpiryForward = parity_forward(ctx.provider.option_chain_snapshot(underlying, expiry), spot_quote, expiry,
                                            valuation, rate, quality)
    except ForwardUnavailable:
        return ForwardOut(expiry=expiry, forward=None, source=None, label=None, strikes_used=0,
                          reason="NOT_PRICEABLE")
    return ForwardOut(expiry=expiry, forward=fwd.forward.quantize(PAISE),
                      source="parity" if fwd.source == "parity" else "spot_fallback", label=fwd.label,
                      strikes_used=fwd.strikes_used, reason=None, spot_health=fwd.spot_health.value)


FORWARD_HOLD_CAP, FORWARD_HOLD_DAYS = 250, 95  # contracts held for forwards; beyond the cap only near expiries


def _forward_hold_ids(ctx: Any, underlying: str, expiries: tuple[datetime.date, ...], spot: Decimal | None,
                      today: datetime.date) -> list[str]:
    """GC-UI F-3: the contracts whose quotes let ``parity_forward`` answer each listed option expiry: one near-the-money
    call as the expiry's 'leg' plus ``forward_strike_ids`` (D-C33's own strike choice, not duplicated). With the spot
    live the money is the spot, else the middle listed strike. Over ``FORWARD_HOLD_CAP`` contracts only the expiries
    within ``FORWARD_HOLD_DAYS`` days are held; the rest stay honestly on the spot-fallback label. A provider that
    offers no instrument master (``NotSupported``) holds nothing extra."""
    if not expiries:
        return []
    try:
        master = [lc for lc in ctx.provider.instrument_master()
                  if lc.contract.name == underlying and lc.contract.expiry in expiries]
    except NotSupported:
        return []

    def build(wanted: tuple[datetime.date, ...]) -> list[str]:
        legs: list[str] = []
        for expiry in wanted:
            calls = [lc for lc in master if lc.contract.expiry == expiry and lc.contract.instrument_type == "CE"
                     and lc.contract.strike is not None]
            if not calls:
                continue
            strikes = sorted(lc.contract.strike for lc in calls)
            centre = spot if spot is not None else strikes[len(strikes) // 2]
            legs.append(contract_id(min(calls, key=lambda lc: (abs(lc.contract.strike - centre), lc.contract.strike))))
        return legs + forward_strike_ids(master, underlying, legs, spot)

    ids = build(expiries)
    if len(ids) > FORWARD_HOLD_CAP:
        horizon = today + datetime.timedelta(days=FORWARD_HOLD_DAYS)
        ids = build(tuple(e for e in expiries if e <= horizon))
    return ids


def futures_answer(feed: LiveFeed | None, underlying: str, catalogue: FuturesCatalogue,  # noqa: PLR0913
                   now: AnswerClock,
                   viewer: str = V1_OWNER_REF, rate: Decimal = DEFAULT_RATE,
                   quality: ForwardQuality = DEFAULT_QUALITY) -> FuturesOut:
    """The futures read. ``rate``: as in :func:`strikes_answer` (the forwards are priced with it)."""
    ctx = None if feed is None else feed.ctx
    answered_at = now() if ctx is None else ctx.clock()
    streamed: frozenset[str] = frozenset()
    if feed is not None and (catalogue.futures or catalogue.option_expiries):
        # the listed futures ride the shared fan-out like an option leg, and so does the index: the spot and the
        # forwards need it and no other screen may hold it (finding live-read-without-own-subscription)
        key = (viewer, underlying, "futures")
        index_id = index_id_of(feed.ctx, underlying)
        # GC-UI F-3: and the strikes nearest the money of every listed option expiry, so each forward is the parity
        # forward a leg on that expiry is priced with (D-C33), not the spot fallback of an unsubscribed chain
        spot_now = live_spot(feed.ctx, underlying)
        forward_ids = _forward_hold_ids(feed.ctx, underlying, catalogue.option_expiries, spot_now, answered_at.date())
        FUTURES_LEASE.hold(feed, key, [c.instrument_id for c in catalogue.futures] + ([index_id] if index_id else [])
                           + forward_ids)
        streamed = FUTURES_LEASE.ids_of(key)
    spot_quote = None if ctx is None else _index_quote(ctx, underlying)
    spot = None if spot_quote is None or not is_live_price(spot_quote.ltp) else spot_quote.ltp
    reason: Literal["CATALOGUE_UNREADABLE", "CATALOGUE_EMPTY", "NOT_CONNECTED", "SPOT_MISSING"] | None
    if catalogue.unreadable:
        reason = "CATALOGUE_UNREADABLE"
    elif not catalogue.futures and not catalogue.option_expiries:
        reason = "CATALOGUE_EMPTY"
    elif ctx is None:
        reason = "NOT_CONNECTED"
    else:
        reason = None if spot is not None else "SPOT_MISSING"
    return FuturesOut(
        state="NOT_LIVE" if ctx is None else "LIVE", reason=reason, underlying=underlying,
        spot=None if spot is None else spot.quantize(PAISE),
        futures=[_future_ltp(ctx, underlying, c, streamed) for c in catalogue.futures],
        forwards=[_forward(ctx, underlying, e, spot_quote, answered_at, rate=rate, quality=quality)
                  for e in catalogue.option_expiries],
        answered_at=answered_at)


# ---- the depth read -------------------------------------------------------------------------------------------------

def _not_available(instrument_id: str, reason: DepthReason, read_at: datetime.datetime, **closed: Any) -> DepthOut:
    """No levels, with the reason. ``closed`` (market-closed answers only): ``market_closed``, ``last_price_at`` and
    the held day values."""
    fields: dict[str, Any] = {"day_open": None, "day_high": None, "day_low": None, "prev_close": None,
                              "last_trade_at": None, "day_stats_reason": None, **closed}
    return DepthOut(state="NOT_AVAILABLE", reason=reason, instrument_id=instrument_id, bids=[], asks=[],
                    read_at=read_at, **fields)


def _depth_blocker(feed: LiveFeed, instrument_id: str) -> DepthReason | None:
    """The first reason the feed cannot give this contract's depth now, or None."""
    status = feed.ctx.provider.status()
    if status.session_ended or not status.connected:
        return "NO_SESSION"
    if status.health is not DataHealth.AVAILABLE:
        return "FEED_STALE"
    return "NOT_STREAMING" if feed.fanout.subscriber_count(instrument_id) == 0 else None


def _paise(value: Decimal | None) -> Decimal | None:
    return None if value is None else value.quantize(PAISE)


def _day_fields(day: DayStatsAnswer) -> dict[str, Any]:
    """The four day values and the last trade time of ``day`` (null with ``day_stats_reason`` when it has none)."""
    stats = day.stats
    return {
        "day_open": None if stats is None else _paise(stats.day_open),
        "day_high": None if stats is None else _paise(stats.day_high),
        "day_low": None if stats is None else _paise(stats.day_low),
        "prev_close": None if stats is None else _paise(stats.prev_close),
        "last_trade_at": None if stats is None or stats.last_trade_ts is None else datetime.datetime.fromtimestamp(
            stats.last_trade_ts, IST),
        "day_stats_reason": day.reason}


def _depth_out(instrument_id: str, depth, day: DayStatsAnswer, read_at: datetime.datetime, *,  # noqa: PLR0913
               market_closed: bool = False, last_price_at: datetime.datetime | None = None) -> DepthOut:
    return DepthOut(
        state="AVAILABLE", reason=None, instrument_id=instrument_id,
        bids=[DepthLevelOut(price=lv.price.quantize(PAISE), quantity=lv.quantity) for lv in depth.bids],
        asks=[DepthLevelOut(price=lv.price.quantize(PAISE), quantity=lv.quantity) for lv in depth.asks],
        read_at=read_at, market_closed=market_closed, last_price_at=last_price_at, **_day_fields(day))


def _after_close(feed: LiveFeed, instrument_id: str, read_at: datetime.datetime) -> DepthOut | None:
    """ADR-200 (1)/(2), REQ-080 AC-7 (read-only), GC-BM F-20: while the market is closed the depth answer is ALWAYS
    the market-closed state (``market_closed`` true, the screen's one banner), never a live-rule reason such as
    FEED_STALE ("not fresh"): the held last depth and day values when the provider holds a sound snapshot; else no
    levels with the reason MARKET_CLOSED, plus the day values when held and the price's own time (Kite's book is empty
    before the open). A session that ended or a contract nobody streams holds nothing: MARKET_CLOSED, no values.
    None only in market hours: the live rules below then answer as before."""
    if not market_state(feed.ctx, read_at).closed:
        return None
    provider = feed.ctx.provider
    if provider.status().session_ended or feed.fanout.subscriber_count(instrument_id) == 0:
        return _not_available(instrument_id, "MARKET_CLOSED", read_at, market_closed=True)
    held = provider.depth_after_close(instrument_id, read_at)  # the interface method (base: None)
    depth, stats = (None, None) if held is None else held
    # ADR-200 (2): the price's own time (the session close outside hours), never a frame's
    own_at = provider.held_quote_time(instrument_id, read_at)
    day = DayStatsAnswer(stats) if stats is not None else DayStatsAnswer.unavailable(PACKET_WITHOUT_DAY_FIELDS)
    if depth is None or (not depth.bids and not depth.asks):
        fields = _day_fields(day) if stats is not None else {}
        return _not_available(instrument_id, "MARKET_CLOSED", read_at, market_closed=True, last_price_at=own_at,
                              **fields)
    return _depth_out(instrument_id, depth, day, read_at, market_closed=True, last_price_at=own_at)


def depth_answer(feed: LiveFeed | None, instrument_id: str, now: AnswerClock) -> DepthOut:
    """One contract's depth. Every answer state: no feed or session ended (NO_SESSION), the feed not healthy
    (FEED_STALE), nobody streams the contract (NOT_STREAMING), no full packet yet or a provider without depth
    (NO_DEPTH_RECEIVED: a quote-only packet is not "no liquidity"), both sides empty (DEPTH_EMPTY), levels (AVAILABLE).
    The day values come from the provider's own ``latest_day_stats`` (an interface method, never a lookup that may
    fail open); when it has none, they are null WITH its reason (``day_stats_reason``), the depth still shown.
    A zero-priced or zero-quantity level never reaches here (``depth_from_levels`` drops it)."""
    if feed is None:
        return _not_available(instrument_id, "NO_SESSION", now())
    ctx = feed.ctx
    read_at = ctx.clock()
    held = _after_close(feed, instrument_id, read_at)
    if held is not None:
        return held
    blocker = _depth_blocker(feed, instrument_id)
    if blocker is not None:
        return _not_available(instrument_id, blocker, read_at)
    depth = ctx.provider.latest_depth(instrument_id, read_at)
    if depth is None:
        return _not_available(instrument_id, "NO_DEPTH_RECEIVED", read_at)
    if not depth.bids and not depth.asks:
        return _not_available(instrument_id, "DEPTH_EMPTY", read_at)
    return _depth_out(instrument_id, depth, ctx.provider.latest_day_stats(instrument_id, read_at), read_at)


# ---- routes ---------------------------------------------------------------------------------------------------------

def get_feed() -> LiveFeed | None:
    """The running app's shared feed (or None): tests override this dependency."""
    return live.current_feed()


def get_picker_reader() -> ChainReader:
    """The stored-catalogue seam of the strikes read: tests override this dependency with a fake catalogue."""
    return stored_chain


def get_futures_reader() -> FuturesReader:
    return stored_futures


# ---- the first cold read (issue 615) -------------------------------------------------------------------------------

def _may_wait(ctx: MarketContext) -> bool:
    """A frame can still arrive: the provider is connected and the market is open. A closed market never waits."""
    return ctx.provider.status().connected and not market_state(ctx, ctx.clock()).closed


def _wait_left(feed: LiveFeed, instrument_id: str, now: float) -> float:
    """How long a read may still wait for this contract: ``market_read.READ_WAIT_S`` counted from when it was FIRST held
    (by any read), never longer; 0 after that."""
    since = read_lease().first_held(feed, instrument_id)
    return market_read.READ_WAIT_S if since is None else max(0.0, since + market_read.READ_WAIT_S - now)


async def hold_for_spot(feed: LiveFeed | None, ctx: MarketContext | None, underlying: str) -> None:
    """Hold the index through the one read door until it has a live price or ``market_read.READ_WAIT_S`` has passed
    since it was first held: a read arriving while the first one still waits (or after it was cancelled, or while another
    read holds the index) waits for what is left; later reads answer at once, spot or no spot.
    Answer states: already priced -> no wait; nothing arrives -> the bound, then the caller's own no-spot answer; no
    feed, no context, unknown index, market closed or disconnected -> no wait (the caller reads the book as it is).
    Shared by the strikes read and leg-edit; ready-made has its own bounded hold (``routes.ready_made``)."""
    if feed is None or ctx is None or not _may_wait(ctx):
        return
    index_id = index_id_of(ctx, underlying)
    if index_id is None:
        return

    def priced_index(quote: NormalizedQuote | None) -> bool:
        return quote is not None and quote.ltp is not None and is_live_price(quote.ltp)

    await read_quotes(feed, [index_id], lambda: ctx.provider.underlying_quote(underlying), priced_index,
                      lambda: ctx.provider.status().connected,
                      _wait_left(feed, index_id, asyncio.get_running_loop().time()))


async def hold_for_window(feed: LiveFeed | None, underlying: str, expiry: datetime.date, width: int,
                          catalogue: ChainCatalogue) -> None:
    """Issue 615: before the strikes read answers, wait (ONE deadline) for the spot, then for a quote of every contract
    of the window around it. A quote that arrived with no price counts as answered (an illiquid strike must not make
    every read wait); a contract the provider does not know is not waited for. A contract is waited for only until
    ``READ_WAIT_S`` after it was first held: later reads of a held set answer at once. The window is held even when the
    spot already was. No spot at the deadline: no window wait (the list is then '-' everywhere, AC-5). Catalogue not
    readable for this expiry: nothing to wait for."""
    if feed is None or _catalogue_reason(catalogue, expiry) is not None:
        return
    ctx = feed.ctx
    if not _may_wait(ctx):
        return
    loop = asyncio.get_running_loop()
    start = loop.time()
    deadline = start + market_read.READ_WAIT_S
    await hold_for_spot(feed, ctx, underlying)
    grid = strike_grid(catalogue)
    centre = _centre_of(grid, _index_quote(ctx, underlying))
    if centre.spot is None:
        return
    ids = [c.instrument_id for c in _window_contracts(catalogue, window_around(grid, centre.anchor, width))]
    now = loop.time()
    left = {i: _wait_left(feed, i, now) for i in ids}
    waited = frozenset(i for i in ids if left[i] > 0)
    taken = [i for i in ids if read_lease().first_held(feed, i) is None]

    try:
        await read_quotes(feed, ids,
                          lambda: {q.instrument_id for q in ctx.provider.option_chain_snapshot(underlying, expiry)},
                          lambda arrived: arrived.issuperset(waited), lambda: ctx.provider.status().connected,
                          max(0.0, min(deadline - now, max((left[i] for i in waited), default=0.0))),
                          done_known=lambda arrived, known: known & waited <= arrived)
    finally:  # also on cancellation: this request's deadline is these contracts' bound
        read_lease().count_from(feed, taken, start)


@router.get(STRIKES_PATH, response_model=StrikesOut)
async def leg_picker_strikes(  # noqa: PLR0913 - one query parameter or seam each
        underlying: Annotated[Underlying, Query()],
        expiry: Annotated[datetime.date, Query()],
        feed: Annotated[LiveFeed | None, Depends(get_feed)],
        now: Annotated[AnswerClock, Depends(get_answer_clock)],
        reader: Annotated[ChainReader, Depends(get_picker_reader)],
        viewer: Annotated[str, Depends(current_user_ref)],
        calc_settings: Annotated[Mapping[str, Decimal], Depends(get_calc_settings)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        width: Annotated[int | None, Query(description="strikes either side of ATM: one of the answer's widths; none = "
                                                       "the first")] = None,
) -> StrikesOut:
    widths = calc.leg_picker_widths(calc_settings)  # REQ-167 AC-5: the settings in force now, read per request
    chosen = width_in_force(width, widths)  # a refused width never holds or waits
    catalogue = await reader(underlying, expiry)
    await hold_for_window(feed, underlying, expiry, chosen, catalogue)
    return strikes_answer(feed, underlying, expiry, chosen, catalogue, now, viewer, widths=widths,
                          quick_picks=calc.quick_pick_distances(calc_settings),
                          quality=DEFAULT_QUALITY if ctx is None else ctx.forward_quality,
                          rate=DEFAULT_RATE if ctx is None else ctx.rate)


@router.get(FUTURES_PATH, response_model=FuturesOut)
async def leg_picker_futures(  # noqa: PLR0913 - one dependency each
        underlying: Annotated[Underlying, Query()],
        feed: Annotated[LiveFeed | None, Depends(get_feed)],
        now: Annotated[AnswerClock, Depends(get_answer_clock)],
        reader: Annotated[FuturesReader, Depends(get_futures_reader)],
        viewer: Annotated[str, Depends(current_user_ref)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
) -> FuturesOut:
    return futures_answer(feed, underlying, await reader(underlying), now, viewer,
                          quality=DEFAULT_QUALITY if ctx is None else ctx.forward_quality,
                          rate=DEFAULT_RATE if ctx is None else ctx.rate)


@router.get(DEPTH_PATH, response_model=DepthOut)
async def leg_picker_depth(
        instrument_id: Annotated[InstrumentId, Query()],
        feed: Annotated[LiveFeed | None, Depends(get_feed)],
        now: Annotated[AnswerClock, Depends(get_answer_clock)],
) -> DepthOut:
    return depth_answer(feed, instrument_id, now)
