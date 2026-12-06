"""Red-first test (desk draft; not placed in REPO). Friday 30 Oct 2026 08:18:54 IST, market closed since Thu 15:30."""
import dataclasses
import datetime
from decimal import Decimal

from ofo.marketdata.health import build_quote
from ofo.marketdata.quote import SourceMetadata
from ofo.rules.inputs import DataHealth
from ofo.scenario.spot import data_label, spot_reading

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
NOW = datetime.datetime(2026, 10, 30, 8, 18, 54, tzinfo=IST)


def _closed_index_quote():
    # The feed's snapshot arrives 08:18:54; FeedState.health(now) is STALE whatever frames arrive while closed.
    q = build_quote(instrument_id="NIFTY", underlying="NIFTY", exchange="NSE", segment="INDICES", instrument_type=None,
                    expiry=None, strike=None, ltp=Decimal("22936.75"), bid=None, ask=None, volume=None, oi=None,
                    oi_change=None, iv=None, delta=None, gamma=None, theta=None, vega=None, timestamp=NOW,
                    source=SourceMetadata("kite", "ws"), now=NOW, feed_connected=True)
    return dataclasses.replace(q, health=DataHealth.STALE)


def test_closed_market_spot_carries_no_stale_since_label():
    label = data_label(spot_reading(_closed_index_quote()))
    assert label is None, f"closed market must not say stale: {label!r}"
