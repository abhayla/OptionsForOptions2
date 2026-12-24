"""PROOF (no fix): a leg held overnight reads YESTERDAY's last trade as a live price until its first trade today.

The rule to hold: no stop, target or suggestion is judged on a price whose last trade is before today's open.
The REAL pieces: ``KiteProvider`` (frame parser, ``QuoteBook``, ``FeedState``), the ``FanOut``, the paper stop monitor
running its own loop (``run_forever``) on the real database. Faked: the Kite frames and the clock.
"""
from __future__ import annotations

import datetime
import struct
from decimal import Decimal

import pytest
from ofo.marketdata.fanout import FanOut
from ofo.timeutil import IST
from ofo_app import catalogue_store, paper_monitor
from ofo_app import paper_trigger_store as triggers
from ofo_app.live_market import KiteProvider, listed_for_kite
from ofo_app.live_push import LiveFeed
from ofo_app.routes.outcome import MarketContext
from test_paper_monitor import _monitor, _stops, _strategy, db  # noqa: F401 - db is a fixture

D = Decimal
YESTERDAY = datetime.datetime(2026, 10, 7, 15, 29, 50, tzinfo=IST)  # Wednesday, the last trade
TODAY = datetime.datetime(2026, 10, 8, 9, 15, 5, tzinfo=IST)  # Thursday, five seconds after the open
STOP = D("120.00")
CLOSE_BEYOND = "130.00"


def _message(body: bytes) -> bytes:
    return (1).to_bytes(2, "big") + len(body).to_bytes(2, "big") + body


def _option(token: int, ltp: str, last_trade: datetime.datetime, exchange: datetime.datetime) -> bytes:
    """Kite's 184-byte full packet: the last TRADE time (44:48) and the packet's exchange time (60:64) are separate."""
    paise = int(D(ltp) * 100)
    head = struct.pack(">11i", token, paise, 65, paise, 1000, 0, 0, 0, 0, 0, paise)
    times = struct.pack(">5i", int(last_trade.timestamp()), 1000, 0, 0, int(exchange.timestamp()))
    empty = b"\x00" * 12
    return _message(head + times + struct.pack(">iihh", 65, paise - 5, 1, 0) + empty * 4
                    + struct.pack(">iihh", 65, paise + 5, 1, 0) + empty * 4)


def _index(token: int, value: str, at: datetime.datetime) -> bytes:
    paise = int(D(value) * 100)
    return _message(struct.pack(">8i", token, paise, paise, paise, paise, paise, 0, int(at.timestamp())))


class Market:
    """The real provider and fan-out over the stored catalogue, on a clock the test moves."""

    def __init__(self, listed) -> None:
        self.at = YESTERDAY
        self.provider = KiteProvider(listed, clock=lambda: self.at)
        self.provider.on_connected(self.at)
        self.feed = LiveFeed(MarketContext(self.provider, lambda: self.at, D("0.065"), None), FanOut(self.provider))

    def token(self, key: str) -> int:
        return self.provider._token_of[key]

    def option(self, key: str, ltp: str, last_trade: datetime.datetime, exchange: datetime.datetime) -> None:
        self.provider.on_frame(_option(self.token(key), ltp, last_trade, exchange), self.at)

    def index(self, value: str) -> None:
        self.provider.on_frame(_index(self.token(self.provider.index_id("NIFTY")), value, self.at), self.at)

    def leg_prices(self, feed, underlying, keys):
        return paper_monitor.provider_prices(feed, underlying, keys)  # production's own reader


async def _run(monitor: paper_monitor.PaperMonitor, passes: int = 3) -> None:
    """The monitor's own loop for ``passes`` passes."""
    done = 0

    class Enough(Exception):
        pass

    async def sleep(_seconds: float) -> None:
        nonlocal done
        done += 1
        if done >= passes:
            raise Enough

    with pytest.raises(Enough):
        await monitor.run_forever(sleep=sleep)


async def _set_up(db):  # noqa: F811
    stored, ids, keys = await _strategy(db)  # SELL ids[0], BUY ids[1]
    catalogue = await catalogue_store.load_catalogue(db)
    market = Market(listed_for_kite(catalogue.all_entries()))
    return market, stored, ids, keys


async def _armed_and_running(db, market, stored, ids, keys):  # noqa: F811
    """Yesterday: the stop is armed and the monitor has loaded it, so the leg is held and listened to overnight."""
    await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", STOP, contract_id=ids[0]))
    monitor = _monitor(db, market)
    await monitor.step()
    return monitor


async def test_a_leg_stop_never_fires_on_a_packet_that_carries_yesterdays_last_trade(db):  # noqa: F811
    """09:15 today: the leg's book moves (a full packet arrives) but it has not traded: ltp is yesterday's."""
    market, stored, ids, keys = await _set_up(db)
    monitor = await _armed_and_running(db, market, stored, ids, keys)
    market.at = TODAY
    market.index("22900.00")
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, TODAY)
    market.option(keys[1], "12.50", YESTERDAY, TODAY)
    await _run(monitor)
    assert await _stops(db, stored.id) == [], "the stop fired on a price last traded yesterday"


async def test_safe_a_held_leg_with_no_packet_today_is_not_fired_by_this_processs_own_poll(db):  # noqa: F811
    market, stored, ids, keys = await _set_up(db)
    market.provider.subscribe([keys[0], keys[1]])
    monitor = _monitor(db, market)
    await monitor.step()
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, YESTERDAY)  # held in the book, not queued as a new tick today
    await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", STOP, contract_id=ids[0]))
    monitor.notify()
    market.at = TODAY
    market.index("22900.00")
    await _run(monitor)
    assert await _stops(db, stored.id) == []


async def test_control_the_same_stop_fires_on_todays_first_trade(db):  # noqa: F811
    market, stored, ids, keys = await _set_up(db)
    monitor = _monitor(db, market)
    await triggers.add(db, stored.id, triggers.NewTrigger("leg_stop", "above", STOP, contract_id=ids[0]))
    await monitor.step()
    market.at = TODAY
    market.index("22900.00")
    market.option(keys[0], CLOSE_BEYOND, TODAY, TODAY)
    await _run(monitor)
    assert [r[3] for r in await _stops(db, stored.id)] == [D(CLOSE_BEYOND)]


async def test_the_price_reader_of_the_api_does_not_call_yesterdays_trade_live(db):  # noqa: F811
    """``provider_prices`` = ``read_snapshot`` + ``paper.leg_price``: the positions, exit and fill routes' rule."""
    market, _stored, _ids, keys = await _set_up(db)
    market.provider.subscribe([keys[0], market.provider.index_id("NIFTY")])
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, YESTERDAY)
    market.at = TODAY
    market.index("22900.00")
    price = paper_monitor.provider_prices(market.feed, "NIFTY", [keys[0]])[keys[0]]
    assert price.state != "live", f"read as live: {price.price} last traded {price.at}"


async def test_safe_an_index_exit_is_not_judged_on_yesterdays_index(db):  # noqa: F811
    market, stored, _ids, keys = await _set_up(db)
    monitor = _monitor(db, market)
    await monitor.step()
    market.index("22800.00")  # yesterday, beyond the level
    await triggers.add(db, stored.id, triggers.NewTrigger("conditional_exit", "below", D("22850.00"),
                                                          underlying="NIFTY"))
    monitor.notify()
    market.at = TODAY
    market.option(keys[0], "41.00", TODAY, TODAY)  # the feed is alive today; the index has not ticked
    market.option(keys[1], "12.50", TODAY, TODAY)
    await _run(monitor)
    assert await _stops(db, stored.id) == []

