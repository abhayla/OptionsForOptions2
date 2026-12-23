"""Which price belongs to which day and time, after the close (issues 817, 845, 770, 771, 773).

Spec basis: ADR-330 (36) (the figure after the close is the last price up to 15:30:00; a contract first priced after
it is labelled with its OWN time, never "Prices are from 15:30:00"), ADR-200 (2) and (4) (a frame's arrival time is
never a price time; no such price -> unpriced), ADR-330 (39) (the index's own age). No database.
"""
from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal

from ofo.marketdata.feed_health import FeedWindows
from ofo.marketdata.spot_source import SourceReading, SourceState, resolve_spot
from ofo.rules.inputs import DataHealth
from ofo_app import last_close_store as lcs
from ofo_app.routes.outcome import closed_label
from test_closed_label import CLOSED, SPOT, _q
from test_last_close_store import MON, OPTION_ID, TUE, FakeStore, at, packet, provider_with

D = Decimal
WINDOWS = FeedWindows(stale=datetime.timedelta(seconds=3), reconnect=datetime.timedelta(seconds=30),
                      index_quote_max_age=datetime.timedelta(seconds=60))
OCT8, OCT7, OCT6 = datetime.date(2026, 10, 8), datetime.date(2026, 10, 7), datetime.date(2026, 10, 6)


# ---- 817: no leg is printed under another day's date -------------------------------------------------------------
def test_817_an_older_day_leg_and_a_post_close_leg_are_named_separately():
    out = closed_label(CLOSED, [_q(at(OCT8, 15, 29, 59)), _q(at(OCT7, 15, 29, 59)), _q(at(OCT8, 15, 31, 10))], SPOT)
    assert str(out.text) == ("Market closed. Prices are from 15:29:59; 1 leg as of 15:31:10; "
                             "1 leg as of 7 Oct, 15:29:59.")


def test_817_two_older_days_are_two_groups():
    out = closed_label(CLOSED, [_q(at(OCT8, 15, 29, 59)), _q(at(OCT7, 15, 29, 59)), _q(at(OCT6, 15, 29, 58))], SPOT)
    assert str(out.text) == ("Market closed. Prices are from 15:29:59; 1 leg as of 7 Oct, 15:29:59; "
                             "1 leg as of 6 Oct, 15:29:58.")


def test_817_with_no_leg_on_the_spots_day_the_older_days_are_not_merged():
    out = closed_label(CLOSED, [_q(at(OCT6, 15, 29, 58)), _q(at(OCT7, 15, 29, 59))], SPOT)
    assert str(out.text) == "Market closed. Prices are from 7 Oct, 15:29:59; 1 leg as of 6 Oct, 15:29:58."


# ---- 845: a seed answered after the open is not applied ----------------------------------------------------------
def test_845_a_close_read_that_returns_after_the_open_is_not_applied():
    provider = provider_with()
    store = FakeStore(latest={OPTION_ID: (D("99.75"), at(MON, 15, 29, 59), MON)})
    taken = asyncio.run(lcs.seed_once(provider, store, at(TUE, 9, 14, 59), clock=lambda: at(TUE, 9, 15, 2)))
    assert taken == 0
    assert provider.book.get(OPTION_ID, at(TUE, 9, 14, 59)) is None


# ---- 770: the index spot after hours is the close, not the post-close value --------------------------------------
def _spot(rest_at, last_at, *, now=None):
    last = None if last_at is None else SourceReading(SourceState.STATED, D("23000.00"), last_at)
    return resolve_spot(None, SourceReading(SourceState.STATED, D("23011.40"), rest_at), last,
                        now=now or at(TUE, 18), windows=WINDOWS, market_closed=True)


def test_770_a_post_close_rest_value_gives_way_to_the_held_close():
    out = _spot(at(TUE, 16, 0, 2), at(TUE, 15, 29, 59))
    assert (out.value, out.source) == (D("23000.00"), "last_close")


def test_770_a_rest_value_made_by_the_close_still_answers():
    assert _spot(at(TUE, 15, 30), at(TUE, 15, 29, 59)).source == "rest_quote"


def test_770_with_no_close_of_that_day_the_rest_value_answers_with_its_own_time():
    for last_at in (None, at(MON, 15, 29, 59), at(TUE, 15, 31)):
        out = _spot(at(TUE, 16), last_at)
        assert (out.source, out.at) == ("rest_quote", at(TUE, 16))


# ---- 771: a frame with no exchange time, after the close ---------------------------------------------------------
def test_771_an_untimed_post_close_frame_is_not_a_price():
    provider = provider_with()
    night = at(TUE, 21, 5, 12)
    provider.on_frame(packet("100.10", datetime.datetime.fromtimestamp(0, datetime.UTC)), night)
    assert provider.book.get(OPTION_ID, night) is None
    assert provider.counters["untimed_after_close"] == 1


def test_771_an_untimed_frame_before_the_open_still_reads_as_the_previous_close():
    provider = provider_with()
    early = at(TUE, 7, 46)
    provider.on_frame(packet("100.10", datetime.datetime.fromtimestamp(0, datetime.UTC)), early)
    assert provider.book.get(OPTION_ID, early).price_at == at(MON, 15, 30)


# ---- 773: a quote stamped in the future is not available ---------------------------------------------------------
def test_773_a_stamp_beyond_the_clock_skew_is_not_available_and_one_within_it_is():
    now = at(TUE, 11)
    for ahead, health in ((600, DataHealth.UNHEALTHY), (3, DataHealth.UNHEALTHY), (2, DataHealth.AVAILABLE)):
        provider = provider_with()
        provider.on_connected(now)
        provider.on_frame(packet("100.10", now + datetime.timedelta(seconds=ahead)), now)
        assert provider.book.get(OPTION_ID, now).health is health, ahead


# ---- found by the independent review ------------------------------------------------------------------------------
def test_817_legs_all_older_than_the_index_read_their_own_day_not_the_indexs():
    for legs in ([_q(at(OCT7, 15, 29, 59))], [_q(at(OCT7, 15, 29, 59)), _q(at(OCT7, 15, 29, 59))],
                 [_q(at(OCT7, 15, 31, 5))]):
        out = closed_label(CLOSED, legs, SPOT)
        assert (out.text, out.last_price_at) == (None, legs[0].timestamp)


def test_771_an_untimed_frame_at_exactly_the_close_is_still_taken():
    provider = provider_with()
    close = at(TUE, 15, 30)
    provider.on_frame(packet("100.10", datetime.datetime.fromtimestamp(0, datetime.UTC)), close)
    assert provider.book.get(OPTION_ID, close).price_at == close


def test_773_after_close_a_future_stamp_is_no_price():
    provider = provider_with()
    provider.on_frame(packet("100.10", at(TUE, 15, 51)), at(TUE, 15, 31))
    assert provider.book.get(OPTION_ID, at(TUE, 15, 31)) is None
    assert provider.counters["future_stamp"] == 1


def test_773_a_reader_holding_an_older_clock_reading_does_not_call_a_fresh_quote_future():
    """A route reads ``now``, waits up to seconds for something else, then reads the book: the frame that arrived in
    between is not a future stamp (it arrived when it says it did)."""
    provider = provider_with()
    provider.on_connected(at(TUE, 11))
    provider.on_frame(packet("100.10", at(TUE, 11, 0, 3)), at(TUE, 11, 0, 3))
    assert provider.book.get(OPTION_ID, at(TUE, 11)).health is DataHealth.AVAILABLE
