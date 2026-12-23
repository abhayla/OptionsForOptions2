"""GC-ICLIVE-B D-15 on the real route: the server DERIVES the price basis from the paper book; no client claim is read.

Core: the replay condor. With no paper strategy the summary says plan prices. With a paper strategy whose open positions
match every leg (contract, side, quantity, entry = the book's average) it says paper fill prices and carries the plan's
credit as one line only while every plan leg is still held
(hand: two SELL legs planned 0.10 above their fills = +2 x 0.10 x 65 = +13.00). An edited leg at a
live price, a book that cannot be read, a plan with other lots and a client-sent basis are each their own answer.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import sys
from decimal import Decimal
from http import HTTPStatus

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests_app"))

from httpx import ASGITransport, AsyncClient  # noqa: E402
from marketdata._kite_fixture import all_instrument_ids, new_provider, replay  # noqa: E402
from ofo.marketdata import quote as quote_module  # noqa: E402
from ofo_app.main import create_app  # noqa: E402
from ofo_app.routes import outcome as outcome_route  # noqa: E402
from ofo_app.routes.outcome import MarketContext, get_market_context  # noqa: E402
from test_outcome_margin import RATE, VALUATION, Transport, _body, source  # noqa: E402


@pytest.fixture(scope="module")
def replayed():
    provider, clock, items = new_provider()
    provider.subscribe(all_instrument_ids(items))
    replay(provider, clock)
    return provider


async def _post(provider, body, fills, plan=None):
    app = create_app()
    app.dependency_overrides[get_market_context] = lambda: MarketContext(provider, lambda: VALUATION, RATE)
    app.dependency_overrides[outcome_route.get_margin_source] = lambda: source(Transport())

    async def reader(_id):
        return fills

    app.dependency_overrides[outcome_route.get_fills_reader] = lambda: reader

    async def plan_reader(_id):  # D-15 round 3: the plan the SERVER stored for that paper strategy (owner-checked read)
        return plan

    app.dependency_overrides[outcome_route.get_plan_reader] = lambda: plan_reader
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        return await ac.post("/api/strategies/outcome", json=body)


def _paper_body(provider, **extra):
    return {**_body(provider), "paper_strategy_id": 7, "include_booked": False, **extra}


async def _fills_of(provider):
    """The book's open positions equal to the legs the plain request prices (signed quantity, average)."""
    resp = await _post(provider, _body(provider), None)
    legs = json.loads(resp.text)["legs"]
    return {x["instrument_id"]: ((1 if x["action"] == "BUY" else -1) * x["quantity"], Decimal(x["planned_entry"]))
            for x in legs}


async def test_no_paper_strategy_says_plan_prices(replayed):
    s = json.loads((await _post(replayed, _body(replayed), None)).text)["summary"]
    assert (s["price_basis_text"], s["plan_line"]) == ("At plan prices", None)


async def test_a_client_sent_basis_is_refused_not_read(replayed):
    resp = await _post(replayed, {**_body(replayed), "price_basis": "paper_fills"}, None)
    assert resp.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


async def _units_of(provider):
    resp = await _post(provider, _body(provider), None)
    return {x["instrument_id"]: x["quantity"] for x in json.loads(resp.text)["legs"]}


async def _held_case(provider):
    """Every plan leg held as planned: (fills, request body, plan); plan SELL prices 0.10 above the fills."""
    fills = await _fills_of(provider)
    units = await _units_of(provider)
    body = _paper_body(provider)
    plan = {x["instrument_id"]: (x["action"], units[x["instrument_id"]],
                                 Decimal(x["planned_entry"]) + (Decimal("0.10") if x["action"] == "SELL" else 0))
            for x in body["legs"]}
    return fills, body, plan


async def test_every_plan_leg_still_held_states_the_plan_credit_from_the_stored_plan(replayed):
    fills, body, plan = await _held_case(replayed)
    base = json.loads((await _post(replayed, _body(replayed), None)).text)
    credit = Decimal(base["summary"]["net_premium"]["amount"])
    s = json.loads((await _post(replayed, body, fills, plan)).text)["summary"]
    assert s["price_basis_text"] == "At paper fill prices"
    assert s["plan_line"] == f"Plan: Get ₹{credit + Decimal('13.00'):,} at plan prices"


async def test_an_exited_plan_leg_never_prices_the_held_subset_as_the_plan_credit(replayed):
    """Plan has one more leg than the book holds (the 23 Nov exited-wing case): no plan line, no made-up credit."""
    fills, body, plan = await _held_case(replayed)
    plan_all = {**plan, "NSE_FO:EXITED-WING": ("BUY", 65, Decimal("1.00"))}
    s = json.loads((await _post(replayed, body, fills, plan_all)).text)["summary"]
    assert s["price_basis_text"] == "At paper fill prices" and s["plan_line"] is None


