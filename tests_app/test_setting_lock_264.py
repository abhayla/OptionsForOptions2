"""ADR-264 (2): the admin's "Users may change this" switch per setting a user can override (default on).

Spec basis: ADR-264 (2) "Each setting has an admin 'Users may change this' switch (default on); off, users see the admin
value greyed with 'Set by admin'"; ADR-245 (the three layers); REQ-167 AC-3 (every settings write is audited and passes
one guard). The lock is applied where values are resolved (``user_preferences_store.answers`` and
``ofo.settings.layers.resolve``), so every reader follows it.
"""
from __future__ import annotations

from decimal import Decimal
from http import HTTPStatus

import pytest
from ofo.settings import SettingRefused, layers
from ofo_app import adjustment_check, settings_in_force, settings_store
from ofo_app import user_preferences_store as store
from ofo_app.routes import settings as settings_route
from ofo_app.routes.broker import current_user_ref
from sqlalchemy import text
from test_background_worker import app_db_url, scenario_mode, seed_mod  # noqa: F401
from test_settings_route import env  # noqa: F401
from test_side_closed_every_trade_330_46 import _asked, _exit, _rebuild, _seed

pytestmark = pytest.mark.real_preferences

D = Decimal
KEY = "adjustments.near_level_percent"  # default 0.5
CHOICE = "adjustments.side_closed"  # 1 ask me (default), 2 carry on
GAP = layers.CARRY_GAP_PERCENT
PREFS = "/api/adjustments/preferences"
AUDITS = text("SELECT count(*) FROM public.audit_events WHERE payload->>'reason' LIKE 'userlock.%'")
REFUSED = "is set by your administrator, so your own value cannot be changed."


async def _switch(client, key: str, allowed: bool):
    return await client.post(f"/api/settings/{key}/users-may-change", json={"allowed": allowed, "note": ""})


def _mine(body: dict, key: str = KEY) -> dict:
    return next(p for p in body["preferences"] if p["key"] == key)


def _admin_row(body: dict, key: str) -> dict:
    return next(s for g in body["groups"] for s in g["settings"] if s["key"] == key)


async def test_core_off_shows_the_admin_value_refuses_writes_keeps_the_stored_value_on_returns_it(env):  # noqa: F811
    env.app.dependency_overrides[current_user_ref] = lambda: "owner"
    c = env.client
    assert (await c.post(f"{PREFS}/{KEY}", json={"value": "1.0"})).status_code == HTTPStatus.OK
    off = await _switch(c, KEY, False)
    assert off.status_code == HTTPStatus.OK, off.text
    assert off.json()["users_may_change"] is False

    got = _mine((await c.get(PREFS)).json())
    assert (got["value"], got["source"], got["locked"]) == ("0.5", "default", True)
    values = await store.values_for(env.session, "owner")
    assert (values[KEY], KEY in values.own) == (D("0.5"), False)
    assert await store.value_or_default(env.session, "owner", KEY) == D("0.5")

    for path, body in ((f"{PREFS}/{KEY}", {"value": "2"}), (f"{PREFS}/{KEY}/reset", {})):
        r = await c.post(path, json=body)
        assert r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, r.text
        assert r.json()["reason"].endswith(REFUSED)
    with pytest.raises(SettingRefused):
        await store.set_preference(env.session, "owner", KEY, "2")
    assert [h.value for h in (await store.history(env.session, "owner"))[KEY]] == [D("1.0")]

    # the admin's own change reaches the locked user
    assert (await c.post(f"/api/settings/{KEY}", json={"value": "0.7", "note": ""})).status_code == HTTPStatus.OK
    assert _mine((await c.get(PREFS)).json())["value"] == "0.7"

    assert (await _switch(c, KEY, True)).json()["users_may_change"] is True
    got = _mine((await c.get(PREFS)).json())
    assert (got["value"], got["source"], got["locked"]) == ("1", "yours", False)


