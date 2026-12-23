# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-330 (80): a position held at the user's broker is totalled on its own. ``totals`` (Paper P&L) sums paper rows
only, ``held_totals`` sums the held rows (absent when none), and a row of unknown kind is never counted as paper.
The one totals function (``_totals``) computes both. Real PostgreSQL, rolled back."""
from __future__ import annotations

from decimal import Decimal as D

from ofo_app import held_entry_store
from test_paper_totals import AT, _list, _seed_three, db  # noqa: F401 - fixture


async def _held(db, strategy_id: int) -> None:
    await held_entry_store.record(db, strategy_id, AT, None)


def _money(totals: dict) -> tuple[str, str, str]:
    return totals["booked"], totals["unbooked"], totals["total"]


def _sum(rows: list[dict]) -> tuple[str, str, str]:
    return tuple(str(sum((D(r[k]) for r in rows), D("0.00"))) for k in ("booked", "unbooked", "total"))


async def test_a_held_position_has_its_own_total_and_is_not_in_the_paper_total(db):
    app, *_, sid = await _seed_three(db)
    before = await _list(app)
    assert before["held_totals"] is None
    await _held(db, sid["48"])
    body = await _list(app)
    rows = {s["strategy_id"]: s for s in body["strategies"]}
    assert _money(body["totals"]) == _sum([rows[sid["50"]], rows[sid["46"]]])
    assert _money(body["held_totals"]) == _sum([rows[sid["48"]]])
    assert body["held_totals"]["total"] == "8856.25"  # 48's own fixture figures: -1504.75 + 10361.00
    assert body["held_totals"]["total_text"] == rows[sid["48"]]["total_text"]


async def test_the_closed_count_of_each_total_is_its_own_rows_only(db):
    app, *_, sid = await _seed_three(db)
    await _held(db, sid["50"])  # the fully exited one
    body = await _list(app)
    assert (body["totals"]["closed_count"], body["held_totals"]["closed_count"]) == (0, 1)


async def test_only_held_positions_leave_nothing_in_the_paper_total(db):
    app, *_, sid = await _seed_three(db)
    for key in ("48", "50", "46"):
        await _held(db, sid[key])
    body = await _list(app)
    assert [D(v) for v in _money(body["totals"])] == [0, 0, 0]
    assert D(body["held_totals"]["total"]) == sum(D(s["total"]) for s in body["strategies"])


async def test_an_unknown_kind_is_never_counted_as_paper_and_no_partial_paper_total_is_shown(db, monkeypatch):
    app, *_, sid = await _seed_three(db)
    await _held(db, sid["48"])

    async def kinds(_db, ids):
        return {i: ("unknown" if i == sid["46"] else "real" if i == sid["48"] else "paper") for i in ids}

    monkeypatch.setattr("ofo_app.strategy_store.kinds_of", kinds)
    body = await _list(app)
    totals = body["totals"]
    assert [totals[k] for k in ("booked", "unbooked", "total", "total_after", "decay", "charges")] == [None] * 6
    # the blank paper figures say why, in the reviewed sentence of an unreadable kind (never a bare dash)
    assert totals["totals_reason_text"] == ("Cannot tell whether this is a real or a paper position, so Exit and Stops "
                                            "are not shown. Check it in Kite.")
    assert body["held_totals"]["total"] == "8856.25"  # the held total rests on the held rows, which were read
