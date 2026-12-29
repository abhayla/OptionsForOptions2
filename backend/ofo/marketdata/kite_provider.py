"""The Kite implementation of ``MarketDataProvider`` (W-059). The only module that joins Kite frames to the product.

Frames come in through ``on_frame`` (the live socket in ``ofo_app.kite_ws`` or a recording replay calls it with the
same bytes); identity comes from the catalogue's per-broker table (``BrokerRef('zerodha', instrument_token)``, ADR-050);
health comes from the feed's state (``feed_health``), never a contract's own age. Standard library only, no clock of
its own (times are passed in), never places or sends an order.

Field mapping (F-29): bid = depth buy[0], ask = depth sell[0], 0 means absent (None); exchange time is epoch seconds
and gets IST attached; Kite sends no OI change, IV or Greeks, so those are None here.
"""
from __future__ import annotations

import datetime
import json
import logging
from collections import Counter
from typing import Callable, Iterable, Sequence

from ofo.engine.executable_price import Depth, depth_from_levels
from ofo.engine.legs import Instrument
from ofo.instruments.models import BSE_FO, BSE_INDEX, INDEX_ROWS, NSE_FO, NSE_INDEX, ZERODHA, ListedContract
from ofo.market_calendar import is_market_open, last_close, session_open
from ofo.marketdata.health import CLOCK_SKEW_TOLERANCE
from ofo.marketdata.feed_health import FeedState, QuoteBook
from ofo.marketdata.kite_frames import RawTick, day_stats_of, parse_frame
from ofo.marketdata.provider import (
    DayStatsAnswer,
    MarketDataProvider,
    NotSupported,
    ProviderStatus,
    QuoteListener,
)
from ofo.marketdata.quote import NormalizedQuote, SourceMetadata
from ofo.settings import calc
from ofo.settings import defaults as settings_defaults
from ofo.rules.inputs import DataHealth
from ofo.timeutil import IST_UNNAMED as IST

SOURCE = SourceMetadata(provider="zerodha-kite", feed_id="kite-ws-full")

# Index identity (REQ-072 AC-1, W-060): the NIFTY 50 and SENSEX rows come from the catalogue's NSE_INDEX / BSE_INDEX
# segments through the per-broker table, like every option; there is no token table here. INDIA VIX is not in AC-1.
_EXCHANGE_OF_SEGMENT = {NSE_FO: "NSE", BSE_FO: "BSE", NSE_INDEX: "NSE", BSE_INDEX: "BSE"}


def _ist(epoch_seconds: int) -> datetime.datetime:
    return datetime.datetime.fromtimestamp(epoch_seconds, IST)


log = logging.getLogger(__name__)


def _after_close(at: datetime.datetime) -> bool:
    """True after the close of a trading day (15:30:00 itself is not after it), until midnight (IST)."""
    close = last_close(at)
    return close is not None and at > close and not is_market_open(at) \
        and close.date() == at.astimezone(close.tzinfo).date()


