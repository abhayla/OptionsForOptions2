"""API memory round 2 (5 Dec 2026), fix A: the single plan-watch route keeps the batch route's expiry-kind memo across
calls, so ``stored_kind`` stops loading the whole stored catalogue on every call.

Real case: round 1 (static scenario feed ADJ-02, 5 strategies) measured the single route at 25 queries per call; the
batch route answers the same rows with one catalogue read for the whole request. The answer must not change.
"""
from __future__ import annotations

import datetime

import pytest
from httpx import ASGITransport, AsyncClient
from ofo_app.routes import plan_watch as pw
from test_adjustment_check import (
    _seeded,
    app_db_url,  # noqa: F401 - the fixture of the check tests
)


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


KEY = ("NIFTY", datetime.date(2026, 11, 9))


def test_memo_answers_then_expires_with_its_ttl():
    clock = _Clock()
    memo = pw.ExpiryKindMemo(ttl=10.0, clock=clock)
    assert memo.get(KEY) is None
    memo.setdefault(KEY, "weekly")
    assert memo.get(KEY) == "weekly"
    clock.now = 9.9
    assert memo.get(KEY) == "weekly"
    clock.now = 10.0
    assert memo.get(KEY) is None  # expired: read again from the catalogue
    assert KEY not in memo  # and gone, not kept


def test_memo_never_stores_an_unknown_kind_and_keeps_the_first_answer():
    memo = pw.ExpiryKindMemo()
    memo.setdefault(KEY, "")
    assert memo.get(KEY) is None
    memo.setdefault(KEY, "weekly")
    memo.setdefault(KEY, "monthly")  # setdefault: the first stored answer stays
    assert memo.get(KEY) == "weekly"


def test_memo_is_bounded_whatever_the_number_of_keys():
    memo = pw.ExpiryKindMemo(limit=8)
    for day in range(1, 200):
        memo.setdefault(("NIFTY", datetime.date(2026, 1, 1) + datetime.timedelta(days=day)), "weekly")
    assert len(memo) <= 8  # noqa: PLR2004


async def test_single_route_reads_the_catalogue_once_and_answers_the_same(app_db_url, monkeypatch):  # noqa: F811
    from ofo_app import adjustment_readers  # noqa: PLC0415
    from ofo_app import db as app_db  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415 - the env must be set first
    from sqlalchemy import event  # noqa: PLC0415
    from test_adjustment_check import _reset_engine  # noqa: PLC0415
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    pw.SINGLE_EXPIRY_KINDS.clear()
    _reset_engine()
    app = create_app()
    count = [0]
    event.listen(app_db.get_engine().sync_engine, "before_cursor_execute",
                 lambda *_a: count.__setitem__(0, count[0] + 1))
    catalogue_reads = [0]
    real = adjustment_readers.stored_kind

    async def counted(*args, **kw):
        catalogue_reads[0] += 1
        return await real(*args, **kw)

    monkeypatch.setattr(adjustment_readers, "stored_kind", counted)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        await ac.get(f"/api/strategies/{sid}/plan-watch")  # warm: imports, caches, and the memo's first fill
        pw.SINGLE_EXPIRY_KINDS.clear()
        count[0] = catalogue_reads[0] = 0
        first = await ac.get(f"/api/strategies/{sid}/plan-watch")
        first_queries, first_reads = count[0], catalogue_reads[0]
        count[0] = catalogue_reads[0] = 0
        second = await ac.get(f"/api/strategies/{sid}/plan-watch")
        second_queries, second_reads = count[0], catalogue_reads[0]
    await app_db.close_db()
    assert first.status_code == second.status_code == 200, (first.text, second.text)  # noqa: PLR2004
    assert first_reads == 1
    assert second_reads == 0  # the memo answered: no catalogue load
    assert second_queries < first_queries  # a catalogue read is several statements (savepoint, load, release)
    assert first.json() == second.json()  # the answer is the same with and without the memo


@pytest.fixture(autouse=True)
def _clean_memo():
    pw.SINGLE_EXPIRY_KINDS.clear()
    yield
    pw.SINGLE_EXPIRY_KINDS.clear()
