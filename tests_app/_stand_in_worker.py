"""The one stand-in for the background worker in tests of the adjustment check's screen (REQ-165 AC-6).

The GET shows the worker's stored result and never computes one. ``stand_in_worker(app)`` gives a test app a worker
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
from ofo_app import check_results, feed_mode, monitoring_state, price_budget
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
    """One request's stand-in worker: its check is computed once, when first asked."""

    def __init__(self, strategy_id: int, inputs: dict[str, Any], kept: dict[int, Any] | None) -> None:
        self.strategy_id, self._inputs, self._run, self._kept = strategy_id, inputs, None, kept

    async def run(self) -> Any:
        if self._run is None and self._kept is not None:
            self._run = self._kept.get(self.strategy_id)
        if self._run is None:
            market, rest = price_budget.budgeted(self._inputs["market_reader"], self._inputs["rest_reader"],
                                                 not_live_market=_read_market())
            self._run = await route.run_check(self.strategy_id, **(self._inputs | {
                "market_reader": market, "rest_reader": rest}))
            if self._kept is not None:
                self._kept[self.strategy_id] = self._run
        return self._run


def _read_market() -> Any:
    from ofo_app.adjustment_readers import read_market  # noqa: PLC0415 - imports routes.adjustment
    return read_market


async def _worker(request: Request, strategy_id: int,  # noqa: PLR0913 - the check's own inputs
                  db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
                  tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
                  market_reader: Annotated[MarketReader, Depends(get_market_reader)],
                  rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
                  margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
                  ctx: Annotated[MarketContext | None, Depends(get_market_context)],
                  rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
                  prefs: UserPreferences, user_values: UserValuesIn) -> _Worker:
    return _Worker(strategy_id, {
        "db": db, "user_ref": user_ref, "tracked_reader": tracked_reader, "market_reader": market_reader,
        "rest_reader": rest_reader, "margin_of": margin_of, "ctx": ctx, "rates": rates, "prefs": prefs,
        "user_values": user_values}, request.app.state.stand_in_kept)


async def _clock(request: Request, worker: Annotated[_Worker, Depends(_worker)]) -> route.CheckClock:
    async def now(_db: Any) -> Any:
        return (await worker.run()).out.as_of + request.app.state.stand_in_age
    return now


async def _results(worker: Annotated[_Worker, Depends(_worker)]) -> route.ResultReader:
    async def read(strategy_id: int, now: Any, fingerprint: str | None) -> check_results.CheckResult | None:
        run = await worker.run()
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


async def _bus_mode() -> str:
    return feed_mode.BUS


def stand_in_worker(app: Any, *, remember: bool = False,
                    age: datetime.timedelta = datetime.timedelta()) -> Any:
    """``app`` with a worker that is alive and has checked every strategy it is asked about. Only the adjustment-check
    route and the monitoring state read these seams. ``remember``: each strategy is checked once and later requests read
    that check, as they read the real worker's (for tests that measure the GET itself). ``age``: how long before the
    route's clock that check was made. Returns ``app``."""
    app.state.stand_in_kept = {} if remember else None
    app.state.stand_in_age = age
    app.dependency_overrides[route.get_check_clock] = _clock
    app.dependency_overrides[route.get_result_reader] = _results
    app.dependency_overrides[get_reader] = _monitoring
    app.dependency_overrides[route.get_feed_mode] = _bus_mode  # a worker is a bus deployment's
    return app
