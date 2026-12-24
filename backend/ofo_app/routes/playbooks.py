"""Playbook API (GC-ADJ2 step 2; REQ-158 AC-3, AC-4, AC-6, AC-7, REQ-159 AC-1): list, read, create, duplicate,
rename, delete, make active, save as new and save in place, all through ``ofo_app.playbook_store`` (public functions).

- The user is the session's (``current_user_ref``), never a body field. Another user's playbook answers 404 exactly
  like a missing one, on every route; a request body or query holds no user.
- Refusals are the store's, answered with the catalogue text at their status: playbook_name_taken 409,
  system_playbook_save_in_place 409, playbook_version_conflict 409, playbook_not_found 404, playbook_body_invalid 422
  (naming the field). A gap or overlap between stages (REQ-159 AC-1) is 422 with the days and stage names. A body
  field or a request field the shape does not define is refused, never ignored. A store failure (database) is raised
  to the error boundary after a rollback: never a 200.
- DRAFT IS A SYSTEM-PLAYBOOK LABEL ONLY: ``draft`` is true only for a system playbook whose status is draft. A user's
  own playbook, including a copy of a draft system playbook, is never labelled Draft and carries ``status`` None (the
  user's own numbers have no approval state; the table's DEFAULT 'draft' is not shown).
- Suggest-only (ADR-003): nothing here places an order.
"""
from __future__ import annotations

import asyncio
import dataclasses
import datetime
import logging
import time
from collections.abc import Callable, Mapping
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import playbook_stages as stages
from ofo.adjustment import roll_check
from ofo.adjustment.approaches import ROLL_MARKET_PERCENT
from ofo.adjustment.playbook_text import name_shown
from ofo.adjustment.playbook_types import SHOWN_NAMES, TYPE_KEYS
from ofo.adjustment.preferences import Preferences
from ofo.charges import ChargeRates
from ofo.errors import render
from ofo.errors.explanations import (
    ADJUSTMENT_APPROACH_LABEL_TEXT,
    PLAYBOOK_APPROACH_LABEL_TEXT,
    PLAYBOOK_DAY_RULE_ACTION_TEXT,
    PLAYBOOK_DAY_RULE_KIND_TEXT,
    PLAYBOOK_GUARD_LABEL_TEXT,
    PLAYBOOK_SUMMARY_TEXT,
    approach_name_id,
    render_explanation,
)
from ofo.settings import layers
from ofo.strategy.stored_form import shown_name
from pydantic import BaseModel, ConfigDict

from ofo_app import adjustment_check as check
from ofo_app import (
    entry_facts_store,
    paper_store,
    roll_setting_check,
    scenario_mode,
    settings_in_force,
    strategy_store,
    user_preferences_store,
)
from ofo_app import playbook_store as store
from ofo_app.api_models import ApiModel, CatalogueText, Identifier
from ofo_app.db import get_db, release_connection
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.playbook_body_out import PlaybookBody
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
from ofo_app.routes.adjustment_check import CheckResultOut, CheckStageOut, current_margin, result_out
from ofo_app.routes.adjustment_preferences import UserPreferences, UserValuesIn
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.outcome import (
    MarketContext,
    get_market_context,
    index_spot_of,
    load_charge_rates,
)
from ofo_app.strategy_refused import StrategyRefused

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
ID_MAX = 9_223_372_036_854_775_807  # the id column is BIGSERIAL: a larger number is simply not there
_STATUS = {
    store.NOT_FOUND: Failure.NOT_FOUND,
    store.NAME_TAKEN: Failure.CONFLICT,
    store.SYSTEM_SAVE_IN_PLACE: Failure.CONFLICT,
    store.VERSION_CONFLICT: Failure.CONFLICT,
    store.BODY_INVALID: None,  # 422
}


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CreateIn(_In):
    type: str
    name: str
    body: dict[str, Any]


class DuplicateIn(_In):
    name: str


