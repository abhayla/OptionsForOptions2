"""The one stand-in for the background worker in tests of the screens that show its check (the adjustment check and
Plan watch, REQ-165 AC-6).

Those GETs show the worker's stored result and never computes one. ``stand_in_worker(app)`` gives a test app a worker
that is alive and has just checked: the check is computed by the product's own ``run_check`` (the same builder and
evaluator the worker uses) from the app's own dependencies and overrides, stored through ``check_results.write`` and
read back through ``check_results.read`` under the ROUTE's fingerprint. Its clock is the check's own clock. The real
two-process chain is ``test_adjustment_check_worker_result.py``."""
from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import Depends, Request
from ofo.charges import ChargeRates
from ofo_app import check_results, feed_mode, monitoring_state, paper_trigger_store, price_budget
from ofo_app.db import get_db
from ofo_app.routes import adjustment_check as route
from ofo_app.routes.adjustment import (
    ApproachMargin,
    MarketReader,
    RestSpotReader,
    TrackedReader,
    get_approach_margin,
    get_market_reader,
    get_rest_spot_reader,
    get_tracked_reader,
)
from ofo_app.routes.adjustment_preferences import UserPreferences, UserValuesIn
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.monitoring_status import get_reader
from ofo_app.routes.outcome import MarketContext, get_market_context, load_charge_rates
from ofo_app.routes.plan_watch import get_exit_reader

EVERY = Decimal(30)


class _Store:
    """The two Redis commands ``check_results`` uses, in memory."""

    def __init__(self) -> None:
        self.kept: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.kept[key] = value

    async def get(self, key: str) -> str | None:
        return self.kept.get(key)


class _Worker:
    """One request's stand-in worker: each strategy's check is computed once, when first asked."""

    def __init__(self, inputs: dict[str, Any], kept: dict[int, Any] | None) -> None:
        self._inputs, self._runs, self._kept = inputs, {} if kept is None else kept, kept

    async def run(self, strategy_id: int) -> Any:
        if strategy_id not in self._runs:
            market, rest = price_budget.budgeted(self._inputs["market_reader"], self._inputs["rest_reader"],
                                                 not_live_market=_read_market())
            self._runs[strategy_id] = await route.run_check(strategy_id, **(self._inputs | {
                "market_reader": market, "rest_reader": rest}))
        return self._runs[strategy_id]


def _read_market() -> Any:
    from ofo_app.adjustment_readers import read_market  # noqa: PLC0415 - imports routes.adjustment
    return read_market


async def _worker(request: Request,  # noqa: PLR0913 - the check's own inputs
                  db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                  tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
                  market_reader: Annotated[MarketReader, Depends(get_market_reader)],
                  rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
                  margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
                  ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                  rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
                  prefs: UserPreferences, user_values: UserValuesIn) -> _Worker:
    return _Worker({
        "db": db, "user_ref": user_ref, "tracked_reader": tracked_reader, "market_reader": market_reader,
        "rest_reader": rest_reader, "margin_of": margin_of, "ctx": ctx, "rates": rates, "prefs": prefs,
        "user_values": user_values}, request.app.state.stand_in_kept)


def _asked(request: Request) -> int:
    """The strategy of the request: the path's, or the first of the batch route's ids."""
    given = request.path_params.get("strategy_id") or request.query_params["strategy_ids"].split(",")[0]
    return int(given)


async def _clock(request: Request, worker: Annotated[_Worker, Depends(_worker)]) -> route.CheckClock:
    async def now(_db: Any) -> Any:
        return (await worker.run(_asked(request))).out.as_of + request.app.state.stand_in_age
    return now


async def _results(worker: Annotated[_Worker, Depends(_worker)]) -> route.ResultReader:
    async def read(strategy_id: int, now: Any, fingerprint: str | None) -> check_results.CheckResult | None:
        run = await worker.run(strategy_id)
        if run.ev is None or fingerprint is None:
            return None
        store = _Store()
        await check_results.write(store, strategy_id, at=run.out.as_of, every=EVERY, fingerprint=fingerprint,
                                  evaluation=run.ev, state=run.state)
        return await check_results.read(store, strategy_id, now, fingerprint)
    return read


async def _monitoring() -> Any:
    async def watching(ids: list[int], _now: Any) -> dict[int, monitoring_state.Entry]:
        return {i: monitoring_state.Entry(i, monitoring_state.ACTIVE, "", "", None) for i in ids}
    return watching


class _EveryStop(monitoring_state.Claims):
    """Every stop is claimed: the test's monitor judges all of the asked strategies' exits, an index exit by 23050.00
    (the scenarios' index) and a leg stop by 40.00."""

    index: frozenset[int] = frozenset()
    now: datetime.datetime

    def __contains__(self, _trigger_id: object) -> bool:
        return True

    def price_of(self, trigger_id: int) -> monitoring_state.JudgedPrice:
        value = Decimal("23050.00" if trigger_id in self.index else "40.00")
        return monitoring_state.JudgedPrice(value, self.now, self.now)


async def _exits(request: Request, db: Annotated[Any, Depends(get_db)]) -> Any:
    """The paper monitor beside it says it judges the asked strategies' stops."""
    given = request.path_params.get("strategy_id") or request.query_params["strategy_ids"]
    index: set[int] = set()
    for sid in str(given).split(","):
        index |= {r.trigger.id for r in await paper_trigger_store.list_for(db, int(sid))
                  if r.trigger.kind == "conditional_exit"}

    async def judged(now: datetime.datetime) -> monitoring_state.Claims:
        claims = _EveryStop()
        claims.index, claims.now = frozenset(index), now
        return claims
    return judged


async def _bus_mode() -> str:
    return feed_mode.BUS


def stand_in_worker(app: Any, *, remember: bool = False,
                    age: datetime.timedelta = datetime.timedelta()) -> Any:
    """``app`` with a worker that is alive and has checked every strategy it is asked about. Only the adjustment-check
    and plan-watch routes and the monitoring state read
    these seams. ``remember``: each strategy is checked once and later requests read
    that check, as they read the real worker's (for tests that measure the GET itself). ``age``: how long before the
    route's clock that check was made. Returns ``app``."""
    app.state.stand_in_kept = {} if remember else None
    app.state.stand_in_age = age
    app.dependency_overrides[route.get_check_clock] = _clock
    app.dependency_overrides[route.get_result_reader] = _results
    app.dependency_overrides[get_reader] = _monitoring
    app.dependency_overrides[get_exit_reader] = _exits
    app.dependency_overrides[route.get_feed_mode] = _bus_mode  # a worker is a bus deployment's
    return app
