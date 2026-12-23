# ruff: noqa: F811 - the imported fixture is used as a test argument
"""ADR-330 (81): words for a position held at the user's broker carry no Paper; paper keeps its words. Through the real
routes (paper list and book, adjustment opportunities, adjustment history). Real PostgreSQL, rolled back."""
from __future__ import annotations

import datetime
from http import HTTPStatus

from ofo_app import playbook_store as pb
from test_held_entry import ENTERED, _held_body, _post, db  # noqa: F401 - fixture
from test_strategy_store import _client
from test_strategy_tracking import D, _paper_body, _setup

PAPER_PAUSED = "Paper P&L paused - prices not live"
HELD_PAUSED = "P&L paused - prices not live"


async def _two(db):
    """(app, held, app, paper) on the replay market, each with the four legs placed."""
    app, held, _provider, clock, last = await _setup(db)
    assert (await _post(app, held, _held_body(held, {"entry_at": ENTERED.isoformat()}))).status_code == 201  # noqa: PLR2004
    other, paper, _other_provider, other_clock, other_last = await _setup(db)
    assert (await _post(other, paper, _paper_body(paper))).status_code == 201  # noqa: PLR2004
    return (app, held, clock, last), (other, paper, other_clock, other_last)


async def _get(app, path):
    async with _client(app) as c:
        reply = await c.get(path)
    assert reply.status_code == HTTPStatus.OK, reply.text
    return reply.json()


def _strings(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)
    elif isinstance(value, str):
        yield value


async def test_a_paused_held_position_says_pl_paused_and_a_paper_one_keeps_paper(db):
    (app, held, clock, last), (other, paper, other_clock, other_last) = await _two(db)
    clock.now = last + datetime.timedelta(minutes=10)  # REQ-109 AC-5: every quote is stale -> paused
    other_clock.now = other_last + datetime.timedelta(minutes=10)
    book = await _get(app, f"/paper/strategies/{held.id}")
    listed = await _get(app, "/paper/strategies")
    assert book["pause_reason_text"] == HELD_PAUSED
    assert not [s for s in _strings(book) if "Paper" in s]
    assert listed["strategies"][0]["pause_reason_text"] == HELD_PAUSED
    assert listed["held_totals"]["totals_reason_text"] == HELD_PAUSED
    assert not [s for s in _strings(listed["strategies"]) if "Paper" in s]
    paper_book = await _get(other, f"/paper/strategies/{paper.id}")
    assert paper_book["pause_reason_text"] == PAPER_PAUSED


async def _acted(db, app, stored, rule="T-01"):
    s = await pb.open_suggestion(db, stored.user_ref, stored.id, rule, trigger_id=rule, stage="Early",
                                 value=D("0.42"), threshold=D("0.5"))
    await pb.act_on(db, stored.user_ref, s.id)
    inbox = await _get(app, "/api/adjustment-opportunities")
    return [r["outcome_text"] for g in inbox["groups"] if g["strategy_id"] == stored.id for r in g["records"]]


async def test_an_acted_on_idea_of_a_held_position_reads_not_sent_without_paper(db):
    (app, held, *_), (other, paper, *_) = await _two(db)
    assert await _acted(db, app, held) == ["Acted on - Not sent to Zerodha"]
    assert await _acted(db, other, paper) == ["Acted on - Paper - not sent to Zerodha"]


async def test_every_history_row_of_a_held_position_reads_not_sent_to_zerodha(db):
    (app, held, *_), (other, paper, *_) = await _two(db)
    one = _paper_body(held)["orders"][0]
    exit_ = {**one, "side": "BUY", "kind": "exit", "price": "41.00"}
    assert (await _post(app, held, {"orders": [exit_]})).status_code == 201  # noqa: PLR2004
    rows = (await _get(app, f"/api/strategies/{held.id}/adjustment-history"))["rows"]
    assert rows and {r["fill_text"] for r in rows} == {"Not sent to Zerodha"}
    rows = (await _get(other, f"/api/strategies/{paper.id}/adjustment-history"))["rows"]
    assert {r["fill_text"] for r in rows} == {"Paper - not sent to Zerodha"}
