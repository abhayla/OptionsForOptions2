"""ADR-358, ADR-330 (2), (33), (46): "ask me" or "carry on with what is left" is the trade owner's own setting. The
default asks, as before. The real worker rebuild, the real paper exit route and the real preference store."""
from __future__ import annotations

import pytest
from ofo_app import user_preferences_store as store
from test_background_worker import app_db_url, scenario_mode, seed_mod  # noqa: F401
from test_side_closed_every_trade_330_46 import _asked, _exit, _rebuild, _seed

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.side_closed"


async def _choose(engine, user: str, value: str | None) -> None:
    async with engine.begin() as conn:
        if value is None:
            await store.reset_preference(conn, user, KEY)
        else:
            await store.set_preference(conn, user, KEY, value)


@pytest.mark.parametrize(("mine", "others", "rows"), [(None, "2", 1), ("1", "2", 1), ("2", "1", 0)])
async def test_the_owners_own_choice_decides_whether_he_is_asked(app_db_url, monkeypatch, mine, others,  # noqa: F811
                                                                 rows):
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _choose(app_db_url, "someone-else", others)
    if mine is not None:
        await _choose(app_db_url, "owner", mine)
    try:
        await _exit(sid, "CE")
        await _rebuild(scn)
        assert len(await _asked(sid)) == rows
    finally:
        await _choose(app_db_url, "owner", None)


async def test_an_unreadable_choice_asks_as_before_and_the_worker_goes_on(app_db_url, monkeypatch):  # noqa: F811
    sid, scn = await _seed(app_db_url, monkeypatch, plan=False)
    await _exit(sid, "CE")

    async def broken(*_a, **_k):
        raise RuntimeError("database")

    with monkeypatch.context() as m:
        m.setattr(store, "values_for", broken)
        await _rebuild(scn)
    assert len(await _asked(sid)) == 1
