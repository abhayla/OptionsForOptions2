"""A strategy is on one index (ADR-007 Q34, ADR-330 (16)): the paper order door refuses an order that opens another
index's contract. Real PostgreSQL; every test rolls back."""
from __future__ import annotations

from http import HTTPStatus

import pytest
from sqlalchemy import text
from test_strategy_store import _client
from test_strategy_tracking import _paper_body, _rows, _setup


@pytest.fixture
async def db(app_engine):
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


async def test_a_sensex_contract_is_refused_on_a_nifty_strategy_and_nothing_is_stored(db):
    app, stored, *_ = await _setup(db)  # a NIFTY strategy
    sensex = (await db.execute(text(
        "SELECT c.id FROM public.catalogue_contracts c JOIN public.broker_instruments b ON b.contract_id = c.id "
        "WHERE b.broker = 'zerodha' AND b.lot_size = 20 AND c.name = 'SENSEX' AND NOT c.retired AND NOT c.delisted "
        "AND c.instrument_type IN ('CE', 'PE') AND c.expiry >= DATE '2026-10-13' ORDER BY c.expiry, c.id LIMIT 1"
    ))).scalar_one()
    body = _paper_body(stored)
    body["orders"].append({"contract_id": sensex, "side": "BUY", "quantity": 20, "price": "100.00", "kind": "open"})
    async with _client(app) as client:
        reply = await client.post(f"/paper/strategies/{stored.id}/orders", json=body)
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "A leg's contract belongs to a different underlying than the strategy." in reply.text
    assert await _rows(db, stored.id) == (0, 0)