@pytest.mark.parametrize("change", ["added_leg", "moved_leg", "leg_left_out_of_the_request", "units", "side"])
async def test_the_plan_line_is_withheld_unless_book_request_and_plan_name_the_same_legs(replayed, change):
    fills, body, plan = await _held_case(replayed)
    first = body["legs"][0]["instrument_id"]
    action, units, price = plan[first]
    if change == "added_leg":
        fills = {**fills, "NSE_FO:ADDED": (65, Decimal("1.00"))}  # held, not planned
    elif change == "moved_leg":
        plan = {("NSE_FO:OLD" if k == first else k): v for k, v in plan.items()}
    elif change == "leg_left_out_of_the_request":
        body = {**body, "legs": body["legs"][1:]}
    elif change == "units":
        plan = {**plan, first: (action, units * 2, price)}
    else:
        plan = {**plan, first: ("BUY" if action == "SELL" else "SELL", units, price)}
    s = json.loads((await _post(replayed, body, fills, plan)).text)["summary"]
    assert s["price_basis_text"].startswith("At paper fill prices") and s["plan_line"] is None


async def test_a_client_sent_plan_figure_is_refused_not_read(replayed):
    body = _paper_body(replayed)
    body["legs"][0]["plan_entry"] = "9.99"
    assert (await _post(replayed, body, await _fills_of(replayed))).status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    body = _paper_body(replayed)
    body["legs"][0]["plan_lots"] = 1
    assert (await _post(replayed, body, await _fills_of(replayed))).status_code == HTTPStatus.UNPROCESSABLE_ENTITY


async def test_no_stored_plan_gives_no_plan_line(replayed):
    s = json.loads((await _post(replayed, _paper_body(replayed), await _fills_of(replayed), None)).text)["summary"]
    assert s["price_basis_text"] == "At paper fill prices" and s["plan_line"] is None


async def test_uneven_fills_average_is_compared_as_the_paper_reply_rounds_it(replayed):
    """Fills 23.85 and 23.86 average 23.855; the paper reply shows 23.86 (half up) and the client sends that: still
    the book's fill. Hand: (23.85 + 23.86) / 2 = 23.855 -> 23.86."""
    fills = await _fills_of(replayed)
    body = _paper_body(replayed)
    first = body["legs"][0]
    net, _ = fills[first["instrument_id"]]
    first["planned_entry"] = "23.86"
    fills[first["instrument_id"]] = (net, (Decimal("23.85") + Decimal("23.86")) / 2)
    s = json.loads((await _post(replayed, body, fills)).text)["summary"]
    assert s["price_basis_text"] == "At paper fill prices"


async def test_an_edited_leg_at_a_live_price_is_not_called_a_paper_fill(replayed):
    fills = await _fills_of(replayed)
    body = _paper_body(replayed)
    first = body["legs"][0]
    first["planned_entry"] = f"{Decimal(first['planned_entry']) + Decimal('0.05'):f}"  # typed at a live price
    s = json.loads((await _post(replayed, body, fills)).text)["summary"]
    assert s["price_basis_text"] == "At paper fill prices for 3 of 4 legs; the rest at their entered prices"
    assert s["plan_line"] is None


async def test_no_leg_matching_the_book_says_so(replayed):
    s = json.loads((await _post(replayed, _paper_body(replayed), {"NSE_FO:1": (-65, Decimal("1.00"))})).text)["summary"]
    assert s["price_basis_text"] == "At their entered prices: none of 4 legs is a paper fill"


async def test_a_book_that_cannot_be_read_claims_no_basis(replayed):
    s = json.loads((await _post(replayed, _paper_body(replayed), None)).text)["summary"]
    assert s["price_basis_text"] == "At their entered prices (the paper book could not be read)"
    assert s["plan_line"] is None


async def test_the_leg_quotes_carry_each_legs_own_quote_time(replayed):
    out = json.loads((await _post(replayed, _body(replayed), None)).text)
    quotes = out["leg_quotes"]
    assert len(quotes) == len(_body(replayed)["legs"]) and all(isinstance(q["quote_at"], str) for q in quotes)


async def test_the_reply_serves_the_oldest_leg_quote_time_so_the_screen_does_no_date_arithmetic(replayed):
    out = json.loads((await _post(replayed, _body(replayed), None)).text)
    times = [q["quote_at"] for q in out["leg_quotes"]]
    assert all(times) and out["oldest_quote_at"] is not None
    parsed = [datetime.datetime.fromisoformat(t) for t in times]
    assert datetime.datetime.fromisoformat(out["oldest_quote_at"]) == min(parsed)


async def test_a_leg_quote_without_a_time_leaves_the_oldest_time_empty(replayed, monkeypatch):
    monkeypatch.setattr(quote_module, "price_time", lambda _ts: None)  # a calendar with no data for the date
    out = json.loads((await _post(replayed, _body(replayed), None)).text)
    assert out["leg_quotes"] and all(q["quote_at"] is None for q in out["leg_quotes"])
    assert out["oldest_quote_at"] is None
