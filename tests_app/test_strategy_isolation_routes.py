"""#659: every mutating route that reaches a stored strategy refuses across the live / scenario line (409
``scenario_strategy_isolated``), through one app-wide dependency (``scenario_guard.guard_strategy_isolation``).

Spec basis: IC e2e paper contract design decision 4 (isolation both ways); the rule is
``scenario_guard.isolation_refusal``. Order routes in SCENARIO mode keep their own guards (409 ``scenario_no_orders``).
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from ofo.errors import render
from ofo_app import db as app_db
from ofo_app import scenario_mode
from sqlalchemy import text
from test_adjustment_plan import _call, _reset_engine, _seeded, _system_ic
from test_strategy_alert_style import app_db_url  # noqa: F401 - the shared fixture

DB = "postgresql+asyncpg://example@127.0.0.1:1/x"
CONFLICT = 409
MODE = "PATH-01"
ISOLATED = render("scenario_strategy_isolated").code
NO_ORDERS = render("scenario_no_orders").code
UNCHECKED = render("internal_system_service_unavailable").code  # the marker could not be read: try again
UNAVAILABLE = 503

#: Mutating routes that reach a stored strategy through another id: (method, path) -> the JSON body to send.
BY_OTHER_ID = {
    ("POST", "/api/alerts/{alert_id}/answer"): {"answer": "continue"},
    ("POST", "/api/adjustment-opportunities/{suggestion_id}/dismiss"): {},
    ("POST", "/api/adjustment-opportunities/{suggestion_id}/acted-on"): {},
    ("POST", "/strategies/bulk-delete"): {"items": [{"id": 1, "expected_revision": 1}]},
}
#: Mutating routes that write no one stored strategy. A new route must be put here (with its reason) or be guarded.
NO_STORED_STRATEGY = {
    ("POST", "/api/broker/disconnect"), ("POST", "/api/scenario/frame"),
    ("POST", "/api/playbooks"), ("POST", "/api/playbooks/{playbook_id}/duplicate"),
    ("PATCH", "/api/playbooks/{playbook_id}"), ("PUT", "/api/playbooks/{playbook_id}"),
    ("DELETE", "/api/playbooks/{playbook_id}"), ("POST", "/api/playbooks/{playbook_id}/activate"),
    ("POST", "/api/playbooks/test"),  # reads only (its own scope: #678)
    ("POST", "/api/strategies/{strategy_id}/adjustment-approaches"),  # a read (REQ-155); its backfill: see below
    ("POST", "/paper/alerts/read"),  # marks every alert of the user read, no one strategy
    ("POST", "/api/strategies/leg-edit"), ("POST", "/api/strategies/outcome"),  # engine reads
    ("POST", "/api/strategies/planned-entry"), ("POST", "/api/strategies/load-template"),
    ("POST", "/api/strategies/quick-pick"),
    ("POST", "/strategies"),  # creates: the server writes the marker itself
    ("POST", "/api/settings/charges"), ("POST", "/api/settings/{key}"), ("POST", "/api/settings/{key}/reset"),
    ("POST", "/api/adjustments/preferences/{key}"), ("POST", "/api/adjustments/preferences/{key}/reset"),
    ("POST", "/api/system-playbooks/{strategy_type}/versions"),
    ("POST", "/api/system-playbooks/{strategy_type}/versions/{version}/restore"),
    ("POST", "/api/system-playbooks/{strategy_type}/approve"),
}


def _app(monkeypatch, scenario: str | None, url: str | None = DB):
    from ofo_app.config import get_settings  # noqa: PLC0415
    from ofo_app.main import create_app  # noqa: PLC0415
    monkeypatch.setenv("APP_ENV", "test")
    if url is not None:
        monkeypatch.setenv("DATABASE_URL", url)
    if scenario is None:
        monkeypatch.delenv("OFO_SCENARIO", raising=False)
    else:
        monkeypatch.setenv("OFO_SCENARIO", scenario)
    get_settings.cache_clear()
    scenario_mode._loaded.clear()
    if url is None:  # a database test: the engine of this test's own loop
        _reset_engine()
    return create_app()


def _mutating(app) -> list[tuple[str, str]]:
    return sorted((m, r.path) for r in app.routes for m in getattr(r, "methods", None) or ()
                  if m in scenario_mode.MUTATING_METHODS)


def _strategy_routes(app) -> list[tuple[str, str]]:
    return [k for k in _mutating(app) if k not in NO_STORED_STRATEGY
            and ("{strategy_id}" in k[1] or k in BY_OTHER_ID)]


def _url(path: str, ident: int) -> str:
    path = re.sub(r"\{(strategy_id|alert_id|suggestion_id)\}", str(ident), path)
    return path.replace("{direction}", "above").replace("{trigger_id}", "1").replace("{seq}", "1") \
        .replace("{number}", "1")


def test_every_mutating_route_is_guarded_or_listed_as_touching_no_strategy(monkeypatch):
    from ofo_app import scenario_guard  # noqa: PLC0415
    app = _app(monkeypatch, None)
    unknown = [k for k in _mutating(app) if k not in _strategy_routes(app) and k not in NO_STORED_STRATEGY]
    assert unknown == []
    for route in app.routes:
        for method in getattr(route, "methods", None) or ():
            if (method, route.path) in _strategy_routes(app):
                calls = [d.call for d in route.dependant.dependencies]
                assert scenario_guard.guard_strategy_isolation in calls, (method, route.path)
                if (method, route.path) in scenario_mode.PAPER_ORDER_ROUTES:  # the app guard leaves these to it
                    assert scenario_guard.guard_paper_order in calls, (method, route.path)
    assert len(_strategy_routes(app)) == 26  # noqa: PLR2004 - the size of the class


@pytest.mark.parametrize("mode", [None, MODE])
async def test_an_unreadable_marker_refuses_every_strategy_route(monkeypatch, mode):
    """No reachable database: the marker read fails -> refused (fail closed), in both modes, and said as "could not
    check, try again", never as "another mode"."""
    monkeypatch.setenv("OFO_ORDER_PATH", "1")
    app = _app(monkeypatch, mode)
    wrong = []
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        for method, path in _strategy_routes(app):
            if mode is None and (method, path) in scenario_mode.REAL_ORDER_ROUTES:
                continue  # checked on the strategy the route loads (the real-row test below)
            r = await ac.request(method, _url(path, 1), json=BY_OTHER_ID.get((method, path), {}))
            want = (CONFLICT, NO_ORDERS) if mode and (method, path) in scenario_mode.ORDER_ROUTES else (
                UNAVAILABLE, UNCHECKED)
            if (r.status_code, r.json().get("code")) != want:
                wrong.append((method, path, r.status_code, r.json().get("code")))
    assert wrong == []


