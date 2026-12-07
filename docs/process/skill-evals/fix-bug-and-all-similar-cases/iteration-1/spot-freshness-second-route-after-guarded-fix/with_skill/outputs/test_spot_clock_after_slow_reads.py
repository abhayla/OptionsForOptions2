"""Proposed red test: the four spot-resolving routes judge spot freshness on a clock read AFTER the slow reads."""
from __future__ import annotations
import datetime
from decimal import Decimal as D
import sys

from tests_app import test_adjustment_approaches_route as base
from ofo.marketdata.spot_source import SourceReading, SourceState
from ofo_app import adjustment_readers as readers
from ofo_app.routes import adjustment as route

S = datetime.timedelta(seconds=1)


def test_rest_quote_stamped_after_market_now_is_still_a_spot(monkeypatch):
    sc = base.load("ADJ-24a")  # feed missing, REST answers: the spot must come from the REST quote
    now = datetime.datetime.fromisoformat(sc["clock"]["ist"])
    client = base.client_for(sc)

    async def rest_later(_u):  # the REST call returns 1.2 s after market.now was read; Kite stamps it with ITS time
        return SourceReading(SourceState.STATED, D(sc["market"]["spot"]), now + S * 1.2)
    client.app.dependency_overrides[route.get_rest_spot_reader] = lambda: rest_later
    monkeypatch.setattr(readers, "server_now", lambda: now + S * 2)  # the clock the route reads after the REST call
    reply = base.post(client).json()
    assert reply["spot"]["source"] == "rest_quote"
    assert reply["spot"]["value"] is not None
