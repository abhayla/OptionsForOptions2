"""ADR-358, ADR-258, ADR-296: whether a condition already true right after an adjustment stays quiet or warns again is
each user's own setting; the default stays quiet, as before. The real reader the worker lists with, the real state
build and the real evaluator, over stored paper orders and the real preference store (rolled back)."""
from __future__ import annotations

import dataclasses
import datetime
from decimal import Decimal

import pytest
import test_stop_base_fixed as s21
from ofo import settings as registry_mod
from ofo.adjustment import playbook_eval as pe
from ofo_app import adjustment_readers
from ofo_app import user_preferences_store as store
from ofo_app.user_preferences_store import SettingRefused
from test_paper_adjustment_limit import _book, db  # noqa: F401
from test_stop_base_fixed import _state_after, plan_body

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.true_after_adjustment"
_REGISTRY = registry_mod.registry


@pytest.fixture(autouse=True)
def offered(monkeypatch):
    """Hidden in registry.json (ADR-358, open): the built behaviour is tested as if offered."""
    reg = dict(_REGISTRY())
    reg[KEY] = dataclasses.replace(reg[KEY], offered=True)
    monkeypatch.setattr(registry_mod, "registry", lambda: reg)


async def _rows(db, monkeypatch, stored, rule: str = "T-01", pnl: str = "-500") -> list[str]:  # noqa: F811
    """What the spot-near-short rule (T-01) answers for spot at the sold put, as it already was at the starting point.
    (A loss stop is never held at all, ADR-330 (47), so the setting has nothing to change for it.)"""
    monkeypatch.setattr(adjustment_readers, "current_user_ref", lambda: stored.user_ref)
    monkeypatch.setattr(s21, "NOW", datetime.datetime(2026, 10, 8, 9, 0, tzinfo=datetime.UTC))  # before the legs expire
    tracked = await adjustment_readers.read_tracked(stored.id, None, db=db)
    state = dataclasses.replace(_state_after(tracked, pnl), spot=Decimal("22400"))
    ev = pe.evaluate(plan_body(), state, {}, state, gap_until="09:30")
    return [type(r).__name__ for r in ev.results if r.rule_id == rule]


@pytest.mark.parametrize(("value", "adjustments", "row"), [
    (None, 1, "AlreadyTrue"), ("1", 1, "AlreadyTrue"), ("2", 1, "Flag"),
    ("2", 0, "AlreadyTrue")])  # at the entry there is no adjustment: the setting does not apply
async def test_a_rule_already_true_after_an_adjustment(db, monkeypatch, value, adjustments, row):  # noqa: F811
    _app, stored, _ids = await _book(db, max_adjustments=None, adjustments=adjustments)
    if value is not None:
        await store.set_preference(db, stored.user_ref, KEY, value)
    await store.set_preference(db, "someone-else", KEY, "2")  # another user's choice changes nothing here
    assert await _rows(db, monkeypatch, stored) == [row]


async def test_a_loss_stop_already_past_alerts_for_both_answers(db, monkeypatch):  # noqa: F811
    for value in ("1", "2"):
        async with db.begin_nested():
            _app, stored, _ids = await _book(db, max_adjustments=None, adjustments=1)
            await store.set_preference(db, stored.user_ref, KEY, value)
            assert await _rows(db, monkeypatch, stored, "T-06", "-5000") == ["Flag"]


async def test_an_unreadable_value_stays_quiet(db, monkeypatch):  # noqa: F811
    _app, stored, _ids = await _book(db, max_adjustments=None, adjustments=1)
    await store.set_preference(db, stored.user_ref, KEY, "2")

    async def broken(*_a, **_k):
        raise RuntimeError("database")
    monkeypatch.setattr(store, "values_for", broken)
    assert await _rows(db, monkeypatch, stored) == ["AlreadyTrue"]


async def test_hidden_warn_again_cannot_be_chosen_and_a_stored_pick_changes_nothing(db, monkeypatch):  # noqa: F811
    """"Warn again" sent nothing for a rule that had already alerted on the trade, so it is not offered."""
    _app, stored, _ids = await _book(db, max_adjustments=None, adjustments=1)
    await store.set_preference(db, stored.user_ref, KEY, "2")  # picked while it was offered
    monkeypatch.setattr(registry_mod, "registry", _REGISTRY)  # as shipped
    assert KEY not in store.preference_keys()
    with pytest.raises(SettingRefused):
        await store.set_preference(db, stored.user_ref, KEY, "2")
    assert await _rows(db, monkeypatch, stored) == ["AlreadyTrue"]