class KiteProvider(MarketDataProvider):
    def __init__(self, listed: Iterable[ListedContract], *, clock: Callable[[], datetime.datetime],
                 feed: FeedState | None = None, trade_time_required: bool = True) -> None:
        self._clock = clock  # injected: the provider never reads the wall clock itself
        self._master = list(listed)
        self._by_token: dict[int, ListedContract] = {}
        self._token_of: dict[str, int] = {}
        for lc in self._master:
            token = int(lc.ref(ZERODHA).broker_token)
            self._by_token[token] = lc
            self._token_of[self._contract_id(lc)] = token
        # underlying name or index name -> the index contract id, from the catalogue rows only
        self._index_id: dict[str, str] = {}
        for lc in self._master:
            key = (lc.contract.exchange_segment, lc.contract.exchange_token)
            if key in INDEX_ROWS:
                name, underlying = INDEX_ROWS[key]
                self._index_id[name] = self._index_id[underlying] = self._contract_id(lc)
        # (underlying name, expiry) -> the listed future's contract id, from the catalogue rows only (REQ-080 AC-6)
        self._future_id: dict[tuple[str, datetime.date], str] = {
            (lc.contract.name, lc.contract.expiry): self._contract_id(lc)
            for lc in self._master if lc.contract.instrument_type == "FUT"}
        # the registry's windows until the first request or tick applies the ones in force (``FeedState.apply_windows``)
        self.feed = feed or FeedState(windows=calc.feed_windows(settings_defaults()))
        self.book = QuoteBook(self.feed, trade_time_required=trade_time_required)
        self._listener: QuoteListener | None = None
        self._wanted: set[int] = set()
        # what Kite was last told (gate 4a D-1): the changes sent are wanted - sent and sent - wanted, computed at the
        # send, so a token released and taken again before the send is never unsubscribed on the wire
        self._sent: set[int] = set()
        self._released: set[int] = set()  # Kite was told to drop these: a late tick never brings a quote back
        self.counters: Counter = Counter()
        self._untraded_noted: tuple[datetime.date | None, set[tuple[str, bool]]] = (None, set())  # #1023 log

    @staticmethod
    def _contract_id(lc: ListedContract) -> str:
        return f"{lc.contract.exchange_segment}:{lc.contract.exchange_token}"

    # ---- inbound: the socket's answer states, each counted -------------------------------------------------
    def on_frame(self, data: bytes, received_at: datetime.datetime) -> list[NormalizedQuote]:
        """A binary message: a data frame or a heartbeat. Returns the quotes it produced, in order."""
        result = parse_frame(data)
        if result.malformed == 0:  # only a well-formed frame or a heartbeat is activity
            # #513 item 1: live data means a tick for a token somebody holds now; a frame of only released or unknown
            # tokens (Kite keeps sending them for a moment) proves the link, like a heartbeat, never prices
            if any(t.token in self._wanted for t in result.ticks):
                self.feed.on_data(received_at)
            else:
                self.feed.on_activity(received_at)
        self.counters["frames"] += 1
        self.counters["heartbeats"] += result.heartbeat
        self.counters["unknown_packets"] += result.unknown_packets
        self.counters["unsupported_segment"] += result.unsupported_segment
        self.counters["malformed"] += result.malformed
        out = []
        for tick in result.ticks:
            if tick.token in self._released:
                self.counters["released_tick"] += 1
                continue
            quote = self._quote_of(tick, received_at)
            if quote is None:
                continue
            depth = self._depth_of(tick)  # never raises: a bad depth is counted and the quote still lands
            day = day_stats_of(tick)
            if tick.token not in self._wanted:  # fail closed: a token nobody holds never reaches the book or a listener
                # parked: kept only for a re-take before the send
                if not self.book.update_parked(quote, depth, day, tick.last_trade_ts):
                    self.counters["unwanted_tick"] += 1
                continue
            self.counters["ticks"] += 1
            self.book.update(quote, depth, day, tick.last_trade_ts)
            self._note_untraded(tick, quote.instrument_id, received_at)
            out.append(quote)
            served = self._with_health(quote, received_at) if self._listener is not None else None
            if served is not None:  # ADR-330 (39): the push carries what the book serves, never the raw frame
                self._listener(served)
        return out

    def _note_untraded(self, tick: RawTick, instrument_id: str, received_at: datetime.datetime) -> None:
        """#1023 measurement, log only: does Kite stamp a packet today while the option has not traded today? At most
        two lines per contract per day (stamped before / since today's open). WARNING: the web app drops INFO."""
        if not self.book.awaiting_first_trade(instrument_id, received_at):
            return
        today = received_at.astimezone(IST).date()
        if self._untraded_noted[0] != today:
            self._untraded_noted = (today, set())
        opened = session_open(received_at)
        stamped = bool(opened and tick.exchange_ts and tick.exchange_ts >= opened.timestamp())
        if (instrument_id, stamped) in self._untraded_noted[1]:
            return
        self._untraded_noted[1].add((instrument_id, stamped))
        log.warning("untraded packet %s exchange=%s last_trade=%s received=%s stamped_since_open=%s",
                    instrument_id, tick.exchange_ts, tick.last_trade_ts, received_at.isoformat(), stamped)

    def _quote_of(self, tick: RawTick, received_at: datetime.datetime) -> NormalizedQuote | None:
        """The tick as a quote, or None with the reason counted."""
        try:
            quote = self.normalise(tick, received_at)
        except (ValueError, KeyError):  # unknown instrument type / segment, invalid value: skip, never raise
            self.counters["unmappable"] += 1
            return None
        if quote is None:
            self.counters["unmapped_token"] += 1
            return None
        return quote if self._has_price_time(tick, quote, received_at) else None

    def _has_price_time(self, tick: RawTick, quote: NormalizedQuote, received_at: datetime.datetime) -> bool:
        """False for a frame that is no price: after the close (ADR-200 (2)) neither its arrival time (#771) nor a time
        that has not happened yet (#773) is a price time."""
        ahead = bool(tick.exchange_ts) and quote.timestamp - received_at > CLOCK_SKEW_TOLERANCE
        if ahead:  # in market hours the health rule refuses it; counted and said, so a slow PC clock shows here
            if not self.counters["future_stamp"]:
                log.warning("a price is stamped ahead of this computer's clock: check the clock")
            self.counters["future_stamp"] += 1
        if (tick.exchange_ts and not ahead) or not _after_close(received_at):
            return True
        self.counters["future_after_close" if ahead else "untimed_after_close"] += 1
        return False

    def _depth_of(self, tick: RawTick) -> Depth | None:
        """The full frame's depth; None for a packet without one (a quote / ltp packet is not 'no liquidity').
        Never raises: unusable, unsorted or crossed depth is counted (``unmappable``), the quote still lands."""
        if tick.depth_unusable:
            self.counters["unmappable"] += 1
            return None
        if tick.depth_bids is None or tick.depth_asks is None:
            return None
        try:
            return depth_from_levels(tick.depth_bids, tick.depth_asks)
        except ValueError:
            self.counters["unmappable"] += 1
            return None

    def latest_depth(self, instrument_id: str, now: datetime.datetime | None = None) -> Depth | None:
        """ADR-080 (3): the 5-level depth the Execute price walks, or None (see ``QuoteBook.latest_depth``)."""
        return self.book.latest_depth(instrument_id, self._now() if now is None else now)

    def awaiting_first_trade(self, instrument_id: str, now: datetime.datetime | None = None) -> bool:
        """ADR-353: held, but not traded today (see ``QuoteBook.awaiting_first_trade``)."""
        return self.book.awaiting_first_trade(instrument_id, self._now() if now is None else now)

    def held_quote_time(self, instrument_id: str, now: datetime.datetime | None = None) -> datetime.datetime | None:
        """ADR-200 (4): the held quote's own time (exchange time), for the market-closed label only."""
        quote = self.book.get(instrument_id, self._now() if now is None else now)
        return None if quote is None else quote.price_at

    def held_quote(self, instrument_id: str, now: datetime.datetime | None = None) -> NormalizedQuote | None:
        """The held quote of ONE instrument with its health (the book's own read, no chain copy): the background
        role's cheap "did this leg tick?" test. None when nothing is held for it."""
        return self.book.get(instrument_id, self._now() if now is None else now)

    def depth_after_close(self, instrument_id: str, now: datetime.datetime | None = None):
        """READ-ONLY popup (REQ-080 AC-7, ADR-200 (1)): see ``QuoteBook.depth_after_close``; never an order input."""
        return self.book.depth_after_close(instrument_id, self._now() if now is None else now)

    def latest_day_stats(self, instrument_id: str, now: datetime.datetime | None = None) -> DayStatsAnswer:
        """REQ-080 AC-7: open / high / low / previous close / last trade time of the latest packet, or the reason."""
        return self.book.latest_day_stats(instrument_id, self._now() if now is None else now)

    def on_text(self, message: str) -> None:
        """A text message (order update or error): counted by type only, nothing stored."""
        try:
            kind = json.loads(message).get("type", "other")
        except (ValueError, AttributeError):
            kind = "unparsed"
        self.counters[f"text:{kind if isinstance(kind, str) else 'other'}"] += 1

    def on_connected(self, now: datetime.datetime) -> None:
        self.feed.on_connected(now)

    def on_disconnected(self, now: datetime.datetime) -> None:
        self.feed.on_disconnected(now)

    def set_capped(self, capped: bool) -> None:
        self.feed.set_capped(capped)

    def on_session_ended(self, now: datetime.datetime) -> None:
        self.feed.on_session_ended(now)

    # ---- normalisation ---------------------------------------------------------------------------------------
    def normalise(self, tick: RawTick, received_at: datetime.datetime) -> NormalizedQuote | None:
        ts = _ist(tick.exchange_ts) if tick.exchange_ts else received_at.astimezone(IST)
        lc = self._by_token.get(tick.token)
        if lc is None:
            return None
        c = lc.contract
        index = INDEX_ROWS.get((c.exchange_segment, c.exchange_token))
        if index is not None:
            return NormalizedQuote(
                instrument_id=self._contract_id(lc), underlying=index[1], exchange=_EXCHANGE_OF_SEGMENT[c.exchange_segment],
                segment=c.exchange_segment, instrument_type=None, expiry=None, strike=None, ltp=tick.ltp, bid=None,
                ask=None, volume=None, oi=None, oi_change=None, iv=None, delta=None, gamma=None, theta=None, vega=None,
                timestamp=ts, source=SOURCE, health=DataHealth.AVAILABLE)
        if c.is_index():  # an index segment row outside AC-1's two: never priced
            return None
        return NormalizedQuote(
            instrument_id=self._contract_id(lc), underlying=c.name, exchange=_EXCHANGE_OF_SEGMENT[c.exchange_segment],
            segment=c.exchange_segment, instrument_type=Instrument(c.instrument_type), expiry=c.expiry,
            strike=None if c.instrument_type == "FUT" else c.strike, ltp=tick.ltp, bid=tick.bid, ask=tick.ask,
            volume=tick.volume, oi=tick.oi, oi_change=None, iv=None, delta=None, gamma=None, theta=None,
            vega=None, timestamp=ts, source=SOURCE, health=DataHealth.AVAILABLE)

    def _with_health(self, quote: NormalizedQuote, now: datetime.datetime) -> NormalizedQuote | None:
        """What the book serves for this instrument now (its health, its frozen close), or None: the book holds it
        back (awaiting its seed, rejected, hidden) and the push carries nothing. Never the raw frame, which would
        reach a listener as health AVAILABLE with no rule having called it so. The history recorder takes the same
        push: its bars need AVAILABLE, so it too records only what the book serves."""
        return self.book.get(quote.instrument_id, now)

    # ---- MarketDataProvider ----------------------------------------------------------------------------------
    def subscribe(self, instrument_ids: Sequence[str]) -> None:
        unknown = [i for i in instrument_ids if i not in self._token_of]
        if unknown:  # validate everything first: a bad id subscribes nothing
            raise KeyError(f"no Kite token for instrument(s) {unknown[:5]!r}")
        for i in instrument_ids:
            token = self._token_of[i]
            if token not in self._wanted:
                self._wanted.add(token)
                self._released.discard(token)
                self.book.restore(i)  # released and taken again before the send: Kite never stopped sending it
                self.counters["vendor_subscribe"] += 1

    def unsubscribe(self, instrument_ids: Sequence[str]) -> None:
        for i in instrument_ids:
            self.book.park(i)  # unreadable at once (no stale price outlives the subscription); restored if retaken
            token = self._token_of.get(i)
            if token in self._wanted:
                self._wanted.discard(token)

    def last_quote_time(self, instrument_id: str) -> datetime.datetime | None:
        return self.book.ended_time(instrument_id)

    def subscribed_tokens(self) -> list[int]:
        return sorted(self._wanted)

    def drain_subscription_changes(self) -> tuple[list[int], list[int]]:
        """(tokens to subscribe, tokens to unsubscribe): the NET difference between what is wanted now and what Kite
        was last told; the socket sends them and Kite is then taken to hold exactly what is wanted. A token in both
        call histories (released and taken again, or taken and released) is in neither list."""
        added = sorted(self._wanted - self._sent)
        removed = sorted(self._sent - self._wanted)
        for token in self._sent - self._wanted:
            self._released.add(token)
        for i in self.book.parked_ids():  # released for good now: never restored, its time stays kept
            if self._token_of.get(i) not in self._wanted:
                self.book.forget_parked(i)
        self._sent = set(self._wanted)
        return added, removed

    def live_quote_stream(self, listener: QuoteListener) -> None:
        self._listener = listener

    def option_chain_snapshot(self, underlying: str, expiry: datetime.date) -> list[NormalizedQuote]:
        now = self._now()
        return [q for q in self.book.quotes(now) if q.underlying == underlying and q.expiry == expiry
                and q.instrument_type in (Instrument.CE, Instrument.PE)]

    def instrument_master(self) -> list[ListedContract]:
        return list(self._master)

    def underlying_quote(self, underlying: str) -> NormalizedQuote | None:
        instrument_id = self._index_id.get(underlying)
        return None if instrument_id is None else self.book.get(instrument_id, self._now())

    def index_id(self, underlying: str) -> str | None:
        """The catalogue id ("NSE_INDEX:1001" / "BSE_INDEX:1") of an index by its name or underlying name."""
        return self._index_id.get(underlying)

    def futures_quote(self, underlying: str, expiry: datetime.date) -> NormalizedQuote | None:
        """The listed future's quote from the platform's own feed (a held subscription, like an option leg); None when
        the catalogue lists no such future or nobody holds it, so no tick has reached the book."""
        instrument_id = self._future_id.get((underlying, expiry))
        return None if instrument_id is None else self.book.get(instrument_id, self._now())
    def historical(self, instrument_id: str, start: datetime.datetime, end: datetime.datetime) -> list[NormalizedQuote]:
        raise NotSupported("historical data is not offered in V1")

    def status(self) -> ProviderStatus:
        now = self._now()
        return ProviderStatus(self.feed.health(now), self.feed.connected, self.feed.session_ended)

    def source_metadata(self) -> SourceMetadata:
        return SOURCE

    def _now(self) -> datetime.datetime:
        return self._clock()
