"""Issue #400 (ADR-008): the recorded positions every moved figure is compared on, old formula against engine.

``documents()`` reads all recorded adjustment scenarios and path frames (tests/fixtures/adjust_scenarios and
adjust_paths). ``exact`` compares Decimals by digits AND exponent, so 5.1 and 5.10 count as different.
"""
from __future__ import annotations

import datetime
import functools
import json
from decimal import Decimal as D
from pathlib import Path

from ofo.engine.legs import Action, Instrument, Leg
from ofo.engine.strategy import Strategy

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
MIN_DOCUMENTS = 300  # 63 scenarios + 248 path frames on 2026-12-23; a floor, so an emptied folder fails


@functools.cache
def documents() -> tuple[dict, ...]:
    paths = sorted((FIXTURES / "adjust_scenarios").glob("ADJ-*.json")) + sorted(
        (FIXTURES / "adjust_paths").glob("*/frame-*.json"))
    docs = tuple(json.loads(p.read_text(encoding="utf-8"), parse_float=D) for p in paths)
    assert len(docs) > MIN_DOCUMENTS
    return docs


def last_prices(doc: dict) -> dict[str, D]:
    """Trading symbol -> recorded price: the broker quote's last price, else the option chain's. Zerodha's "not found"
    rows on the contracts of a partial quote stay without a price (the no-LTP case)."""
    prices = {r["tradingsymbol"]: r["ltp"] for c in doc["market"]["chains"] for r in c["rows"]}
    quote = doc["broker"].get("quote") or {}
    for r in quote.get("legs") or []:
        if r["last_price"] is not None:
            prices[r["tradingsymbol"]] = r["last_price"]
        elif quote.get("state") == "partial":
            prices.pop(r["tradingsymbol"], None)
    return {symbol: D(str(price)).quantize(D("0.01")) for symbol, price in prices.items() if price is not None}


def open_leg(row: dict, prices: dict[str, D]) -> Leg:
    return Leg(Action(row["side"]), Instrument(row["type"]), None if row["strike"] is None else D(row["strike"]),
               datetime.date.fromisoformat(row["expiry"]), row["quantity"], D(row["entry"]),
               prices.get(row["tradingsymbol"]))


@functools.cache
def recorded_strategies() -> tuple[Strategy, ...]:
    return tuple(Strategy(tuple(open_leg(r, last_prices(doc)) for r in doc["position"]["legs"]))
                 for doc in documents() if doc["position"]["legs"])


EXPIRY = datetime.date(2026, 10, 27)
_LATER = datetime.date(2026, 11, 24)


def _leg(side: str, kind: str, strike: str | None, qty: int, entry: str, ltp: str | None,  # noqa: PLR0913
         expiry: datetime.date = EXPIRY) -> Leg:
    return Leg(Action(side), Instrument(kind), None if strike is None else D(strike), expiry, qty, D(entry),
               None if ltp is None else D(ltp))


#: Shapes the recordings do not hold, or hold rarely: each is named by what it exercises.
EDGE_STRATEGIES: dict[str, Strategy] = {name: Strategy(tuple(_leg(*row) for row in rows)) for name, rows in {
    "golden_condor": [("BUY", "PE", "22800", 75, "42.50", "38.20"), ("SELL", "PE", "23000", 75, "86.00", "72.50"),
                      ("SELL", "CE", "23400", 75, "91.50", "78.00"), ("BUY", "CE", "23600", 75, "44.00", "39.50")],
    "unlimited_loss_short_call": [("SELL", "CE", "23400", 65, "91.5", "120.05")],
    "unlimited_profit_long_call": [("BUY", "CE", "23400", 65, "91.50", "3.1")],
    "short_put": [("SELL", "PE", "23000", 130, "80", "95.35")],
    "ratio_1_2": [("BUY", "CE", "23000", 75, "100", "110"), ("SELL", "CE", "23200", 150, "60", "71.15")],
    "short_strangle_unequal_lots": [("SELL", "PE", "23000", 65, "33.35", "10"),
                                    ("SELL", "CE", "23400", 195, "41.05", "77.7")],
    "sensex_lots": [("SELL", "PE", "73900", 20, "401.35", "377.10"), ("BUY", "PE", "73600", 20, "300.05", "288.95")],
    "zero_pnl": [("BUY", "CE", "23000", 75, "100.00", "100.00")],
    "zero_entry": [("BUY", "CE", "25000", 65, "0", "0.05")],
    "zero_ltp": [("SELL", "CE", "25000", 65, "3.35", "0")],
    "cannot_lose": [("BUY", "CE", "23000", 75, "50", "60"), ("SELL", "CE", "23200", 75, "60", "50")],
    "cannot_win": [("BUY", "CE", "23000", 75, "260", "250"), ("SELL", "CE", "23200", 75, "50", "45")],
    "zero_max_loss": [("BUY", "CE", "23000", 75, "50", "55"), ("SELL", "CE", "23200", 75, "50", "45")],
    "no_ltp_on_one_leg": [("BUY", "CE", "23000", 75, "100", None), ("SELL", "CE", "23200", 75, "60", "50")],
    "futures_hedge": [("BUY", "FUT", None, 75, "23250.00", "23240.05"), ("BUY", "PE", "23000", 75, "80", "91")],
    "short_future": [("SELL", "FUT", None, 65, "23250.00", "23300")],
    "calendar": [("SELL", "CE", "23400", 65, "91.5", "88"), ("BUY", "CE", "23400", 65, "191.5", "180", _LATER)],
}.items()}


def all_strategies() -> tuple[Strategy, ...]:
    return recorded_strategies() + tuple(EDGE_STRATEGIES.values())


def exact(value: object) -> str:
    """A Decimal's own digits and exponent (repr); None and UNLIMITED by name."""
    return repr(value)
