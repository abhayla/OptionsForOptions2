"""REQ-168 AC-2..AC-5: per-user adjustment preferences (migration 0033, ``ofo_app.user_preferences_store``,
``routes.adjustment_preferences``) and their wiring into the near-level alert of the tracking view.

Spec basis: ADR-222 (7) "A user who has not changed a value follows the admin default in force (an admin change moves
them); a user who changed it keeps their own"; (9) "applies at the next check ... a strategy's saved plan ... is not
changed by it; every alert line names the value it used"; REQ-168 AC-3 "A user reads and changes only their own
preferences ... passes one guard".

Real input: the recorded 2026-10-08 replay (test_strategy_tracking), NIFTY 50 at 22,533.25; a three-leg untyped shape
(no playbook) whose short 22400 is 133.25 points = 0.59% away. Every test runs in a rolled-back transaction: the
preference and settings tables are insert-only, a committed row would stay for ever.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from decimal import Decimal
from functools import partial
from http import HTTPStatus
from types import SimpleNamespace

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests_app"))

from ofo.adjustment import playbook_eval, roll_check  # noqa: E402
from ofo.settings import SettingRefused  # noqa: E402
from ofo_app import settings_store  # noqa: E402
from ofo_app import user_preferences_store as store  # noqa: E402
from ofo_app.main import create_app  # noqa: E402
from ofo_app.roll_setting_check import _found  # noqa: E402
from ofo_app.routes import adjustment_preferences as prefs_routes  # noqa: E402
from ofo_app.routes import tracking as tracking_routes  # noqa: E402
from ofo_app.routes.adjustment import _number_owners, _setting_words  # noqa: E402
from ofo_app.settings_store import SettingsError  # noqa: E402
from test_strategy_store import _client  # noqa: E402
from test_strategy_tracking import _paper_body, _setup  # noqa: E402

D = Decimal
pytestmark = pytest.mark.real_preferences

KEY = "adjustments.near_level_percent"
PREFS = "/api/adjustments/preferences"


@pytest.fixture
async def db(app_engine):
    """One connection whose outer transaction is always rolled back (the route's commits become savepoints)."""
    async with app_engine.connect() as conn:
        outer = await conn.begin()
        try:
            yield conn
        finally:
            await outer.rollback()


async def _untyped(db_conn):
    """The app (rolled-back db, the user from ``_setup``) with a tracked three-leg untyped shape; the tracking
    threshold comes from the REAL dependency (the user's preference), not an override."""
    app, stored, *_ = await _setup(db_conn)
    del app.dependency_overrides[tracking_routes.get_near_level_threshold]
    body = _paper_body(stored)
    body["orders"] = body["orders"][:3]
    return app, stored, body


def _near_short(view: dict) -> list[tuple[str, str, str]]:
    return [(d["level"], d["threshold_percent"], d["line"]) for d in view["detections"]
            if d["condition"] == "near_short_strike"]


async def _plan_digest(conn, strategy_id: int) -> str:
    rows = (await conn.execute(text(
        "SELECT s::text FROM public.strategies s WHERE id = :i UNION ALL "
        "SELECT p::text FROM public.strategy_adjustment_plans p WHERE strategy_id = :i ORDER BY 1"),
        {"i": strategy_id})).scalars().all()
    return hashlib.md5("\n".join(rows).encode()).hexdigest()  # noqa: S324 - a change detector, not security


async def test_core_proof_user_value_then_reset_then_admin_default_moves_the_reset_user(db):
    """Core proof (REQ-168 AC-4, AC-5): 22400 is 0.59% from 22533.25.
    no rows -> admin/registry default 0.5 -> no flag; the user sets 1.0 -> the next check flags it and the line names
    1.0%; reset -> follows the default (0.5) -> no flag; the admin sets the default 0.6 -> the reset user follows 0.6
    -> flags naming 0.6%; the saved strategy and its plan rows are unchanged throughout."""
    app, stored, body = await _untyped(db)
    async with _client(app) as c:
        placed = await c.post(f"/paper/strategies/{stored.id}/orders", json=body)
        assert placed.status_code == HTTPStatus.CREATED, placed.text
        before = await _plan_digest(db, stored.id)

        view = (await c.get(f"/strategies/{stored.id}/tracking")).json()
        assert _near_short(view) == []  # 0.59% > 0.5% (the default)

        r = await c.post(f"{PREFS}/{KEY}", json={"value": "1.0"})
        assert r.status_code == HTTPStatus.OK, r.text
        view = (await c.get(f"/strategies/{stored.id}/tracking")).json()
        assert _near_short(view) == [("22400.00", "1.0", "Index 22533.25 is within 1.0% of the short strike 22400.00 "
                                                       "(0.59% away).")]

        r = await c.post(f"{PREFS}/{KEY}/reset", json={})
        assert r.status_code == HTTPStatus.OK, r.text
        mine = next(p for p in r.json()["preferences"] if p["key"] == KEY)
        assert (mine["value"], mine["source"], mine["admin_default"]) == ("0.5", "default", "0.5")
        assert [h["value"] for h in mine["history"]] == [None, "1"]  # AC-2: the reset is a row, the change kept
        view = (await c.get(f"/strategies/{stored.id}/tracking")).json()
        assert _near_short(view) == []

        await settings_store.add_setting(db, KEY, "0.6", set_by="admin-test", correlation_id="prefs-test")
        view = (await c.get(f"/strategies/{stored.id}/tracking")).json()
        assert _near_short(view) == [("22400.00", "0.6", "Index 22533.25 is within 0.6% of the short strike "
                                                         "22400.00 (0.59% away).")]
        assert await _plan_digest(db, stored.id) == before


async def test_a_users_own_value_is_kept_when_the_admin_default_changes(db):
    await store.set_preference(db, "user-a", KEY, "1.0")
    await settings_store.add_setting(db, KEY, "0.6", set_by="admin-test", correlation_id="prefs-test")
    got = (await store.answers(db, "user-a"))[KEY]
    assert (got.value, got.source, got.admin_default) == (D("1.0"), "yours", D("0.6"))


async def test_isolation_a_write_by_user_a_never_changes_user_b(db):
    await store.set_preference(db, "user-a", KEY, "1.0")
    b = (await store.answers(db, "user-b"))[KEY]
    assert (b.value, b.source) == (D("0.5"), "default")
    assert (await store.history(db, "user-b"))[KEY] == []
    assert [r.value for r in (await store.history(db, "user-a"))[KEY]] == [D("1.0")]


async def test_isolation_over_http_the_guard_decides_whose_row_is_written(db):
    app, _stored, _body = await _untyped(db)
    app.dependency_overrides[prefs_routes.require_user] = lambda: "user-a"
    async with _client(app) as c:
        assert (await c.post(f"{PREFS}/{KEY}", json={"value": "2"})).status_code == HTTPStatus.OK
        app.dependency_overrides[prefs_routes.require_user] = lambda: "user-b"
        mine = next(p for p in (await c.get(PREFS)).json()["preferences"] if p["key"] == KEY)
    assert (mine["value"], mine["source"], mine["history"]) == ("0.5", "default", [])


def test_every_preference_route_and_the_read_dependency_depend_on_the_one_guard():
    """AC-3: a route under /api/adjustments/preferences without ``require_user`` fails the suite."""
    def deps(dependant) -> set:
        out = set()
        for d in dependant.dependencies:
            out.add(d.call)
            out |= deps(d)
        return out

    app = create_app()
    routes = [r for r in app.routes if getattr(r, "path", "").startswith(PREFS)]
    assert {(next(iter(r.methods)), r.path) for r in routes} == {
        ("GET", PREFS), ("POST", PREFS + "/{key}"), ("POST", PREFS + "/{key}/reset")}
    assert all(prefs_routes.require_user in deps(r.dependant) for r in routes)
    from fastapi.dependencies.utils import get_dependant  # noqa: PLC0415
    assert prefs_routes.require_user in deps(get_dependant(path="", call=prefs_routes.get_user_preferences))


@pytest.mark.parametrize(("raw", "status", "reason"), [
    ("9", 422, "Alert distance with no playbook must be between 0.1 and 5 (percent)."),
    ("abc", 422, "Alert distance with no playbook must be a number, for example 0.5."),
])
async def test_a_refused_value_answers_the_reason_and_writes_nothing(db, raw, status, reason):
    app, _stored, _body = await _untyped(db)
    async with _client(app) as c:
        r = await c.post(f"{PREFS}/{KEY}", json={"value": raw})
    assert (r.status_code, r.json()["reason"]) == (status, reason)
    user = next(iter(_users(app)))
    assert (await store.history(db, user))[KEY] == []


def _users(app) -> list[str]:
    from ofo_app.routes import strategies as strategy_routes  # noqa: PLC0415
    return [app.dependency_overrides[strategy_routes.current_user_ref]()]


async def test_an_unknown_key_is_404(db):
    app, _stored, _body = await _untyped(db)
    async with _client(app) as c:
        r = await c.post(f"{PREFS}/pricing.risk_free_rate", json={"value": "0.07"})  # an admin-only setting
        r2 = await c.post(f"{PREFS}/adjustments.nope/reset", json={})
    assert (r.status_code, r2.status_code) == (404, 404)
    assert r.json()["reason"] == "There is no adjustment preference with that name."


async def test_a_gap_time_with_60_minutes_is_refused(db):
    with pytest.raises(SettingRefused) as info:
        await store.set_preference(db, "user-a", "adjustments.gap_at_open_until", "960")
    assert info.value.code == "setting_not_a_time"


async def test_a_stored_own_value_the_registry_now_refuses_fails_closed(db):
    await db.execute(text("INSERT INTO public.user_adjustment_preferences (user_ref, key, value, effective_from) "
                          "VALUES ('user-a', :k, 9, clock_timestamp())"), {"k": KEY})
    with pytest.raises(store.PreferencesError):
        await store.answers(db, "user-a")


async def test_an_admin_default_the_registry_now_refuses_fails_closed(db):
    await db.execute(text("INSERT INTO public.app_settings (key, value, effective_from, set_by) "
                          "VALUES (:k, 9, clock_timestamp(), 'raw-test')"), {"k": KEY})
    with pytest.raises(SettingsError):
        await store.answers(db, "user-b")  # a user with no own value follows a refused default: no figure


@pytest.mark.parametrize("sql", [
    "UPDATE public.user_adjustment_preferences SET value = 2 WHERE user_ref = 'user-a'",
    "DELETE FROM public.user_adjustment_preferences WHERE user_ref = 'user-a'",
    "TRUNCATE public.user_adjustment_preferences",
])
async def test_the_application_role_cannot_update_delete_or_truncate(db, sql):
    await store.set_preference(db, "user-a", KEY, "1.0")
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await db.execute(text(sql))


@pytest.mark.parametrize("sql", [
    "UPDATE public.user_adjustment_preferences SET value = 2",
    "DELETE FROM public.user_adjustment_preferences",
    "TRUNCATE public.user_adjustment_preferences",
])
async def test_the_guard_refuses_update_delete_truncate_even_for_the_owner(admin_engine, sql):
    async with admin_engine.connect() as conn:
        trans = await conn.begin()
        try:
            await conn.execute(text("INSERT INTO public.user_adjustment_preferences (user_ref, key, value, "
                                    "effective_from) VALUES ('owner-test', :k, 1, clock_timestamp())"), {"k": KEY})
            with pytest.raises(DBAPIError) as info:
                await conn.execute(text(sql))
            assert getattr(info.value.orig, "sqlstate", None) == "OF033"
        finally:
            await trans.rollback()


async def test_a_back_dated_raw_insert_is_refused(db):
    with pytest.raises(DBAPIError) as info:
        async with db.begin_nested():
            await db.execute(text("INSERT INTO public.user_adjustment_preferences (user_ref, key, value, "
                                  "effective_from) VALUES ('user-a', :k, 1, clock_timestamp() - interval '1 minute')"),
                             {"k": KEY})
    assert getattr(info.value.orig, "sqlstate", None) == "OF033"


# ---- ADR-331 (3): a roll setting never lands inside the user's own alert --------------------------------------------

PERCENT = "adjustments.roll_percent_weekly"
ALERT_REFUSAL = ("Not saved. Your alert fires within 0.75% of a sold strike, so a roll to 0.5% would set it off again "
                 "at once. The roll distance must be more than 0.75%.")


async def test_a_roll_distance_inside_the_alert_and_a_delta_above_it_are_refused_and_write_nothing(db):
    app, _stored, _body = await _untyped(db)
    user = next(iter(_users(app)))
    async with _client(app) as c:
        near = await c.post(f"{PREFS}/{PERCENT}", json={"value": "0.5"})
        delta = await c.post(f"{PREFS}/adjustments.short_delta_weekly", json={"value": "0.35"})
        wide = await c.post(f"{PREFS}/{PERCENT}", json={"value": "0.8"})
    assert (near.status_code, near.json()["reason"]) == (HTTPStatus.UNPROCESSABLE_ENTITY, ALERT_REFUSAL)
    assert delta.status_code == HTTPStatus.UNPROCESSABLE_ENTITY and "delta 0.35" in delta.json()["reason"]
    assert wide.status_code == HTTPStatus.OK, wide.text
    history = await store.history(db, user)
    assert history["adjustments.short_delta_weekly"] == [] and [r.value for r in history[PERCENT]] == [D("0.8")]


async def test_the_same_check_runs_when_the_alert_side_changes(db):
    app, _stored, _body = await _untyped(db)
    async with _client(app) as c:
        wide_alert = await c.post(f"{PREFS}/{KEY}", json={"value": "1.2"})  # target delta basis: allowed
        assert wide_alert.status_code == HTTPStatus.OK, wide_alert.text
        assert (await c.post(f"{PREFS}/{KEY}/reset", json={})).status_code == HTTPStatus.OK
        assert (await c.post(f"{PREFS}/adjustments.roll_basis", json={"value": "3"})).status_code == HTTPStatus.OK
        refused = await c.post(f"{PREFS}/{KEY}", json={"value": "1.2"})
        standard = (await c.get("/api/playbooks", params={"type": "ic"})).json()["playbooks"][0]
        body = (await c.get(f"/api/playbooks/{standard['id']}")).json()["body"]
        body["triggers"]["T-01"]["weekly"] = ["1.25", "0.5", "0.3"]
        own = await c.post("/api/playbooks", json={"type": "ic", "name": "Wide alert", "body": body})
    assert refused.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert "within 1.2% of a sold strike" in refused.json()["reason"]
    assert own.status_code == HTTPStatus.CONFLICT, own.text
    assert "this alert fires within 1.25% of a sold strike" in own.json()["what_happened"]


async def test_the_save_checks_playbook_read_equals_the_stores_active_one_for_every_type(db):
    """The check reads playbooks with its own queries (the order-closure wall): they answer as ``active_for``."""
    from ofo.adjustment.playbook_types import SHOWN_NAMES  # noqa: PLC0415
    from ofo_app import playbook_store, roll_setting_check  # noqa: PLC0415

    own = dict((await playbook_store.active_for(db, "owner", "ic")).body)
    made = await playbook_store.create(db, "owner", "ic", "Mine", own)
    await playbook_store.make_active(db, "owner", made.id)
    for kind in SHOWN_NAMES:
        want = (await playbook_store.active_for(db, "owner", kind)).body["triggers"]
        got = (await roll_setting_check.active_body(db, "owner", kind))["triggers"]
        for tid in ("T-01", "T-03"):
            assert [str(x) for x in got[tid]["weekly"]] == [str(x) for x in want[tid]["weekly"]], (kind, tid)
            assert got[tid]["on"] == want[tid]["on"], (kind, tid)


async def test_a_points_alert_is_checked_at_niftys_last_close_on_save(db):
    """ADR-331 (7): 300 points at 23,400 is 1.29 %, so a 1.0 % roll would set it off again; refused, nothing written."""
    from ofo_app import playbook_store  # noqa: PLC0415
    from sqlalchemy import text  # noqa: PLC0415

    app, _stored, _body = await _untyped(db)
    user = next(iter(_users(app)))
    await db.execute(text("INSERT INTO public.last_close (instrument_id, trade_date, price, price_at, source) "
                          "VALUES ('NSE_INDEX:1001', DATE '2026-11-02', 23400, TIMESTAMPTZ '2026-11-02 15:30+05:30', 'seed') "
                          "ON CONFLICT DO NOTHING"))
    own = json.loads(json.dumps(dict((await playbook_store.active_for(db, user, "ic")).body), default=str))
    own["triggers"]["T-01b"] = {**own["triggers"]["T-01b"], "on": True, "weekly": ["300"] * 3}
    made = await playbook_store.create(db, user, "ic", "Points", own)
    await playbook_store.make_active(db, user, made.id)
    await db.commit()
    async with _client(app) as c:
        refused = await c.post(f"{PREFS}/adjustments.roll_percent_weekly", json={"value": "1.0"})
        wide = await c.post(f"{PREFS}/adjustments.roll_percent_weekly", json={"value": "1.3"})
    assert refused.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, refused.json()
    assert "300 points" in refused.json()["reason"] and "1.29%" in refused.json()["reason"]
    assert wide.status_code == HTTPStatus.OK, wide.json()


def test_the_roll_line_says_whose_number_picked_the_strike():
    """ADR-331 (7): the user's own distance is never worded as the standard one, whoever chose the method."""
    mine = SimpleNamespace(own={"adjustments.short_delta_weekly": Decimal("0.2")})
    owners = _number_owners(mine, "weekly", "NIFTY")
    assert owners == {"delta": "user", "market_percent": "default", "points": "default"}
    built = SimpleNamespace(refusal_message=None, step_basis="delta", step_value=Decimal("0.2"), basis_source="default")
    assert _setting_words(built, owners) == (
        "Picked by target delta, 0.2 or less (your number). Roll method: the standard setting.")
    assert _setting_words(built, _number_owners(None, "weekly", "NIFTY")) is None
    body = {"triggers": {"T-01": {"on": True, "cmp": "le", "weekly": ["1.0"]}},
            "stages": {"weekly": [{"from": 0, "to": None}]}, "tightened": ["T-01"],
            "day_rules": [{"on": True, "action": playbook_eval.DAY_ACTION_TIGHTEN, "when": "expiry", "at": "09:15",
                           "percent": "50"}]}
    [found] = _found("market_percent", {"weekly": Decimal("1.2")}, {}, partial(roll_check.alerts_of, [body]))
    assert found.expiry_day and found.alert == Decimal("1.5")
    untightened = dict(body, day_rules=[])
    [plain] = _found("market_percent", {"weekly": Decimal("0.8")}, {}, partial(roll_check.alerts_of, [untightened]))
    assert not plain.expiry_day
