import datetime
from decimal import Decimal as D
from ofo.marketdata.feed_health import FeedWindows
from ofo.marketdata.spot_source import SourceReading, SourceState, resolve_spot

S = datetime.timedelta(seconds=1)
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
T0 = datetime.datetime(2026, 11, 3, 10, 57, 50, tzinfo=IST)
W = FeedWindows(stale=datetime.timedelta(seconds=60), reconnect=datetime.timedelta(seconds=60))

def test_tick_after_the_read_start_clock_is_not_future():
    """now = the clock read before the 3 s leg wait; the tick arrived during it."""
    feed = SourceReading(SourceState.STATED, D("23658.75"), T0 + S)
    ans = resolve_spot(feed, None, None, now=T0, windows=W)
    assert ans.value == D("23658.75"), ans.reasons

def test_rest_quote_read_after_the_clock_is_not_future():
    rest = SourceReading(SourceState.STATED, D("23658.75"), T0 + 2 * S)
    ans = resolve_spot(None, rest, None, now=T0, windows=W)
    assert ans.value == D("23658.75"), ans.reasons
