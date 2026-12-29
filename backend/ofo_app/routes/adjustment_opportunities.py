"""Positions > Adjustment opportunities (GC-ADJ2 step 5; REQ-162 AC-1..AC-3, REQ-112 AC-1/AC-2/AC-4/AC-6, REQ-045 AC-8).

- GET /api/adjustment-opportunities: every suggestion record of the user's strategies (paper and imported real),
  newest first, grouped as the check that opened them groups them (one group = one strategy at one check; each record
  keeps its own outcome), with the strategy's saved name (the user-text slot), the source label ("Adjustment
  opportunity detected" for a system playbook's flag, "Your rule was triggered" for the user's own playbook or the
  strategy's plan), the condition in plain words, the outcome's text, and the outcome counts. An acted-on record of a
  paper strategy says Paper - not sent to Zerodha (ADR-135). Empty -> "No adjustment opportunities".
- POST /api/adjustment-opportunities/{id}/dismiss {reason}: reason from the closed list (DISMISS_REASONS) or none;
  outcome dismissed, shown as "You dismissed this" (REQ-112 AC-6).
- POST /api/adjustment-opportunities/{id}/acted-on: the compare's prepare button; outcome acted on.

Refusals (nothing written on any): another user's or a missing id -> suggestion_not_found (404); a final record ->
suggestion_not_open (409); a reason off the list -> 422. Each outcome change is one timeline entry (the store's
UPDATE, guarded by the database). Suggest-only (ADR-003): no route here reaches an order.
"""
from __future__ import annotations

import dataclasses
import datetime
import logging
from collections.abc import Collection, Mapping
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from ofo.adjustment import leg_rules, level_watch, popup_quiet
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.held_reasons import HELD_TEXT_IDS
from ofo.adjustment.playbook_eval import TIME_TRIGGERS, is_day_rule_id, is_situation_rule_id
from ofo.adjustment.popup_quiet import QUIET_PERIOD, hold_period, popup_due, quiet_period
from ofo.engine.position import GREEK_STEP, round_greek_total
from ofo.errors import render
from ofo.errors.explanations import DAY_RULE_GENERIC_TEXT, LEVEL_WATCH_LABEL_TEXT, render_explanation
from ofo.strategy.stored_form import shown_name
from pydantic import BaseModel, ConfigDict

from ofo_app import actionable_alerts as aa
from ofo_app import feed_bus, feed_mode, held_entry_store, rule_readings
from ofo_app import playbook_store as store
from ofo_app import user_preferences_store as preferences_store
from ofo_app.adjustment_check import (
    CLOCK_UNIT,
    TargetFigures,
    condition_line,
    condition_line_t19,
    day_rule_words,
    stage_name_text,
    with_leg,
)
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, Money
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.outcome import AnswerClock, get_answer_clock
from ofo_app.strategy_refused import StrategyRefused
from ofo_app.strategy_store import StrategyStoreError

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
ID_MAX = 9_223_372_036_854_775_807  # BIGSERIAL: a larger number is simply not there
OUTCOMES = ("open", "dismissed", "acted_on", "completed", "partly_completed", "lapsed")
_STATUS = {store.SUGGESTION_NOT_FOUND: Failure.NOT_FOUND, store.SUGGESTION_NOT_OPEN: Failure.CONFLICT}
_LABEL = {store.SOURCE_SYSTEM: "adjust_check_flag_system", store.SOURCE_OWN: "adjust_check_flag_user"}

Outcome = Literal["open", "dismissed", "acted_on", "completed", "partly_completed", "lapsed"]


class DismissIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    reason: Literal["expected_within_plan", "will_act_later", "not_relevant", "other"] | None = None


class OpportunityOut(ApiModel):
    id: int
    rule_id: Identifier
    trigger_id: Identifier | None
    stage: CatalogueText | None
    value: Money | None
    threshold: Money | None
    condition: CatalogueText | None
    shown_at: datetime.datetime
    outcome: Outcome
    outcome_text: CatalogueText
    detail: CatalogueText | None  # a dismiss reason or why it lapsed
    can_act: bool  # open: Dismiss and acted on are allowed
    closed_at: datetime.datetime | None = None  # D-26: when it lapsed / was dismissed / acted on; None while open
    # D-67 (ADR-326 (5)): the pop-up for this record is raised now. False only while a rule that was already true at
    # entry is inside its first 5 minutes; the record and the bell's count do not wait (ofo.adjustment.popup_quiet)
    popup_due: bool = True
    # FD2 item 4: the worker's last stored reading of THIS rule's value, in the units of ``value``, and when it stored
    # it; null/null when the worker stored none (never the record's own value shown as "now")
    now_value: Money | None = None
    now_as_of: datetime.datetime | None = None


