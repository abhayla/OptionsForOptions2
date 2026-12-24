"""ADR-262: the ready-made Short Iron Condor places its strikes by the user's preference.

Proof on a NIFTY chain priced by Black-Scholes at IV 12% (spot 24693, 5 days, grid 23500..26000 step 50, lot 65), over
the real app door and the real chain model. The preference read is the seam ``values_for`` (conftest); one test below
saves a real preference in PostgreSQL.
"""
from __future__ import annotations

import datetime
import math
from decimal import Decimal
from http import HTTPStatus
from statistics import NormalDist
from types import SimpleNamespace

import pytest
from ofo import settings
from ofo.engine.legs import Instrument
from ofo.marketdata.quote import NormalizedQuote, SourceMetadata
from ofo.rules.inputs import DataHealth
from ofo_app import held_switches, user_preferences_store
from ofo_app.catalogue_picker import PickableContract
from ofo_app.chain_push import ChainCatalogue
from ofo_app.routes import chain, outcome
from ofo_app.routes.outcome import MarketContext
from starlette.testclient import TestClient

D = Decimal
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
T0 = datetime.datetime(2026, 10, 22, 10, 0, 0, tzinfo=IST)
EXPIRY = datetime.date(2026, 10, 27)
SPOT, IV, RATE = D(24693), 0.12, D("0.065")
GRID = [D(23500 + 50 * i) for i in range(51)]
INDEX = "NSE_INDEX:256265"
LOAD = "/api/strategies/load-template"
BODY = {"underlying": "NIFTY", "template_id": "iron_condor", "expiry": EXPIRY.isoformat()}

CONTRACTS = tuple(
    PickableContract(t, f"NSE_FO:{t}", "NSE_FO", t, side, EXPIRY, strike, 65, f"NIFTY{strike}{side}")
    for i, strike in enumerate(GRID) for j, side in enumerate(("CE", "PE")) for t in (40000 + 2 * i + j,))


def _price(strike: Decimal, side: str) -> Decimal:
    years = (datetime.datetime.combine(EXPIRY, datetime.time(15, 30), IST) - T0).total_seconds() / (365 * 86400)
    s, k, r, sd = float(SPOT), float(strike), float(RATE), IV * math.sqrt(years)
    d1 = (math.log(s / k) + r * years) / sd + sd / 2
    n = NormalDist().cdf
    call = s * n(d1) - k * math.exp(-r * years) * n(d1 - sd)
    value = call if side == "CE" else call - s + k * math.exp(-r * years)
    return D(max(round(value * 20), 1)) / 20


def _quote(iid, side, strike, ltp):
    return NormalizedQuote(iid, "NIFTY", "NSE", "NFO-OPT" if side else "INDICES", None if side is None else Instrument(side),
                           None if side is None else EXPIRY, strike, ltp,
                           None if side is None else ltp, None if side is None else ltp, 1000, 1000, None, None, None,
                           None, None, None, T0, SourceMetadata("fake", "fake-feed"), DataHealth.AVAILABLE)


class Provider:
    def __init__(self, *, priced=True) -> None:
        self.priced = priced

    def status(self):
        return SimpleNamespace(connected=True)

    def index_id(self, underlying):
        return INDEX

    def underlying_quote(self, underlying):
        return _quote(INDEX, None, None, SPOT)

    def latest_day_stats(self, iid, now=None):
        return None

    def instrument_master(self):
        return [SimpleNamespace(contract=SimpleNamespace(name="NIFTY", expiry=c.expiry, strike=c.strike,
                                                         instrument_type=c.instrument_type, exchange_segment="NSE_FO",
                                                         exchange_token=c.exchange_token),
                                broker_refs=[SimpleNamespace(broker_symbol=c.symbol)]) for c in CONTRACTS]

    def option_chain_snapshot(self, underlying, expiry):
        if not self.priced:
            return []
        return [_quote(c.instrument_id, c.instrument_type, c.strike, _price(c.strike, c.instrument_type))
                for c in CONTRACTS]


async def _reader(underlying, expiry):
    return ChainCatalogue(expiries=(EXPIRY,), contracts=CONTRACTS)


def _use(monkeypatch, **mine):
    """The user's values: the registry defaults with ``mine`` ("condor_<name>") on top."""
    async def values_for(session, user_ref, at=None):
        values = dict(settings.defaults()) | {f"adjustments.condor_{k}": D(v) for k, v in mine.items()}
        return user_preferences_store.UserValues(
            {k: user_preferences_store.Answer(k, values[k], "default", values[k], None)
             for k in user_preferences_store.preference_keys()})

    monkeypatch.setattr(user_preferences_store, "values_for", values_for)


