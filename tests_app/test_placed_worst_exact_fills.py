# ruff: noqa: F811 - the imported fixture is used as a test argument
"""Build 977 check, M3 (ADR-341, ADR-008): with "Add Booked P&L" off, a placed trade's worst result comes from the EXACT
fills, never from their average as shown to the paisa.

The replay condor (200 wide), 20 lots = 1,300 units. Each sold leg is filled half at one price and half 0.01
lower, so its exact average ends in half a paisa and is SHOWN rounded up: 0.005 x 2 legs x 1,300 = Rs 13.00 more than
the fills give. At the one credit where the shown prices leave a small profit after charges, the fills leave a loss.
Expected figures: hand arithmetic, and the paper book's own engine (``book_extremes``) on the very same orders.
"""
from __future__ import annotations

import datetime
import json
import math
import pathlib
import sys
from decimal import Decimal as D

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from ofo.engine.extremes import ContractTerms, book_extremes
from ofo.engine.legs import Instrument
from ofo.engine.orderbook import PaperOrder, net_positions
from ofo.money import shown_price, without_division_noise
from ofo_app.routes import outcome as outcome_route
from test_outcome_charges_wiring import RATES
from test_outcome_price_basis_d15 import _paper_body, _post, replayed  # noqa: F401 - a fixture

LOTS, UNITS = 20, 1300
AT = datetime.datetime(2026, 10, 8, 9, 20, tzinfo=datetime.UTC)
PAISA = D("0.01")


ONE_PRICE = ((1, 0),)
TWO_PRICES = ((1, 0), (1, 1))  # half at the price, half 0.01 lower: the average ends in half a paisa, shown rounded up
UNEVEN = ((7, 0), (13, 1))  # 455 + 845 units


async def _ask(provider, monkeypatch, lift, sold_parts):
    """(summary, the book's own max loss before charges): the first sold leg ``lift`` a unit above the replay price;
    ``sold_parts``: (share of the units, paise off the price) of each fill of a sold leg."""
    monkeypatch.setattr(outcome_route, "_rates_cache", {"until": math.inf, "value": RATES})
    body = _paper_body(provider)
    orders, raised = [], False
    for leg in body["legs"]:
        price, parts = D(leg["planned_entry"]), ONE_PRICE
        if leg["action"] == "SELL":
            price, parts, raised = price + (0 if raised else lift), sold_parts, True
        whole = sum(share for share, _ in parts)
        orders += [PaperOrder(leg["instrument_id"], leg["action"], UNITS * share // whole, price - off * PAISA, "open",
                              AT) for share, off in parts]
    view = net_positions(orders, {})
    for leg, p in zip(body["legs"], view.positions, strict=True):
        leg["lots"], leg["planned_entry"] = LOTS, f"{shown_price(p.average):f}"
    got = json.loads((await _post(provider, body, {p.instrument_id: (p.net_quantity, p.average)
                                                   for p in view.positions})).text)
    terms = {x["instrument_id"]: ContractTerms(Instrument(x["instrument"]), D(x["strike"]),
                                               datetime.date.fromisoformat(x["expiry"])) for x in got["legs"]}
    assert [x["planned_entry"] for x in got["legs"]] == [x["planned_entry"] for x in body["legs"]]
    return got, book_extremes(view, terms, {}).max_loss


async def _small_profit_lift(provider, monkeypatch):
    """The lift at which the SHOWN prices end 0 to 13.00 above zero after charges (0.01 a unit = 13.00)."""
    got, before = await _ask(provider, monkeypatch, D(130), ONE_PRICE)
    over = before - D(got["summary"]["charges"])
    return D(130) - PAISA * (over // (UNITS * PAISA))


async def test_one_price_fills_that_end_in_profit_still_say_so(replayed, monkeypatch):
    got, before = await _ask(replayed, monkeypatch, await _small_profit_lift(replayed, monkeypatch), ONE_PRICE)
    s = got["summary"]
    worst = before - D(s["charges"])
    assert 0 < worst < UNITS * PAISA and s["worst_result_text"] == f"+{worst:.2f}"
    assert s["what_can_i_lose"].startswith(f"Worst result at expiry: +Rs {worst:.2f}, ")


async def test_two_price_fills_that_end_in_a_loss_are_never_said_to_be_a_profit(replayed, monkeypatch):
    lift = await _small_profit_lift(replayed, monkeypatch)
    _, shown_before = await _ask(replayed, monkeypatch, lift, ONE_PRICE)
    got, before = await _ask(replayed, monkeypatch, lift, TWO_PRICES)
    s = got["summary"]
    loss = D(s["charges"]) - before
    assert before == shown_before - 13 and loss > 0  # hand: 0.005 x 2 legs x 1,300
    assert s["price_basis_text"] == "At paper fill prices"
    assert D(s["max_loss"]) == loss and s["max_loss_display"].startswith("\u2212") and "worst_result_text" not in s
    assert s["what_can_i_lose"].startswith(f"At most \u20b9{loss:.2f} at expiry, ")
    assert min(D(x["pnl"]) for x in got["payoff"]["points"]) == before  # the drawn line ends where the fills do


async def test_a_never_ending_average_leaves_no_tail_in_the_figures(replayed, monkeypatch):
    """7 + 13 lots at two prices: the average (price - 0.0065) and 100.05 / 3 at the one door every figure leaves by."""
    average = D("100.05") / 3
    assert without_division_noise(average * 3) == D("100.05")
    assert without_division_noise(average) == average  # a real part of a paisa is kept
    got, before = await _ask(replayed, monkeypatch, D(0), UNEVEN)
    assert D(got["summary"]["max_loss"]) == D(got["summary"]["charges"]) - before
    assert len(got["summary"]["max_loss"].partition(".")[2]) <= len("000")