class GroupOut(ApiModel):
    group: Identifier
    strategy_id: int
    strategy_name: CatalogueText
    shown_at: datetime.datetime
    label: CatalogueText
    summary: CatalogueText | None  # "3 adjustment conditions triggered" for a group of several (REQ-045 AC-8)
    has_open: bool  # an open record links to the compare of its strategy (REQ-162 AC-3)
    records: list[OpportunityOut]


class CountOut(ApiModel):
    outcome: Outcome
    text: CatalogueText
    count: int


class TotalsOut(ApiModel):
    conditions: int  # every record in the counters' sum
    rows: int  # every row (group) the list shows
    text: CatalogueText


class ReasonOut(ApiModel):
    id: Identifier
    text: CatalogueText


class HeldOut(ApiModel):
    """REQ-170 AC-4: a crossing the alert gate held (daily limit / quiet time). Not a record: no outcome, nothing to
    act on, no compare link."""

    id: int
    strategy_id: int
    strategy_name: CatalogueText
    rule_id: Identifier
    trigger_id: Identifier | None
    reason: Literal["daily_limit", "quiet_time"]
    text: CatalogueText
    held_at: datetime.datetime


class InboxOut(ApiModel):
    groups: list[GroupOut]
    held: list[HeldOut]
    counts: list[CountOut]
    totals: TotalsOut  # D-30: conditions and rows, each on its own unit
    empty_text: CatalogueText | None
    dismiss_reasons: list[ReasonOut]


class SuggestionOut(ApiModel):
    id: int
    outcome: Outcome
    outcome_text: CatalogueText


def shown_of(s: store.Suggestion, paper: bool) -> str:
    """ADR-330 (78)(a): a paper order is never "Completed" or "Partly completed" (REQ-112 AC-3: those are Zerodha's
    confirmed fills); it reads "Acted on - Paper - not sent to Zerodha"."""
    shown = s.shown_outcome
    return "acted_on" if paper and shown in ("completed", "partly_completed") else shown


def outcome_text(s: store.Suggestion, paper: bool, held: bool = False) -> Any:
    shown = shown_of(s, paper)
    if shown == "acted_on" and paper:  # ADR-330 (81): a held position is never worded as paper
        return render_explanation("suggestion_outcome_acted_on_held" if held else "suggestion_outcome_acted_on_paper")
    return render_explanation(f"suggestion_outcome_{shown}")


def _detail(s: store.Suggestion) -> Any:
    if s.outcome == "dismissed" and s.dismiss_reason in store.DISMISS_REASONS:
        return render_explanation(f"suggestion_dismiss_{s.dismiss_reason}")
    if s.lapse_reason is not None:
        return render_explanation(f"suggestion_lapsed_{s.lapse_reason}")
    return None


def _yes_no_name(s: store.Suggestion) -> str | None:
    """The stored label of a clock-time rule, situation rule or level watch, else a watch's catalogue label."""
    own = _stored_label(s)
    if s.unit == CLOCK_UNIT or s.trigger_id in TIME_TRIGGERS:  # a clock-time rule stores no value: its own label
        return own
    if not (is_situation_rule_id(s.rule_id) or level_watch.is_rule_id(s.rule_id)):
        return None
    return own or LEVEL_WATCH_LABEL_TEXT.get(level_watch.direction_of(s.rule_id) or "")


def _stored_label(s: store.Suggestion) -> Any:
    """The label the record stored, or None when it is only the rule's raw id (an id is no wording). The ONE place a
    record's label is read for a line, so no rule id reaches the screen as its label (D-58)."""
    return None if s.label == s.rule_id else s.label


