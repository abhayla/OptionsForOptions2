"""Issue 658: a playbook rule that speaks of the carry gap states the USER'S OWN value in force (ADR-245: strategy
plan, else user, else admin default), for every family, copies and a trade's own rules included; the stored body is
never rewritten (REQ-169). Value not readable: "your carry gap", never a figure."""
from __future__ import annotations

from http import HTTPStatus

import pytest
from ofo_app import user_preferences_store
from sqlalchemy import text
from test_adjustment_plan_customise import (  # noqa: F401
    _call,
    _playbook_rows,
    _seeded,
    app_db_url,
    plan_path,
    rules_path,
)

pytestmark = pytest.mark.asyncio

KEY = "other.carry_gap_percent"
FAMILIES = 12
_PLAN_GAP = text("UPDATE public.strategy_adjustment_plans SET body = jsonb_set(body, '{settings}', "
                 "CAST(:gap AS jsonb)) WHERE strategy_id = :id")


def _words(value: str) -> str:
    return f"your carry gap of {value}% up or down"


async def _system(kind: str) -> dict:
    status, listed = await _call("GET", "/api/playbooks", params={"type": kind})
    assert status == HTTPStatus.OK, listed
    status, out = await _call("GET", f"/api/playbooks/{listed['playbooks'][0]['id']}")
    assert status == HTTPStatus.OK, out
    return out


async def _set(value: str) -> None:
    status, out = await _call("POST", f"/api/adjustments/preferences/{KEY}", json={"value": value})
    assert status == HTTPStatus.OK, out


async def test_every_family_states_the_users_own_gap_and_the_stored_body_is_unchanged(app_db_url):  # noqa: F811
    _, types = await _call("GET", "/api/playbooks/types")
    families = [t["key"] for t in types["types"] if t["has_system"]]
    assert len(families) == FAMILIES
    before = {kind: (await _system(kind))["body"] for kind in families}
    await _set("3")
    rows = await _playbook_rows(app_db_url)
    for kind in families:
        out = await _system(kind)
        assert out["carry_gap_words"] == _words("3"), kind
        assert out["body"] == before[kind], kind  # words are shown, never written into the playbook
    assert await _playbook_rows(app_db_url) == rows


async def test_a_users_copy_states_their_gap(app_db_url):  # noqa: F811
    await _set("2.5")
    system = await _system("strangle")
    status, made = await _call("POST", "/api/playbooks", json={"type": "strangle", "name": "Mine 658",
                                                              "body": system["body"]})
    assert status == HTTPStatus.CREATED, made
    assert made["carry_gap_words"] == _words("2.5")


async def test_a_trades_rules_state_the_plans_gap_over_the_users(app_db_url, monkeypatch):  # noqa: F811
    sid = await _seeded(app_db_url, monkeypatch, "ADJ-01")
    await _set("3")
    status, read = await _call("GET", rules_path(sid))
    assert status == HTTPStatus.OK and read["carry_gap_words"] == _words("3"), read
    status, saved = await _call("PUT", rules_path(sid), json={"body": read["body"]})  # the trade's own plan row
    assert status == HTTPStatus.OK and saved["carry_gap_words"] == _words("3"), saved
    async with app_db_url.begin() as conn:  # the strategy layer of ADR-245: the plan body's ``settings``
        await conn.execute(_PLAN_GAP, {"id": sid, "gap": '{"other.carry_gap_percent": "4"}'})
    _, again = await _call("GET", rules_path(sid))
    assert again["carry_gap_words"] == _words("4"), plan_path(sid)


async def test_a_value_that_cannot_be_read_is_never_a_figure(app_db_url, monkeypatch):  # noqa: F811
    async def broken(*_a, **_k):
        raise OSError("preferences unreadable")

    monkeypatch.setattr(user_preferences_store, "values_for", broken)
    out = await _system("ic")
    assert out["carry_gap_words"] == "your carry gap"
