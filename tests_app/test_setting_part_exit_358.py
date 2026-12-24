"""ADR-358, ADR-255: whether a part exit uses up an adjustment is each user's own setting; the default counts it, as
before. Real paper order and history routes and the real reader the worker lists with (rolled back)."""
from __future__ import annotations

from http import HTTPStatus
from types import SimpleNamespace

import pytest
from ofo.adjustment import compare, playbook_eval
from ofo_app import adjustment_readers
from ofo_app import user_preferences_store as store
from ofo_app.routes.adjustment_history import closed_figures_many
from test_paper_adjustment_limit import _book, _leg, _post_orders, db  # noqa: F401
from test_strategy_store import _client

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.part_exit_counts"


@pytest.mark.parametrize(("value", "used", "roll"), [
    (None, 1, HTTPStatus.UNPROCESSABLE_ENTITY), ("1", 1, HTTPStatus.UNPROCESSABLE_ENTITY),
    ("2", 0, HTTPStatus.CREATED)])
async def test_a_part_exit_uses_up_an_adjustment_only_for_a_user_who_says_so(db, monkeypatch, value, used,  # noqa: F811
                                                                             roll):
    app, stored, ids = await _book(db, max_adjustments=1, adjustments=1)  # one part exit, then the roll below
    if value is not None:
        await store.set_preference(db, stored.user_ref, KEY, value)
    await store.set_preference(db, "someone-else", KEY, "2")  # another user's choice changes nothing here
    async with _client(app) as c:
        history = (await c.get(f"/api/strategies/{stored.id}/adjustment-history")).json()
    assert history["totals"]["adjustments_used"] == used
    assert [r["is_exit"] for r in history["rows"]] == [False, used == 0]
    monkeypatch.setattr(adjustment_readers, "current_user_ref", lambda: stored.user_ref)
    tracked = await adjustment_readers.read_tracked(stored.id, None, db=db)
    assert (tracked.adjustments_used, tracked.basket_count) == (used, 1)  # the rule memory still restarts
    reply = await _post_orders(app, stored.id, [_leg(ids[1], "SELL", "exit"), _leg(ids[1], "BUY", "open")])
    assert reply.status_code == roll, reply.text


@pytest.mark.parametrize(("value", "made"), [(None, 1), ("2", 0)])
async def test_the_completed_figures_follow_the_setting(db, value, made):  # noqa: F811
    app, stored, ids = await _book(db, max_adjustments=None, adjustments=1)  # one part exit
    if value is not None:
        await store.set_preference(db, stored.user_ref, KEY, value)
    rest = [_leg(ids[1], "SELL", "exit"), _leg(ids[2], "BUY", "exit"), _leg(ids[3], "SELL", "exit")]
    assert (await _post_orders(app, stored.id, rest)).status_code == HTTPStatus.CREATED  # the exit of the rest
    got = await closed_figures_many(db, stored.user_ref, [stored.id], None)
    assert got[stored.id]["adjustments_made"] == made


@pytest.mark.parametrize(("counts", "shown"), [(True, 2), (False, 1)])
def test_compare_counts_a_part_exit_approach_by_the_setting(counts, shown):
    leg = SimpleNamespace(type="CE", strike=1, expiry=2, side="SELL", lots=2)
    less = SimpleNamespace(type="CE", strike=1, expiry=2, side="SELL", lots=1)
    ctx = SimpleNamespace(adjustments_used=1, adjustments_max=None, position=SimpleNamespace(legs=(leg,)),
                          part_exits_count=counts)
    column = SimpleNamespace(ctx=ctx, b=SimpleNamespace(trades=("t",), after=(less,)))
    assert compare._Rows.adjustments(column).value == shown


@pytest.mark.parametrize("value", [None, "2"])
async def test_the_limit_refusal_is_true_whatever_the_user_chose(db, value):  # noqa: F811
    """ADR-358 (wording pending owner read): the words never say a part exit counts for a user who chose No."""
    app, stored, ids = await _book(db, max_adjustments=0, adjustments=0)
    if value is not None:
        await store.set_preference(db, stored.user_ref, KEY, value)
    reply = await _post_orders(app, stored.id, [_leg(ids[0], "SELL", "add")])
    assert reply.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, reply.text
    assert "No order was stored; the entry is not an adjustment, and a partial exit is one unless your Preferences " \
           "say it is not." in reply.text
    assert "a partial exit counts as an adjustment" not in reply.text


def test_already_true_names_the_part_exit_basket_when_it_does_not_count():
    """The rule's starting point is that basket (ADR-258): "when tracking started" would be wrong."""
    assert playbook_eval._after(SimpleNamespace(adjustments_used=0, basket_count=1)) == 1
    unknown = SimpleNamespace(adjustments_used=1, basket_count=None)  # no basket number: the adjustments used
    assert playbook_eval._after(unknown) == 1