def _own_label(s: store.Suggestion) -> Any:
    """The label for a valued record's line: the stored one, else the rule's own words (a day rule's action words, a
    level watch's catalogue label); None when the rule has no wording."""
    own = _stored_label(s)
    if own is not None:
        return own
    if is_day_rule_id(s.rule_id):
        return day_rule_words(s.rule_id)
    if level_watch.is_rule_id(s.rule_id):
        return LEVEL_WATCH_LABEL_TEXT.get(level_watch.direction_of(s.rule_id) or "")
    return None


def _valued_line(s: store.Suggestion, shown: Any, figures: Any) -> Any:
    label = _own_label(s)
    if label is None and s.trigger_id == leg_rules.base_of(s.rule_id):  # an id is no label: no wording, no line
        return None
    return condition_line(s.trigger_id, label, s.unit, format(s.value, "f"), format(shown, "f"), s.beyond, figures)


def condition_text(s: store.Suggestion) -> Any:
    """A record's condition in the catalogue's words (the inbox line; the adjustment history's Why, REQ-163 AC-1), with
    the sold leg it is about when it is about one of two expiries (ADR-360 (8))."""
    return with_leg(_condition_words(s), s.rule_id)


def _condition_words(s: store.Suggestion) -> Any:
    if s.cmp not in ("le", "ge", "lt") or s.trigger_id is None or s.value is None or s.threshold is None:
        if is_day_rule_id(s.rule_id):  # ADR-267 amendment: a day rule names itself, never an empty "What happened"
            # the rule's action words; the id as a label is no wording: the id's own sentence, never the raw id
            names = (_stored_label(s), day_rule_words(s.rule_id), DAY_RULE_GENERIC_TEXT)
            if names[1].startswith(DAY_RULE_GENERIC_TEXT):
                log.warning("day rule id with no wording: %s", s.rule_id)  # the raw id goes to the log only
            for name in names:
                if name is None:
                    continue
                try:
                    return render_explanation("adjust_condition_line_id", label=name)
                except (TypeError, ValueError):
                    continue
        elif (name := _yes_no_name(s)) is not None:  # situation rule / level watch: its own name
            try:
                return render_explanation("adjust_condition_line_id", label=name)
            except (TypeError, ValueError):
                return None
        return None
    if s.trigger_id == "T-19" and s.approach is not None and s.approach_cost is not None:  # ADR-221: as the check
        return condition_line_t19(s.label, format(s.value, "f"), format(s.threshold, "f"), s.approach,
                                  s.approach_cost, s.unpriced)
    shown = s.threshold if s.limit is None else s.limit
    found = s.target if s.trigger_id == "T-07" else None  # ADR-294 (2): the figures it was shown with
    figures = None if found is None else TargetFigures(*found)
    return _valued_line(s, shown, figures)


@dataclasses.dataclass(frozen=True)
class PopupFacts:
    """D-67: what ``popup_quiet.popup_due`` needs besides the record (``store.popup_facts``) and the clock."""

    entry: dict[int, datetime.datetime]
    seen_clear: dict[tuple[int, str], bool]
    now: datetime.datetime
    quiet: datetime.timedelta = QUIET_PERIOD  # ADR-358: the user's own quiet period after entry
    #: strategy id -> its plan's own exit rule ids (``sl.plan_exit_rule_ids``), so a mixed rule is capped too
    exits: Mapping[int, frozenset[str]] = dataclasses.field(default_factory=dict)


def _popup_due(s: store.Suggestion, facts: PopupFacts | None) -> bool:
    if facts is None or s.outcome != "open":
        return True
    exit_ = sl.is_plan_exit(s.rule_id, facts.exits.get(s.strategy_id, frozenset())) \
        or s.trigger_id in sl.PLAN_EXIT_TRIGGERS
    return popup_due(quiet=hold_period(facts.quiet, plan_exit=exit_),
                     entry_at=facts.entry.get(s.strategy_id), shown_at=s.shown_at,
                     seen_clear=facts.seen_clear.get((s.strategy_id, s.rule_id)), now=facts.now)


def _shown_reading(value: Decimal | None) -> Decimal | None:
    """The one place a stored rule reading becomes reply text (every rule): a reading with more places than a rule shows
    (``GREEK_STEP``; a Greek is summed unrounded) is rounded once, by the engine's rounding (ADR-008)."""
    if value is None or value.as_tuple().exponent >= GREEK_STEP.as_tuple().exponent:
        return value
    return round_greek_total(value)


