"""#642 the worker reads the next expiry as the screen does; #829 a REST stand-in index is re-read inside the minute;
#764 an unknown comparison word is refused on save. No database."""
from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
from decimal import Decimal

import pytest
from ofo.adjustment import playbook_eval as pe
from ofo.marketdata.shared_compute import FeedScope
from ofo.marketdata.spot_source import SourceReading, SourceState
from ofo.rules.inputs import DataHealth
from ofo_app import adjustment_readers, background, playbook_store
from ofo_app.routes.adjustment import priced_approach
from ofo_app.routes.outcome import MarketContext, ctx_in_force
from t19_support import BASIS, RATES
from test_background_cycle import (  # noqa: F401 - the fixtures are used by name
    DEFAULTS,
    PREFS,
    RATE,
    Calls,
    Prov,
    _price_time,
    _system_body,
    _watched,
    _worker,
    scenario_on,
    scn,
)


async def test_642_the_worker_prices_the_next_expiry_as_the_screen_does(scn, scenario_on):  # noqa: F811
    prov = Prov(scn)
    at = _price_time(prov)
    w = _watched(scn)[0]
    screen = await adjustment_readers.read_market(w.tracked, ctx_in_force(MarketContext(prov, lambda: at, RATE),
                                                                          DEFAULTS))
    read = background.read_prices(prov, w, at)
    bg = background.market_inputs(w, read, FeedScope(background.SharedCompute(), "owner"), at, DEFAULTS)
    assert {r.expiry for r in bg.chain} == {r.expiry for r in screen.chain}
    assert len({r.expiry for r in bg.chain}) > 1
    costs = []
    for market in (screen, bg):
        built, priced = priced_approach("A-04", w.tracked, market, prov.spot.ltp, RATES, PREFS.approach,
                                        roll_basis=BASIS)
        assert priced is not None, built.refusal
        costs.append((built.trades, priced.adjustment_charges))
    assert costs[0] == costs[1]


async def test_642_the_worker_asks_the_feed_for_the_next_expiry(scn, scenario_on):  # noqa: F811
    prov = Prov(scn)
    now = [_price_time(prov)]
    w = _worker(prov, _watched(scn), now, Calls())
    await w.cycle()
    options, _ = w._tokens_of(prov)
    wanted = w._window_tokens(w.monitors[0])
    assert {k[1] for k, t in options.items() if t in wanted} == {datetime.date(2026, 11, 9),
                                                                 datetime.date(2026, 11, 17)}


async def test_642_the_next_expiry_strikes_are_not_rebuilt_while_spot_stays_in_place(scn, scenario_on,  # noqa: F811
                                                                                 monkeypatch):
    prov = Prov(scn)
    now = [_price_time(prov)]
    w = _worker(prov, _watched(scn), now, Calls())
    await w.cycle()
    built, real = [], adjustment_readers.later_ids
    monkeypatch.setattr(adjustment_readers, "later_ids", lambda *a: built.append(1) or real(*a))
    first = w._window_tokens(w.monitors[0])
    assert w._window_tokens(w.monitors[0]) == first and len(built) <= 1
    prov.move_spot(prov.spot.ltp + Decimal(400), now[0])
    assert w._window_tokens(w.monitors[0]) != first


async def test_829_a_rest_stand_in_is_read_again_inside_the_same_minute(scn):  # noqa: F811
    prov, calls = Prov(scn), Calls()
    now = [scn.clock_at.replace(second=0, microsecond=0)]
    prov.spot = dataclasses.replace(prov.spot, health=DataHealth.STALE,
                                    timestamp=now[0] - datetime.timedelta(minutes=10))
    value = [Decimal("23420")]

    async def rest(_underlying):
        return SourceReading(SourceState.STATED, value[0], now[0])
    w = _worker(prov, _watched(scn), now, calls, rest_spot=rest)
    await w.cycle()
    now[0] += datetime.timedelta(seconds=10)
    value[0] = Decimal("23500")
    await w.cycle()
    assert [s.spot for _, s in calls.states] == [Decimal("23420"), Decimal("23500")], w.paused_reason


@pytest.mark.parametrize("cmp", ["gt", "lt", "GE", None, 1])
def test_764_an_unknown_comparison_word_is_refused_on_save(cmp):
    body = _system_body("ic")
    body["triggers"]["T-01"]["cmp"] = cmp
    with pytest.raises(playbook_store.PlaybookStoreError):
        playbook_store.check_body(body, "ic")


def test_764_every_shipped_playbook_still_saves():
    rows = json.loads(pathlib.Path(pe.__file__).with_name("system_playbooks.json").read_text("utf-8"))["playbooks"]
    for row in rows:
        playbook_store.check_body(row["body"], row["strategy_type"])


@pytest.mark.parametrize("word", ["", None])
def test_925_a_switched_on_rule_that_compares_a_value_is_not_saved_without_a_word(word):
    """Saved like that it reads "not checked" for ever, so it never alerts. ``None`` stands for no ``cmp`` at all."""
    body = _system_body("ic")
    body["triggers"]["T-01"].pop("cmp")
    if word is not None:
        body["triggers"]["T-01"]["cmp"] = word
    with pytest.raises(playbook_store.PlaybookStoreError) as refused:
        playbook_store.check_body(body, "ic")
    assert refused.value.slots["field"] == "triggers.T-01.cmp"
    body["triggers"]["T-01"]["on"] = False  # switched off, it judges nothing
    assert playbook_store.check_body(body, "ic") is body


@pytest.mark.parametrize("tid", ["T-02", "T-06", "T-10b", "T-16", "T-18", "T-20", "T-21"])
def test_925_a_rule_that_reads_no_word_is_saved_switched_on_with_no_word(tid):
    body = _system_body("ic")
    body["triggers"][tid] |= {"on": True, "cmp": ""}
    assert playbook_store.check_body(body, "ic") is body
