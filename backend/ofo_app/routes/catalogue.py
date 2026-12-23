"""GET /api/catalogue/{underlying}/expiries and /contracts (W-068; REQ-035 AC-8, ADR-068 item 4).

Spec basis: REQ-035 AC-8 ("a picker that offers only listed, not-expired contracts of the chosen underlying"); ADR-003
Q226 (every user-facing message from the template catalogue: an unsupported underlying is ``gate_underlying_unsupported``,
USER_INPUT_101); ADR-012 (the browser never talks to Zerodha: it reads our catalogue); ADR-008 (strike is a string).

Read-only. "Not expired" is judged on the DATABASE clock in Asia/Kolkata (``get_today``); a test overrides that
dependency. A past or unknown expiry answers an empty list, not an error. A contract is identified for the outcome route
as ``<exchange_segment>:<exchange_token>``; the segment and token are separate fields here because an ApiModel
``Identifier`` cannot hold ':' (the browser joins them).
"""

from __future__ import annotations

import datetime
from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal, Optional

from fastapi import APIRouter, Depends, Query
from ofo.market_calendar import MarketStatus, session_status
from ofo.timeutil import IST, SESSION_CLOSE, days_to_expiry

from ofo_app import catalogue_picker as picker
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, Money
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute
from ofo_app.underlying import Underlying, require_supported

router = APIRouter(route_class=ClosedRoute)


class ExpiryDaysOut(ApiModel):
    expiry: datetime.date
    days: int | None  # calendar days from today (IST, the database clock) to the expiry; 0 on expiry day


class ExpiriesOut(ApiModel):
    underlying: Underlying
    expiries: list[datetime.date]
    expiry_days: list[ExpiryDaysOut]  # REQ-135 AC-2: the same expiries, 1:1 and in the same order, with days left
    today: datetime.date  # u510: the date the days-left are counted from (IST, scenario clock in scenario mode); a far expiry prints its year against it
    default_expiry: Optional[datetime.date] = None  # ADR-199 (4): the server's default; null when the list is empty
    list_day: datetime.date | None = None  # India date of the latest instrument-list load; null = none loaded
    list_notice: CatalogueText | None = None  # ADR-330 (61): the one line said while yesterday's list is in use
    list_current: bool = False  # false: today's list is not loaded, list_day's list is in use (ADR-016..019)


class ContractOut(ApiModel):
    contract_id: int  # the catalogue's internal id; a saved strategy leg links to it (ADR-057)
    exchange_segment: Identifier
    exchange_token: int
    instrument_type: Literal["CE", "PE", "FUT"]
    expiry: datetime.date
    strike: Optional[Money]
    lot_size: int
    symbol: Identifier


class ContractsOut(ApiModel):
    underlying: Underlying
    contracts: list[ContractOut]


async def get_today(db: Any = Depends(get_db)) -> datetime.date:
    """The database clock's date in India: the one clock every not-expired judgement uses."""
    return await picker.database_today(db)


def get_shown_now() -> Callable[[Any, datetime.date], Awaitable[datetime.datetime]]:
    """The reader of the instant the picker SHOWS days-left and the default expiry from (#681): the database instant;
    scenario mode overrides it with the scenario clock. A reader, so no query runs before the underlying is checked.
    The list-currency judgement (``today``) stays on the database clock."""
    return picker.judging_instant


async def get_shown_date(
        db: Annotated[Any, Depends(get_db)],
        shown_now: Annotated[Callable[[Any, datetime.date], Awaitable[datetime.datetime]], Depends(get_shown_now)],
) -> datetime.date:
    """The ONE date a screen is shown against (the `today` of the expiries reply): the database date in India, the
    scenario clock in scenario mode. List replies send it as `shown_date` so a label can leave the current year off
    (ADR-330 (19))."""
    return (await shown_now(db, await picker.database_today(db))).astimezone(IST).date()


def _todays_expiry_spent(now: datetime.datetime) -> bool:
    """Whether an expiry dated today can no longer trade at ``now`` (IST). Answer states: OPEN -> no; closed hours ->
    only from the close (before the open it is still today's); weekend or holiday -> yes (nothing trades today); no
    calendar for the year -> the plain 15:30 test, as before."""
    status = session_status(now)  # a special session changes no expiry (ADR-119)
    if status is MarketStatus.OPEN:
        return False
    if status in (MarketStatus.CLOSED_WEEKEND, MarketStatus.CLOSED_HOLIDAY):
        return True
    return now.time() >= SESSION_CLOSE


@router.get("/api/catalogue/{underlying}/expiries", response_model=ExpiriesOut)
async def expiries(underlying: str, db: Any = Depends(get_db),
                   today: datetime.date = Depends(get_today),
                   shown_now: Any = Depends(get_shown_now)) -> ExpiriesOut:
    require_supported(underlying)
    listed = await picker.pickable_expiries(db, underlying, today)  # list currency: the real database date
    status = await picker.list_status(db, today)
    now = (await shown_now(db, today)).astimezone(IST)
    today = now.date()  # from here on only what is shown: days left and the default (scenario clock in scenario mode)
    closed = _todays_expiry_spent(now)  # ADR-199 (1)(4), market calendar (ADR-119)
    usable = [e for e in listed if not (closed and e <= today)]  # ADR-199 (2): it stays LISTED, just never the default
    return ExpiriesOut.model_validate({
        "underlying": underlying, "expiries": listed, "today": today, "default_expiry": usable[0] if usable else None,
        "list_day": status.list_day, "list_current": status.current, "list_notice": status.notice,
        "expiry_days": [{"expiry": e, "days": days_to_expiry(e, today)} for e in listed]})  # REQ-135 AC-2


@router.get("/api/catalogue/{underlying}/contracts", response_model=ContractsOut)
async def contracts(underlying: str, expiry: datetime.date = Query(), db: Any = Depends(get_db),
                    today: datetime.date = Depends(get_today)) -> ContractsOut:
    require_supported(underlying)
    rows = await picker.pickable_contracts(db, underlying, today, expiry)
    return ContractsOut.model_validate({"underlying": underlying, "contracts": [
        {"contract_id": r.contract_id, "exchange_segment": r.exchange_segment, "exchange_token": r.exchange_token,
         "instrument_type": r.instrument_type, "expiry": r.expiry, "strike": r.strike, "lot_size": r.lot_size,
         "symbol": r.symbol} for r in rows]})