def _record(s: store.Suggestion, paper: bool, popup: PopupFacts | None = None,
            readings: Mapping[tuple[int, str], tuple[Decimal, datetime.datetime]] | None = None,
            held: bool = False) -> dict:
    now_value, now_as_of = (readings or {}).get((s.strategy_id, s.rule_id), (None, None))
    return {"now_value": _shown_reading(now_value), "now_as_of": now_as_of, "popup_due": _popup_due(s, popup),
            "id": s.id, "rule_id": s.rule_id, "trigger_id": s.trigger_id,
            "stage": stage_name_text(s.stage), "value": s.value, "threshold": s.threshold,
            "condition": condition_text(s), "shown_at": s.shown_at, "outcome": shown_of(s, paper),
            "outcome_text": outcome_text(s, paper, held), "detail": _detail(s), "can_act": s.outcome == "open",
            "closed_at": s.closed_at}


def held_body(rows: list[store.HeldInboxRow]) -> list[dict]:
    """The held crossings in the catalogue's words (held_reasons.HELD_TEXT_IDS), newest first."""
    return [{"id": h.id, "strategy_id": h.strategy_id, "strategy_name": shown_name(h.strategy_name),
             "rule_id": h.rule_id, "trigger_id": h.trigger_id, "reason": h.reason,
             "text": render_explanation(HELD_TEXT_IDS[h.reason]), "held_at": h.held_at} for h in rows]


def inbox_body(rows: list[store.InboxRow], held: list[store.HeldInboxRow] | None = None,
               popup: PopupFacts | None = None,
               readings: Mapping[tuple[int, str], tuple[Decimal, datetime.datetime]] | None = None,
               held_ids: Collection[int] = ()) -> dict:
    groups: dict[str, dict] = {}
    for row in rows:  # newest first; a group's first row seen is its newest record
        s = row.suggestion
        key = f"{s.strategy_id}-{s.group or s.id}"
        g = groups.get(key)
        if g is None:
            label = _LABEL.get(s.source or "", _LABEL[store.SOURCE_SYSTEM])
            g = groups[key] = {"group": key, "strategy_id": s.strategy_id,
                               "strategy_name": shown_name(row.strategy_name), "shown_at": s.shown_at,
                               "label": render_explanation(label), "records": []}
        g["records"].append(_record(s, row.paper, popup, readings, s.strategy_id in held_ids))
    for g in groups.values():
        g["records"].sort(key=lambda r: (r["rule_id"], r["id"]))
        n = len(g["records"])
        g["summary"] = render_explanation("suggestion_group_count", count=n) if n > 1 else None
        g["has_open"] = any(r["can_act"] for r in g["records"])
    counted = {o: sum(1 for r in rows if shown_of(r.suggestion, r.paper) == o) for o in OUTCOMES}
    return {"groups": list(groups.values()), "held": held_body(held or []),
            "counts": [{"outcome": o, "text": render_explanation(f"suggestion_outcome_{o}"), "count": counted[o]}
                       for o in OUTCOMES],
            "totals": {"conditions": len(rows), "rows": len(groups),
                       "text": render_explanation("suggestion_counts_units", conditions=len(rows), rows=len(groups))},
            "empty_text": None if rows else render_explanation("suggestion_inbox_empty"),
            "dismiss_reasons": [{"id": r, "text": render_explanation(f"suggestion_dismiss_{r}")}
                                for r in store.DISMISS_REASONS]}


def open_counts(rows: list[store.InboxRow]) -> dict[int, int]:
    """GC-MU A3 (ADR-230 (2)): open records per strategy, by the inbox's own definition (outcome "open", as
    `can_act` and the "open" count above); a strategy with none is absent. One definition, read from `store.inbox`."""
    counts: dict[int, int] = {}
    for row in rows:
        if row.suggestion.outcome == "open":
            counts[row.suggestion.strategy_id] = counts.get(row.suggestion.strategy_id, 0) + 1
    return counts


def open_mark(count: int) -> Any:
    """The card's words for `count` open records, or None for none (no mark at 0)."""
    if count < 1:
        return None
    if count == 1:
        return render_explanation("suggestion_open_count_one")
    return render_explanation("suggestion_open_count", count=count)


