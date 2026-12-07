"""Failing-first test: on a closed market no stale text is built from the held last close (ADR-177, ADR-200 (1))."""
import datetime
from pathlib import Path

import pytest
from ofo.engine.model import data_label
from ofo.instruments.parser import parse_instruments_csv
from ofo.marketdata.kite_provider import IST, KiteProvider
from ofo.outcome.service import _quote_label
from ofo.scenario.spot import spot_reading
from ofo.tracking.paper import price_of

FIX = Path("tests/fixtures/kite_ws")
FRAME = (FIX / "full-frame-12080386-150720.bin").read_bytes()
IID = "NSE_FO:47189"
FRIDAY_PRE_OPEN = datetime.datetime(2026, 10, 30, 8, 18, 54, tzinfo=IST)  # the owner's morning; close was Thu 15:30


def _held_quote():
    p = KiteProvider(list(parse_instruments_csv(FIX / "instruments-2026-10-08-subscribed.csv")),
                     clock=lambda: FRIDAY_PRE_OPEN)
    p.subscribe([IID])
    p.on_connected(FRIDAY_PRE_OPEN)
    p.on_frame(FRAME, FRIDAY_PRE_OPEN)
    now = FRIDAY_PRE_OPEN + datetime.timedelta(seconds=1)
    return next(iter(p.book.quotes(now)))


def _paper_stale(q):
    p = price_of(q, q.instrument_id)
    return p.state if p.state == "stale" else None


MEMBERS = {
    "builder/engine data_label(spot_reading)": lambda q: data_label(spot_reading(q)),
    "outcome leg _quote_label": _quote_label,
    "live strategies / paper price_of stale state": _paper_stale,
}


@pytest.mark.parametrize("name", list(MEMBERS))
def test_closed_market_builds_no_stale_text(name):
    q = _held_quote()
    assert q.health.value == "stale"  # the held close, marked stale by the feed (feed_health)
    assert MEMBERS[name](q) is None, name
