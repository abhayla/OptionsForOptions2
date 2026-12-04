"""R2 F2 (live paper test 2 Dec; ADR-016/017, ADR-330 (74)): a failure AFTER the order door committed must never
answer a refusal 4xx ("store busy, nothing was changed"): the page would drop its lock and key and a resend would
place a second order. It answers 500, which the page reads as an unknown result.
Real PostgreSQL; every test rolls back."""
# ruff: noqa: F811 - the imported fixtures are used as test arguments
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from ofo_app import paper_store
from ofo_app.routes import paper as paper_route
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from test_paper_armed_exits import _order
from test_paper_routes import _new
from test_paper_triggers_routes import _open, db, notified  # noqa: F401 - fixtures

HTTP_UNKNOWN = 500  # the page's unknown-result status (any 5xx)


class _Timeout(Exception):
    sqlstate = "57014"  # statement_timeout


def _busy() -> DBAPIError:
    return DBAPIError("SELECT", {}, _Timeout("canceling statement due to statement timeout"))


async def _post_orders(app, stored, orders):
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        return await c.post(f"/paper/strategies/{stored.id}/orders", json={"orders": [_order(o) for o in orders]})


@pytest.mark.parametrize("failing", ["_book", "load"])
async def test_a_read_that_times_out_after_the_commit_is_not_a_refusal(db, notified, monkeypatch, failing):
    app, stored, ids = await _open(db)
    before = len(await paper_store.load(db, stored.id))
    real_load = paper_store.load

    async def boom(*_a, **_k):
        raise _busy()

    async def load_after_commit(*a, **k):
        if committed["yes"]:  # the order door has committed: this is the read of the route's own answer
            raise _busy()
        return await real_load(*a, **k)

    real_commit = AsyncSession.commit
    committed = {"yes": False}

    async def commit(self):
        await real_commit(self)
        committed["yes"] = len(await real_load(self, stored.id)) > before

    if failing == "_book":
        monkeypatch.setattr(paper_route, "_book", boom)
    else:
        monkeypatch.setattr(paper_route.paper_store, "load", load_after_commit)
        monkeypatch.setattr(AsyncSession, "commit", commit)
    reply = await _post_orders(app, stored, [_new(ids[2], "SELL", 65, "82.75")])
    assert reply.status_code == HTTP_UNKNOWN, reply.text  # never a 4xx: the page maps a 5xx to the unknown result
    assert "nothing was changed" not in reply.text.lower()
    monkeypatch.undo()
    assert len(await paper_store.load(db, stored.id)) == before + 1  # the order is stored