def _id(suggestion_id: int) -> int:
    if not 1 <= suggestion_id <= ID_MAX:
        raise StrategyStoreError(store.SUGGESTION_NOT_FOUND, f"suggestion {suggestion_id}")
    return suggestion_id


async def _close(db: Any, work: Any) -> SuggestionOut:
    """One store call: commit on success; a refusal rolls back (nothing written) and answers its catalogue text."""
    try:
        s = await work()
        await db.commit()
    except StrategyStoreError as exc:
        await db.rollback()
        if exc.code not in _STATUS:
            raise
        raise StrategyRefused(exc.code, _STATUS[exc.code], message=render(exc.code)) from None
    except Exception:
        await db.rollback()
        raise
    return SuggestionOut.model_validate({"id": s.id, "outcome": s.outcome, "outcome_text": outcome_text(s, False)})


async def read_rule_values(now: datetime.datetime) -> dict:
    """The seam a test replaces: the worker's stored readings (Redis). No bus (in-process feed) = no worker = none."""
    if feed_mode.feed_mode() != feed_mode.BUS:
        return {}
    client = feed_bus.new_client(feed_mode.redis_url())
    try:
        return await rule_readings.read(client, now)
    finally:
        await client.aclose()


async def get_rule_reader() -> Any:
    return read_rule_values


async def _plan_exits(db: Any, user_ref: str, strategy_ids: Collection[int]) -> dict[int, frozenset[str]] | None:
    """Each strategy's plan exit rule ids; None when a plan cannot be read (then nothing waits longer than before)."""
    try:
        async with db.begin_nested():
            plans = {i: await store.plan_for(db, user_ref, i) for i in strategy_ids}
    except Exception:  # noqa: BLE001 - the list is still answered
        log.warning("adjustment opportunities: a plan could not be read", exc_info=True)
        return None
    return {i: sl.plan_exit_rule_ids(p.body) for i, p in plans.items() if p is not None}


@router.get("/api/adjustment-opportunities", response_model=InboxOut)
async def adjustment_opportunities(db: Annotated[Any, Depends(get_db)],
                                   user_ref: Annotated[str, Depends(current_user_ref)],
                                   now: Annotated[AnswerClock, Depends(get_answer_clock)],
                                   reader: Annotated[Any, Depends(get_rule_reader)]) -> InboxOut:
    rows = await store.inbox(db, user_ref)
    entry, clear = await store.popup_facts(db, user_ref, {r.suggestion.strategy_id for r in rows})
    own = None
    if rows:
        found = await preferences_store.value_or_default(db, user_ref, popup_quiet.SETTING)
        own = {popup_quiet.SETTING: found}
    quiet, exits = quiet_period(own), {}
    if quiet > QUIET_PERIOD:  # only then can a plan exit's cap matter
        exits = await _plan_exits(db, user_ref, {r.suggestion.strategy_id for r in rows})
        if exits is None:
            quiet, exits = QUIET_PERIOD, {}
    popup = PopupFacts(entry, clear, now(), quiet, exits)
    held_ids = set(await held_entry_store.read_many(db, sorted({r.suggestion.strategy_id for r in rows})))  # (81)
    return InboxOut.model_validate(inbox_body(rows, await store.held_inbox(db, user_ref), popup,
                                              await reader(now()), held_ids=held_ids))


@router.post("/api/adjustment-opportunities/{suggestion_id}/dismiss", response_model=SuggestionOut)
async def dismiss_opportunity(suggestion_id: int, body: DismissIn, db: Annotated[Any, Depends(get_db)],
                              user_ref: Annotated[str, Depends(current_user_ref)]) -> SuggestionOut:
    return await _close(db, lambda: aa.dismiss(db, user_ref, _id(suggestion_id), body.reason))


@router.post("/api/adjustment-opportunities/{suggestion_id}/acted-on", response_model=SuggestionOut)
async def acted_on_opportunity(suggestion_id: int, db: Annotated[Any, Depends(get_db)],
                               user_ref: Annotated[str, Depends(current_user_ref)]) -> SuggestionOut:
    return await _close(db, lambda: aa.act_on(db, user_ref, _id(suggestion_id)))
