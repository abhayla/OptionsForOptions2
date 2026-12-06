import datetime, decimal
from zoneinfo import ZoneInfo
from ofo.marketdata.quote import SourceMetadata
from ofo.marketdata.health import build_quote

from ofo.scenario.spot import spot_reading
from ofo.engine.model import data_label
IST = ZoneInfo("Asia/Kolkata")
D = decimal.Decimal
arrived = datetime.datetime(2026, 10, 30, 7, 52, 0, tzinfo=IST)   # frame arrival, Friday before the open
now = datetime.datetime(2026, 10, 30, 8, 30, 0, tzinfo=IST)      # market closed (opens 09:15 IST)
q = build_quote(instrument_id="NIFTY-INDEX", underlying="NIFTY", exchange="NSE", segment="INDICES",
                instrument_type=None, expiry=None, strike=None, ltp=D("22936.75"), bid=None, ask=None,
                volume=None, oi=None, oi_change=None, iv=None, delta=None, gamma=None, theta=None, vega=None,
                timestamp=arrived, source=SourceMetadata(provider="kite", feed_id="ws"), now=now)
print("quote.health =", q.health)
r = spot_reading(q)
print("spot_reading.at =", r.at, "health =", r.health)
print("data_label =", data_label(r))
