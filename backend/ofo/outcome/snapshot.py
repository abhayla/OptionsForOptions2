"""One consistent market snapshot for a strategy, read from a ``MarketDataProvider`` (W-063 step 2).

The snapshot holds, read at ONE provider time: each leg's listed contract and quote, the index spot quote, each
expiry's forward (ADR-061) and the provider status. Nothing here computes a P&L; a stale or unavailable input is kept
with its health so the outcome service labels or refuses it (W-059/W-060), never computes it silently.

Answer states per input (run-discipline B4 (d)):

- leg instrument not in the provider's master: ``LegMarket.contract`` None, ``problem`` "unknown instrument".
- leg contract expired (its expiry date is before the valuation date, or the forward says the expiry close passed):
  ``problem`` "expired".
- leg with no quote yet: ``quote`` None (the outcome labels it "no live quote").
- forward refused (spot missing/unhealthy, expired, absurd chain): ``forward_errors[expiry]`` holds the reason.
- spot fallback: the ``ExpiryForward`` itself carries "estimated from spot".
- an expiry's chain: ``chains[expiry]`` holds every quote read for it (empty mapping when no leg expiry was read).

Standard library only.
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from ofo.engine.legs import Instrument
from ofo.errors.explanations import ExplanationText, render_explanation
from ofo.instruments.models import Contract, ListedContract
from ofo.marketdata.feed_health import market_closed_for
from ofo.marketdata.forward import ExpiryForward, ForwardQuality, ForwardUnavailable, parity_forward
from ofo.marketdata.provider import MarketDataProvider, NotSupported, ProviderStatus
from ofo.marketdata.quote import NormalizedQuote
from ofo.marketdata.shared_compute import FeedScope, call_shared
from ofo.timeutil import EXPIRY_CLOSE


def contract_id(lc: ListedContract) -> str:
    return f"{lc.contract.exchange_segment}:{lc.contract.exchange_token}"


@dataclass(frozen=True)
class LegMarket:
    instrument_id: str
    contract: ListedContract | None
    quote: NormalizedQuote | None
    problem: ExplanationText | None = None  # a catalogue render (W-066)
    waiting: bool = False  # ADR-353: no quote because the contract has not traded today


@dataclass(frozen=True)
class MarketSnapshot:
    underlying: str
    valuation: datetime.datetime
    rate: Decimal
    status: ProviderStatus
    spot: NormalizedQuote | None
    legs: Mapping[str, LegMarket]
    forwards: Mapping[datetime.date, ExpiryForward]
    forward_errors: Mapping[datetime.date, ExplanationText] = field(default_factory=dict)
    #: ADR-077: the kept last quote TIME of each input (spot index, legs) that holds no quote now; never a price.
    ended_times: Mapping[str, datetime.datetime] = field(default_factory=dict)
    #: REQ-106 AC-1 / REQ-027 (Q254): each read expiry's chain quotes, kept so the outcome finds the ATM strike (nearest
    #: that expiry's forward) and solves its CE and PE IV for the expected move; read at the same instant as the rest.
    chains: Mapping[datetime.date, tuple[NormalizedQuote, ...]] = field(default_factory=dict)
    #: ADR-200 / ADR-119: the market is closed at ``valuation`` by the provider's own market-state answer
    #: (``feed_health.market_closed_for``, the one every quote health reads). Then a STALE quote is the last close
    #: held from the session (priced for planning, labelled by the market-closed banner), never a live price.
    market_closed: bool = False
    #: D-64: the clock reading the snapshot was read at (the real time, not the newest frame's instant): the one time
    #: the expired and after-the-close decisions are made on. None = unknown (a hand-built snapshot).
    clock: datetime.datetime | None = None


#: A leg is one of the three engine types; any other catalogue row (the index rows) is not a leg.
_LEG_TYPES = frozenset(i.value for i in Instrument)


def _parity_forward(chain, spot, expiry, valuation, rate, quality):  # noqa: PLR0913
    """The shared figure: the engine's parity forward, keyed by exactly these arguments (every quote of ``chain`` in
    full, the spot quote, the expiry, the instant, the rate and the forward quality settings; #519, REQ-167)."""
    return parity_forward(chain, spot, expiry, valuation, rate, quality)


