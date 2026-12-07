import datetime
from decimal import Decimal
from ofo.marketdata.quote import NormalizedQuote, SourceMetadata
from ofo.rules.inputs import DataHealth
from ofo.engine.inputs import SpotReading
from ofo.engine.model import data_label
from ofo.tracking.paper import price_of
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
t = datetime.datetime(2026, 10, 30, 8, 18, 54, tzinfo=IST)
src = SourceMetadata(provider="kite", feed_id="x")
q = NormalizedQuote(instrument_id="i", underlying="NIFTY", exchange="NSE", segment="NFO-OPT", instrument_type=None,
                    expiry=None, strike=None, ltp=Decimal("22936.75"), bid=None, ask=None, volume=None, oi=None,
                    oi_change=None, iv=None, delta=None, gamma=None, theta=None, vega=None, timestamp=t, source=src,
                    health=DataHealth.STALE)
print("price_at", q.price_at)
print("label", data_label(SpotReading(q.ltp, q.timestamp, q.health)))
print("paper", price_of(q, "i"))
