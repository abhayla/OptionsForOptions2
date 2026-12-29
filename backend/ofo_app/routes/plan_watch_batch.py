"""GET /api/plan-watch?strategy_ids=1,2,3: the Plan watch of a whole Positions list in ONE request (Lane H, 27 Nov 2026;
REQ-049 AC-4; ADR-330 (13)). The page asked once per row; each ask was its own HTTP request, auth, market context and
connection, and the checks piled up on the API's event loop (10 at once: median 525 ms, 20: 1006 ms).

Per row the answer is the single route's: ``watch_of`` (bus: the worker's check; in-process: ``run_check``), or
that route's refusal for that row (its message and status, from ``row_answer``). One bad row never fails the others
(fail closed per row). The caller's own strategies only: a row not theirs is the same 404 the single route gives.
Rows run one after another with a yield between them, so the loop stays free for stops, alerts and other requests.
Writes nothing. Suggest-only (ADR-003).
"""
from __future__ import annotations

import asyncio
import datetime
import functools
import logging
import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from ofo.charges import ChargeRates

from ofo_app.api_models import ApiModel, CatalogueText
from ofo_app.db import get_db, release_connection
from ofo_app.errors import ClosedRoute, refuse_request, row_answer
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
from ofo_app.routes.adjustment_check import CheckClock, get_check_clock, get_result_reader
from ofo_app.routes.adjustment_preferences import UserPreferences, UserValuesIn
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.monitoring_status import get_reader
from ofo_app.routes.outcome import MarketContext, get_market_context, load_charge_rates
from ofo_app.routes.plan_watch import (
    BatchReads,
    ExitReader,
    PlanWatchOut,
    get_exit_reader,
    get_feed_mode,
    prefetch,
    watch_of,
)

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
MAX_ROWS = 20
#: #859: ONE time budget for the whole request, under the browser's 20 s limit (the old 4 s was per row: 20 hanging rows
#: ran 80 s and the page got no answer at all). A row not finished when it runs out is shown as ``not_read``.
BATCH_BUDGET_S = 15.0


class PlanWatchItemOut(ApiModel):
    """One row: ``watch`` when ``state`` is "ok"; else ``refusal`` (the message the single route shows) and its HTTP
    ``status`` (404 not found, 409 ..., 500)."""

    strategy_id: int
    state: Literal["ok", "refused", "not_read"]  # not_read (#859): the one time budget ran out before this row
    watch: PlanWatchOut | None = None
    refusal: CatalogueText | None = None
    status: int | None = None


class PlanWatchBatchOut(ApiModel):
    as_of: datetime.datetime | None  # the newest row's as-of; None when no row was answered
    items: list[PlanWatchItemOut]


def _ids_of(raw: str) -> list[int]:
    """The asked ids, in order, each once; anything not 1 to MAX_ROWS whole positive numbers is the 422 of a request
    the API cannot read."""
    try:
        ids = [int(x) for x in raw.split(",") if x.strip()]
    except ValueError:
        refuse_request(("query", "strategy_ids"), "int_parsing", raw)
    ids = list(dict.fromkeys(ids))
    if not ids or len(ids) > MAX_ROWS or any(i < 1 for i in ids):
        refuse_request(("query", "strategy_ids"), "value_error", raw)
    return ids


def _with_shared_reads(tracked_reader: TrackedReader, reads: BatchReads) -> TrackedReader:
    """The default reader (``read_tracked`` on the request's session) with the batch's shared reads: the expiry-kind
    memo as its ``kinds`` (the first row reads the stored catalogue; rows with the same underlying and nearest expiry
    reuse that answer, as the worker does, #864) and ``prefetched`` (the rows' orders and traded contracts, read
    once). Any other reader (a test's own) is left as it is."""
    from ofo_app.adjustment_readers import read_tracked  # noqa: PLC0415 - it imports routes.adjustment
    if isinstance(tracked_reader, functools.partial) and tracked_reader.func is read_tracked:
        return functools.partial(tracked_reader, kinds=reads.expiry_kinds, prefetched=reads.tracked)
    return tracked_reader


def _running(clock: CheckClock) -> CheckClock:
    """The database clock is read once for all rows and then runs on by this process's monotonic clock, so each row is
    judged on its own time (a heartbeat or result written during a slow batch is not "from the future")."""
    started = time.monotonic()
    seen: list[datetime.datetime] = []

    async def now(db: Any) -> datetime.datetime:
        if not seen:
            seen.append(await clock(db))
        return seen[0] + datetime.timedelta(seconds=time.monotonic() - started)
    return now


@router.get("/api/plan-watch", response_model=PlanWatchBatchOut)
async def plan_watch_batch(  # noqa: PLR0913 - FastAPI dependencies, one per input
        strategy_ids: Annotated[str, Query(max_length=200)], *,
        db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
        market_reader: Annotated[MarketReader, Depends(get_market_reader)],
        rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
        prefs: UserPreferences, user_values: UserValuesIn,
        monitoring: Annotated[Any, Depends(get_reader)],
        results: Annotated[Any, Depends(get_result_reader)],
        clock: Annotated[CheckClock, Depends(get_check_clock)],
        exits: Annotated[ExitReader, Depends(get_exit_reader)],
        margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
        mode: Annotated[str, Depends(get_feed_mode)]) -> PlanWatchBatchOut:
    items: list[dict] = []
    deadline = time.monotonic() + BATCH_BUDGET_S
    ids = _ids_of(strategy_ids)
    reads = BatchReads()
    clock = _running(clock)
    try:
        reads = await prefetch(db, ids, user_ref)  # I-48: the shared reads, once (a failure: each row reads its own)
        try:
            await release_connection(db)  # D-36 (c): shared reads done, rows wait on prices
        except Exception:  # noqa: BLE001 - a broken connection: each row then refuses on its own, the batch still answers
            log.warning("plan watch batch: the connection could not be released after the shared reads")
        tracked_reader = _with_shared_reads(tracked_reader, reads)
        for sid in ids:
            left = deadline - time.monotonic()
            if left <= 0:  # the budget is spent: this row is not read (never guessed, never waited for)
                items.append({"strategy_id": sid, "state": "not_read"})
                continue
            try:
                watch = await asyncio.wait_for(
                    watch_of(sid, db=db, user_ref=user_ref, tracked_reader=tracked_reader, market_reader=market_reader,
                             rest_reader=rest_reader, ctx=ctx, rates=rates, prefs=prefs, user_values=user_values,
                             monitoring=monitoring, results=results, clock=clock, exits=exits, margin_of=margin_of,
                             mode=mode, reads=reads), left)
                items.append({"strategy_id": sid, "state": "ok", "watch": watch})
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - one row's failure is that row's refusal, never the whole reply
                if isinstance(exc, TimeoutError) and time.monotonic() >= deadline:  # cut by the one budget
                    items.append({"strategy_id": sid, "state": "not_read"})
                else:
                    message, status = row_answer(exc, f"GET /api/plan-watch row {sid}")
                    items.append({"strategy_id": sid, "state": "refused", "refusal": message, "status": status})
                rollback = getattr(db, "rollback", None)
                if rollback is not None:  # a failed statement leaves the shared session unusable for the next row
                    await rollback()
            await asyncio.sleep(0)  # let the loop serve a stop, an alert or another request between two checks
        as_of = max((i["watch"].as_of for i in items if i["state"] == "ok" and i["watch"].as_of is not None),
                    default=None)
    finally:
        reads.restore()  # the request's session answers from the database again (nothing else uses it after this)
    return PlanWatchBatchOut.model_validate({"as_of": as_of, "items": items})
