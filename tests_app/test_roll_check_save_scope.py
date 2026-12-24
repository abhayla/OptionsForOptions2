"""ADR-331 (3), the check on save: what it reads and what it compares, through the real routes. A deleted trade is not
read; every alert conflict is compared, not only the first; a conflict already stored does not block an edit of other
things. Harness of test_adjustment_plan.py; a file of its own so that no other test's stored trades are in the database.
"""
from __future__ import annotations

import copy

import pytest
from ofo_app import playbook_store, user_preferences_store
from sqlalchemy import text

from test_adjustment_plan import (  # noqa: F401 - app_db_url is a fixture
    CONFLICT,
    OK,
    UNPROCESSABLE,
    USER,
    _alert_at,
    _call,
    _plan_path,
    _seeded,
    _system_ic,
    app_db_url,
)

_PREF = "/api/adjustments/preferences"
_BASIS = "adjustments.roll_basis"
_WEEKLY = "adjustments.roll_percent_weekly"


async def _prefer(engine, **values: str) -> None:
    async with engine.begin() as conn:
        for key, value in values.items():
            await user_preferences_store.set_preference(conn, USER, f"adjustments.{key}", value, "test")


async def test_a_deleted_trades_own_alert_no_longer_refuses_a_setting(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-08")
    system = await _system_ic(app_db_url)
    path = _plan_path(sid)
    assert (await _call("POST", path, json={"playbook_id": system.id}))[0] == OK
    rules = (await _call("GET", path + "/rules"))[1]["body"]
    assert (await _call("PUT", path + "/rules", json={"body": _alert_at(rules, "1.4")}))[0] == OK
    status, out = await _call("POST", f"{_PREF}/{_BASIS}", json={"value": "3"})
    assert status == UNPROCESSABLE and "open trades" in out["reason"], out
    async with app_db_url.connect() as conn:
        revision = (await conn.execute(text("SELECT revision FROM public.strategies WHERE id = :i"),
                                       {"i": sid})).scalar_one()
    status, out = await _call("DELETE", f"/strategies/{sid}", params={"expected_revision": revision})
    assert status == OK, out
    status, out = await _call("POST", f"{_PREF}/{_BASIS}", json={"value": "3"})
    assert status == OK, out


async def test_an_old_percent_conflict_does_not_hide_a_new_points_conflict(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-09")
    async with app_db_url.begin() as conn:
        await conn.execute(text(
            "INSERT INTO public.last_close (instrument_id, trade_date, price, price_at, source) VALUES "
            "('NSE_INDEX:1001', DATE '2026-12-22', 23400, TIMESTAMPTZ '2026-12-22 15:30+05:30', 'seed') "
            "ON CONFLICT DO NOTHING"))
    await _prefer(app_db_url, roll_basis="1", roll_percent_weekly="1.0")
    system = await _system_ic(app_db_url)
    path = _plan_path(sid)
    assert (await _call("POST", path, json={"playbook_id": system.id, "settings": {_BASIS: "3"}}))[0] == OK
    old = _alert_at((await _call("GET", path + "/rules"))[1]["body"], "0.9")
    status, out = await _call("PUT", path + "/rules", json={"body": old})
    assert status == OK, out
    await _prefer(app_db_url, roll_percent_weekly="0.8")  # the percent conflict already there
    status, out = await _call("PUT", path + "/rules", json={"body": old})
    assert status == OK, out
    new = copy.deepcopy(old)
    new["triggers"]["T-01b"] = {**new["triggers"]["T-01b"], "on": True, "weekly": ["400"] * 3}
    status, out = await _call("PUT", path + "/rules", json={"body": new})
    assert status == CONFLICT and "400 points" in out["what_happened"], out


async def test_a_stored_conflict_does_not_block_an_edit_of_other_things_in_a_playbook(app_db_url, monkeypatch):  # noqa: F811
    await _seeded(app_db_url, monkeypatch, "ADJ-10")
    await _prefer(app_db_url, roll_basis="1", roll_percent_weekly="1.0")
    system = await _system_ic(app_db_url)
    async with app_db_url.begin() as conn:
        own = await playbook_store.create(conn, USER, "ic", "Older", _alert_at(dict(system.body), "0.9"))
    await _prefer(app_db_url, roll_basis="3", roll_percent_weekly="0.8")
    path = f"/api/playbooks/{own.id}"
    read = (await _call("GET", path))[1]
    edited = copy.deepcopy(read["body"])
    edited["guards"]["max_adjustments"] = 1
    status, out = await _call("PUT", path, json={"body": edited, "version": read["version"]})
    assert status == OK, out
    worse = _alert_at(edited, "0.9")
    worse["triggers"]["T-01"]["monthly"] = ["3"] * 3  # a NEW conflict is still refused
    status, out = await _call("PUT", path, json={"body": worse, "version": out["version"]})
    assert status == CONFLICT, out


def _staged(body: dict, trigger: str, weekly: list[str]) -> dict:
    out = copy.deepcopy(body)
    out["triggers"][trigger] = {**out["triggers"][trigger], "on": True, "weekly": weekly}
    return out


async def _own_playbook(engine, name: str, trigger: str, weekly: list[str]) -> tuple[str, dict]:
    """Stored under the standard basis (target delta 0.30), which none of these clash with but the delta one."""
    await _prefer(engine, roll_basis="1", roll_percent_weekly="1.0", short_delta_weekly="0.15")
    system = await _system_ic(engine)
    async with engine.begin() as conn:
        own = await playbook_store.create(conn, USER, "ic", name, _staged(dict(system.body), trigger, weekly))
    path = f"/api/playbooks/{own.id}"
    return path, (await _call("GET", path))[1]


@pytest.mark.parametrize("case", [
    ({"roll_basis": "3", "roll_percent_weekly": "0.8"}, "T-01", ["0.9", "0.3", "0.3"], ["0.9", "0.85", "0.85"]),
    ({"short_delta_weekly": "0.30"}, "T-03", ["0.20", "0.40", "0.40"], ["0.20", "0.21", "0.21"]),
])
async def test_an_old_clash_in_one_stage_does_not_let_a_new_clash_in_another_stage_save(
        app_db_url, monkeypatch, case):  # noqa: F811
    prefs, trigger, stored, new = case
    await _seeded(app_db_url, monkeypatch, "ADJ-10")
    path, read = await _own_playbook(app_db_url, f"Stages {trigger}", trigger, stored)
    await _prefer(app_db_url, **prefs)
    body = _staged(read["body"], trigger, new)
    status, out = await _call("PUT", path, json={"body": body, "version": read["version"]})
    assert status == CONFLICT, out


async def test_removing_or_lessening_part_of_a_stored_clash_saves(app_db_url, monkeypatch):  # noqa: F811
    await _seeded(app_db_url, monkeypatch, "ADJ-10")
    path, read = await _own_playbook(app_db_url, "Part", "T-01", ["0.95", "0.9", "0.3"])
    await _prefer(app_db_url, roll_basis="3", roll_percent_weekly="0.8")
    version = read["version"]
    for weekly in (["0.3", "0.9", "0.3"], ["0.3", "0.85", "0.3"]):  # the widest one goes, then one comes closer
        status, out = await _call("PUT", path, json={"body": _staged(read["body"], "T-01", weekly),
                                                     "version": version})
        assert status == OK, out
        version = out["version"]
    status, out = await _call("PUT", path, json={"body": _staged(read["body"], "T-01", ["0.3", "0.86", "0.3"]),
                                                 "version": version})
    assert status == CONFLICT, out  # further into the clash again


async def test_a_trades_own_rules_refuse_a_new_clash_beside_an_old_one(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-09")
    system = await _system_ic(app_db_url)
    path = _plan_path(sid)
    await _prefer(app_db_url, roll_basis="1", roll_percent_weekly="1.0", short_delta_weekly="0.15")
    assert (await _call("POST", path, json={"playbook_id": system.id}))[0] == OK
    old = _staged((await _call("GET", path + "/rules"))[1]["body"], "T-01", ["0.9", "0.3", "0.3"])
    status, out = await _call("PUT", path + "/rules", json={"body": old})
    assert status == OK, out
    await _prefer(app_db_url, roll_basis="3", roll_percent_weekly="0.8")
    status, out = await _call("PUT", path + "/rules",
                              json={"body": _staged(old, "T-01", ["0.9", "0.85", "0.85"])})
    assert status == CONFLICT, out
