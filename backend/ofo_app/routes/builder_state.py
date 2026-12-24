"""The builder state API (REQ-154, issue 751; REQ-138 AC-2, issue 750; ADR-339 PROPOSED).

Spec basis: REQ-154 AC-1 ("After a reload, the builder restores the unsaved strategy: the legs (side, strike, type,
expiry, lots), the planned entry prices (REQ-077), the multiplier and the what-if settings"); AC-2 (kept on the server
for the signed-in user); AC-3 ("Live prices are never stored"); AC-4 ("Restoring never places, changes or cancels any
order or saved strategy. If the stored draft cannot be read, the builder opens empty and says ... with the reason");
REQ-138 AC-2 (settings per user, never change a saved strategy's definition).

- GET / PUT / DELETE /api/builder/draft: the user's one unsaved NEW strategy (never a saved, paper or real trade).
  Every PUT and DELETE carries the writer (one page load), its increasing counter and the copy version the page holds
  (0: none). A sender that does not hold the copy is answered "refused" and nothing changes. A DELETE leaves a
  tombstone. The body is a STRICT whitelist of what the user chose (extra keys refused, money as exact decimal strings,
  at most MAX_DRAFT_LEGS legs): no live price, LTP or computed figure has a field to go into. The multiplier is each
  leg's lots over base_lots. Saving the copy as a strategy is POST /api/strategies (``kept_copy``).
- GET / PUT /api/builder/settings: Lots or Quantity (the one REQ-138 setting whose control the builder has).
- Answer states: none, stored, unreadable (with the reason; the row is left as it is), refused.

This router writes only public.user_builder_state: no strategy, no order.
Known bypasses (out of the threat model today): until sign-in exists ``require_user`` is the one fixed owner
(``current_user_ref``), so any caller that can reach the API is that user.
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from ofo.errors.explanations import render_explanation
from ofo.errors.slots import INT_ABS_MAX
from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
    ValidationError,
)
from sqlalchemy.ext.asyncio import AsyncSession

from ofo_app import builder_state_store as store
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, InstrumentId, Money
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.outcome import check_lots, get_calc_settings
from ofo_app.underlying import Underlying

router = APIRouter(route_class=ClosedRoute)
Db = Annotated[AsyncSession, Depends(get_db)]

#: the builder's own cap is 20 legs (ofo.strategy.definition.MAX_LEGS); room for staged legs beside them
MAX_DRAFT_LEGS = 40
_MAX_LOT_SIZE = 100_000  # a size bound on a contract's lot size (units per lot), which is not a lots count
_MAX_ID = 2**62


def require_user(user: Annotated[str, Depends(current_user_ref)]) -> str:
    """The ONE guard of every builder-state read and write. Today the one fixed owner; the signed-in user later."""
    return user


User = Annotated[str, Depends(require_user)]

WRITER_PATTERN = r"^[A-Za-z0-9\-]{8,64}$"
Writer = Annotated[str, Query(pattern=WRITER_PATTERN)]
Seq = Annotated[int, Query(gt=0, lt=2**53)]
Holds = Annotated[int, Query(ge=0, lt=2**53)]

Price = Annotated[str, StringConstraints(strict=True, pattern=r"^\d{1,12}(\.\d{1,4})?$")]
Points = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]{1,7}$")]
Token = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Za-z0-9_\-.]{1,64}$")]
Instrument = Annotated[str, StringConstraints(strict=True, pattern=r"^[A-Z][A-Z_]{0,15}:[0-9]{1,12}$")]
LinkMark = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9a-f]{8}$")]
RowId = Annotated[StrictInt, Field(gt=0, lt=_MAX_ID)]
LotSize = Annotated[StrictInt, Field(gt=0, le=_MAX_LOT_SIZE)]
Side = Literal["BUY", "SELL"]


def _stamp(writer: Writer, seq: Seq, holds: Holds) -> store.Stamp:
    return store.Stamp(writer, seq, holds)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DraftLegIn(_Strict):
    underlying: Underlying
    instrument_id: Instrument | None
    contract_id: RowId | None
    symbol: Token | None
    expiry: datetime.date | None
    instrument_type: Literal["CE", "PE", "FUT"] | None
    strike: Price | None
    lot_size: LotSize | None
    action: Side
    lots: StrictInt | None = Field(gt=0, le=INT_ABS_MAX)  # cap: limits.max_lots (check_lots)
    base_lots: StrictInt | None = Field(gt=0, le=INT_ABS_MAX)
    included: StrictBool
    planned_entry: Price | None
    captured_at: AwareDatetime | None
    close_at: AwareDatetime | None
    typed: StrictBool
    source: Literal["ltp", "mid"] | None
    reason_code: Token | None
    not_live: StrictBool


class DraftIn(_Strict):
    legs: list[DraftLegIn] = Field(max_length=MAX_DRAFT_LEGS)
    view: Literal["at_expiry", "estimated_now"]
    range_start: Points | None
    range_end: Points | None
    payoff_step: Literal[10, 25, 50, 100] | None
    target_level: Points | None
    target_at: AwareDatetime | None
    include_booked: StrictBool
    link: LinkMark | None  # a mark of the ?draft= link these legs started from


class SettingsIn(_Strict):
    show_legs_as: Literal["lots", "quantity"]


class DraftLegOut(ApiModel):
    underlying: Underlying
    instrument_id: InstrumentId | None
    contract_id: int | None
    symbol: Identifier | None
    expiry: datetime.date | None
    instrument_type: Literal["CE", "PE", "FUT"] | None
    strike: Money | None
    lot_size: int | None
    action: Literal["BUY", "SELL"]
    lots: int | None
    base_lots: int | None
    included: bool
    planned_entry: Money | None
    captured_at: datetime.datetime | None
    close_at: datetime.datetime | None
    typed: bool
    source: Literal["ltp", "mid"] | None
    reason_code: Identifier | None
    not_live: bool


class DraftOut(ApiModel):
    legs: list[DraftLegOut]
    view: Literal["at_expiry", "estimated_now"]
    range_start: Identifier | None
    range_end: Identifier | None
    payoff_step: Literal[10, 25, 50, 100] | None
    target_level: Identifier | None
    target_at: datetime.datetime | None
    include_booked: bool
    link: Identifier | None


class DraftAnswerOut(ApiModel):
    state: Literal["none", "stored", "unreadable", "refused"]
    reason: CatalogueText | None
    draft: DraftOut | None
    copy_id: Identifier | None
    version: int | None


class SettingsAnswerOut(ApiModel):
    state: Literal["none", "stored", "unreadable"]
    reason: CatalogueText | None
    show_legs_as: Literal["lots", "quantity"] | None


def _unreadable() -> object:
    return render_explanation("builder_state_unreadable")


def _draft_out(d: DraftIn) -> DraftOut:
    raw = d.model_dump()
    for leg in raw["legs"]:
        for key in ("strike", "planned_entry"):
            leg[key] = None if leg[key] is None else Decimal(leg[key])
    return DraftOut.model_validate(raw)


def _answer(state: str, *, draft: DraftOut | None = None, reason: object = None, copy_id: str | None = None,
            version: int | None = None) -> DraftAnswerOut:
    return DraftAnswerOut(state=state, reason=reason, draft=draft, copy_id=copy_id, version=version)


@router.get("/api/builder/draft", response_model=DraftAnswerOut)
async def read_draft(db: Db, user: User) -> DraftAnswerOut:
    held = await store.read_draft(db, user)
    if held is None or held.body is None:
        return _answer("none")
    try:
        draft = _draft_out(DraftIn.model_validate(held.body))
    except ValidationError:  # the version goes with it: the page that was told may replace it (AC-4)
        return _answer("unreadable", reason=_unreadable(), copy_id=held.copy_id, version=held.version)
    return _answer("stored", draft=draft, copy_id=held.copy_id, version=held.version)


async def _write(db: AsyncSession, user: str, body: dict[str, object] | None, stamp: store.Stamp) -> DraftAnswerOut:
    done = "none" if body is None else "stored"
    changed = await store.write_draft(db, user, body, stamp=stamp)
    await db.commit()
    if changed is not None:
        return _answer(done, copy_id=changed[0], version=changed[1])
    held = await store.read_draft(db, user)
    # a page's own late write is only ignored; removing what is already removed is done; anything else is refused
    if held is not None and (held.writer == stamp.writer or (body is None and held.body is None)):
        return _answer(done)
    return _answer("refused")


@router.put("/api/builder/draft", response_model=DraftAnswerOut)
async def write_draft(body: DraftIn, db: Db, user: User, stamp: Annotated[store.Stamp, Depends(_stamp)],
                      calc_settings: Annotated[Mapping[str, Decimal], Depends(get_calc_settings)]) -> DraftAnswerOut:
    check_lots([n for x in body.legs for n in (x.lots, x.base_lots) if n is not None], calc_settings)  # REQ-167 AC-5
    return await _write(db, user, body.model_dump(mode="json"), stamp)


@router.delete("/api/builder/draft", response_model=DraftAnswerOut)
async def delete_draft(db: Db, user: User, stamp: Annotated[store.Stamp, Depends(_stamp)]) -> DraftAnswerOut:
    return await _write(db, user, None, stamp)


@router.get("/api/builder/settings", response_model=SettingsAnswerOut)
async def read_builder_settings(db: Db, user: User) -> SettingsAnswerOut:
    found, body = await store.read_settings(db, user)
    if not found:
        return SettingsAnswerOut(state="none", reason=None, show_legs_as=None)
    try:
        kept = SettingsIn.model_validate(body)
    except ValidationError:
        return SettingsAnswerOut(state="unreadable", reason=_unreadable(), show_legs_as=None)
    return SettingsAnswerOut(state="stored", reason=None, show_legs_as=kept.show_legs_as)


@router.put("/api/builder/settings", response_model=SettingsAnswerOut)
async def write_builder_settings(body: SettingsIn, db: Db, user: User) -> SettingsAnswerOut:
    await store.write_settings(db, user, body.model_dump(mode="json"))
    await db.commit()
    return SettingsAnswerOut(state="stored", reason=None, show_legs_as=body.show_legs_as)
