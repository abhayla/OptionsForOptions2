"""#279 / #684, ADR-083: past its settlement time an expired leg that is still open says "awaiting settlement".

Real case (probe, 23 Dec 2026): legs expiring 13 Oct, read with no broker session on 14 Oct 08:00 IST: the row read
"Running", no price, and nothing said the contracts had expired or why the legs were still open."""
from __future__ import annotations

import datetime

from ofo.marketdata.kite_provider import IST
from ofo_app.routes.outcome import MarketContext, get_answer_clock, get_market_context
from test_paper_routes import _client, db  # noqa: F401 - db is the rollback fixture
from test_stored_close_paper_pnl_ra2_1128 import D, _no_session_book

WAITING = "Expired contracts are awaiting settlement. These legs stay open until a settlement price is read."


async def _read(app, stored, when):
    provider = app.dependency_overrides[get_market_context]().provider
    context = MarketContext(provider, lambda: when, D("0.065"), None)
    app.dependency_overrides[get_market_context] = lambda: context
    app.dependency_overrides[get_answer_clock] = lambda: (lambda: when)
    async with _client(app) as c:
        one = (await c.get(f"/paper/strategies/{stored.id}")).json()
        listed_ = (await c.get("/paper/strategies")).json()
    return one, next(s for s in listed_["strategies"] if s["strategy_id"] == stored.id)


async def test_an_open_leg_on_expiry_day_after_settlement_time_says_it_is_awaiting_settlement(db):  # noqa: F811
    app, stored = await _no_session_book(db)
    expiry = stored.saved.definition.legs[0].expiry
    for body in await _read(app, stored, datetime.datetime.combine(expiry, datetime.time(16, 0), IST)):
        assert body["after_close_text"] == WAITING
        assert all(p["ltp"] is None for p in body["positions"])  # no old price is shown


async def test_the_day_after_keeps_naming_the_expired_contracts_with_no_old_price(db):  # noqa: F811
    app, stored = await _no_session_book(db)
    expiry = stored.saved.definition.legs[0].expiry
    when = datetime.datetime.combine(expiry + datetime.timedelta(days=1), datetime.time(8, 0), IST)
    for body in await _read(app, stored, when):
        assert body["unpriced_text"].startswith("Expired contracts have no price: ")  # ADR-324 (3)
        assert body["after_close_text"] is None  # the naming line is not replaced
        assert all(p["ltp"] is None for p in body["positions"])


async def test_before_expiry_nothing_says_awaiting_settlement(db):  # noqa: F811
    app, stored = await _no_session_book(db)
    expiry = stored.saved.definition.legs[0].expiry
    when = datetime.datetime.combine(expiry - datetime.timedelta(days=1), datetime.time(16, 0), IST)
    for body in await _read(app, stored, when):
        assert body["after_close_text"] is None


async def test_the_tracking_route_says_the_same_line(db):  # noqa: F811
    app, stored = await _no_session_book(db)
    expiry = stored.saved.definition.legs[0].expiry
    await _read(app, stored, datetime.datetime.combine(expiry, datetime.time(16, 0), IST))
    async with _client(app) as c:
        body = (await c.get(f"/strategies/{stored.id}/tracking")).json()
    assert body["after_close_text"] == WAITING
