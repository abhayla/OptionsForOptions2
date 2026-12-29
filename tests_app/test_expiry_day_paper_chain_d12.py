"""D-12 (ADR-320 (1)) server parts: the paper reply's Greeks and the option chain's cells on expiry day carry the
engine's "Decay left today" (``leg_decay_left_today`` / ``unit_decay_left_today``); on another day they do not.

Paper: the C2-shaped book of tests_app/test_charges_basis_d13_d14.py (NIFTY, 65 units, expiry 25 Nov 2026) at 12:30
IST, spot 25,600, live 3.10 / 4.20 / 1.05 / 0.60 (all out of the money: all time value). The snapshot is the route's
own input shape (``_greeks(figures, found, snapshot, underlying)``), built here without a database: the DB paper fixture
is a replay on a fixed non-expiry date. Hand sum: net decay left = (4.20 + 1.05 - 3.10 - 0.60) x 65 = +100.75; per leg
BUY 25200 PE -3.10 x 65 = -201.50, SELL 25300 PE +273.00, SELL 25900 CE +68.25, BUY 26000 CE -39.00.
Chain: the live chain rig of test_chain_live.py with its wall clock on the chain's own expiry day (12:30 IST)."""
from __future__ import annotations

import datetime
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from ofo.engine.legs import Instrument
from ofo.marketdata.forward import spot_fallback_forward
from ofo.marketdata.quote import NormalizedQuote, SourceMetadata
from ofo.rules.inputs import DataHealth
from ofo.timeutil import IST
from ofo.tracking import paper_greeks
from ofo_app.routes import paper as route

EXPIRY = datetime.date(2026, 11, 25)
NOON = datetime.datetime(2026, 11, 25, 12, 30, tzinfo=IST)
LEGS = ((1, Instrument.PE, "25200", 65, "3.10"), (2, Instrument.PE, "25300", -65, "4.20"),
        (3, Instrument.CE, "25900", -65, "1.05"), (4, Instrument.CE, "26000", 65, "0.60"))


def _quote(iid, kind, strike, ltp, at):
    """A live quote of ``iid`` (``kind`` None: the index) on EXPIRY."""
    return NormalizedQuote(iid, "NIFTY", "NSE", "NSE_FO" if kind else "INDICES", kind, kind and EXPIRY, strike, D(ltp),
                           None, None, None, None, None, None, None, None, None, None, at,
                           SourceMetadata("fake", "fake-feed"), DataHealth.AVAILABLE)


def _paper(at: datetime.datetime):
    spot = _quote("NIFTY-INDEX", None, None, "25600", at)
    fwd = spot_fallback_forward(EXPIRY, D("25600"), at, at, D("0.065"))
    snapshot = SimpleNamespace(spot=spot, valuation=at, rate=D("0.065"), forwards={EXPIRY: fwd},
                               legs={f"k{cid}": SimpleNamespace(quote=_quote(f"k{cid}", kind, D(k), ltp, at))
                                     for cid, kind, k, _q, ltp in LEGS})
    figures = {"unbooked": D(0), "pause_reason": None,
               "positions": [{"contract_id": cid, "net_quantity": q, "instrument": kind.value, "strike": D(k),
                              "expiry": EXPIRY, "ltp": D(ltp)} for cid, kind, k, q, ltp in LEGS]}
    found = {cid: SimpleNamespace(feed_key=f"k{cid}") for cid, *_ in LEGS}
    return route._greeks(figures, found, snapshot, "NIFTY")


def test_paper_reply_on_expiry_day_carries_decay_left_today_per_leg_and_net():
    got = _paper(NOON)["greeks"]
    assert got is not None
    assert got["net"]["decay_left_today"] == D("100.75")
    assert got["net"]["decay_left_today_text"].startswith("Decay left today: ")
    assert "100.75" in got["net"]["decay_left_today_text"]
    assert [g["decay_left_today"] for g in got["legs"]] == [D("-201.50"), D("273.00"), D("68.25"), D("-39.00")]
    assert abs(D(got["net"]["theta"])) > D("1000")  # theta per day at the same instant: the figure it replaces


@pytest.mark.parametrize(("hhmm", "name", "exact", "text"), [
    ((14, 44), "delta", "0.554957", "0.55"),  # rounded to 0.5550 first it read 0.56
    ((13, 43), "vega", "-12.214971", "-12.21"),  # rounded to -12.2150 first it read -12.22
    ((14, 59), "theta", "7936.274993", "7936.27"),  # rounded to 7936.2750 first it read 7936.28
])
def test_the_net_greek_text_is_rounded_once_from_the_unrounded_sum(monkeypatch, hhmm, name, exact, text):
    """ADR-008: the card's text used to be made from the figure already rounded to 4 decimals."""
    unrounded, real = [], paper_greeks.book_greeks
    monkeypatch.setattr(paper_greeks, "book_greeks", lambda *a: unrounded.append(real(*a)) or unrounded[-1])
    net = _paper(datetime.datetime(2026, 11, 25, *hhmm, tzinfo=IST))["greeks"]["net"]
    value = getattr(unrounded[0].net, name)
    assert value.quantize(D("0.000001")) == D(exact)
    assert (net[name], str(net[f"{name}_text"])) == (value.quantize(D("0.0001")), text)


def test_paper_reply_on_another_day_has_no_decay_left_today():
    got = _paper(datetime.datetime(2026, 11, 24, 12, 30, tzinfo=IST))["greeks"]
    assert got["net"]["decay_left_today"] is None and got["net"]["decay_left_today_text"] is None
    assert all(g["decay_left_today"] is None for g in got["legs"])
    assert got["net"]["theta"] is not None