def _load(monkeypatch, tmp_path, *, priced=True, reader=_reader, underlying="NIFTY"):
    from ofo_app.main import create_app  # noqa: PLC0415

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_ENV", "development")
    app = create_app()
    ctx = MarketContext(Provider(priced=priced), lambda: T0, RATE)
    app.dependency_overrides[outcome.get_market_context] = lambda: ctx
    app.dependency_overrides[chain.get_chain_reader] = lambda: reader
    return TestClient(app).post(LOAD, json=BODY | {"underlying": underlying})


def _strikes(reply):
    assert reply.status_code == HTTPStatus.OK, reply.text
    return [(leg["action"], leg["instrument"], int(D(leg["strike"]))) for leg in reply.json()["legs"]]


def _condor(put, call, width=200):
    return [("BUY", "PE", put - width), ("SELL", "PE", put), ("SELL", "CE", call), ("BUY", "CE", call + width)]


def test_the_default_user_sells_delta_020_with_200_point_wings(monkeypatch, tmp_path):
    reply = _load(monkeypatch, tmp_path)
    assert _strikes(reply) == _condor(24400, 25000)  # |24400 PE| 0.1832 and 25000 CE 0.2152 are nearest 0.20
    assert reply.json()["note"] is None


@pytest.mark.parametrize(("mine", "want"), [
    ({"delta_target": "0.10"}, _condor(24250, 25200)),
    ({"wing_nifty": "300"}, _condor(24400, 25000, 300)),
    ({"method": "3", "points": "150"}, _condor(24550, 24850)),
    ({"method": "3"}, _condor(24600, 24800)),
    ({"method": "2"}, _condor(24350, 25050)),
    ({"method": "2", "sd_multiple": "0.5"}, _condor(24500, 24850)),
])
def test_the_users_settings_place_the_condor(monkeypatch, tmp_path, mine, want):
    _use(monkeypatch, **mine)
    reply = _load(monkeypatch, tmp_path)
    assert _strikes(reply) == want
    assert reply.json()["note"] is None


def test_no_greeks_falls_back_to_the_users_points_and_says_so(monkeypatch, tmp_path):
    _use(monkeypatch, points="150")
    reply = _load(monkeypatch, tmp_path, priced=False)
    assert _strikes(reply) == _condor(24550, 24850)
    assert reply.json()["note"] == ("No live option prices to choose strikes by delta, so the sold strikes were placed "
                                    "150 points from the index.")


def test_sd_without_an_implied_volatility_is_refused_and_places_nothing(monkeypatch, tmp_path):
    _use(monkeypatch, method="2")
    reply = _load(monkeypatch, tmp_path, priced=False)
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY and "legs" not in reply.text
    assert "standard deviation" in reply.text


def test_sold_strikes_that_would_not_be_out_of_the_money_are_refused(monkeypatch, tmp_path):
    """On a 500-point list, 25 points from 24693 lands the call on 24500, below the index."""
    async def sparse(underlying, expiry):
        return ChainCatalogue(expiries=(EXPIRY,), contracts=tuple(c for c in CONTRACTS if c.strike % 500 == 0))

    _use(monkeypatch, method="3", points="25")
    reply = _load(monkeypatch, tmp_path, reader=sparse)
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY and "at or in the money" in reply.text


def test_sensex_uses_its_own_wing_width(monkeypatch, tmp_path):
    _use(monkeypatch, method="3")
    assert _strikes(_load(monkeypatch, tmp_path, underlying="SENSEX")) == _condor(24600, 24800, 500)


async def test_a_saved_preference_in_the_database_places_the_condor(app_engine, monkeypatch, tmp_path):
    from ofo_app.routes import chain as chain_route  # noqa: PLC0415
    from test_strategy_store import _client  # noqa: PLC0415
    from test_strategy_tracking import _setup  # noqa: PLC0415

    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            app, *_ = await _setup(conn)
            ctx = MarketContext(Provider(), lambda: T0, RATE)
            app.dependency_overrides[outcome.get_market_context] = lambda: ctx
            app.dependency_overrides[chain_route.get_chain_reader] = lambda: _reader
            monkeypatch.setattr(held_switches, "held_on", lambda name: True)
            async with _client(app) as c:
                for key, value in (("method", "3"), ("points", "150")):
                    saved = await c.post(f"/api/adjustments/preferences/adjustments.condor_{key}",
                                         json={"value": value})
                    assert saved.status_code == HTTPStatus.OK, saved.text
                reply = await c.post(LOAD, json=BODY)
            assert _strikes(reply) == _condor(24550, 24850)
        finally:
            await outer.rollback()
