# ruff: noqa: F811 - the imported fixture is used as a test argument
"""Issue #959 (ADR-341) on the real routes and a real PostgreSQL: a condor typed in as "Held at my broker" (a REAL
position, ADR-292) whose worst result at expiry is above zero.

It is stored in its own book, so the book reply (Builder, Live card) and the list reply (Positions) give the signed
worst result with its sentence, exactly as for a paper trade. Expected figures are hand arithmetic on the typed
prices and the strikes: the condor's credit a unit less its wider wing, times the units.
"""
from __future__ import annotations

from decimal import Decimal as D
from http import HTTPStatus

import pytest
from ofo.engine.legs import Action
from ofo_app import db as db_module
from ofo_app.routes import broker as broker_route
from ofo_app.routes import outcome
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from test_held_entry import ENTERED, _get, _listed, _paper_body, _post, db  # noqa: F401 - db is a fixture
from test_strategy_tracking import ENTRY_PRICES, _setup

UNITS = 65


def _rich_prices(legs) -> list[str]:
    """Both sold legs typed 500 a unit higher: more credit than either wing can lose."""
    return [f"{D(p) + 500:f}" if x.action is Action.SELL else p for x, p in zip(legs, ENTRY_PRICES, strict=True)]


def _worst(legs, prices) -> D:
    """The condor's worst result before charges: (credit - the wider wing) x units."""
    credit = sum((D(p) if x.action is Action.SELL else -D(p)) for x, p in zip(legs, prices, strict=True))
    strikes = sorted(x.strike for x in legs)
    return (credit - max(strikes[1] - strikes[0], strikes[3] - strikes[2])) * UNITS


async def _held(db, *, rich: bool):
    app, stored, *_ = await _setup(db)
    legs = stored.saved.definition.legs
    prices = _rich_prices(legs) if rich else ENTRY_PRICES
    body = {**_paper_body(stored, prices), "held": {"entry_at": ENTERED.isoformat(), "broker": "Zerodha"}}
    placed = await _post(app, stored, body)
    assert placed.status_code == HTTPStatus.CREATED, placed.text
    return app, stored, _worst(legs, prices)


async def _replies(app, stored):
    book = await _get(app, f"/paper/strategies/{stored.id}")
    assert book.status_code == HTTPStatus.OK, book.text
    return book.json(), await _listed(app, stored.id)


async def test_a_held_position_says_its_signed_worst_result_in_the_book_and_the_list(db):
    app, stored, before = await _held(db, rich=True)
    book, row = await _replies(app, stored)
    assert before > 0 and row["position_kind"] == "real" and book["held"]["source"] == "held_elsewhere"
    for got in (book, row):
        worst = before - D(got["extremes_charges"] or 0)
        assert D(got["max_loss"]) == worst and got["max_loss_text"] == f"+{worst:,.2f}"
        assert got["what_can_i_lose"].startswith(f"Worst result at expiry: +Rs {worst:,.2f}, ")


async def test_a_held_position_that_can_lose_is_unchanged(db):
    app, stored, before = await _held(db, rich=False)
    for got in await _replies(app, stored):
        loss = D(got["extremes_charges"] or 0) - before
        assert loss > 0 and D(got["max_loss"]) == -loss and got["max_loss_text"] == f"\u2212{loss:,.2f}"
        assert got["what_can_i_lose"].startswith(f"At most \u20b9{loss:,.2f} at expiry, ")


@pytest.mark.parametrize("mine", [True, False])
async def test_the_builder_reads_a_held_book_for_the_whole_position_check_only_for_its_owner(db, monkeypatch, mine):
    """With Add Booked P&L off the outcome route matches the legs shown against this read: the held book's open legs,
    signed; another user's strategy reads as no book, so its legs never count as placed."""
    _, stored, _ = await _held(db, rich=True)
    maker = async_sessionmaker(bind=db, class_=AsyncSession, expire_on_commit=False,
                               join_transaction_mode="create_savepoint")
    monkeypatch.setattr(db_module, "get_sessionmaker", lambda: maker)
    monkeypatch.setattr(broker_route, "current_user_ref", lambda: stored.user_ref if mine else "someone-else")
    fills = await outcome.read_fills(stored.id)
    if not mine:
        assert fills is None
        return
    legs = stored.saved.definition.legs
    assert sorted(fills.values()) == sorted(
        (UNITS if x.action is Action.BUY else -UNITS, D(p)) for x, p in zip(legs, _rich_prices(legs), strict=True))
