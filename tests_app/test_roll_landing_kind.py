"""ADR-360 (6) on the app's build path (the screen and the background check's T-19 both go through ``as_of_market`` and
``priced_approach``): a roll into another expiry reads that expiry's weekly / monthly setting, holds its strikes by that
setting's delta and words whose number it was. No database, no Kite."""
from __future__ import annotations

import dataclasses
import datetime
import sys
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))  # t19_support sits next to this file
import t19_support as s
from ofo_app import adjustment_readers
from ofo_app.routes import adjustment as route

from tests.adjustment.test_approaches import inputs as builder_inputs

NEXT = datetime.date(2026, 11, 17)


def _case():
    tracked, market, spot = s.inputs(s.load("ADJ-02"))
    market = dataclasses.replace(market, chain=tuple(builder_inputs(s.load("ADJ-02"))[1]))  # the next expiry's rows too
    nearest = min(x.expiry for x in tracked.position.legs)
    market = dataclasses.replace(market, expiry_kind="weekly", expiry_kinds={nearest: "weekly", NEXT: "monthly"})
    return tracked, market, spot, nearest


def _cfg():
    return dataclasses.replace(s.PREFS.approach, roll_percent_from_market={"weekly": D("0.5"), "monthly": D("2")},
                               target_short_delta={"weekly": D("0.30"), "monthly": D("0.10")})


def test_the_app_path_reads_the_landing_expirys_percent_and_words_its_owner():
    tracked, market, spot, _ = _case()
    basis = dataclasses.replace(s.BASIS, code="market_percent", source="default", reason=None)
    built, _priced = route.priced_approach("A-04", route.as_of_market(tracked, market), market, spot, s.RATES, _cfg(),
                                           roll_basis=basis, alerts={})
    assert built.refusal is None, built.refusal
    assert built.step_value == D("2")
    item = {"setting_words": None}
    mine = SimpleNamespace(own={"adjustments.roll_percent_monthly": D("2")})
    route._say_setting(item, built, mine, route.as_of_market(tracked, market).position)
    assert "your number" in str(item["setting_words"])


def test_the_second_pass_reaches_each_expirys_strikes_by_its_own_delta(monkeypatch):
    tracked, market, _spot, nearest = _case()
    seen = {}

    def reach(_rows, _ids, _position, models, target):
        seen.update(dict.fromkeys(models, target))
        return []

    monkeypatch.setattr(adjustment_readers, "delta_reach_ids", reach)
    monkeypatch.setattr(route, "unpriced_ids", lambda _built, _market: ["x"])
    market = dataclasses.replace(market, reach={nearest: object(), NEXT: object()})
    assert route.second_pass_ids([], market, route.as_of_market(tracked, market).position, _cfg()) == ["x"]
    assert seen == {nearest: D("0.30"), NEXT: D("0.10")}