@pytest.mark.parametrize("raw", ["7.0", "%207%20", "+7"])
async def test_every_spelling_the_route_reads_as_an_id_is_checked(monkeypatch, caplog, raw):
    app = _app(monkeypatch, None)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.delete(f"/strategies/{raw}?expected_revision=1")
    assert r.status_code == UNAVAILABLE and r.json()["code"] == UNCHECKED, r.text  # the marker was asked for
    assert "scenario marker could not be read" in caplog.text


# ---- real database: each marker state in each mode ---------------------------------------------------------------
_SET = text("UPDATE public.strategies SET scenario_id = :marker WHERE id = :id")
_ROW = text("SELECT name, revision, deleted_at FROM public.strategies WHERE id = :id")
_ALERT = text("INSERT INTO public.adjustment_suggestions (strategy_id, rule_id, kind, outcome, shown_at) "
              "VALUES (:id, 'r' || gen_random_uuid(), NULL, 'open', now()) RETURNING id")
_ATTEMPTS = text("SELECT count(*) FROM public.order_attempts WHERE strategy_id = :id")
_ALERT_ROW = text("SELECT outcome, answer FROM public.adjustment_suggestions WHERE id = :id")


@pytest.mark.parametrize(("mode", "marker", "refused"), [
    (None, None, False), (None, MODE, True), (None, "ADJ-02", True),
    (MODE, MODE, False), (MODE, None, True), (MODE, "ADJ-02", True),
])
async def test_each_marker_state_on_real_rows(  # noqa: PLR0913
        app_db_url, admin_engine, monkeypatch, mode, marker, refused):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, MODE)
    async with admin_engine.begin() as conn:  # the app role may not rewrite a marker
        await conn.execute(_SET, {"marker": marker, "id": sid})
    async with app_db_url.begin() as conn:
        alert = (await conn.execute(_ALERT, {"id": sid})).scalar_one()
        before = (await conn.execute(_ROW, {"id": sid})).one()
        attempts = (await conn.execute(_ATTEMPTS, {"id": sid})).scalar_one()
    app = _app(monkeypatch, mode, None)
    from ofo_app.routes import execute, execution_return  # noqa: PLC0415
    for door in (execute, execution_return):  # a session is there, so only the marker stands between it and a basket
        app.dependency_overrides[door.get_kite_session] = lambda: object()  # noqa: PLW0108

    book_reads: list[int] = []

    async def numbered(_req):  # Zerodha's book read
        book_reads.append(1)
        return 1, []

    monkeypatch.setattr(execute, "_reserve_number", numbered)
    calls = [("POST", f"/api/alerts/{alert}/answer", {"answer": "continue"}),
             ("POST", f"/api/adjustment-opportunities/{alert}/dismiss", {}),
             ("POST", f"/api/adjustment-opportunities/{alert}/acted-on", {}),
             ("PUT", f"/api/strategies/{sid}/monitoring-pause", {}),
             ("PATCH", f"/strategies/{sid}/name", {"name": "x", "expected_revision": before.revision}),
             ("POST", "/strategies/bulk-delete",
              {"items": [{"id": sid, "expected_revision": before.revision}]}),
             ("DELETE", f"/strategies/{sid}?expected_revision={before.revision}", None)]
    if mode is None:  # in scenario mode the real order routes are refused whatever the marker (scenario_no_orders)
        monkeypatch.setenv("OFO_ORDER_PATH", "1")
        calls[:0] = [("POST", f"/strategies/{sid}/execute", {"action": "ENTRY", "revision": before.revision}),
                     ("POST", f"/strategies/{sid}/execution/return", None)]
    answers = []
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        for method, path, body in calls:
            r = await ac.request(method, path, json=body)
            answers.append((method, path, r.status_code, r.json().get("code")))
    await app_db.close_db()
    async with app_db_url.connect() as conn:
        after = (await conn.execute(_ROW, {"id": sid})).one()
        alert_after = (await conn.execute(_ALERT_ROW, {"id": alert})).one()
        attempts_after = (await conn.execute(_ATTEMPTS, {"id": sid})).scalar_one()
    if refused:
        assert [a for a in answers if a[2:] != (CONFLICT, ISOLATED)] == []
        assert after == before and tuple(alert_after) == ("open", None)
        assert (attempts_after, book_reads) == (attempts, [])  # refused before the attempt row and Zerodha's book
    else:
        assert [a for a in answers if a[3] == ISOLATED] == []  # a real or same-scenario strategy passes the guard


