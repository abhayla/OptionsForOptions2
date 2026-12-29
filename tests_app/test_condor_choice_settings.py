"""ADR-358: the twelve iron condor settings are registered but not offered, and a choice-type one works end to end once
offered (real routes, real store). ``_offer`` is the flip a building branch makes (``"offered": false`` removed).
Every test runs in a rolled-back transaction."""
from __future__ import annotations

import dataclasses
import pathlib
import sys
from decimal import Decimal
from http import HTTPStatus

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests_app"))

from ofo import settings as registry_mod  # noqa: E402
from ofo.settings import layers  # noqa: E402
from ofo_app import settings_store  # noqa: E402
from ofo_app import user_preferences_store as store  # noqa: E402
from ofo_app.real_action_store import DEFAULT_RESET_WAIT  # noqa: E402
from test_strategy_store import _client  # noqa: E402
from test_strategy_tracking import _setup  # noqa: E402
from test_user_preferences import PREFS, db  # noqa: E402, F401

pytestmark = pytest.mark.real_preferences

D = Decimal
KEY = "adjustments.reached_stop_watch"
HIDDEN = "adjustments.two_expiry_day_basis"  # not built yet
NEW = {  # key -> the default (ADR-358)
    KEY: "1", "adjustments.stop_reset_wait_minutes": "5", "adjustments.entry_quiet_minutes": "5",
    "adjustments.missed_time_exit": "1", "adjustments.two_expiry_day_basis": "1",
    "adjustments.true_after_adjustment": "1", "adjustments.stop_after_adjustment": "1",
    "adjustments.part_exit_counts": "1", "adjustments.side_closed": "1",
    "adjustments.attach_active_playbook": "1", "adjustments.suggestion_order": "2",
    "adjustments.stop_closes_wing": "1",
}
#: the ones whose behaviour is built (their "offered": false line is gone)
BUILT = {"adjustments.entry_quiet_minutes", "adjustments.part_exit_counts",
         "adjustments.side_closed",
         "adjustments.reached_stop_watch", "adjustments.missed_time_exit",  # the last built by ADR-351
         "adjustments.attach_active_playbook",
         "adjustments.stop_closes_wing",  # test_stop_closes_wing.py
         "adjustments.stop_reset_wait_minutes"}


def _offer(monkeypatch, key: str) -> None:
    reg = dict(registry_mod.registry())
    reg[key] = dataclasses.replace(reg[key], offered=True)
    monkeypatch.setattr(registry_mod, "registry", lambda: reg)


def test_the_twelve_are_registered_with_their_defaults_and_only_the_built_ones_are_offered():
    reg = registry_mod.registry()
    assert {k: registry_mod.plain(reg[k].default) for k in NEW} == NEW
    assert {k for k, s in reg.items() if not s.offered} == set(NEW) - BUILT
    assert set(NEW) & set(store.preference_keys()) == BUILT


def test_the_defaults_follow_the_accepted_decisions_and_the_words_say_what_happens():
    reg = registry_mod.registry()
    words = {k: dict(reg[k].choices).get(reg[k].default) for k in NEW}
    assert words["adjustments.suggestion_order"] == "Cost or credit"  # ADR-248 (accepted)
    assert words["adjustments.stop_closes_wing"] == "Ticked"  # ADR-257 (accepted)
    assert "A stop already saved is not changed" in reg["adjustments.stop_closes_wing"].what_it_changes
    wait = reg["adjustments.stop_reset_wait_minutes"]
    assert wait.default == D(DEFAULT_RESET_WAIT.seconds // 60)
    assert "After you answer continue there is no wait" in wait.what_it_changes


async def test_an_unoffered_key_is_not_listed_and_a_save_is_refused(db):  # noqa: F811
    app, *_ = await _setup(db)
    async with _client(app) as c:
        listed = {p["key"] for p in (await c.get(PREFS)).json()["preferences"]}
        saved = await c.post(f"{PREFS}/{HIDDEN}", json={"value": "2"})
        reset = await c.post(f"{PREFS}/{HIDDEN}/reset", json={})
        admin_listed = {s["key"] for g in (await c.get("/api/settings")).json()["groups"] for s in g["settings"]}
        admin_saved = await c.post(f"/api/settings/{HIDDEN}", json={"value": "2"})
    assert set(NEW) & listed == BUILT and set(NEW) & admin_listed == BUILT
    assert [saved.status_code, reset.status_code, admin_saved.status_code] == [HTTPStatus.NOT_FOUND] * 3


async def test_an_offered_choice_is_listed_with_its_words_saved_and_reset(db, monkeypatch):  # noqa: F811
    _offer(monkeypatch, KEY)
    app, *_ = await _setup(db)

    def mine(reply):
        return next(p for p in reply.json()["preferences"] if p["key"] == KEY)

    async with _client(app) as c:
        first = mine(await c.get(PREFS))
        saved = await c.post(f"{PREFS}/{KEY}", json={"value": "2"})
        outside = await c.post(f"{PREFS}/{KEY}", json={"value": "3"})
        back = await c.post(f"{PREFS}/{KEY}/reset", json={})
    assert first["choices"] == [{"value": "1", "words": "Until I act on it"},
                                {"value": "2", "words": "Until the end of that day"}]
    assert (first["value"], first["source"]) == ("1", "default")
    assert (mine(saved)["value"], mine(saved)["source"]) == ("2", "yours")
    assert outside.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert (mine(back)["value"], mine(back)["source"]) == ("1", "default")


async def test_no_admin_lock_exists_a_user_still_changes_a_value_the_admin_set(db, monkeypatch):  # noqa: F811
    """ADR-264 (2) "Users may change this" is NOT built (no switch, no field): this pins today's behaviour, and the
    change that builds the lock replaces it."""
    _offer(monkeypatch, KEY)
    app, *_ = await _setup(db)
    await settings_store.add_setting(db, KEY, "2", set_by="admin-test", correlation_id="adr358-test")
    async with _client(app) as c:
        listed = next(p for p in (await c.get(PREFS)).json()["preferences"] if p["key"] == KEY)
        saved = await c.post(f"{PREFS}/{KEY}", json={"value": "1"})
    assert (listed["value"], listed["admin_default"]) == ("2", "2")
    assert set(listed) == {"key", "label", "unit", "type", "what_it_changes", "value", "source", "admin_default",
                           "min", "max", "since", "history", "choices"}
    assert saved.status_code == HTTPStatus.OK


def test_a_plan_cannot_write_a_hidden_setting(monkeypatch):
    """Even once a key is in THREE_LAYER_KEYS, "offered": false keeps a plan from storing it."""
    monkeypatch.setattr(layers, "THREE_LAYER_KEYS", (*layers.THREE_LAYER_KEYS, HIDDEN))
    with pytest.raises(ValueError, match="not a setting a strategy can change"):
        layers.check_plan_settings({HIDDEN: "2"})
    _offer(monkeypatch, HIDDEN)
    assert layers.check_plan_settings({HIDDEN: "2"}) == {HIDDEN: "2"}
