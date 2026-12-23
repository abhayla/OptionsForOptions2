"""The background builds an expiry's chain rows once per set of inputs, not once per strategy: kept on the worker, one
entry per (feed owner, underlying, expiry), reused only when every input is equal. No database."""
from __future__ import annotations

import dataclasses
import datetime
from decimal import Decimal

from ofo.marketdata.shared_compute import FeedScope
from ofo.settings import RISK_FREE_RATE
from ofo_app import adjustment_readers, background, scenario_mode
from test_background_cycle import (  # noqa: F401 - the fixtures are used by name
    DEFAULTS,
    Calls,
    Prov,
    _price_time,
    _watched,
    _worker,
    scenario_on,
    scn,
)

STRATEGIES = 20
BOTH = 2  # the nearest and the next expiry


def _count_builds(monkeypatch) -> list[datetime.date]:
    built: list[datetime.date] = []
    real = adjustment_readers.chain_rows

    def counted(listed, expiry, *a, **k):
        built.append(expiry)
        return real(listed, expiry, *a, **k)
    monkeypatch.setattr(adjustment_readers, "chain_rows", counted)
    return built


class _Case:
    """One strategy, one price read, one store: ``market`` is the worker's own call."""

    def __init__(self, scn) -> None:  # noqa: F811
        self.prov = Prov(scn)
        self.at = _price_time(self.prov)
        self.w = _watched(scn)[0]
        self.read = background.read_prices(self.prov, self.w, self.at)
        self.cache = background.SharedCompute()
        self.kept = background.ChainRowsStore()

    def market(self, read=None, owner="owner", values=DEFAULTS):
        return background.market_inputs(self.w, read or self.read, FeedScope(self.cache, owner), self.at, values,
                                        kept=self.kept)

    def changed_quote(self):
        """The read with one option's bid and ask moved and every time as it was; -> (read, that row's symbol)."""
        expiry = background.primary_expiry(self.w.tracked.position)
        symbol = self.w.tracked.position.legs[0].tradingsymbol
        iid = self.market().instrument_ids[symbol]
        chain = tuple(dataclasses.replace(q, bid=Decimal("1.05"), ask=Decimal("1.10")) if q.instrument_id == iid else q
                      for q in self.read.chains[expiry])
        return dataclasses.replace(self.read, chains={**self.read.chains, expiry: chain}), symbol


def _row(market, symbol):
    return next(r for r in market.chain if r.tradingsymbol == symbol)


async def test_many_strategies_on_one_market_build_the_rows_once_per_expiry(scn, monkeypatch):  # noqa: F811
    built = _count_builds(monkeypatch)
    prov, now, calls = Prov(scn), [scn.clock_at], Calls()
    w = _worker(prov, _watched(scn, STRATEGIES), now, calls)
    await w.cycle()
    assert len(calls.states) == STRATEGIES and w.errors == []
    assert len(built) == len(set(built)) == BOTH  # once each


def test_the_same_inputs_reuse_the_rows_and_give_the_same_market(scn, monkeypatch):  # noqa: F811
    case = _Case(scn)
    built = _count_builds(monkeypatch)
    first = case.market()
    once = len(built)
    second = case.market()
    assert len(built) == once == BOTH
    assert second == first
    # equal quotes that are new objects (a provider may build a snapshot's quotes anew) reuse too
    fresh = {e: tuple(dataclasses.replace(q) for q in c) for e, c in case.read.chains.items()}
    assert case.market(dataclasses.replace(case.read, chains=fresh)) == first and len(built) == once


def test_a_consumer_that_changes_its_mappings_changes_nobody_elses(scn):  # noqa: F811
    case = _Case(scn)
    first = case.market()
    ids, greeks = dict(first.instrument_ids), dict(first.leg_greeks)
    first.instrument_ids.clear()
    first.leg_greeks.clear()
    second = case.market()
    assert second.instrument_ids == ids and second.leg_greeks == greeks


def test_a_changed_quote_with_an_unchanged_newest_time_rebuilds(scn, monkeypatch):  # noqa: F811
    case = _Case(scn)
    read, symbol = case.changed_quote()
    built = _count_builds(monkeypatch)
    before = case.market()
    assert built == []  # reused: built by the call inside changed_quote
    after = case.market(read)
    assert built == [background.primary_expiry(case.w.tracked.position)]  # only the expiry whose quote changed
    assert _row(after, symbol).bid == Decimal("1.05") != _row(before, symbol).bid
    # the model is the same one, so it is the quote itself that was compared
    assert (after.forward, after.years, after.now) == (before.forward, before.years, before.now)


def test_another_feed_owner_never_gets_these_rows(scn, monkeypatch):  # noqa: F811
    case = _Case(scn)
    read, symbol = case.changed_quote()
    mine = case.market()
    built = _count_builds(monkeypatch)
    same_quotes = case.market(owner="other")
    assert len(built) == BOTH and same_quotes == mine  # built for itself even from equal quotes
    assert _row(case.market(read, owner="other"), symbol).bid == Decimal("1.05")
    assert _row(case.market(), symbol).bid == _row(mine, symbol).bid
    assert len(built) == BOTH + 1  # the other owner's change replaced only its own entry


def test_a_changed_contract_list_rebuilds(scn, monkeypatch):  # noqa: F811
    case = _Case(scn)
    first = case.market()
    gone = first.chain[0].tradingsymbol
    built = _count_builds(monkeypatch)
    listed = tuple(x for x in case.read.listed if x.broker_refs[0].broker_symbol != gone)
    after = case.market(dataclasses.replace(case.read, listed=listed))
    assert len(built) == BOTH and gone not in {r.tradingsymbol for r in after.chain}


def test_a_changed_setting_that_changes_the_model_rebuilds(scn, monkeypatch):  # noqa: F811
    case = _Case(scn)
    first = case.market()
    built = _count_builds(monkeypatch)
    after = case.market(values={**DEFAULTS, RISK_FREE_RATE: DEFAULTS[RISK_FREE_RATE] + Decimal("0.02")})
    assert len(built) == BOTH and after.leg_greeks != first.leg_greeks


def test_a_scenario_row_changed_in_place_rebuilds(scn, scenario_on, monkeypatch):  # noqa: F811
    case = _Case(scn)
    first = case.market()
    symbol = case.w.tracked.position.legs[0].tradingsymbol
    iid = first.instrument_ids[symbol]
    built = _count_builds(monkeypatch)
    row = scenario_mode.current().rows_by_id[iid]
    monkeypatch.setitem(row, "tradable", not _row(first, symbol).tradable)
    after = case.market()
    assert built and _row(after, symbol).tradable is not _row(first, symbol).tradable


def test_the_store_is_bounded(scn):  # noqa: F811
    case = _Case(scn)
    for i in range(background.CHAIN_ROWS_KEPT + 5):
        case.market(owner=f"owner-{i}")
    assert len(case.kept) == background.CHAIN_ROWS_KEPT
