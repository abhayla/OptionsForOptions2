"""ADR-364 (5) (proposed): the plan sheet says how many sold units have no cover, when it opens and in the reply of a
save. Its own file: the scenario library's catalogue and the recorded market's cannot share one database."""
from __future__ import annotations

import json

from _scenario_catalogue import load_library
from ofo_app import scenario_mode
from sqlalchemy import text
from test_adjustment_plan import OK, _call, _plan_path, app_db_url, seed_mod  # noqa: F401 - app_db_url is a fixture

CALL_10 = "10 of the sold call units have no cover, so the loss on that side has no limit."


async def test_the_plan_sheet_and_the_save_reply_carry_the_line(app_db_url, monkeypatch, tmp_path):  # noqa: F811
    """The library's calendar ADJ-37 with its near contract at 75 a lot: read, save and edit all answer the line."""
    sc = json.loads((seed_mod.FIXTURES / "ADJ-37.json").read_text(encoding="utf-8"))
    sc["position"]["legs"][0]["quantity"] = sc["market"]["chains"][0]["lot"] = 75
    (tmp_path / "ADJ-37.json").write_text(json.dumps(sc), encoding="utf-8")
    monkeypatch.setattr(seed_mod, "FIXTURES", tmp_path)
    monkeypatch.setattr(scenario_mode, "read", lambda _sid: sc)
    monkeypatch.setenv("OFO_SCENARIO", "ADJ-37")
    await load_library(app_db_url)
    async with app_db_url.begin() as conn:
        await conn.execute(text("UPDATE public.broker_instruments SET lot_size = 75 "
                                "WHERE broker_symbol = 'NIFTY26N0323000CE'"))
    try:
        sid = await seed_mod.seed("ADJ-37")
        status, sheet = await _call("GET", _plan_path(sid))
        assert (status, sheet["type"], sheet["no_cover_text"]) == (OK, "calendar", CALL_10), sheet
        for method in ("POST", "PUT"):
            status, saved = await _call(method, _plan_path(sid), json={"playbook_id": sheet["prefill"]["playbook_id"]})
            assert status == OK, saved
            assert saved["plan"] is not None and saved["no_cover_text"] == CALL_10
    finally:  # the catalogue row is shared by this file's database
        async with app_db_url.begin() as conn:
            await conn.execute(text("UPDATE public.broker_instruments SET lot_size = 65 "
                                    "WHERE broker_symbol = 'NIFTY26N0323000CE'"))
