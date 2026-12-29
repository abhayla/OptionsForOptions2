"""ADR-353: an option has no live price until its first trade today. Real ``KiteProvider``, book and snapshot readers;
the Kite frames and the clock are faked (the helpers of ``test_overnight_first_trade``)."""
from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from ofo import market_calendar
from ofo.checks import pnl_amount
from ofo.engine.legs import Action, Instrument
from ofo.outcome import read_snapshot
from ofo.timeutil import IST
from ofo.tracking import paper
from ofo_app import paper_reasons
from ofo_app.live_market import KiteProvider
from test_overnight_first_trade import (  # noqa: F401 - db is a fixture
    CLOSE_BEYOND,
    TODAY,
    YESTERDAY,
    Market,
    _message,
    _option,
    _set_up,
    db,
)

D = Decimal
WAITING = "Waiting for the first live price"
NEVER = datetime.datetime.fromtimestamp(0, IST)  # Kite sends 0 for "no last trade time"


async def _market(db):  # noqa: F811
    market, _stored, _ids, keys = await _set_up(db)
    market.provider.subscribe([keys[0], keys[1], market.provider.index_id("NIFTY")])
    market.at = TODAY
    market.index("22900.00")
    return market, keys


def _snapshot(market, keys):
    ctx = market.feed.ctx
    return read_snapshot(ctx.provider, "NIFTY", list(keys), market.at, ctx.rate, quality=ctx.forward_quality)


def _tracked(snapshot, keys):
    legs = []
    for action, key in zip((Action.SELL, Action.BUY), keys, strict=True):
        c = snapshot.legs[key].contract.contract
        legs.append(paper.TrackedLeg(key, action, Instrument(c.instrument_type), c.strike, c.expiry, c.lot_size,
                                     D("100.00"), YESTERDAY))
    return legs


def _served(market, key):
    return market.provider.book.get(key, market.at)


@pytest.mark.parametrize("last_trade", [YESTERDAY, NEVER], ids=["yesterday", "no-trade-time"])
async def test_no_trade_today_is_not_served_by_get_quotes_or_depth(db, last_trade):  # noqa: F811
    market, keys = await _market(db)
    market.option(keys[0], CLOSE_BEYOND, last_trade, TODAY)
    assert _served(market, keys[0]) is None
    assert keys[0] not in [q.instrument_id for q in market.provider.book.quotes(market.at)]
    assert market.provider.latest_depth(keys[0], market.at) is None
    assert market.provider.awaiting_first_trade(keys[0], market.at)
    assert market.provider.underlying_quote("NIFTY").ltp == D("22900.00")  # the index is unchanged


async def test_a_packet_of_a_kind_with_no_trade_time_is_not_served_by_the_kite_book(db):  # noqa: F811
    market, keys = await _market(db)
    quote_packet = _option(market.token(keys[0]), CLOSE_BEYOND, TODAY, TODAY)[4:4 + 44]  # a 44-byte quote packet
    market.provider.on_frame(_message(quote_packet), market.at)
    assert _served(market, keys[0]) is None


async def test_a_provider_whose_frames_carry_no_trade_time_says_so_and_is_served(db):  # noqa: F811
    market, keys = await _market(db)
    plain = KiteProvider(market.provider.instrument_master(), clock=lambda: market.at, trade_time_required=False)
    plain.subscribe([keys[0]])
    plain.on_connected(market.at)
    plain.on_frame(_option(market.token(keys[0]), CLOSE_BEYOND, NEVER, TODAY), market.at)
    assert plain.book.get(keys[0], market.at).ltp == D(CLOSE_BEYOND)


async def test_an_untraded_packet_is_logged_once_per_contract_per_day_and_per_stamp(db, caplog):  # noqa: F811
    market, keys = await _market(db)
    for stamp in (YESTERDAY, YESTERDAY, TODAY, TODAY):
        market.option(keys[0], CLOSE_BEYOND, YESTERDAY, stamp)
    market.option(keys[1], CLOSE_BEYOND, TODAY, TODAY)  # traded today: no line
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("untraded packet")]
    assert [(keys[0] in line, line.rsplit("=", 1)[1]) for line in lines] == [(True, "False"), (True, "True")]


