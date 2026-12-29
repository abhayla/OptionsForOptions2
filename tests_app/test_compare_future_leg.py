"""Issue 1052: the Compare route on a position holding a future (scenario ADJ-41) answers, never a server error.

The tracked strategy and the market come through the route's own seams (the library harness of
``test_adjustment_approaches_route``). No futures price is read for the Compare, so it says so and works out nothing.
"""
from __future__ import annotations

import asyncio
import datetime
from decimal import Decimal as D
from http import HTTPStatus
from types import SimpleNamespace

import pytest
import test_adjustment_approaches_route as h
from fastapi.testclient import TestClient
from ofo.adjustment.approaches import Position, PositionLeg
from ofo.errors import render
from ofo_app import adjustment_readers as readers
from ofo_app.main import create_app
from ofo_app.routes import adjustment as route
from ofo_app.strategy_refused import StrategyRefused

FUTURE_EXPIRY = datetime.date(2026, 11, 23)


def _future(side: str) -> PositionLeg:
    return PositionLeg(side, "FUT", None, FUTURE_EXPIRY, 1, D("23165.00"), "NIFTY26NOVFUT", lot=65)


def _option(side: str, kind: str, strike: str) -> PositionLeg:
    return PositionLeg(side, kind, D(strike), FUTURE_EXPIRY, 1, D("200.00"), f"NIFTY26NOV{strike}{kind}", lot=65)


POSITIONS = {
    "long_future": (_future("BUY"),),
    "short_future": (_future("SELL"),),
    "covered_future": (_future("BUY"), _option("SELL", "CE", "23200")),
    "future_and_put": (_future("BUY"), _option("BUY", "PE", "22800")),
}


def _client(monkeypatch, legs):
    sc = h.load("ADJ-41")
    today = datetime.date.fromisoformat(sc["clock"]["ist"][:10])

    def tracked_of(_sc, _booked="stated"):
        return route.Tracked(Position("NIFTY", "monthly", today, legs), D(0), D(0), adjustments_used=0)

    monkeypatch.setattr(h, "tracked_of", tracked_of)
    return h.client_for(sc)


def _says_why(r) -> None:
    assert r.status_code == HTTPStatus.CONFLICT, r.text
    assert r.json() == render("adjust_future_not_compared").as_dict()


@pytest.mark.parametrize("name", list(POSITIONS))
def test_1052_compare_with_a_future_leg_is_refused_with_the_reason(monkeypatch, name):
    _says_why(h.post(_client(monkeypatch, POSITIONS[name])))


@pytest.mark.parametrize("approach", ["A-24", "A-25"])
def test_1052_take_profit_basket_on_a_future_is_refused_with_the_same_reason(monkeypatch, approach):
    _client(monkeypatch, POSITIONS["long_future"])

    async def tracked(_sid, _rates):
        return h.tracked_of(h.load("ADJ-41"))

    async def unread(_sid, _rates):
        raise readers.TrackedHasFuture("contract 1 is a futures leg")

    for seam in (tracked, unread):  # a reader that hands the leg over, and the real one that names it
        with pytest.raises(StrategyRefused) as refused:
            asyncio.run(route.refuse_take_profit_at_loss(approach, 72, seam, None, None, None, None))
        assert refused.value.message.as_dict() == render("adjust_future_not_compared").as_dict()


def test_1052_the_real_reader_names_a_future_and_the_route_says_why():
    async def reader(_sid, _rates):
        raise readers.TrackedHasFuture("contract 1 is a futures leg")

    app = create_app()
    app.dependency_overrides[route.get_tracked_reader] = lambda: reader
    _says_why(h.post(TestClient(app)))


def test_1052_the_position_reader_raises_for_an_open_futures_leg():
    contract = SimpleNamespace(instrument_type="FUT", lot_size=65, name="NIFTY", strike=D(0), expiry=FUTURE_EXPIRY)
    found = {5: SimpleNamespace(stored=SimpleNamespace(listed=SimpleNamespace(contract=contract)))}
    book = SimpleNamespace(positions=[SimpleNamespace(instrument_id="5", net_quantity=65, average=D("23165.00"))])
    with pytest.raises(readers.TrackedHasFuture):
        readers._legs_of(book, found)