def _forward(chain, spot, expiry, at, where):
    """One expiry's forward; with ``shared`` computed once per (feed owner, underlying, expiry, snapshot instant, every
    argument of the engine call, the forward quality settings included). A refused forward raises and is never cached
    (the next reader tries again). The chain is ordered by instrument id, so the order a chain is read in never splits
    the entry."""
    shared, underlying = where
    instant, rate, quality = at
    quotes = tuple(sorted(chain, key=lambda q: q.instrument_id))
    scope = (underlying, expiry, instant, None)
    return call_shared(shared, scope, _parity_forward, quotes, spot, expiry, instant, rate, quality)


#: D-C33 (GC-UI checker 2026-10-28): the strikes nearest the money held per leg expiry, CE and PE each, so the chain an
#: outcome hands to ``parity_forward`` has ADR-061's 3+ two-sided strikes (5 leaves room for 2 one-sided or crossed).
#: Feed load: 2 x 5 = 10 contracts per distinct leg expiry of a followed strategy (a calendar: 20), shared on the one
#: fan-out with every other holder (the strike drawer's lease holds the same contracts when it is open).
FORWARD_STRIKES = 5


def forward_strike_ids(master, underlying: str, legs: list[str], spot: Decimal | None,
                       n: int = FORWARD_STRIKES) -> list[str]:
    """The CE and PE ids of the ``n`` strikes nearest the money of every leg expiry of ``legs`` (instrument ids).

    The money is ``spot`` when there is a live one, else the middle leg strike of that expiry (the index may not stream
    yet when the strategy is first followed). An unknown leg, a future, an expired or other-underlying leg adds
    nothing; the legs themselves are not repeated. Pure: the caller holds the ids on the feed (D-C33's RCA: the live
    provider's chain snapshot is the book, which holds only subscribed contracts, so with only the legs held the
    forward fell back to spot while the chain was live)."""
    by_id = {contract_id(lc): lc for lc in master}
    leg_strikes: dict[datetime.date, list[Decimal]] = {}
    for iid in legs:
        lc = by_id.get(iid)
        if lc is None or lc.contract.name != underlying or lc.contract.expiry is None:
            continue
        if lc.contract.instrument_type not in (Instrument.CE.value, Instrument.PE.value) or lc.contract.strike is None:
            continue
        leg_strikes.setdefault(lc.contract.expiry, []).append(lc.contract.strike)
    pairs: dict[tuple[datetime.date, Decimal, str], str] = {}
    for iid, lc in by_id.items():
        c = lc.contract
        if (c.name == underlying and c.expiry in leg_strikes and c.strike is not None
                and c.instrument_type in (Instrument.CE.value, Instrument.PE.value)):
            pairs[(c.expiry, c.strike, c.instrument_type)] = iid
    out: list[str] = []
    for expiry, strikes in sorted(leg_strikes.items()):
        centre = spot if spot is not None else sorted(strikes)[len(strikes) // 2]
        listed = sorted({k for (e, k, _t) in pairs if e == expiry}, key=lambda k: (abs(k - centre), k))
        for k in listed[:n]:
            for t in (Instrument.CE.value, Instrument.PE.value):
                iid = pairs.get((expiry, k, t))
                if iid is not None and iid not in legs and iid not in out:
                    out.append(iid)
    return out


def snapshot_instant(clock: datetime.datetime, quotes) -> datetime.datetime:
    """The one instant of an answer: the latest frame time among the quotes actually read, never later than ``clock``.
    Every figure (IV, Greeks, forward, the strategy's P&L) is valued at it, so two readers of one snapshot share every
    figure whatever their clocks say; with no quote read it is the clock."""
    times = [q.timestamp for q in quotes if q is not None]
    return min(clock, max(times)) if times else clock


def _expired(expiry: datetime.date, clock: datetime.datetime) -> bool:
    """Judged on the REAL clock, never the frame time: after the close no contract is valued with time left."""
    return expiry < clock.date() or datetime.datetime.combine(expiry, EXPIRY_CLOSE) <= clock


def _leg_quote(provider: MarketDataProvider, underlying: str, instrument_id: str, contract: Contract,
               chain: list[NormalizedQuote]) -> NormalizedQuote | None:
    """A leg's own quote: an option's from its expiry's chain; a FUTURE's from ``futures_quote`` (the chain holds CE and
    PE only, so a future was never found there and was never priced: finding live-read-without-own-subscription, I-12).
    A provider with no futures quote, or one that answers another instrument, gives no quote (never a stand-in)."""
    if contract.instrument_type == Instrument.FUT.value:
        try:
            quote = provider.futures_quote(underlying, contract.expiry)
        except NotSupported:
            return None
        return quote if quote is not None and quote.instrument_id == instrument_id else None
    return next((q for q in chain if q.instrument_id == instrument_id), None)


def read_snapshot(provider: MarketDataProvider, underlying: str, instrument_ids: list[str],  # noqa: PLR0913
                  valuation: datetime.datetime, rate: Decimal, shared: FeedScope | None = None, *,
                  quality: ForwardQuality) -> MarketSnapshot:
    """Read every input the outcome needs from ``provider`` in one pass (one status, one spot, one chain/expiry).

    ``valuation`` is the clock reading; the snapshot's own ``valuation`` is the one snapshot instant (the latest frame
    time read, capped at the clock). ``shared`` (REQ-050, ADR-053): a :class:`FeedScope`; each expiry's forward is then
    computed once per feed snapshot, with the feed owner and ``quality`` (the forward settings in force, required) in
    the key."""
    if not isinstance(provider, MarketDataProvider):
        raise ValueError(f"provider must be a MarketDataProvider, got {provider!r}")
    status = provider.status()
    spot = provider.underlying_quote(underlying)
    master = {contract_id(lc): lc for lc in provider.instrument_master()}
    chains: dict[datetime.date, list[NormalizedQuote]] = {}
    legs: dict[str, LegMarket] = {}
    for iid in instrument_ids:
        lc = master.get(iid)
        if lc is None or lc.contract.instrument_type not in _LEG_TYPES:  # an INDEX row is not a leg (REQ-001 AC-2)
            legs[iid] = LegMarket(iid, None, None, render_explanation("outcome_why_unknown_instrument"))
            continue
        c = lc.contract
        if c.name != underlying:
            legs[iid] = LegMarket(iid, lc, None, render_explanation("outcome_why_other_underlying", contract_on=c.name,
                                                              underlying=underlying))
            continue
        if c.expiry is None or _expired(c.expiry, valuation):
            legs[iid] = LegMarket(iid, lc, None, render_explanation("outcome_why_expired"))
            continue
        if c.expiry not in chains:
            chains[c.expiry] = provider.option_chain_snapshot(underlying, c.expiry)
        quote = _leg_quote(provider, underlying, iid, c, chains[c.expiry])
        asks = None if quote is not None else getattr(provider, "awaiting_first_trade", None)
        legs[iid] = LegMarket(iid, lc, quote, waiting=asks is not None and asks(iid) is True)
    instant = snapshot_instant(valuation, [spot, *(q for chain in chains.values() for q in chain)])
    forwards: dict[datetime.date, ExpiryForward] = {}
    errors: dict[datetime.date, str] = {}
    for expiry, chain in chains.items():
        try:
            forwards[expiry] = _forward(chain, spot, expiry, (instant, rate, quality), (shared, underlying))
        except ForwardUnavailable:
            errors[expiry] = render_explanation("outcome_why_forward")  # the cause goes to no user
    ended: dict[str, datetime.datetime] = {}
    index_id = getattr(provider, "index_id", lambda _u: None)(underlying)
    for iid in [*instrument_ids, *([index_id] if index_id else [])]:
        held = spot if iid == index_id else (legs[iid].quote if iid in legs else None)
        t = provider.last_quote_time(iid) if held is None else None
        if t is not None:
            ended[iid] = t
    return MarketSnapshot(underlying, instant, rate, status, spot, legs, forwards, errors, ended,
                          {expiry: tuple(chain) for expiry, chain in chains.items()},
                          market_closed=market_closed_for(provider, valuation), clock=valuation)
