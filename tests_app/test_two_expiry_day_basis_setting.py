"""ADR-358 C5 / ADR-360: the user's "Expiry-day limits on a trade with two expiries" setting reaches the watcher, the
screens and the suggestions. 1 (default) = each sold leg by its own expiry day, 2 = the whole trade from the first
expiry. The trade is ADJ-02's condor with the put side expiring today and the tested call side a week later; no DB
except for the stored-value test (rolled back)."""
from __future__ import annotations

import copy
import dataclasses
import datetime
import pathlib
import sys
from decimal import Decimal as D
from http import HTTPStatus

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests_app"))

import t19_support as s  # noqa: E402
from ofo.adjustment import playbook_eval as pe  # noqa: E402
from ofo.adjustment.approaches import ExpiryMode  # noqa: E402
from ofo.marketdata.spot_source import SourceReading, SourceState, SpotAnswer  # noqa: E402
from ofo.settings import defaults as registry_defaults  # noqa: E402
from ofo_app import adjustment_check as check  # noqa: E402
from ofo_app import background  # noqa: E402
from ofo_app import user_preferences_store as store  # noqa: E402
from ofo_app.routes import adjustment_preferences as prefs_routes  # noqa: E402
from test_adjustment_approaches_route import client_for, load, post  # noqa: E402
from test_strategy_tracking import _setup  # noqa: E402
from test_user_preferences import db  # noqa: E402, F401

from tests.adjustment.test_day_rules import _ic  # noqa: E402

KEY = "adjustments.two_expiry_day_basis"
EACH, FIRST = ExpiryMode.EACH_LEG, ExpiryMode.FIRST_EXPIRY
TIGHTEN = {"on": True, "action": 4, "when": "expiry", "percent": "20", "at": "09:15"}


def _values(choice: str | None) -> dict:
    return registry_defaults() | ({} if choice is None else {KEY: D(choice)})


def _body() -> dict:
    """The user's condor playbook: distance 1.0 % on expiry day, 0.3 % before it. 23500 CE is 0.34 % from 23420."""
    body = _ic()
    body["triggers"]["T-01"] |= {"on": True, "cmp": "le", "weekly": ["0.3", "0.3", "1.0"]}
    body["rules"] = [{"id": "r1", "any_of": ["T-01"]}]
    body["day_rules"] = [TIGHTEN | {"on": False}]
    return body


def _trade(*, two_weeks: bool = True, later: tuple[str, ...] = ("CE",)):
    """(tracked, market, spot): ADJ-02's condor on its first expiry day, the ``later`` side a week after it."""
    tracked, market, spot = s.inputs(s.load("ADJ-02"))
    first = min(x.expiry for x in tracked.position.legs)
    after = first + datetime.timedelta(days=7)
    legs = tuple(dataclasses.replace(x, expiry=after) if two_weeks and x.type in later else x
                 for x in tracked.position.legs)
    now = datetime.datetime.combine(first, datetime.time(14, 0), tzinfo=check.IST)
    market = dataclasses.replace(market, now=now, feed=SourceReading(SourceState.STATED, spot, now))
    return dataclasses.replace(tracked, position=dataclasses.replace(tracked.position, legs=legs)), market, spot


def _screen(tracked, market, spot, body, values) -> pe.StrategyState:
    """The screen's and the playbook test's state (``state_of``)."""
    return check.state_of(tracked, market, SpotAnswer(spot, "feed", market.now), None, s.RATES, True, body,
                          config=s.PREFS.approach, user_values=values, strategy_layer=None, entry_facts=None,
                          resolved=None)


def _worker(tracked, market, body, values) -> pe.StrategyState:
    """The watcher's state (``background.state_from_market``, which every worker check passes through)."""
    w = background.Watched("owner", 1, tracked, body, True, "owner", None, None, resolved=None)
    return background.state_from_market(w, market, market.now, registry_defaults(), s.PREFS, None,
                                        user_values=values, rates=s.RATES)


def _rule(body, state):
    return next((r for r in pe.evaluate(body, state, gap_until="09:30").results if r.rule_id == "r1"), None)