async def test_the_switch_is_default_on_only_for_user_settings_audited_and_admin_guarded(env):  # noqa: F811
    c = env.client
    body = (await c.get("/api/settings")).json()
    assert _admin_row(body, KEY)["users_may_change"] is True
    assert _admin_row(body, "pricing.risk_free_rate")["users_may_change"] is None
    assert (await _switch(c, "pricing.risk_free_rate", False)).status_code == HTTPStatus.NOT_FOUND
    assert (await _switch(c, "adjustments.nope", False)).status_code == HTTPStatus.NOT_FOUND
    r = await c.post(f"/api/settings/{KEY}/users-may-change", json={"allowed": 0})
    assert r.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    before = await env.count(AUDITS)
    assert (await _switch(c, KEY, False)).status_code == HTTPStatus.OK
    assert await env.count(AUDITS) == before + 1

    def deny():
        from fastapi import HTTPException  # noqa: PLC0415
        raise HTTPException(status_code=403)

    env.app.dependency_overrides[settings_route.require_admin] = deny
    assert (await _switch(c, KEY, True)).status_code == HTTPStatus.FORBIDDEN
    assert _admin_row((await c.get("/api/settings")).json(), KEY)["users_may_change"] is False


async def test_the_admin_page_gets_the_words_of_a_choice_setting(env):  # noqa: F811
    body = (await env.client.get("/api/settings")).json()
    choices = _admin_row(body, CHOICE)["choices"]
    assert [x["value"] for x in choices] == ["1", "2"] and all(x["words"] for x in choices)
    assert _admin_row(body, KEY)["choices"] == []


async def test_a_trades_own_plan_value_is_not_used_while_locked(env):  # noqa: F811
    plan = {GAP: "4"}
    admin = (await settings_store.settings_in_force(env.session))[GAP]
    values = await store.values_for(env.session, "owner")
    assert adjustment_check.carry_gap_of(admin, values, plan).value == D(4)
    assert (await _switch(env.client, GAP, False)).status_code == HTTPStatus.OK
    values = await store.values_for(env.session, "owner")
    got = adjustment_check.carry_gap_of(admin, values, plan)
    assert (got.value, got.source) == (admin, layers.SOURCE_DEFAULT)
    one = settings_in_force.setting_of(GAP, values, plan)
    assert (one.value, one.source) == (admin, layers.SOURCE_DEFAULT)
    assert (await _switch(env.client, GAP, True)).status_code == HTTPStatus.OK
    assert adjustment_check.carry_gap_of(admin, await store.values_for(env.session, "owner"), plan).value == D(4)


async def test_a_lock_row_that_is_not_one_or_zero_counts_as_locked(env):  # noqa: F811
    await store.set_preference(env.session, "owner", KEY, "1.0")
    await env.session.execute(text("INSERT INTO public.app_settings (key, value, effective_from, set_by) "
                                   "VALUES (:k, 7, clock_timestamp(), 'x')"), {"k": f"userlock.{KEY}"})
    assert (await store.values_for(env.session, "owner"))[KEY] == D("0.5")
    assert _admin_row((await env.client.get("/api/settings")).json(), KEY)["users_may_change"] is False


async def test_an_unreadable_lock_never_answers_the_users_own_value(env, monkeypatch):  # noqa: F811
    await store.set_preference(env.session, "owner", KEY, "1.0")

    async def broken(*_a, **_k):
        raise RuntimeError("database")

    monkeypatch.setattr(settings_store, "locked_keys", broken)
    with pytest.raises(RuntimeError):
        await store.values_for(env.session, "owner")
    assert await store.value_or_default(env.session, "owner", KEY) == D("0.5")


async def _admin(engine, key: str, allowed: bool) -> None:
    async with engine.begin() as conn:
        await settings_store.set_user_change(conn, key, allowed, set_by="admin-test", correlation_id="lock-test")


async def test_the_worker_uses_the_admin_value_while_locked(app_db_url, monkeypatch):  # noqa: F811
    """The real worker rebuild: the user chose "carry on" (2); locked, the admin default "ask me" raises the alert."""
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    async with app_db_url.begin() as conn:
        await store.set_preference(conn, "owner", CHOICE, "2")
    try:
        await _admin(app_db_url, CHOICE, False)
        await _exit(sid, "CE")
        await _rebuild(scn)
        assert len(await _asked(sid)) == 1
    finally:
        await _admin(app_db_url, CHOICE, True)
        async with app_db_url.begin() as conn:
            await store.reset_preference(conn, "owner", CHOICE)
