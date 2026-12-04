"""TR-074 (live paper test 2 Dec, trades 230/231; ADR-330 (5) "either in rupees or in percent", ADR-016/019): a plan save
(API create and API update) that carries BOTH boxes of one level is refused with a 4xx and stores nothing. Same harness as
test_plan_save_1127.py (fresh migrated DB, scenario ADJ-02). One file at a time through scripts/orchestrator/db_run.py."""
# ruff: noqa: F811 - the sibling file's fixture is imported by name, as the other tests_app files do
from __future__ import annotations

import pytest
from test_adjustment_plan import UNPROCESSABLE, _call, _plan_path, _plan_row, _seeded, _system_ic, app_db_url  # noqa: F401

BOTH = [{"stop": "40", "stop_rupees": "1000"}, {"target": "50", "target_rupees": "1000"}]


@pytest.mark.parametrize("method", ["POST", "PUT"])
@pytest.mark.parametrize("typed", BOTH)
async def test_both_boxes_of_one_level_are_refused_and_nothing_is_stored(app_db_url, monkeypatch, method, typed):
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-02")
    system = await _system_ic(app_db_url)
    before = await _plan_row(app_db_url, sid)
    status, out = await _call(method, _plan_path(sid), json={"playbook_id": system.id, **typed})
    assert status == UNPROCESSABLE, out
    assert "both filled in" in str(out)
    after = await _plan_row(app_db_url, sid)
    assert (None if before is None else before.body) == (None if after is None else after.body)