@pytest.mark.parametrize("mode", [None, MODE])
async def test_an_absent_strategy_is_left_to_the_routes_own_answer(app_db_url, monkeypatch, mode):  # noqa: F811
    await _seeded(app_db_url, monkeypatch, MODE)
    app = _app(monkeypatch, mode, None)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.delete("/strategies/999999999?expected_revision=1")
    await app_db.close_db()
    assert r.status_code == 404, r.text  # noqa: PLR2004


async def test_bulk_delete_with_one_isolated_item_deletes_nothing(app_db_url, monkeypatch):  # noqa: F811
    first = await _seeded(app_db_url, monkeypatch, MODE)
    async with app_db_url.begin() as conn:
        rev = (await conn.execute(_ROW, {"id": first})).one().revision
    app = _app(monkeypatch, None, None)  # live: the seeded strategy is a scenario one
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.post("/strategies/bulk-delete", json={
            "items": [{"id": 999999999, "expected_revision": 1}, {"id": str(first), "expected_revision": rev}]})
    await app_db.close_db()
    async with app_db_url.connect() as conn:
        assert (await conn.execute(_ROW, {"id": first})).one().deleted_at is None
    assert r.status_code == CONFLICT and r.json()["code"] == ISOLATED, r.text


# ---- a read must not write either: the one write a read reaches is the stop base backfill (ADR-330 (1)) ------------
_CLEAR_BASE = text("UPDATE public.strategy_adjustment_plans SET stop_base = NULL WHERE strategy_id = :id")
_BASE = text("SELECT stop_base IS NOT NULL FROM public.strategy_adjustment_plans WHERE strategy_id = :id")


