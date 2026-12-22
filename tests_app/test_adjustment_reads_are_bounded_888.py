"""Issue 888: one adjustment check / plan watch must not rebuild the whole instrument list.

Root cause (measured 23 Dec 2026, moving ticks, 4,736 live contracts, 6 open trades, the pages' polling): the expiry
kind read built every stored contract of the underlying on EVERY check, and the strike gap built every listed contract
of it too. 62 % of the adjustment check's samples were in the first; plan watch answered in 6-19 s and the 4 s price
budget ran out. The counted rule: the work follows what is asked for (the futures; the legs' expiries), never the size
of the list. Spec basis: REQ-119 AC-4, ADR-016 to ADR-019.
"""
from __future__ import annotations

import datetime
from decimal import Decimal

from _scenario_catalogue import CATALOGUE_AS_OF, MAX_DELIST, library_contracts, load_library
from ofo.adjustment import strategy_type
from ofo.instruments.catalogue import Catalogue
from ofo.instruments.models import BrokerRef, Contract, ListedContract
from ofo_app import adjustment_readers, catalogue_store
from test_adjustment_check import app_db_url  # noqa: F401 - the database fixture

LEG = datetime.date(2026, 11, 3)


class _Rollback(Exception):
    """Ends the test's transaction without a commit: the futures never reach the shared database."""


async def test_the_expiry_kind_read_builds_only_the_futures(app_db_url, monkeypatch):  # noqa: F811
    await load_library(app_db_url)
    built: list[str] = []
    real = catalogue_store._stored_row
    kind = None
    try:
        # The write and the read share one transaction, which is rolled back: the catalogue's guard trigger forbids
        # deleting rows, so a committed test future would leak into every later test on this database.
        async with app_db_url.begin() as conn:  # the scenario library lists no future; Zerodha's real list does
            await catalogue_store.apply_update(conn, library_contracts() + _futures(), as_of=CATALOGUE_AS_OF,
                                               force=True, reason="test: two index futures", actor="test",
                                               max_delist_percent=MAX_DELIST)

            def counted(rows):
                built.append(rows[0].instrument_type)
                return real(rows)
            monkeypatch.setattr(catalogue_store, "_stored_row", counted)
            kind = await adjustment_readers.stored_kind(conn, "NIFTY", LEG)
            raise _Rollback
    except _Rollback:
        pass
    assert kind in ("weekly", "monthly")
    assert built and set(built) == {"FUT"}, f"{len(built)} contracts built, types {sorted(set(built))}"


def _futures() -> list[ListedContract]:
    out = []
    for n, expiry in enumerate((datetime.date(2026, 11, 24), datetime.date(2026, 12, 29))):
        token = 9_000_001 + n
        contract = Contract(exchange_segment="NSE_FO", exchange_token=token, name="NIFTY", expiry=expiry,
                            strike=Decimal(0), tick_size=Decimal("0.05"), lot_size=65, instrument_type="FUT")
        ref = BrokerRef(broker="zerodha", broker_token=str(token * 256 + 2), broker_symbol=f"NIFTYFUT888{n}",
                        broker_segment="NFO-FUT", lot_size=65, tick_size=Decimal("0.05"),
                        seen_on=CATALOGUE_AS_OF.date())
        out.append(ListedContract(contract=contract, broker_refs=(ref,)))
    return out


def _listed(expiry: datetime.date, strike: int, token: int) -> ListedContract:
    contract = Contract(exchange_segment="NSE_FO", exchange_token=token, name="NIFTY", expiry=expiry,
                        strike=Decimal(strike), tick_size=Decimal("0.05"), lot_size=65, instrument_type="CE")
    return ListedContract(contract=contract, broker_refs=())


def test_the_strike_gap_loads_only_the_legs_expiries(monkeypatch):
    others = [LEG + datetime.timedelta(days=7 * n) for n in range(1, 30)]
    listed = [_listed(e, 22000 + 50 * s, 1000 + i * 100 + s)
              for i, e in enumerate([LEG, *others]) for s in range(20)]
    loaded: list[int] = []
    real = Catalogue.load

    def counted(self, rows):
        loaded.append(len(rows))
        return real(self, rows)
    monkeypatch.setattr(Catalogue, "load", counted)
    assert strategy_type.strike_gap_of(listed, "NIFTY", {LEG}) == Decimal(50)
    assert loaded == [20], loaded
