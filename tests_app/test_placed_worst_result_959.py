"""Issue #959 (ADR-341) on the served replies: a trade whose worst result at expiry is above zero.

The paper reply's Max Loss text and sentence say the same signed result; the outcome reply gives the open legs' signed
worst result only when the legs are the placed book, and 0 while building. Expected figures are formed from the reply's
own booked P&L, charges and prices by hand arithmetic, never by the code under test.
"""
from __future__ import annotations

import json
import pathlib
import sys
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests_app"))

from ofo.engine.orderbook import PaperOrder  # noqa: E402
from ofo_app.routes import paper as route  # noqa: E402
from test_charges_basis_d13_d14 import EXPIRY, T0, _book  # noqa: E402
from test_outcome_charges_wiring import RATES, seed  # noqa: E402
from test_outcome_margin import _body  # noqa: E402
from test_outcome_price_basis_d15 import _fills_of, _post, replayed  # noqa: E402,F401

REASON = "the worst result at expiry is above zero"


def _paper_reply(last: str, rates, *, paused: bool = False):
    """The D-13 iron condor's book (credit 7.45 x 65 = 484.25, wings 100 wide: worst 484.25 - 6,500 = -6,015.75) plus 65
    units of a fifth contract bought at 100.00 and sold at ``last``."""
    orders, found, prices = _book()
    found[5] = SimpleNamespace(contract_id=5, stored=SimpleNamespace(listed=SimpleNamespace(contract=SimpleNamespace(
        name="NIFTY", instrument_type="CE", strike=D(26100), expiry=EXPIRY, lot_size=65))))
    for side, price, kind in (("BUY", D(100), "open"), ("SELL", D(last), "exit")):
        as_paper = PaperOrder("5", side, 65, price, kind, T0)
        orders.append(SimpleNamespace(order=SimpleNamespace(
            contract_id=5, kind=kind, side=side, quantity=65, price=price, placed_at=T0,
            as_paper=lambda p=as_paper: p)))
    if paused:  # one open leg has no live price
        prices = {c: p for c, p in prices.items() if c != 1}
    return route._extremes(orders, found, prices, "NIFTY", rates)


def test_a_placed_trade_whose_booked_profit_is_above_its_risk_says_one_signed_result():
    """Booked (300 - 100) x 65 = 13,000: worst 13,000 - 6,015.75 = 6,984.25 before the charges."""
    got = _paper_reply("300", RATES)
    worst = D("6984.25") - got["extremes_charges"]
    assert got["extremes_charges"] > 0 and got["max_loss"] == worst
    assert got["max_loss_text"] == f"+{worst:,.2f}"
    assert got["what_can_i_lose"].startswith(
        f"Worst result at expiry: +Rs {worst:,.2f}, after about \u20b9{got['extremes_charges']:,.2f} of charges and taxes. ")
    assert (got["reward_risk"], got["reward_risk_reason"]) == (None, REASON)


@pytest.mark.parametrize("missing", ["rates", "one_paused_leg_price"])
def test_charges_that_were_not_priced_keep_the_signed_figure_and_say_before_charges(missing):
    """Booked 13,000 less 6,015.75 = +6,984.25; one open leg without a live price is enough for no charges figure."""
    got = _paper_reply("300", None if missing == "rates" else RATES, paused=missing != "rates")
    assert (got["max_loss"], got["max_loss_text"], got["extremes_charges"]) == (D("6984.25"), "+6,984.25", None)
    assert got["what_can_i_lose"].startswith("Worst result at expiry: +Rs 6,984.25, before charges and taxes. ")
    assert "before charges" in got["extremes_charges_text"]
    assert got["reward_risk_reason"] == "the charges could not be priced, so the ratio is not shown"


def test_a_worst_result_that_is_a_loss_is_unchanged():
    got = _paper_reply("100", RATES)
    loss = D("6015.75") + got["extremes_charges"]
    assert got["max_loss"] == -loss and got["max_loss_text"] == f"\u2212{loss:,.2f}"
    assert got["what_can_i_lose"].startswith(f"At most \u20b9{loss:,.2f} at expiry, including about ")


def _rich_body(provider, **extra):
    """The replay condor with both SELL legs entered 500 a unit higher: more credit than either wing can lose."""
    body = {**_body(provider), **extra}
    body["legs"] = [{**x, "planned_entry": f"{D(x['planned_entry']) + 500:f}"} if x["action"] == "SELL" else x
                    for x in body["legs"]]
    return body


