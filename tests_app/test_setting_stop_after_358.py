"""ADR-358, ADR-330 (1): whether the stop amounts stay as entered or are worked out again for what is left after an
adjustment or part close is each user's own setting; the default keeps them, as before. Real stored paper orders, the
real reader the worker lists with, the real stop lines and the real preference and plan stores (rolled back).

Condor of 1 lot (65): sold 100, bought 80, sold 60, bought 40: credit Rs 2,600, max loss Rs 10,400. Closing the call
spread with the sold call bought back at 80 (+1,300) and the bought one sold at 70 (-650) leaves a put spread with
credit so far Rs 1,950 and max loss Rs 11,050."""
from __future__ import annotations

import copy
import dataclasses
import datetime
from decimal import Decimal as D

import pytest
from ofo import settings as registry_mod
from ofo.adjustment import stop_lines as sl
from ofo_app import adjustment_readers, paper_store, playbook_store
from ofo_app import settings_in_force as sif
from ofo_app import user_preferences_store as store
from ofo_app.user_preferences_store import SettingRefused
from test_paper_adjustment_limit import T0, _book, _new, db  # noqa: F401
from test_stop_base_fixed import lines_of, plan_body

pytestmark = pytest.mark.real_preferences
KEY = "adjustments.stop_after_adjustment"
_REGISTRY = registry_mod.registry


@pytest.fixture(autouse=True)
def offered(monkeypatch):
    """Hidden in registry.json (ADR-358, open): the built behaviour is tested as if offered."""
    reg = dict(_REGISTRY())
    reg[KEY] = dataclasses.replace(reg[KEY], offered=True)
    monkeypatch.setattr(registry_mod, "registry", lambda: reg)
PCT = D("15.4")
AS_ENTERED = (D("10400") * PCT / 100, D("5200"))
RECALCULATED = (D("11050") * PCT / 100, D("3900"))


async def _trade(db, value: str | None, close: tuple[str, str] | None, rupee_stop=None):  # noqa: F811
    """The condor with a plan; with ``close`` = (buy back price, sell price) its call spread is then closed."""
    _app, stored, ids = await _book(db, max_adjustments=None, adjustments=0)
    system = await playbook_store.active_for(db, stored.user_ref, "ic")
    mine = copy.deepcopy(system.body)
    mine["triggers"][sl.TRIGGER_MAX_LOSS] = plan_body()["triggers"][sl.TRIGGER_MAX_LOSS]
    if rupee_stop is not None:
        mine["guards"][sl.RUPEE_LOSS_KEY] = rupee_stop
    await playbook_store.accept_plan(db, stored.user_ref, stored.id, system.id, mine)
    if close is not None:
        at = T0 + datetime.timedelta(hours=1)
        await paper_store.place(db, stored.user_ref, stored.id, [_new(ids[0], "BUY", close[0], "exit", at),
                                                                 _new(ids[1], "SELL", close[1], "exit", at)])
    if value is not None:
        await store.set_preference(db, stored.user_ref, KEY, value)
    await store.set_preference(db, "someone-else", KEY, "2")  # another user's choice changes nothing here
    return stored


async def _amounts(db, monkeypatch, stored) -> dict:  # noqa: F811
    monkeypatch.setattr(adjustment_readers, "current_user_ref", lambda: stored.user_ref)
    tracked = await adjustment_readers.read_tracked(stored.id, None, db=db)
    plan = await playbook_store.plan_for(db, stored.user_ref, stored.id)
    return {k: x.amount for k, x in lines_of(tracked, plan.body).items()}


def _pair(got: dict) -> tuple:
    return got[sif.STOP_MAX_LOSS], got[sif.STOP_CREDIT]


@pytest.mark.parametrize(("value", "close", "want"), [
    (None, ("80", "70"), AS_ENTERED), ("1", ("80", "70"), AS_ENTERED), ("2", ("80", "70"), RECALCULATED),
    ("2", None, AS_ENTERED),
    # the new credit so far would be nil or a debit: the credit stop is never removed by a recalculation
    ("2", ("90", "50"), (D("13000") * PCT / 100, D("5200")))])
async def test_the_stop_amounts_after_a_part_close(db, monkeypatch, value, close, want):  # noqa: F811
    stored = await _trade(db, value, close)
    assert _pair(await _amounts(db, monkeypatch, stored)) == want


async def test_a_typed_rupee_stop_and_the_stored_entry_figures_are_never_changed(db, monkeypatch):  # noqa: F811
    stored = await _trade(db, "2", ("80", "70"), "1500")
    got = await _amounts(db, monkeypatch, stored)
    after = await playbook_store.plan_for(db, stored.user_ref, stored.id)
    assert got[sif.STOP_CREDIT] == D("3900") and got[sif.STOP_MAX_LOSS] is None  # the typed level is the plan's stop
    assert after.body["guards"][sl.RUPEE_LOSS_KEY] == "1500"
    assert (after.stop_base["max_loss"], after.stop_base["credit"]) == ("10400.00", "2600")  # the entry's, stored


async def test_an_unreadable_value_keeps_them_as_entered(db, monkeypatch):  # noqa: F811
    stored = await _trade(db, "2", ("80", "70"))

    async def broken(*_a, **_k):
        raise RuntimeError("database")
    monkeypatch.setattr(store, "values_for", broken)
    assert _pair(await _amounts(db, monkeypatch, stored)) == AS_ENTERED


async def test_hidden_recalculate_cannot_be_chosen_and_a_stored_pick_changes_nothing(db, monkeypatch):  # noqa: F811
    """"Recalculate" could loosen the loss stop with nobody told, so it is not offered: the entry's amounts stay."""
    stored = await _trade(db, "2", ("80", "70"))  # picked while it was offered
    monkeypatch.setattr(registry_mod, "registry", _REGISTRY)  # as shipped
    assert KEY not in store.preference_keys()
    with pytest.raises(SettingRefused):
        await store.set_preference(db, stored.user_ref, KEY, "2")
    assert _pair(await _amounts(db, monkeypatch, stored)) == AS_ENTERED