async def test_control_traded_today_is_live_at_once_with_depth(db):  # noqa: F811
    market, keys = await _market(db)
    market.option(keys[0], "90.00", YESTERDAY, TODAY)
    assert _served(market, keys[0]) is None
    market.option(keys[0], CLOSE_BEYOND, TODAY, TODAY)
    assert _served(market, keys[0]).ltp == D(CLOSE_BEYOND)
    assert market.provider.latest_depth(keys[0], market.at) is not None


async def test_release_and_hold_neither_frees_an_untraded_leg_nor_drops_a_traded_one(db):  # noqa: F811
    market, keys = await _market(db)
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, TODAY)
    market.option(keys[1], "12.50", TODAY, TODAY)
    market.provider.unsubscribe([keys[0], keys[1]])
    market.provider.subscribe([keys[0], keys[1]])
    assert _served(market, keys[0]) is None
    assert _served(market, keys[1]).ltp == D("12.50")


async def test_the_leg_says_waiting_and_a_paper_fill_or_exit_is_refused(db):  # noqa: F811
    market, keys = await _market(db)
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, TODAY)
    market.option(keys[1], "12.50", TODAY, TODAY)
    snapshot = _snapshot(market, keys)
    first, second = (paper.leg_price(snapshot, k) for k in keys)
    assert (first.state, first.price, first.waiting) == ("missing", None, True)
    assert second.state == paper.LIVE
    assert paper_reasons.no_price_text(waiting=first.waiting) == WAITING
    legs = _tracked(snapshot, keys)
    with pytest.raises(paper.PricesNotLive):
        paper.exit_prices_now(snapshot, legs)


async def test_the_strategys_stop_and_target_have_no_pnl_to_judge_until_every_leg_has_traded(db):  # noqa: F811
    market, keys = await _market(db)
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, TODAY)
    market.option(keys[1], "12.50", TODAY, TODAY)

    def view():
        snapshot = _snapshot(market, keys)
        return paper.tracking_view(snapshot, _tracked(snapshot, keys), D("1"), [None, None])

    waiting = view()
    assert (waiting.paused, waiting.paper_pnl) == (True, None)
    for side in (pnl_amount.LOSS, pnl_amount.PROFIT):  # the plan's rupee stop and target
        assert pnl_amount.pnl_amount(D("1000"), waiting.paper_pnl, side) == pnl_amount.NotComputable(pnl_amount.NO_PNL)
    market.option(keys[0], CLOSE_BEYOND, TODAY, TODAY)
    assert view().paper_pnl is not None


async def test_a_closed_market_keeps_showing_the_last_close(db):  # noqa: F811
    market, keys = await _market(db)
    market.at = YESTERDAY
    market.option(keys[0], CLOSE_BEYOND, YESTERDAY, YESTERDAY)
    market.at = datetime.datetime(2026, 10, 8, 9, 0, tzinfo=IST)  # before the open
    assert _served(market, keys[0]).ltp == D(CLOSE_BEYOND)
    assert not market.provider.awaiting_first_trade(keys[0], market.at)


@pytest.mark.parametrize(("at", "opened"), [
    (datetime.datetime(2026, 10, 8, 11, 0, tzinfo=IST), datetime.datetime(2026, 10, 8, 9, 15, tzinfo=IST)),
    (datetime.datetime(2026, 11, 8, 15, 0, tzinfo=IST), datetime.datetime(2026, 11, 8, 14, 20, tzinfo=IST)),
    (datetime.datetime(2026, 12, 25, 11, 0, tzinfo=IST), None),  # holiday
    (datetime.datetime(2026, 10, 10, 11, 0, tzinfo=IST), None),  # Saturday
], ids=["normal", "muhurat", "holiday", "weekend"])
def test_todays_open_comes_from_the_market_calendar(at, opened):
    assert market_calendar.session_open(at) == opened
