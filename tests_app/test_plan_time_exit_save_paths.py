"""Which save paths refuse a time exit dated in the past (Thu 5 Nov 2026) or on a weekday NSE holiday (Tue 10 Nov
2026)? PINS CURRENT BEHAVIOUR, measured for ADR-351: the plan sheet (accept and edit, paper and typed-in alike, one
route) refuses both; this trade's rules editor and a user's own playbook STORE both, and accepting such a playbook
without typing a time exit copies it into the plan. ADJ-02 is read on Fri 6 Nov 2026. Save validation is unchanged.

Spec basis: ADR-330 (7); ADR-351 (proposed).
"""
# ruff: noqa: F811
from __future__ import annotations

import json

import pytest
from test_adjustment_plan import (
    OK,
    UNPROCESSABLE,
    _call,
    _plan_path,
    _plan_row,
    _seeded,
    app_db_url,  # noqa: F401 - a fixture, found by name
)
from test_plan_time_exit_any_day import _system_ic_id

CREATED = 201
DAYS = [("2026-11-05", "Time exit date is in the past."), ("2026-11-10", "Time exit date is not valid.")]


async def _guard(engine, sid: int):
    return json.loads((await _plan_row(engine, sid)).body)["guards"]["time_exit"]


@pytest.mark.parametrize(("day", "said"), DAYS)
async def test_the_plan_sheet_refuses_on_accept_and_on_edit(app_db_url, monkeypatch, day, said):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    pid = await _system_ic_id(app_db_url)
    ask = {"playbook_id": pid, "time_exit": {"at": "15:15", "on": day}}
    status, out = await _call("POST", _plan_path(sid), json=ask)
    assert (status, out["what_happened"]) == (UNPROCESSABLE, said)
    assert (await _call("POST", _plan_path(sid), json={"playbook_id": pid}))[0] == OK
    status, out = await _call("PUT", _plan_path(sid), json=ask)
    assert (status, out["what_happened"]) == (UNPROCESSABLE, said)


@pytest.mark.parametrize("day", [d for d, _ in DAYS])
async def test_the_trades_rules_editor_stores_it(app_db_url, monkeypatch, day):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    pid = await _system_ic_id(app_db_url)
    assert (await _call("POST", _plan_path(sid), json={"playbook_id": pid}))[0] == OK
    status, shown = await _call("GET", _plan_path(sid) + "/rules")
    assert status == OK
    body = shown["body"]
    body["guards"]["time_exit"] = {"at": "15:15", "on": day}
    status, out = await _call("PUT", _plan_path(sid) + "/rules", json={"body": body})
    assert status == OK, out
    assert await _guard(app_db_url, sid) == {"at": "15:15", "on": day}


@pytest.mark.parametrize("day", [d for d, _ in DAYS])
async def test_a_users_playbook_stores_it_and_accepting_copies_it(app_db_url, monkeypatch, day):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    system = await _system_ic_id(app_db_url)
    status, found = await _call("GET", f"/api/playbooks/{system}")
    assert status == OK
    body = found["body"]
    body["guards"]["time_exit"] = {"at": "15:15", "on": day}
    status, made = await _call("POST", "/api/playbooks",
                               json={"type": "ic", "name": f"Exit {day}", "body": body})
    assert status == CREATED, made
    status, out = await _call("POST", _plan_path(sid), json={"playbook_id": made["id"]})
    assert status == OK, out
    assert await _guard(app_db_url, sid) == {"at": "15:15", "on": day}