class SaveIn(_In):
    body: dict[str, Any]
    version: int


class TypeOut(ApiModel):
    key: Identifier
    name: CatalogueText
    active_id: int
    has_system: bool


class TypesOut(ApiModel):
    types: list[TypeOut]


class PlaybookOut(ApiModel):
    id: int
    name: CatalogueText
    type: Identifier
    type_name: CatalogueText
    is_system: bool
    status: Literal["approved", "draft"] | None
    draft: bool
    active: bool
    version: int
    updated_at: datetime.datetime


class PlaybookListOut(ApiModel):
    playbooks: list[PlaybookOut]


class SituationKindOut(ApiModel):
    """One situation of the body: ``kind`` "rule" or "guidance" (ADR-240 (1)), from one server constant
    (``pe.GUIDANCE_SITUATIONS``); ``label`` is the catalogue's "Guidance" for guidance, None for a rule.
    Not a body key."""

    id: Identifier
    kind: Literal["rule", "guidance"]
    label: CatalogueText | None


def situation_kinds(body: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every listed situation of ``body`` with its kind (a body without a ``situations`` list: none)."""
    listed = body.get("situations")
    out: list[dict[str, Any]] = []
    for x in listed if isinstance(listed, list) else []:
        sid = x.get("id") if isinstance(x, Mapping) else None
        if isinstance(sid, str):
            kind = pe.situation_kind(sid)
            out.append({"id": sid, "kind": kind,
                        "label": render_explanation("playbook_situation_guidance") if kind == "guidance" else None})
    return out


class PlaybookFullOut(PlaybookOut):
    body: PlaybookBody
    situation_kinds: list[SituationKindOut]
    #: issue 658: the words the screen shows where a rule of ``body`` speaks of the carry gap (the value in force)
    carry_gap_words: CatalogueText


async def carry_gap_words(db: Any, user_ref: str, plan_body: object = None) -> Any:
    """Issue 658: the carry gap in force (ADR-245: the trade's plan ``plan_body``, else the user's own, else the admin
    value) as the words a rule shows. The stored body is never rewritten. Any layer not readable -> "your carry gap",
    never another layer's figure. The read has its own savepoint, so its failure never spoils the caller's write."""
    try:
        async with db.begin_nested():
            values = await user_preferences_store.values_for(db, user_ref)
        gap = settings_in_force.carry_gap_in_force(values, layers.strategy_layer(plan_body)).value
    except Exception:  # noqa: BLE001 - whatever failed, the words carry no figure
        log.warning("playbook rule words: the carry gap could not be read", exc_info=True)
        gap = None
    if gap is None:
        return render_explanation("playbook_carry_gap_unread")
    return render_explanation("playbook_carry_gap_value", gap=gap.normalize())


class DeletedOut(ApiModel):
    deleted: bool
    active_now_system: bool
    message: CatalogueText | None


def _refused(exc: store.PlaybookStoreError | stages.StageProblem) -> StrategyRefused:
    if isinstance(exc, stages.StageProblem):
        return StrategyRefused(exc.template, None, message=render(exc.template, **exc.slots))
    return StrategyRefused(exc.code, _STATUS[exc.code], message=render(exc.code, **exc.slots))


#: Public name for the editor's refusal, shared with the system playbook routes (GC-SET step 9): the admin's
#: system editor refuses a body with exactly the user editor's words.
refused = _refused


async def refuse_alert_over_roll(db: Any, user_ref: str, body: object, *, before: object = None) -> None:
    """ADR-331 (3): alerts that the roll setting in force would set off again at once are not saved or made active.
    ``before``: the rules being edited; a conflict they already had, unchanged, does not block an edit of other
    things."""
    if not isinstance(body, dict):
        return  # the body check refuses it
    found = await roll_setting_check.playbook_conflicts(db, user_ref, body)
    had = await roll_setting_check.playbook_conflicts(db, user_ref, before) if isinstance(before, dict) else []
    conflict = next((c for c in found if c not in had), None)
    if conflict is None:
        return
    if conflict.points is not None:
        raise StrategyRefused("playbook_points_alert_over_roll", Failure.CONFLICT, message=render(
            "playbook_points_alert_over_roll", points=conflict.points.normalize(), alert=conflict.alert,
            value=conflict.value))
    template = ("playbook_alert_over_roll_distance" if conflict.basis == ROLL_MARKET_PERCENT
                else "playbook_alert_under_roll_delta")
    raise StrategyRefused(template, Failure.CONFLICT,
                          message=render(template, alert=conflict.alert, value=conflict.value))


async def _system_again(db: Any, user_ref: str, type_key: str) -> str:
    """What the delete of an active playbook says. ADR-356: the delete always goes through; where the alerts that now
    apply clash with the roll setting, each clash is named with the number to change."""
    name = SHOWN_NAMES[type_key]
    body = await roll_setting_check.active_body(db, user_ref, type_key)
    lines = [_clash_line(c) for c in await roll_setting_check.playbook_conflicts(db, user_ref, body)]
    if not lines:
        return render_explanation("playbook_system_active_again", type=name)
    if len(lines) == 1:
        return render_explanation("playbook_deleted_alert_clash", type=name, first=lines[0])
    return render_explanation("playbook_deleted_alert_clashes", type=name, first=lines[0], second=lines[1])


def _clash_line(c: roll_check.Conflict) -> str:
    if c.points is not None:
        return render_explanation("playbook_deleted_clash_points", kind=c.kind, points=c.points.normalize(),
                                  alert=c.alert, value=c.value)
    which = "percent" if c.basis == ROLL_MARKET_PERCENT else "delta"
    return render_explanation("playbook_deleted_clash_" + which, kind=c.kind, alert=c.alert, value=c.value)


def _id(playbook_id: int) -> int:
    if not 1 <= playbook_id <= ID_MAX:
        raise store.PlaybookStoreError(store.NOT_FOUND, f"playbook {playbook_id}")
    return playbook_id


def _name(name: str) -> str:
    """A double quote cannot be quoted back in a refusal's text (the PlaybookName slot): refused as an invalid name."""
    if '"' in name:
        raise store.PlaybookStoreError(store.BODY_INVALID, "playbook name", field="name")
    return name


def _precheck(strategy_type: str, body: object) -> None:
    """What every save checks before a write: the store's body check, then the keys and the stage coverage."""
    if strategy_type not in SHOWN_NAMES:
        raise store.PlaybookStoreError(store.BODY_INVALID, "strategy type", field="strategy_type")
    checked = store.check_body(body, strategy_type)  # a dict, or it raised
    stages.check_keys(checked)
    stages.check_stages(checked)


#: REQ-169 AC-1: the admin's system playbook save runs exactly this check (one validator, never a second one)
precheck = _precheck


def _row(pb: store.Playbook, active_id: int) -> dict[str, Any]:
    return {"id": pb.id, "name": name_shown(pb.name), "type": pb.strategy_type,
            "type_name": render_explanation("adjust_check_type_name", name=SHOWN_NAMES[pb.strategy_type]),
            "is_system": pb.is_system, "status": pb.status if pb.is_system else None,
            "draft": pb.is_system and pb.status == "draft", "active": pb.id == active_id, "version": pb.version,
            "updated_at": pb.updated_at}


async def _out(db: Any, user_ref: str, pb: store.Playbook, *, full: bool = False) -> PlaybookOut:
    active = await store.active_for(db, user_ref, pb.strategy_type)
    row = _row(pb, active.id)
    if full:
        extra = {"body": PlaybookBody.of(pb.body), "situation_kinds": situation_kinds(pb.body),
                 "carry_gap_words": await carry_gap_words(db, user_ref)}
        return PlaybookFullOut.model_validate(row | extra)
    return PlaybookOut.model_validate(row)


async def _run(db: Any, work: Any) -> Any:
    """One store call: commit on success; any refusal or failure rolls back (nothing half-written)."""
    try:
        result = await work()
        await db.commit()
    except (store.PlaybookStoreError, stages.StageProblem) as exc:
        await db.rollback()
        raise _refused(exc) from None
    except Exception:
        await db.rollback()
        raise
    return result


@router.get("/api/playbooks/types", response_model=TypesOut)
async def playbook_types(db: Annotated[Any, Depends(get_db)],
                         user_ref: Annotated[str, Depends(current_user_ref)]) -> TypesOut:
    async def work() -> TypesOut:
        out = []
        for key in TYPE_KEYS:
            active = await store.active_for(db, user_ref, key)
            listed = await store.list_for_type(db, user_ref, key)
            out.append({"key": key, "name": render_explanation("adjust_check_type_name", name=SHOWN_NAMES[key]),
                        "active_id": active.id, "has_system": any(p.is_system for p in listed)})
        return TypesOut.model_validate({"types": out})
    return await _run(db, work)


class LabelOut(ApiModel):
    key: Identifier
    text: CatalogueText


class DayPairOut(ApiModel):
    when: Identifier
    action: int


class LabelsOut(ApiModel):
    approaches: list[LabelOut]
    day_kinds: list[LabelOut]
    day_actions: list[LabelOut]
    past_note: CatalogueText  # REQ-160 AC-4, shown on the Test step before any run
    summary: list[LabelOut]  # sentence templates: "{slot}" is filled by the editor from the body's own strings
    guards: list[LabelOut]  # each guard key in words (Limits and guards never shows a raw key)
    no_values: CatalogueText  # a trigger with no value list for an expiry kind (null in the body)
    day_acting: list[DayPairOut]  # every day rule (kind, action) pair the worker acts on (the one table in playbook_eval)
    day_not_checked: CatalogueText  # why any other switched-on day rule is shown as not checked


def _labels(table: Mapping[str, str], template_id: Callable[[str], str]) -> list[dict[str, Any]]:
    return [{"key": key, "text": render_explanation(template_id(key))} for key in table]


@router.get("/api/playbooks/labels", response_model=LabelsOut)
async def playbook_labels() -> LabelsOut:
    """GC-ADJ2 step 3 (REQ-159 AC-4/AC-5, REQ-160 AC-1): every word the editor shows that the body does not carry, all
    from the catalogue: approach names (the compare's table first, the editor's table for the rest), day rule kinds and
    actions, the summary's sentences. A read of fixed text: no user, no database. Declared before
    ``/api/playbooks/{playbook_id}`` so "labels" is never read as an id."""
    return LabelsOut.model_validate(_labels_body())


def _labels_body() -> dict[str, Any]:
    """The labels answer. Only catalogue template ids are built here (``playbook_day_kind_<key>``); every shown text
    is ``render``/``render_explanation`` output, so the route's return holds no string building (error boundary)."""
    return {
        "approaches": _labels(ADJUSTMENT_APPROACH_LABEL_TEXT, approach_name_id)
        + _labels(PLAYBOOK_APPROACH_LABEL_TEXT, lambda k: "playbook_approach_" + k.lower().replace("-", "_")),
        "day_kinds": _labels(PLAYBOOK_DAY_RULE_KIND_TEXT, lambda k: f"playbook_day_kind_{k}"),
        "day_actions": _labels(PLAYBOOK_DAY_RULE_ACTION_TEXT, lambda k: f"playbook_day_action_{k}"),
        "past_note": render_explanation("playbook_test_past_out_of_v1"),
        "summary": _labels(PLAYBOOK_SUMMARY_TEXT, lambda k: f"playbook_summary_{k}"),
        "guards": _labels(PLAYBOOK_GUARD_LABEL_TEXT, lambda k: f"playbook_guard_{k}"),
        "no_values": render("adjust_trigger_no_expiry_values"),
        "day_acting": [{"when": k, "action": a} for k, a in sorted(pe.ACTING_DAY_PAIRS)],
        "day_not_checked": render(pe.DAY_RULE_NOT_CHECKED)}


@router.get("/api/playbooks", response_model=PlaybookListOut)
async def list_playbooks(type: Annotated[str, Query()], db: Annotated[Any, Depends(get_db)],
                         user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookListOut:
    """The type's system playbook first, then the user's own by name."""
    async def work() -> PlaybookListOut:
        rows = await store.list_for_type(db, user_ref, type)
        active = await store.active_for(db, user_ref, type)
        return PlaybookListOut.model_validate({"playbooks": [_row(p, active.id) for p in rows]})
    return await _run(db, work)


@router.get("/api/playbooks/{playbook_id}", response_model=PlaybookFullOut)
async def read_playbook(playbook_id: int, db: Annotated[Any, Depends(get_db)],
                        user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookOut:
    async def work() -> PlaybookOut:
        return await _out(db, user_ref, await store.get(db, user_ref, _id(playbook_id)), full=True)
    return await _run(db, work)


@router.post("/api/playbooks", status_code=201, response_model=PlaybookFullOut)
async def create_playbook(data: CreateIn, db: Annotated[Any, Depends(get_db)],
                          user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookOut:
    """Create, or save as new: the body may be a system playbook's. The new one is the user's own (no Draft label)."""
    async def work() -> PlaybookOut:
        _precheck(data.type, data.body)
        await refuse_alert_over_roll(db, user_ref, data.body)
        made = await store.create(db, user_ref, data.type, _name(data.name), data.body)
        return await _out(db, user_ref, made, full=True)
    return await _run(db, work)


@router.post("/api/playbooks/{playbook_id}/duplicate", status_code=201, response_model=PlaybookFullOut)
async def duplicate_playbook(playbook_id: int, data: DuplicateIn, db: Annotated[Any, Depends(get_db)],
                             user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookOut:
    async def work() -> PlaybookOut:
        copy = await store.duplicate(db, user_ref, _id(playbook_id), _name(data.name))
        return await _out(db, user_ref, copy, full=True)
    return await _run(db, work)


@router.patch("/api/playbooks/{playbook_id}", response_model=PlaybookFullOut)
async def rename_playbook(playbook_id: int, data: DuplicateIn, db: Annotated[Any, Depends(get_db)],
                          user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookOut:
    async def work() -> PlaybookOut:
        renamed = await store.rename(db, user_ref, _id(playbook_id), _name(data.name))
        return await _out(db, user_ref, renamed, full=True)
    return await _run(db, work)


@router.put("/api/playbooks/{playbook_id}", response_model=PlaybookFullOut)
async def save_playbook(playbook_id: int, data: SaveIn, db: Annotated[Any, Depends(get_db)],
                        user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookOut:
    """Save in place: the user's own playbook only, at the version the caller read."""
    async def work() -> PlaybookOut:
        current = await store.get(db, user_ref, _id(playbook_id))
        if not current.is_system:  # a system playbook goes straight to the store's refusal, row unchanged
            _precheck(current.strategy_type, data.body)
            await refuse_alert_over_roll(db, user_ref, data.body)
        saved = await store.save_in_place(db, user_ref, playbook_id, data.body, data.version)
        return await _out(db, user_ref, saved, full=True)
    return await _run(db, work)


@router.delete("/api/playbooks/{playbook_id}", response_model=DeletedOut)
async def delete_playbook(playbook_id: int, db: Annotated[Any, Depends(get_db)],
                          user_ref: Annotated[str, Depends(current_user_ref)]) -> DeletedOut:
    async def work() -> DeletedOut:
        current = await store.get(db, user_ref, _id(playbook_id))  # not found for another user's, before any write
        answer = await store.delete(db, user_ref, playbook_id)
        # the store returns plain text; the door takes only a catalogue result: render the same entry
        message = (await _system_again(db, user_ref, current.strategy_type) if answer.active_now_system else None)
        return DeletedOut.model_validate({"deleted": True, "active_now_system": answer.active_now_system,
                                          "message": message})
    return await _run(db, work)


@router.post("/api/playbooks/{playbook_id}/activate", response_model=PlaybookFullOut)
async def activate_playbook(playbook_id: int, db: Annotated[Any, Depends(get_db)],
                            user_ref: Annotated[str, Depends(current_user_ref)]) -> PlaybookOut:
    async def work() -> PlaybookOut:
        chosen = await store.get(db, user_ref, _id(playbook_id))
        await refuse_alert_over_roll(db, user_ref, chosen.body)  # ADR-331 (3), the standard one too
        return await _out(db, user_ref, await store.make_active(db, user_ref, _id(playbook_id)), full=True)
    return await _run(db, work)


# ---- Test (GC-ADJ2 step 3; REQ-160 AC-3, AC-4) -----------------------------------------------------------------------
class TestIn(_In):
    type: str
    body: dict[str, Any]


class TestStrategyOut(ApiModel):
    strategy_id: int
    name: CatalogueText
    stage: CheckStageOut
    withheld: CatalogueText | None
    results: list[CheckResultOut]


class TestOut(ApiModel):
    type: Identifier
    type_name: CatalogueText
    none_text: CatalogueText | None  # "No current <type> strategy to test against", or None when one was tested
    past_note: CatalogueText  # REQ-160 AC-4: testing past expiries is out of V1
    strategies: list[TestStrategyOut]


@dataclasses.dataclass(frozen=True)
class _Seams:
    tracked_reader: TrackedReader
    market_reader: MarketReader
    rest_reader: RestSpotReader
    margin_of: ApproachMargin
    ctx: MarketContext | None
    rates: ChargeRates | None
    prefs: Preferences  # the user's adjustment preferences (REQ-168), read once per request
    #: the user's values as the store reads them (own values on ``.own``: the user layer of ADR-245), once per request
    user_values: Mapping


#: REQ-160 AC-3: the outside read of ONE strategy (chain/market, REST spot, margin; the legs are read first, one by one,
#: database only, so the connection can go back before any broker wait) is bounded by
#: this many seconds; strategies are read TEST_READ_CONCURRENCY at a time, so N strategies take at most
#: ceil(N / TEST_READ_CONCURRENCY) x this limit. A slow strategy is listed not checked, never a stalled answer.
TEST_READ_LIMIT_SECONDS = 8.0
TEST_READ_CONCURRENCY = 4
TEST_TIMED_OUT_CODE = "adjust_test_read_timed_out"


@dataclasses.dataclass
class _Read:
    """What one strategy's bounded read got to (kept on a timeout, so a known type can still be listed)."""
    tracked: Any = None
    market: Any = None
    spot: Any = None
    margin: dict | None = None
    done: bool = False
    legs_done: bool = False  # the legs were read first (``_tracked_first``), before the connection was given back


async def _read_one(row: Any, seams: _Seams, listed: Any, read: _Read) -> None:
    if not read.legs_done:
        read.tracked = await _tracked_first(seams, row)
    if read.tracked is None:  # none readable: its type is not known, so it is not "of that type"
        return
    market = await seams.market_reader(read.tracked, seams.ctx)
    read.market = market
    read.spot = await index_spot_of(market, seams.rest_reader, read.tracked.position.underlying, seams.ctx)
    read.margin = await current_margin(seams.margin_of, read.tracked, market)
    read.done = True


def _not_checked(row: Any, body: dict[str, Any]) -> dict[str, Any]:
    """A strategy of the type whose reads did not finish: every rule listed not checked, with the reason."""
    results = [pe.NotChecked(rule["id"], (rule.get("any_of") or rule["all_of"])[0], TEST_TIMED_OUT_CODE)
               for rule in body.get("rules", [])]
    return {"strategy_id": row.id, "name": shown_name(row.name), "stage": {"name": None, "index": None},
            "withheld": None, "results": [result_out(r, None) for r in results]}


async def _tracked_first(seams: _Seams, row: Any) -> Any:
    """The strategy's tracked legs (a database read on the request's session), or None when they are not readable as
    option legs: its type is not known, so it is not "of that type" (``TrackedUnreadable``, ``TrackedExited``: the
    expected case, and the only one caught). #858: a database error (or any other fault) is NOT "not of the type": it
    propagates, so the preview shows the failure instead of dropping this strategy and, with the shared session
    aborted, every strategy after it. Read before any broker wait so the connection can go back."""
    from ofo_app.adjustment_readers import TrackedUnreadable  # noqa: PLC0415 - it imports routes.adjustment
    try:
        return await seams.tracked_reader(row.id, seams.rates)
    except TrackedUnreadable:
        return None


async def _read_bounded(row: Any, seams: _Seams, listed: Any, gate: asyncio.Semaphore, data: TestIn,  # noqa: PLR0913
                        tracked: Any = None) -> tuple[Any, _Read] | dict[str, Any] | None:
    """-> (row, read) when read in full and of the type; a not-checked entry when the type is known but the read timed
    out or failed; None when not of the type (or its type is not known)."""
    read = _Read()
    read.tracked, read.legs_done = tracked, True
    async with gate:
        started = time.monotonic()
        try:
            await asyncio.wait_for(_read_one(row, seams, listed, read), TEST_READ_LIMIT_SECONDS)
        except Exception as exc:  # noqa: BLE001 - one strategy's failed read is "not checked", never a 500
            log.debug("playbook test: strategy %s read %s after %.2fs", row.id, type(exc).__name__,
                      time.monotonic() - started)
            if read.tracked is None:
                return None  # not even its legs are read: its type is not known
            known = check.entry_type(read.tracked, listed)  # D-04
            return _not_checked(row, data.body) if known == data.type else None
        log.debug("playbook test: strategy %s read in %.2fs", row.id, time.monotonic() - started)
    if read.tracked is None:
        return None
    if check.entry_type(read.tracked, listed) != data.type:  # D-04
        return None
    return row, read


async def _strategy_layer(db: Any, user_ref: str, strategy_id: int) -> layers.Layer:
    """ADR-245: the strategy layer for a tested strategy is ITS plan copy's settings (the unsaved body under test is a
    playbook, not that strategy's override): no plan -> None; a plan read that fails -> ``Unreadable`` (the carry
    figures then show the named reason, never the user's or the admin value)."""
    try:
        plan = await store.plan_for(db, user_ref, strategy_id)
    except Exception:  # read only: a failed plan read fails the carry figures closed, not the whole test
        log.exception("playbook test: the plan of strategy %s could not be read", strategy_id)
        return layers.Unreadable("plan_read_failed")
    return None if plan is None else layers.strategy_layer(plan.body)


async def _tested(db: Any, user_ref: str, data: TestIn, seams: _Seams) -> list[dict[str, Any]]:
    """Read only, and only the process's own side of the live / scenario line (#678, the worker's rule). Cheap first: a
    strategy with no open paper leg is skipped before any outside read; the rest are read
    TEST_READ_CONCURRENCY at a time, each under TEST_READ_LIMIT_SECONDS."""
    from ofo_app.adjustment_readers import entry_facts_in  # noqa: PLC0415 - it imports routes.adjustment

    rows = [r for r in await strategy_store.list_strategies(db, user_ref)
            if scenario_mode.in_scope(r.scenario_id, scenario_mode.current_id())]
    tracked_ids = await paper_store.tracked_ids(db, [r.id for r in rows])
    wanted = [r for r in rows if r.id in tracked_ids]
    listed = check.listed_of(seams.ctx)
    legs = [await _tracked_first(seams, r) for r in wanted]  # the only database reads of the outside part, one by one
    await release_connection(db)  # D-36 (c): the reads below wait on the broker; give the pooled connection back first
    gate = asyncio.Semaphore(TEST_READ_CONCURRENCY)
    answers = await asyncio.gather(*(_read_bounded(r, seams, listed, gate, data, t)
                                     for r, t in zip(wanted, legs, strict=True)))
    strategies = []
    for answer in answers:
        if answer is None:
            continue
        if isinstance(answer, dict):
            strategies.append(answer)
            continue
        row, read = answer
        tracked, market, spot = read.tracked, read.market, read.spot
        state = check.state_of(tracked, market, spot, read.margin, seams.rates, check.prices_fresh(seams.ctx),
                               data.body, config=seams.prefs.approach, user_values=seams.user_values,
                               strategy_layer=await _strategy_layer(db, user_ref, row.id),
                               entry_facts=await entry_facts_in(db, row.id),  # ADR-243: the roll basis's facts
                               # step 3: the stops of the playbook under test, followed as the user's own copy
                               resolved=check.Resolved("active", data.body, None, None, False,
                                                       saved_before_adr247=False))
        scn, facts = scenario_mode.current(), await entry_facts_in(db, row.id)
        state = check.with_entry_iv(scn, state, tracked.position, facts)
        marker = check.rule_marker(state.adjustments_used, {})  # ADR-283: the same starting point as the worker's
        entry = check.entry_baseline(scn, state, tracked.position, facts, marker,
                                     await entry_facts_store.read_basket(db, row.id, marker))
        ev = pe.evaluate(data.body, state, {}, entry, gap_until=seams.prefs.gap_until)  # empty memory; the returned memory is dropped
        strategies.append({"strategy_id": row.id, "name": shown_name(row.name),
                           "stage": check.stage_out(ev.stage_name, ev.stage_index),
                           "withheld": None if ev.withheld is None else render(ev.withheld),
                           "results": [result_out(r, None, target=check.target_of(state)) for r in ev.results]})
    return strategies


@router.post("/api/playbooks/test", response_model=TestOut)
async def test_playbook(  # noqa: PLR0913 - FastAPI dependencies, one per input (as the check route)
        data: TestIn, db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
        market_reader: Annotated[MarketReader, Depends(get_market_reader)],
        rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
        margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
        prefs: UserPreferences, user_values: UserValuesIn) -> TestOut:
    """REQ-160 AC-3: the unsaved body checked exactly as a save checks it (``_precheck``: body, keys, stage gap and
    overlap), then evaluated on each of the user's tracked strategies of the type. Nothing is written: empty rule
    memory (a rule true now flags; the F-71 entry state is the scenario's stated entry only), no rule state, no
    suggestion, no order; the transaction is rolled back. A not-checked rule is listed with its reason, never passed."""
    seams = _Seams(tracked_reader, market_reader, rest_reader, margin_of, ctx,
                   rates if isinstance(rates, ChargeRates) else None, prefs, user_values)
    try:
        _precheck(data.type, data.body)
    except (store.PlaybookStoreError, stages.StageProblem) as exc:
        raise _refused(exc) from None
    try:
        strategies = await _tested(db, user_ref, data, seams)
    finally:
        await db.rollback()  # read only: whatever a reader touched is never kept
    type_name = SHOWN_NAMES[data.type]
    return TestOut.model_validate({
        "type": data.type, "type_name": render_explanation("adjust_check_type_name", name=type_name),
        "none_text": None if strategies else render_explanation("playbook_test_no_strategy", type=type_name),
        "past_note": render_explanation("playbook_test_past_out_of_v1"), "strategies": strategies})