async def _summary(provider, body, fills):
    return json.loads((await _post(provider, body, fills)).text)["summary"]


async def _cases(provider):
    fills = {k: (q, p + 500 if q < 0 else p) for k, (q, p) in (await _fills_of(provider)).items()}
    plain = await _summary(provider, _body(provider), None)
    units = abs(next(iter(fills.values()))[0])
    return fills, 500 * 2 * units - D(plain["max_loss"])  # worst result: 1,000 a unit better than the plain condor's


async def test_the_outcome_says_0_while_building_and_the_signed_worst_once_every_leg_is_the_book(
        replayed, monkeypatch):  # noqa: F811
    seed(monkeypatch, None)
    fills, before_charges = await _cases(replayed)
    seed(monkeypatch, RATES)
    building = await _summary(replayed, _rich_body(replayed), None)
    assert (building["max_loss"], building["max_loss_display"]) in {("0", "0"), ("0.00", "0")}
    assert building["what_can_i_lose"].startswith("At most \u20b90.00 at expiry, including about ")
    assert building["reward_risk_reason"] == "max loss is 0" and "worst_result_text" not in building
    placed = await _summary(replayed, _rich_body(replayed, paper_strategy_id=7, include_booked=False), fills)
    worst = before_charges - D(placed["charges"])
    assert worst > 0 and D(placed["worst_result_text"].replace(",", "")) == worst
    assert placed["worst_result_text"].startswith("+") and placed["max_loss_display"].startswith("+")
    assert f": +Rs {placed['worst_result_text'][1:]}, after about " in placed["what_can_i_lose"]
    assert placed["reward_risk_reason"] == REASON


@pytest.mark.parametrize("case", ["edited_leg", "leg_not_shown", "book_not_read", "charges_not_read"])
async def test_the_outcome_stays_at_0_unless_the_legs_are_the_placed_book_and_priced(
        replayed, monkeypatch, case):  # noqa: F811
    seed(monkeypatch, None)
    fills, _ = await _cases(replayed)
    seed(monkeypatch, None if case == "charges_not_read" else RATES)
    first = next(iter(fills))
    if case == "edited_leg":
        fills = {**fills, first: (fills[first][0] * 2, fills[first][1])}
    elif case == "leg_not_shown":
        fills = {**fills, "NSE_FO:OTHER": (65, D("1.00"))}
    elif case == "book_not_read":
        fills = None
    got = await _summary(replayed, _rich_body(replayed, paper_strategy_id=7, include_booked=False), fills)
    assert got["max_loss_display"] == "0" and "worst_result_text" not in got
    assert got["what_can_i_lose"].startswith("At most \u20b90.00 at expiry, ")
    assert got["reward_risk_reason"] != REASON


async def test_a_repeated_leg_never_passes_as_the_whole_book(replayed, monkeypatch):  # noqa: F811
    """Four legs, each a fill, and four open contracts: but one contract is sent twice and another is not shown."""
    seed(monkeypatch, None)
    fills, _ = await _cases(replayed)
    seed(monkeypatch, RATES)
    body = _rich_body(replayed, paper_strategy_id=7, include_booked=False)
    bought = next(n for n, x in enumerate(body["legs"]) if x["action"] == "BUY")
    sold = next(n for n, x in enumerate(body["legs"]) if x["action"] == "SELL")
    body["legs"][sold] = dict(body["legs"][bought])
    got = await _summary(replayed, body, fills)
    assert got["price_basis_text"] == "At paper fill prices"  # every leg sent is a fill, so only the set can tell
    assert got["max_loss_display"] == "0" and "worst_result_text" not in got
    assert got["reward_risk_reason"] != REASON


async def test_booked_profit_and_loss_that_was_not_read_never_reads_as_a_profit(replayed, monkeypatch):  # noqa: F811
    """The switch is on and the booked P&L could not be read: the open legs' profit is not the trade's worst result."""
    seed(monkeypatch, None)
    fills, _ = await _cases(replayed)
    seed(monkeypatch, RATES)
    body = _rich_body(replayed, paper_strategy_id=7, include_booked=True)
    reply = json.loads((await _post(replayed, body, fills)).text)
    assert "could not be read" in reply["curve_booked_unreadable_text"]
    got = reply["summary"]
    assert got["max_loss_display"] == "0" and "worst_result_text" not in got
    assert got["what_can_i_lose"].startswith("At most \u20b90.00 at expiry, ")