@pytest.mark.parametrize(("choice", "mode", "fires"), [(None, EACH, False), ("1", EACH, False), ("2", FIRST, True)])
def test_the_watcher_and_the_screen_judge_a_two_week_trade_by_the_users_choice(choice, mode, fires):
    tracked, market, spot = _trade()
    body = _body()
    values = _values(choice)
    screen, watcher = _screen(tracked, market, spot, body, values), _worker(tracked, market, body, values)
    assert screen == watcher
    assert screen.expiry_mode is mode
    assert isinstance(_rule(body, screen), pe.Flag) is fires, pe.evaluate(body, screen, gap_until="09:30").results


@pytest.mark.parametrize(("choice", "tighten"), [("1", None), ("2", D(20))])
def test_the_tightening_when_only_a_bought_leg_expires_today(choice, tighten):
    tracked, market, spot = _trade(later=("CE", "PE"))
    first = market.now.date()
    bought = next(x for x in tracked.position.legs if x.side == "BUY")
    legs = tuple(dataclasses.replace(x, expiry=first) if x == bought else x for x in tracked.position.legs)
    tracked = dataclasses.replace(tracked, position=dataclasses.replace(tracked.position, legs=legs))
    body = _body() | {"day_rules": [TIGHTEN]}
    values = _values(choice)
    assert _screen(tracked, market, spot, body, values).tighten_percent == tighten
    assert _worker(tracked, market, body, values).tighten_percent == tighten


@pytest.mark.parametrize(("choice", "mode"), [("1", EACH), ("2", FIRST)])
def test_the_suggestion_inside_the_check_reads_the_same_choice(choice, mode, monkeypatch):
    seen = []
    for name in ("exit_inputs_of", "alert_lines_of"):
        real = getattr(check, name)

        def spy(*a, _real=real, _name=name, **k):
            out = _real(*a, **k)
            seen.append((_name, k.get("mode", a[-1])))
            return out
        monkeypatch.setattr(check, name, spy)
    tracked, market, spot = _trade()
    _screen(tracked, market, spot, _body(), _values(choice))
    assert seen == [("exit_inputs_of", mode), ("alert_lines_of", mode)]


def test_one_expiry_reads_the_same_with_either_choice():
    tracked, market, spot = _trade(two_weeks=False)
    body = _body() | {"day_rules": [TIGHTEN]}
    one, two = (_screen(tracked, market, spot, body, _values(c)) for c in ("1", "2"))
    assert dataclasses.replace(two, expiry_mode=one.expiry_mode) == one
    assert pe.evaluate(body, one, gap_until="09:30") == pe.evaluate(body, two, gap_until="09:30")
    assert _worker(tracked, market, body, _values("2")) == two


@pytest.mark.real_preferences
async def test_the_value_the_user_saves_is_the_one_the_check_reads(db):  # noqa: F811
    await _setup(db)
    assert check.expiry_mode_of(await store.values_for(db, "owner-adr358")) is EACH
    await store.set_preference(db, "owner-adr358", KEY, "2")
    values = await store.values_for(db, "owner-adr358")
    assert check.expiry_mode_of(values) is FIRST
    tracked, market, _spot = _trade()
    assert _worker(tracked, market, _body(), values).expiry_mode is FIRST


@pytest.mark.parametrize(("choice", "mode"), [("1", EACH), ("2", FIRST)])
def test_the_approaches_screen_passes_the_users_choice(choice, mode, monkeypatch):
    seen = []
    for name in ("exit_inputs_of", "alert_lines_of"):
        real = getattr(check, name)

        def spy(*a, _real=real, _name=name, **k):
            seen.append((_name, k.get("mode", a[-1])))
            return _real(*a, **k)
        monkeypatch.setattr(check, name, spy)
    sc = copy.deepcopy(load("ADJ-09"))
    client = client_for(sc)

    async def values():
        return _values(choice)
    client.app.dependency_overrides[prefs_routes.get_user_values] = values
    r = post(client)
    assert r.status_code == HTTPStatus.OK, r.text
    assert {m for _, m in seen} == {mode} and {n for n, _ in seen} == {"exit_inputs_of", "alert_lines_of"}