@pytest.mark.parametrize(("mode", "marker", "stored"), [
    (None, None, True), (None, MODE, False), (MODE, MODE, True), (MODE, None, False), (MODE, "ADJ-02", False),
])
async def test_a_read_stores_the_stop_base_only_on_its_own_side(  # noqa: PLR0913
        app_db_url, admin_engine, monkeypatch, mode, marker, stored):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, MODE)
    plan = f"/api/strategies/{sid}/adjustment-plan"
    async with admin_engine.begin() as conn:  # the seed reuses its row: an earlier case may have moved the marker
        await conn.execute(_SET, {"marker": MODE, "id": sid})
    status, out = await _call("POST", plan, json={"playbook_id": (await _system_ic(app_db_url)).id})
    assert status == 200, out  # noqa: PLR2004
    async with admin_engine.begin() as conn:
        await conn.execute(_SET, {"marker": marker, "id": sid})
    reads = [("GET", plan, None), ("GET", plan + "/levels", None), ("GET", plan + "/rules", None),
             ("GET", f"/api/strategies/{sid}/adjustment-check", None),
             ("POST", f"/api/strategies/{sid}/adjustment-approaches", {})]
    wrong = []
    for method, path, body in reads:
        async with admin_engine.begin() as conn:
            await conn.execute(_CLEAR_BASE, {"id": sid})
        app = _app(monkeypatch, mode, None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            r = await ac.request(method, path, json=body)
        await app_db.close_db()
        async with app_db_url.connect() as conn:
            found = (await conn.execute(_BASE, {"id": sid})).scalar_one()
        if found is not stored:
            wrong.append((method, path, r.status_code, found))
    assert wrong == []


async def test_a_paper_order_is_stamped_on_arrival_before_the_marker_is_read(monkeypatch):
    """R9: the 8 s commit deadline counts the guard's database wait, so the arrival stamp comes first."""
    from ofo_app.db import get_db  # noqa: PLC0415
    from ofo_app.routes import paper  # noqa: PLC0415
    app = _app(monkeypatch, None)
    events: list[str] = []
    monkeypatch.setattr(paper, "_monotonic", lambda: events.append("arrival stamp") or 0.0)

    class _Db:
        async def execute(self, *_a, **_k):
            events.append("marker read")
            return SimpleNamespace(first=lambda: (MODE,))  # a scenario strategy in the live app

        async def rollback(self):
            pass

    async def fake_db():
        yield _Db()

    app.dependency_overrides[get_db] = fake_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
        r = await ac.post("/paper/strategies/1/orders", json={})
    assert r.status_code == CONFLICT and r.json()["code"] == ISOLATED, r.text
    assert events == ["arrival stamp", "marker read"]
