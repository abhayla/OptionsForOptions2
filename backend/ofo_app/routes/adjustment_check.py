"""GET /api/strategies/{id}/adjustment-check (GC-ADJ2 step 1C; REQ-158 AC-5, REQ-159 AC-2, REQ-160 AC-3, REQ-045 AC-1,
F-71; REQ-165 AC-6): the tracked strategy's playbook check, with its time. Which check is shown depends on the feed mode
(``checks_itself``), never on whether a result happens to exist.

BUS: the background worker's latest stored check (``ofo_app.check_results``). The GET never evaluates and reads no
price, spot or margin; ``worker_check`` is that answer, also what Plan watch (``routes.plan_watch``) builds its plan
lines from. IN-PROCESS (FEED_MODE unset): no worker runs, so the GET makes the check itself (``run_check``,
also the plan watch's) and ``monitoring`` says nothing is watching (``as_in_process``).

Answer states, both modes: strategy not found / another user's -> the approaches route's not-found answer; legs
unreadable (TrackedUnreadable) -> its refusal; no plan -> playbook source ``none``; the user's pause in force ->
``paused``; in EVERY state an open alert record is shown with its time (ADR-309); the records' store unreadable -> a
refusal (503), never an empty list. Bus only: the worker down or late, its state unreadable or no bus
(``monitoring_state``) -> ``monitoring`` (the paused sentence) and NOTHING of any stored result; the worker alive with a
result worked out from these same inputs -> that result, ``as_of`` its own time (with ``monitoring`` beside it when the
worker says it is not watching now: the market closed, a price not live); the worker alive with no such result (just
saved, just restarted) -> ``not_checked_text`` and no values. In-process only: never ``not_checked_text``; prices not
live -> the check's own not-checked rows. ADR-237 (6): this route writes NOTHING. Suggest-only (ADR-003): nothing here
places an order. Wording: a system playbook's flag is "Adjustment opportunity detected", the user's own playbook or
plan's "Your rule was triggered" (REQ-045 AC-1, Q252); a rule true at entry is "Already true when tracking started"
(F-71).
"""
from __future__ import annotations

import dataclasses
import datetime
import logging
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from ofo.adjustment import leg_rules
from ofo.adjustment import playbook_eval as pe
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.playbook_types import SHOWN_NAMES
from ofo.charges import ChargeRates
from ofo.checks import pnl_amount as rupee
from ofo.checks.time_of_day import resolve_on, time_exit_parts
from ofo.errors import render
from ofo.errors.explanations import QUIET_RULE_TEXT, quiet_template_id, render_explanation
from ofo.money import PAISE
from ofo.timeutil import IST
from sqlalchemy.exc import SQLAlchemyError

from ofo_app import adjustment_check as check
from ofo_app import (
    check_results,
    feed_bus,
    feed_mode,
    monitoring_state,
    playbook_store,
    price_budget,
    scenario_mode,
    settings_store,
    side_closed,
    step_timing,
    strategy_level_watch_store,
)
from ofo_app.api_models import ApiModel, CatalogueText, Identifier, Money
from ofo_app.db import get_db
from ofo_app.errors import ClosedRoute, Failure
from ofo_app.outcome_margin import PlannedOrderIn
from ofo_app.routes.adjustment import (
    ApproachMargin,
    MarketReader,
    RestSpotReader,
    TrackedReader,
    get_approach_margin,
    get_market_reader,
    get_rest_spot_reader,
    get_tracked_reader,
    margin_block,
    release_connection,
)
from ofo_app.routes.adjustment_opportunities import condition_text
from ofo_app.routes.adjustment_preferences import UserPreferences, UserValuesIn
from ofo_app.routes.broker import current_user_ref
from ofo_app.routes.monitoring_status import MonitoringOut, compose, get_reader, reader_now
from ofo_app.routes.outcome import (
    MarketContext,
    get_market_context,
    index_spot_of,
    load_charge_rates,
)
from ofo_app.strategy_refused import StrategyRefused

log = logging.getLogger(__name__)
router = APIRouter(route_class=ClosedRoute)
_NOT_AVAILABLE = "user_input_request_not_available"


class CheckPlaybookOut(ApiModel):
    source: Literal["plan", "active", "system", "none"]
    id: int | None
    status: Literal["approved", "draft"] | None
    draft: bool


class CheckStageOut(ApiModel):
    name: CatalogueText | None  # the stage name as the user typed it (spaces allowed)
    index: int | None


class CheckResultOut(ApiModel):
    kind: Literal["flag", "not_checked", "already_true"]
    rule_id: Identifier
    trigger_id: Identifier
    cmp: Literal["le", "ge", "lt"] | None
    value: Money | None  # None for a clock trigger (T-10b) and for a not-checked rule
    threshold: Money | None
    reason: CatalogueText | None
    wording: CatalogueText | None
    condition: CatalogueText | None = None  # the condition in words, from the body's label and unit
    #: GC-ICFIX u142: a fired stop's loss now and stop line in rupees and percent, and the time it fired
    #: (all server text)
    stop_text: CatalogueText | None = None
    fired_at: datetime.datetime | None = None  # issue 12: when its open record was shown
    #: ADR-309: the rule's value at this check and that check's time text; `value` of a held fired rule is the value
    #: that fired it
    live_value: Money | None = None
    live_as_of_text: CatalogueText | None = None
    suggestion_id: int | None = None  # a flag's open REQ-112 record (Dismiss / acted on name it)
    note: CatalogueText | None = None  # ADR-217: "You dismissed this" on a flag whose dismissed record still holds


class CheckLimitOut(ApiModel):
    """ADR-304: the limit a rule acts on for this trade now, the evaluator's own number (``playbook_eval.limits_now``)."""  # noqa: E501

    rule_id: Identifier
    trigger_id: Identifier
    threshold: Money | None  # the % now (the credit line: the multiple); None = nothing to compare
    amount: Money | None  # a stop's rupee loss, where there is one
    later: list[Money]  # the later stages' values
    tightened_by: Money | None  # the expiry-day tightening X % when it is applied now
    state: Literal["checked", "not_checked", "already_true"]
    reason: CatalogueText | None  # the evaluator's reason text when not checked
    text: CatalogueText | None  # the one sentence the card prints for this limit; None -> the card says could-not-load
    # ADR-296: "already_true" only: the adjustment number it has been true since (None = the entry)
    after: int | None = None
    # why a not-checked row is not (e.g. target_unset: the trade's Target was emptied)
    reason_code: Identifier | None = None


class CheckWatchedOut(ApiModel):
    """Item 88 (ADR-350 (2), proposed): a rule this check looked at that did not trigger, in words."""

    rule_id: Identifier
    trigger_id: Identifier
    needs_all: bool  # an all_of rule of several conditions: one may be met while the rule is not
    conditions: list[CatalogueText]


class CheckPauseOut(ApiModel):
    until: Identifier  # HHMM IST, e.g. 1030 (an Identifier has no ':')
    text: CatalogueText


class AdjustmentCheckOut(ApiModel):
    strategy_id: int
    #: GC-ICFIX u141: the time the shown check was evaluated, and its display text ("As of 10:42:17 AM IST"); None =
    #: no check is shown (REQ-165 AC-6: paused, not checked yet, no plan)
    as_of: datetime.datetime | None = None
    as_of_text: CatalogueText | None = None
    strategy_type: Identifier | None
    type_name: CatalogueText | None
    playbook: CheckPlaybookOut
    stage: CheckStageOut
    withheld: CatalogueText | None
    results: list[CheckResultOut]
    # ADR-304: the limits the target / stop rules act on now (empty: no playbook / paused)
    limits: list[CheckLimitOut] = []  # noqa: RUF012
    #: A-38 (GC-IC1 4a): the user's pause in force at the check's own time -> {until, text} and no evaluation (the
    #: worker skips it too); none, cleared or expired -> None
    paused: CheckPauseOut | None = None
    #: item 88: the checked rules that did not trigger, from the same evaluation as ``results``
    watched: list[CheckWatchedOut] = []  # noqa: RUF012
    #: REQ-165 AC-6 / REQ-115 AC-6: the worker is not watching this trade now -> its paused badge and reason
    monitoring: MonitoringOut | None = None
    not_checked_text: CatalogueText | None = None  # the worker is alive and has no check of the strategy as it is now


def reply_of(reply: Mapping) -> AdjustmentCheckOut:
    """The one way a reply is built: a figure of a check is never sent without the check's time (GC-ICFIX u141)."""
    out = AdjustmentCheckOut.model_validate(reply)
    evaluated = out.limits or out.withheld is not None or out.stage.index is not None \
        or any(x.live_value is not None for x in out.results)
    if (out.as_of is None) != (out.as_of_text is None) or (evaluated and out.as_of is None):
        raise ValueError("an evaluated reply carries its time in both forms")
    return out


async def pause_in_force(db: Any, user_ref: str, strategy_id: int, now: datetime.datetime) -> dict | None:
    """The check's pause block at ``now`` (the market reader's clock, the check's own time); None when not paused."""
    from ofo.adjustment import monitor_pause  # noqa: PLC0415 - A-38

    from ofo_app import strategy_pause_store  # noqa: PLC0415 - A-38
    until = await strategy_pause_store.pause_of(db, user_ref, strategy_id)
    if until is None or not monitor_pause.in_force(until, now):
        return None
    end = until.astimezone(IST).time().replace(second=0, microsecond=0)
    return {"until": f"{end:%H%M}", "text": render_explanation("monitor_pause_shown", time=end)}


#: the shown scale of a check value and threshold (the scenario fixtures' "0.3416" / "0.5000"); the evaluator keeps
#: the exact values, only the answer is rounded (half-up, GC-ADJ2 step 5 item 1)
SHOWN_PLACES = Decimal("0.0001")


def _num(v: Decimal | str | None) -> Decimal | None:
    if not isinstance(v, Decimal):  # a clock value or UNLIMITED is not a number
        return None
    return v.quantize(SHOWN_PLACES, rounding=ROUND_HALF_UP)


def _condition(r: pe.Flag | pe.AlreadyTrue, body: Mapping | None,
               cheapest: tuple[str, Decimal, int] | None = None, target: check.TargetFigures | None = None) -> Any:
    """The condition in words from the evaluated body's own label and unit; None without a comparison. T-19 also names
    the cheapest offered approach and its cost (``cheapest``, ADR-221)."""
    if r.cmp is None:
        return None
    if (passed := check.passed_time_exit_line(body, r)) is not None:  # ADR-351: before the record's "reached"
        return passed
    if isinstance(r, HeldFlag):  # ADR-309: the record's own figures, never the live ones beside them
        target = None if r.target is None else check.TargetFigures(*r.target)
        body, cheapest = None, None  # no live label, unit or T-19 approach, even when the record has no sentence
        if r.record is not None and (own := condition_text(r.record)) is not None:
            return own
    value, threshold = _num(r.value), _num(r.threshold)
    label, unit = check.trigger_words(body, r.trigger_id)
    shown = str(r.value) if value is None else str(value)
    limit = str(r.threshold) if threshold is None else str(threshold)
    if r.trigger_id == "T-19" and cheapest is not None:
        return check.with_leg(check.condition_line_t19(label, shown, limit, *cheapest), r.rule_id)
    side = next((h.side for h in getattr(r, "members", ()) if h.trigger_id == r.trigger_id), None)  # D-58: tested side
    line = check.condition_line(r.trigger_id, label, unit, shown, limit, r.beyond, target, side)
    return check.with_leg(line, r.rule_id)


def _named(r: pe.NotChecked, body: Mapping | None) -> Any:
    """Item 90: the not-checked rule's name for the screen, so no list ever falls back to its raw id. The watched
    lines' neutral words (ADR-350 (2)), never a fired or instruction sentence."""
    try:
        label = check.neutral_rule_words(body, r.rule_id, r.trigger_id)
        line = render_explanation("adjust_condition_line_id", label=label)
    except (TypeError, ValueError):  # a label the slot refuses: the id's own words
        line = render_explanation("adjust_condition_line_id", label=check.rule_id_words(r.trigger_id))
    return check.with_leg(line, r.rule_id)


def result_out(r: pe.Result, flag_wording: Any, opened: dict[str, int] | None = None, *,  # noqa: PLR0913
               dismissed: frozenset[str] = frozenset(), body: Mapping | None = None,
               cheapest: tuple[str, Decimal, int] | None = None, target: check.TargetFigures | None = None) -> dict:
    # dismissed and body are keyword-only: a positional body once landed in dismissed (TypeError on a None body)
    if isinstance(r, pe.Flag):
        return {"kind": "flag", "rule_id": r.rule_id, "trigger_id": r.trigger_id, "cmp": r.cmp, "value": _num(r.value),
                "threshold": _num(r.threshold), "reason": None, "wording": flag_wording,
                "condition": _condition(r, body, cheapest, target), "suggestion_id": (opened or {}).get(r.rule_id),
                "note": render_explanation("suggestion_outcome_dismissed") if r.rule_id in dismissed else None}
    if isinstance(r, pe.AlreadyTrue):
        return {"kind": "already_true", "rule_id": r.rule_id, "trigger_id": r.trigger_id, "cmp": r.cmp,
                "value": _num(r.value), "threshold": _num(r.threshold), "reason": None,
                "wording": render("adjust_trigger_already_true_after", n=r.after) if r.after else render(r.code),
                "condition": _condition(r, body, cheapest, target)}
    return {"kind": "not_checked", "rule_id": r.rule_id, "trigger_id": r.trigger_id, "cmp": None, "value": None,
            "threshold": None, "reason": render(r.code, **dict(r.slots)), "wording": None,
            "condition": _named(r, body)}


def _met(value: Decimal | str, cmp: str, limit: Decimal | str) -> bool:
    return value <= limit if cmp == "le" else value >= limit if cmp == "ge" else value < limit  # type: ignore[operator]


def _as_shown(hit: pe.Hit, body: Mapping | None) -> pe.Hit:
    """ADR-330 (5)(a): inside a mixed rule T-06 is answered from the plan's rupee loss stop, so it reads as that
    line."""
    if hit.trigger_id == sl.TRIGGER_MAX_LOSS and body is not None and sl.rupee_loss_is_the_stop(body):
        return replace(hit, trigger_id=sl.RUPEE_LOSS_RULE)
    return hit


_Figures = dict[tuple[Decimal, Decimal], tuple[Decimal, dict[tuple[str, Decimal, bool], Decimal]] | None]


def _numbers(rule_id: str, hit: pe.Hit) -> tuple[Decimal, Decimal, Decimal] | None:
    """(value, limit, shown scale) of a numeric watched hit; None for a clock or an unlimited figure."""
    value, limit = hit.value, hit.threshold
    if not (isinstance(value, Decimal) and isinstance(limit, Decimal)):
        return None
    kind = QUIET_RULE_TEXT.get(check.quiet_key(hit.trigger_id), ("", ""))[1]
    if sl.RUPEE_LOSS_RULE in (rule_id, hit.trigger_id) or rule_id == sl.CREDIT_RULE:
        value = max(value, Decimal("0.00"))  # a profit is no loss (the credit stop's own max(-pnl, 0))
    return value, limit, PAISE if kind == "rupees" else SHOWN_PLACES


def _figures(rules: list[tuple[pe.RuleValue, tuple[pe.Hit, ...]]]) -> _Figures:
    """One shown form per compared figure, over every watched line that compares it, so it reads the same wherever it
    shows and never as met."""
    wanted: dict[tuple[Decimal, Decimal], list[tuple[str, Decimal, bool]]] = {}
    for v, hits in rules:
        for h in hits:
            if (n := _numbers(v.rule_id, h)) is not None:
                wanted.setdefault((n[0], n[2]), []).append((h.cmp, n[1], h.fired))
    out: _Figures = {}
    for (value, places), uses in wanted.items():
        got = check.shown_quiet(value, places, uses)
        out[(value, places)] = None if got is None else (got[0], dict(zip(uses, got[1], strict=True)))
    return out


def _quiet_member(  # noqa: PLR0911, PLR0913 - one answer per figure kind
        rule_id: str, hit: pe.Hit, body: Mapping | None, cheapest: tuple[str, Decimal, int] | None,
                expiry: datetime.date | None, figures: _Figures) -> Any:
    """One compared member's figures in its own neutral words (``QUIET_RULE_TEXT``), never the fired sentence."""
    key = check.quiet_key(hit.trigger_id)
    words = QUIET_RULE_TEXT.get(key)
    if words is None:
        return None
    try:
        if words[1] == "time":
            parts = time_exit_parts(((body or {}).get("guards") or {}).get("time_exit"))
            day = expiry if parts is None else resolve_on(parts[1], expiry)
            variant = "stage" if parts is None else "plan"
            return None if day is None else render_explanation(
                quiet_template_id(key, variant), value=hit.value, limit=hit.threshold, day=day)
        n = _numbers(rule_id, hit)
        figure = None if n is None else figures[(n[0], n[2])]
        if n is None or figure is None:
            return None
        value, limit = figure[0], figure[1][(hit.cmp, n[1], hit.fired)]
        if hit.beyond is not None and hit.beyond[0] in ("CE", "PE"):  # no distance is left to state
            return render_explanation(
                quiet_template_id(key, f"{hit.cmp}_beyond_{hit.beyond[0].lower()}"), strike=hit.beyond[1],
                points=hit.beyond[2], limit=str(limit))
        if words[1] == "count":
            return render_explanation(quiet_template_id(key, hit.cmp), value=int(value), limit=int(limit))
        if words[1] == "rupees":
            return render_explanation(quiet_template_id(key, hit.cmp), value=value, limit=limit)
        slots: dict[str, Any] = {"value": str(value), "limit": str(limit)}
        if key != "T-19" or cheapest is None:
            return render_explanation(quiet_template_id(key, hit.cmp), **slots)
        if cheapest[2] > 0:
            return render_explanation(quiet_template_id(key, f"{hit.cmp}_unpriced"), **slots, cost=cheapest[1],
                                      count=cheapest[2])
        return render_explanation(quiet_template_id(key, f"{hit.cmp}_cost"), **slots, cost=cheapest[1])
    except (TypeError, ValueError, ArithmeticError):  # a figure a slot refuses: not listed, never a 500
        return None


def _quiet_line(  # noqa: PLR0913 - passed on to _quiet_member
        rule_id: str, hit: pe.Hit, body: Mapping | None, cheapest: tuple[str, Decimal, int] | None,
        expiry: datetime.date | None, figures: _Figures) -> Any:
    """The member's quiet line, with what its hit says beside the figures (ADR-268 (1) delta taken as 1, D-58 the side
    of the nearest sold strike). None = no quiet wording for this trigger type, or a figure or note that cannot be
    stated: the rule is not listed (fail closed)."""
    line = _quiet_member(rule_id, hit, body, cheapest, expiry, figures)
    if line is None:
        return None
    try:
        if hit.beyond is not None and hit.beyond[0] == pe.DELTA_TAKEN:
            return render_explanation("adjust_condition_line_delta_taken", line=line)
        if hit.beyond is None and hit.side in ("CE", "PE"):
            return render_explanation("adjust_quiet_side_put" if hit.side == "PE" else "adjust_quiet_side_call",
                                      line=line)
    except (TypeError, ValueError):  # a line the slot refuses: not listed, never a line that says less
        return None
    return line


def watched_out(ev: pe.Evaluation, results: Any, body: Mapping | None,
                cheapest: tuple[str, Decimal, int] | None, expiry: datetime.date | None = None) -> list[dict]:
    """Item 88: the rules this evaluation read as clear, from its own values (ADR-008: nothing is worked out again).
    Left out: a rule shown as anything but not-checked (a fired record held over a clear check), a rule with ANY
    member whose figures read as met although it did not fire (a time exit dated later: the figures cannot say why),
    alone or beside others, so no listed rule reads as triggered, and a rule with a member that has no quiet line."""
    shown = {r.rule_id for r in results if not isinstance(r, pe.NotChecked)}
    all_of = {r["id"] for r in (body or {}).get("rules", []) if len(r.get("all_of") or ()) > 1}
    rules = []
    for v in ev.values:
        if v.fired or v.rule_id not in ev.clear or v.rule_id in shown:
            continue
        hits = v.hits or (pe.Hit(v.trigger_id, v.value, v.threshold, v.cmp, v.fired, v.beyond),)
        if any(not h.fired and _met(h.value, h.cmp, h.threshold) for h in hits):
            continue
        rules.append((v, tuple(_as_shown(h, body) for h in hits)))
    figures = _figures(rules)
    out = []
    for v, hits in rules:
        lines = [_quiet_line(v.rule_id, h, body, cheapest, expiry, figures) for h in hits]
        if all(x is not None for x in lines):
            out.append({"rule_id": v.rule_id, "trigger_id": v.trigger_id,
                        "needs_all": leg_rules.named_in(v.rule_id, all_of) is not None,
                        "conditions": [check.with_leg(x, v.rule_id) for x in lines]})
    return out


def limit_text(x: pe.LimitNow, reason: Any, percent_stop_checked: bool, target_unset: bool = False,  # noqa: C901 - one sentence per answer state
               max_profit_at_zero: bool = False) -> Any:
    """ADR-304 (3): the one sentence for a limit row, from the evaluator's own numbers
    (the card prints it, derives nothing).
    A rule that is not checked says why and shows NO number, even when the row still carries one; a row the card cannot
    state (an unknown state, a checked row with nothing to compare) -> None."""
    if x.state not in ("checked", "not_checked", "already_true"):
        return None
    target, credit = x.trigger_id == "T-07" or x.rule_id == sl.RUPEE_PROFIT_RULE, x.rule_id == sl.CREDIT_RULE
    if x.state == "not_checked":
        # ADR-305: the Target was emptied for this trade; not "switched off in the rule set"
        if target and target_unset:
            return render_explanation("limit_target_none")
        return None if reason is None else render_explanation("limit_target_off" if target else "limit_stop_off", reason=reason)  # noqa: E501
    if not isinstance(x.threshold, Decimal):
        return None
    pct = x.threshold.normalize()
    money = isinstance(x.amount, Decimal)
    if x.rule_id in sl.RUPEE_RULES:  # ADR-330 (5): the typed rupee level itself, whole trade, before charges
        line = render_explanation("limit_target_rupees" if target else "limit_stop_rupees", amount=x.threshold)
    elif target:  # #692: say when the max profit under the % is only the value with the index at 0
        line = render_explanation("limit_target_at_zero" if max_profit_at_zero else "limit_target", pct=pct)
    elif credit:
        line = render_explanation("limit_stop_credit", multiple=pct, amount=x.amount) if money else \
            render_explanation("limit_stop_credit_plain", multiple=pct)
    else:
        line = render_explanation("limit_stop_loss", pct=pct, amount=x.amount) if money else \
            render_explanation("limit_stop_loss_plain", pct=pct)
    if not credit and x.later and isinstance(x.later[-1], Decimal) and x.later[-1] != x.threshold:
        line = render_explanation("limit_later", line=line, pct=x.later[-1].normalize())
    if isinstance(x.tightened_by, Decimal):
        line = render_explanation("limit_tightened", line=line, pct=x.tightened_by.normalize())
    if x.state == "already_true":
        line = (render_explanation("limit_already_true_after", line=line, n=x.after) if x.after > 0
                else render_explanation("limit_already_true", line=line))
    if credit and percent_stop_checked:  # two stops race: the first to be reached acts (ADR-247)
        line = render_explanation("plan_stop_words_first", words=line)
    return line


def target_is_unset(source: str, guards: object) -> bool:
    """ADR-305: the plan's Target was emptied for this trade (the percent guard is ""), AND no readable rupee target
    stands in for it (ADR-330 (5): a rupee target save sets the percent guard to "" on purpose)."""
    if source != "plan" or not isinstance(guards, Mapping) or guards.get("profit_target_pct_of_max_profit") != "":
        return False
    raw = guards.get(sl.RUPEE_PROFIT_KEY)
    try:
        return not (isinstance(raw, str) and rupee.level_of(raw) is not None)
    except ValueError:
        return True


def limits_out(limits: tuple[pe.LimitNow, ...], target_unset: bool = False,
               max_profit_at_zero: bool = False) -> list[dict]:
    """The limits now as the reply states them: numbers in the reply's shown scale, the reason as its catalogue text."""
    race = any(x.trigger_id in (sl.TRIGGER_MAX_LOSS, sl.RUPEE_LOSS_RULE) and x.state != "not_checked" for x in limits)
    out = []
    for x in limits:
        reason = None if x.reason is None else render(x.reason, **dict(x.slots))
        out.append({"rule_id": x.rule_id, "trigger_id": x.trigger_id, "threshold": _num(x.threshold), "amount": _num(x.amount),  # noqa: E501
                    "later": [_num(v) for v in x.later], "tightened_by": _num(x.tightened_by), "state": x.state,
                    "reason": reason, "text": limit_text(x, reason, race, target_unset, max_profit_at_zero),
                    "after": x.after if x.state == "already_true" and x.after > 0 else None,
                    "reason_code": ("target_unset"
                                    if target_unset and x.trigger_id == "T-07" and x.state == "not_checked" else None)})
    return out


def _held_stop_line(r: pe.Flag, credit: bool) -> Any:
    """ADR-309: a stop kept fired from its record: the record's loss and line only; None if not numbers."""
    if not all(isinstance(v, Decimal) for v in (r.value, r.threshold)):
        return None
    if credit:
        return render_explanation("stop_held_credit", loss=_num(r.value), stop=_num(r.threshold))
    return render_explanation("stop_held_loss", loss_pct=_num(r.value).normalize(),
                              stop_pct=_num(r.threshold).normalize())


def _reached(line: Any, at: datetime.datetime, today: datetime.date | None) -> Any:
    """The stop sentence with when it was reached: the time, and the date too when that was not today (IST, the server's
    day; ``today`` None = the time only)."""
    day = at.astimezone(IST).date()
    if today is None or day == today:
        return render_explanation("stop_fired_at", line=line, time=at)
    return render_explanation("stop_fired_on", line=line, date=day, time=at)


def stop_text(
    r: pe.Result, limits: tuple[pe.LimitNow, ...], pnl: Any, fired_at: Mapping[str, datetime.datetime],
    today: datetime.date | None = None,
) -> Any:
    """GC-ICFIX u142: a fired stop's warning detail, all from the evaluator's numbers: the loss now and the stop line in
    rupees and percent (the credit stop: rupees and the multiple), and when its record opened.
    Any figure missing -> None."""
    if not isinstance(r, pe.Flag):
        return None
    credit = r.rule_id == sl.CREDIT_RULE
    if not credit and r.trigger_id != sl.TRIGGER_MAX_LOSS:
        return None
    at = fired_at.get(r.rule_id)
    if isinstance(r, HeldFlag):  # ADR-309: the record's own figures, never the loss now beside them
        line = _held_stop_line(r, credit)
        return line if line is None or at is None else _reached(line, at, today)
    lim = next((x for x in limits if x.rule_id == r.rule_id and (credit or x.trigger_id == sl.TRIGGER_MAX_LOSS)), None)
    if lim is None or not all(isinstance(v, Decimal) for v in (lim.amount, lim.threshold, pnl, r.value, r.threshold)):
        return None
    loss = max(-pnl, Decimal(0)).quantize(PAISE, rounding=ROUND_HALF_UP)
    try:
        if credit:
            line = render_explanation(
                "stop_fired_credit", loss=loss, stop=lim.amount, multiple=lim.threshold.normalize())
        else:
            line = render_explanation("stop_fired_loss", loss=loss, loss_pct=_num(r.value).normalize(), stop=lim.amount,
                                      stop_pct=_num(r.threshold).normalize())
        return line if at is None else _reached(line, at, today)
    except (TypeError, ValueError):
        return None


def t19_record(trigger_id: str, cheapest: tuple[str, Decimal, int] | None) -> dict:
    """ADR-221: a T-19 record keeps the approach, cost and unpriced count it was shown with (the list draws them)."""
    if trigger_id != "T-19" or cheapest is None:
        return {}
    return {"approach": cheapest[0], "approach_cost": cheapest[1], "unpriced": cheapest[2]}


def target_record(trigger_id: str, state: pe.StrategyState | None) -> dict:
    """ADR-294 (2): a T-07 record keeps the two figures it was shown with (exact text; the record's own timeline entry,
    no new column), so the inbox and the history draw the same sentence as the check screen. Others: nothing."""
    figures = check.target_of(state) if trigger_id == "T-07" else None
    if figures is None:
        return {}
    return {"target": {"before": format(figures.before, "f"),
                       "after": None if figures.after is None else format(figures.after, "f"),
                       "reason": figures.reason}}


def cheapest(state: pe.StrategyState) -> tuple[str, Decimal, int] | None:
    """The T-19 approach, cost and unpriced count the check used (ADR-221); None when it had none."""
    if state.adjustment_approach is None or state.adjustment_cost is None:
        return None
    return state.adjustment_approach, state.adjustment_cost, state.adjustment_unpriced


async def stored_records(db: Any, user_ref: str, strategy_id: int,
                         ev: pe.Evaluation,
                         ) -> tuple[dict[str, int], frozenset[str], dict[str, datetime.datetime], list[pe.Result]]:
    """ADR-237 (6): the screen READS the records; only the background worker opens and lapses them, through the one
    gate (``ofo.adjustment.alert_gate``, stored by ``background.DbGateStore``). Returns (rule id -> id of its open
    record, for each flagged rule that has one; the flagged rules whose latest record is dismissed and none is open,
    for the ADR-217 "You dismissed this" note). Writes nothing. A store read that fails raises
    ``StrategyRefused`` (never an empty answer that would read as "nothing is open")."""
    try:
        open_recs = await playbook_store.open_suggestions(db, user_ref, strategy_id)
        open_now = {rec.rule_id: rec.id for rec in open_recs}
        held = await playbook_store.dismissed_holding(db, user_ref, strategy_id)
    except SQLAlchemyError as exc:
        log.warning("adjustment check: records of strategy %s unreadable: %s", strategy_id, type(exc).__name__)
        raise StrategyRefused(_NOT_AVAILABLE, Failure.UPSTREAM_BUSY) from None
    results = shown_results(ev, open_recs)
    flagged = {r.rule_id for r in results if isinstance(r, pe.Flag)}
    opened = {rid: sid for rid, sid in open_now.items() if rid in flagged}
    fired = {rec.rule_id: rec.shown_at for rec in open_recs if rec.rule_id in opened}
    return opened, frozenset(rid for rid in held if rid in flagged and rid not in opened), fired, results


@dataclass(frozen=True)
class HeldFlag(pe.Flag):
    """ADR-309: a rule shown fired from its open record while the check reads it clear; the figures are the record's.
    ``target`` = the T-07 record's own (before, after, reason) shown when it fired; None when none was stored."""

    target: tuple[Decimal, Decimal | None, str | None] | None = None
    #: #709 item 7: the stored record itself; its sentence is ``condition_text(record)``, so the label, unit, beyond
    #: and T-19 approach are the record's, never the live playbook's or the live check's
    record: Any = None


def live_fields(rule_id: str, live: Mapping[str, Decimal], fired_at: Mapping[str, datetime.datetime],
                as_of_text: Any) -> dict:
    """The per-rule fields beside the evaluator's answer: when its record opened, and the value now WITH the check's own
    time (ADR-309)."""
    value = live.get(rule_id)
    return {"fired_at": fired_at.get(rule_id), "live_value": value,
            "live_as_of_text": None if value is None else as_of_text}


def _from_record(flag: pe.Flag, rec: Any) -> pe.Flag:
    """D-31: ``flag`` as its open record ``rec`` shows it (the record's value, limit and sentence); the flag itself when
    the rule has no open record or the record stored no comparison to show."""
    if (rec is None or rec.trigger_id is None or rec.value is None or rec.threshold is None
            or (flag.cmp or rec.cmp) is None):
        return flag
    return HeldFlag(flag.rule_id, flag.trigger_id, flag.stage_name, rec.value,
                    rec.threshold if rec.limit is None else rec.limit, flag.cmp or rec.cmp, flag.members, flag.beyond,
                    target=getattr(rec, "target", None), record=rec)


def shown_results(ev: pe.Evaluation, open_recs: Any) -> list[pe.Result]:
    """ADR-309 (1): the shown fired state follows the gate's open RECORD. A rule the check evaluated false
    (``ev.clear``), or could not check at all (market closed, prices not live: ``NotChecked``), that still has an open
    record is shown as fired, with the figures that fired it; a not-checked rule keeps its not-checked line beside it.
    The gate (never the screen) ends the record. A rule with NO open record is left as the evaluator says it (not
    checked, already true): nothing is invented where no record exists."""
    cmp_of = {v.rule_id: v.cmp for v in ev.values}
    # GC-ICFIX issue 19: a close (prices not live) reads the rule "not checked", which is not "cleared": the open record
    # stays shown as fired with its own figures, the not-checked line beside it (the stop must not vanish at 15:30)
    unread = {r.rule_id for r in ev.results if isinstance(r, pe.NotChecked)}
    # D-31 (ADR-309 (1)): a rule that is firing now AND has an open record is shown from that record too (its value, its
    # sentence), the figures the opportunity list shows; the value of this poll is the separate "Now" value
    by_rule = {rec.rule_id: rec for rec in open_recs}
    # ADR-360 (8): a record kept under another id of a rule still asked (from before the trade had two expiries, or of a
    # sold leg that is gone) is unanswered too: it stays shown until the user answers it
    asked = {*unread, *ev.clear, *(r.rule_id for r in ev.results)}
    rules = {leg_rules.family_of(rid) for rid in asked}
    unread |= {rec.rule_id for rec in open_recs
               if rec.rule_id not in asked and leg_rules.family_of(rec.rule_id) in rules}
    return [*(_from_record(x, by_rule.get(x.rule_id)) if isinstance(x, pe.Flag) else x for x in ev.results),
            *(HeldFlag(rec.rule_id, rec.trigger_id, rec.stage, rec.value,
                       rec.threshold if rec.limit is None else rec.limit,
                       cmp_of.get(rec.rule_id) or rec.cmp, target=getattr(rec, "target", None), record=rec)
              for rec in open_recs
              if ((rec.rule_id in ev.clear and rec.rule_id in cmp_of) or rec.rule_id in unread)
              and rec.trigger_id is not None and rec.value is not None and rec.threshold is not None
              and (cmp_of.get(rec.rule_id) or rec.cmp) is not None)]


def live_values(ev: pe.Evaluation) -> dict[str, Decimal]:
    """The rule's value at this check (its own as-of is the reply's ``as_of``), shown beside a held fired state."""
    return {v.rule_id: q for v in ev.values if (q := _num(v.value)) is not None}


async def current_margin(margin_of: ApproachMargin, tracked: Any, market: Any) -> dict | None:
    try:
        legs = [PlannedOrderIn(market.instrument_ids[x.tradingsymbol], x.side, x.lots, x.entry)
                for x in tracked.position.legs]
        return margin_block(await margin_of(legs))
    except Exception:  # noqa: BLE001 - a margin read failing is "margin not stated" (T-16 not checked), never a 500
        log.warning("adjustment check: margin read failed")
        return None


@dataclass(frozen=True)
class CheckRun:
    """One adjustment check as ``run_check`` leaves it, or as Plan watch rebuilds it from the worker's stored check:
    the reply, and the pieces it was built from (None when there is no evaluation: no playbook, the user's pause, or no
    stored check to show). ``state``: the ``StrategyState`` evaluated, or the stored ``check_results.Figures``."""

    out: AdjustmentCheckOut
    state: pe.StrategyState | None = None
    ev: pe.Evaluation | None = None
    body: Mapping | None = None
    tracked: Any = None
    market: Any = None
    spot: Decimal | None = None  # the judged spot; None = no usable spot
    fresh: bool | None = None  # the prices' health (check.prices_fresh): True fresh, False stale, None unknown


# ---- the GET: by feed mode (REQ-165 AC-6) ----------------------------------------------------------------------

ResultReader = Callable[[int, datetime.datetime, "str | None"], Awaitable["check_results.CheckResult | None"]]
CheckClock = Callable[[Any], Awaitable[datetime.datetime]]
#: the worker's monitoring reasons under which no stored result of it is shown: it is down or late, cannot be read, or
#: does not list the trade (fail closed)
NO_RESULT_REASONS = frozenset({monitoring_state.WORKERS_DOWN, monitoring_state.NO_BUS,
                               monitoring_state.STATE_UNREADABLE, monitoring_state.NOT_LISTED})


async def get_feed_mode() -> str:
    return feed_mode.feed_mode()


def checks_itself(mode: str) -> bool:
    """The one mode decision of the screens that show a check: in-process (no worker runs there) they make their own;
    anything else shows the worker's stored check only."""
    return mode == feed_mode.INPROCESS


def _flag_words(playbook: CheckPlaybookOut) -> Any:
    """The flag sentence of a reply's playbook: only a system playbook carries a status (REQ-158 AC-2)."""
    return render_explanation("adjust_check_flag_user" if playbook.status is None else "adjust_check_flag_system")


async def as_in_process(db: Any, user_ref: str, strategy_id: int, run: CheckRun) -> CheckRun:
    """The route's own check as this deployment may show it: ``monitoring`` says nothing watches the plan (no bus, no
    worker), and the open records are carried whatever the check read (ADR-309): all of them when it evaluated nothing
    (no plan, the user's pause), else those of a rule it did not read."""
    out = run.out
    update: dict[str, Any] = {}
    today = out.as_of.astimezone(IST).date()
    if run.ev is None:
        update["results"] = await record_rows(db, user_ref, strategy_id, _flag_words(out.playbook), today)
    else:
        flagged = frozenset(r.rule_id for r in out.results if r.kind == "flag")
        others = await record_rows(db, user_ref, strategy_id, _flag_words(out.playbook), today, flagged)
        update["results"] = [*out.results, *others]
    if run.body is not None and out.paused is None:  # something would be watched: say that nothing is
        entry = monitoring_state.Entry(strategy_id, monitoring_state.PAUSED, monitoring_state.NO_BUS, "", None)
        update["monitoring"] = compose({strategy_id: entry}, [strategy_id], out.as_of)[0]
    return dataclasses.replace(run, out=reply_of(dict(out) | update))


async def read_result(strategy_id: int, now: datetime.datetime,
                      fingerprint: str | None) -> check_results.CheckResult | None:
    """The seam a test replaces: the Redis read of the worker's last check. No bus or no fingerprint -> None."""
    if fingerprint is None or feed_mode.feed_mode() != feed_mode.BUS:
        return None
    client = feed_bus.new_client(feed_mode.redis_url())
    try:
        return await check_results.read(client, strategy_id, now, fingerprint)
    finally:
        await client.aclose()  # type: ignore[attr-defined]


async def get_result_reader() -> ResultReader:
    return read_result


async def get_check_clock() -> CheckClock:
    return reader_now


async def inputs_fingerprint(db: Any, user_ref: str, strategy_id: int, *, resolved: check.Resolved,  # noqa: PLR0913
                             tracked: Any, prefs: Any, user_values: Any, rates: Any,
                             now: datetime.datetime) -> str | None:
    """The reader's fingerprint of the check's inputs, each read as the worker reads it (``background.Worker``): a
    stored result worked out from other inputs is not this strategy's current check. None: an input cannot be read."""
    from ofo_app.adjustment_readers import entry_facts_in  # noqa: PLC0415 - imports routes.adjustment
    try:
        admin = await settings_store.settings_in_force(db, now)
    except settings_store.SettingsError as exc:
        log.warning("adjustment check: the settings cannot be read: %s", type(exc).__name__)
        return None
    return check_results.safe_fingerprint(
        resolved=resolved, tracked=tracked, entry_facts=await entry_facts_in(db, strategy_id),
        user_values=user_values, prefs=prefs, admin=admin,
        watches=await strategy_level_watch_store.watches_of(db, user_ref, strategy_id), rates=rates)


async def tracked_of(strategy_id: int, db: Any, user_ref: str, tracked_reader: TrackedReader, rates: Any) -> Any:
    """The tracked strategy, behind the isolation check and the approaches route's refusals (both checks' one door)."""
    from ofo_app.adjustment_readers import (  # noqa: PLC0415 - imports routes.adjustment
        TrackedExited,
        TrackedUnreadable,
    )
    from ofo_app.scenario_guard import check_screen_isolation  # noqa: PLC0415 - imports routes.broker
    await check_screen_isolation(db, user_ref, strategy_id)  # IC e2e decision 4: never across the live/scenario line
    scn = scenario_mode.current()
    if scn is not None:
        await scenario_mode.sync_frame(db, scn)  # IC e2e decision 2: the shared frame index, read on every check
    try:
        tracked = await tracked_reader(strategy_id, rates)
    except TrackedExited:  # every leg exited: the worker lapses its open records (REQ-112 AC-2; ADR-237 (6))
        raise StrategyRefused(_NOT_AVAILABLE, Failure.CONFLICT) from None
    except TrackedUnreadable as exc:
        log.warning("adjustment check: strategy %s unreadable: %s", strategy_id, exc)
        raise StrategyRefused(_NOT_AVAILABLE, Failure.CONFLICT) from None
    if tracked is None:
        raise StrategyRefused(_NOT_AVAILABLE, Failure.NOT_FOUND)
    return tracked


def reply_head(strategy_id: int, stype: str | None, resolved: check.Resolved) -> dict[str, Any]:
    """The reply's fields that need no evaluation."""
    return {
        "strategy_id": strategy_id, "strategy_type": stype,
        "type_name": None if stype is None else render_explanation("adjust_check_type_name", name=SHOWN_NAMES[stype]),
        "playbook": {"source": resolved.source, "id": resolved.playbook_id, "status": resolved.status,
                     "draft": resolved.draft},
        "stage": {"name": None, "index": None}, "withheld": None, "results": []}


def as_of_words(at: datetime.datetime, now: datetime.datetime) -> Any:
    """"As of" the check's own time; with its day when that was not today (IST): an old check never reads as today's."""
    day = at.astimezone(IST).date()
    if day == now.astimezone(IST).date():
        return render_explanation("check_as_of", time=at)
    return render_explanation("check_as_of_day", date=day, time=at)


def record_row(rec: Any, wording: Any, today: datetime.date) -> dict:
    """ADR-309: one open alert record as a fired row, from the record alone (its figures, sentence and time)."""
    threshold = rec.threshold if rec.limit is None else rec.limit
    cmp = rec.cmp if rec.cmp in ("le", "ge", "lt") else None
    stop = None
    if cmp is not None and rec.trigger_id is not None and rec.value is not None and threshold is not None:
        held = HeldFlag(rec.rule_id, rec.trigger_id, rec.stage, rec.value, threshold, cmp, record=rec)
        stop = stop_text(held, (), None, {rec.rule_id: rec.shown_at}, today)
    return {"kind": "flag", "rule_id": rec.rule_id, "trigger_id": rec.trigger_id or rec.rule_id, "cmp": cmp,
            "value": _num(rec.value), "threshold": _num(threshold), "reason": None, "wording": wording,
            "condition": condition_text(rec), "stop_text": stop, "fired_at": rec.shown_at, "suggestion_id": rec.id}


async def record_rows(db: Any, user_ref: str, strategy_id: int, wording: Any, today: datetime.date,  # noqa: PLR0913
                      shown: frozenset[str] = frozenset()) -> list[dict]:
    """A row for every open alert record of the strategy whose rule has no fired row in ``shown``. The side-closed
    notice is not a rule of the plan (the alerts page shows it). An unreadable store refuses, never an empty list."""
    try:
        open_recs = await playbook_store.open_suggestions(db, user_ref, strategy_id)
    except SQLAlchemyError as exc:
        log.warning("adjustment check: records of strategy %s unreadable: %s", strategy_id, type(exc).__name__)
        raise StrategyRefused(_NOT_AVAILABLE, Failure.UPSTREAM_BUSY) from None
    return [record_row(rec, wording, today) for rec in open_recs
            if rec.rule_id not in shown and not rec.rule_id.startswith(side_closed.RULE_PREFIX)]


async def result_reply(db: Any, user_ref: str, strategy_id: int, resolved: check.Resolved,  # noqa: PLR0913
                       found: check_results.CheckResult, now: datetime.datetime) -> dict[str, Any]:
    """The reply's evaluated fields from the worker's stored check; records and ids from the database."""
    ev, figures = found.evaluation, found.figures
    opened, dismissed, fired_at, shown = await stored_records(db, user_ref, strategy_id, ev)
    live = live_values(ev)
    as_of_text = as_of_words(found.at, now)
    wording = render_explanation("adjust_check_flag_system" if resolved.is_system else "adjust_check_flag_user")
    target_unset = target_is_unset(resolved.source, resolved.body.get("guards"))  # ADR-305: emptied for this trade
    today = now.astimezone(IST).date()
    results = [result_out(r, wording, opened, dismissed=dismissed, body=resolved.body, cheapest=cheapest(figures),
                          target=check.target_of(figures))
               | {"stop_text": stop_text(r, ev.limits, figures.pnl, fired_at, today)}
               | live_fields(r.rule_id, live, fired_at, as_of_text)
               for r in shown]
    flagged = frozenset(r["rule_id"] for r in results if r["kind"] == "flag")
    return {"as_of": found.at, "as_of_text": as_of_text, "stage": check.stage_out(ev.stage_name, ev.stage_index),
            "withheld": None if ev.withheld is None else render(ev.withheld),
            "results": [*results, *await record_rows(db, user_ref, strategy_id, wording, today, flagged)],
            "limits": limits_out(ev.limits, target_unset, figures.max_profit_at_zero),
            "watched": watched_out(ev, shown, resolved.body, cheapest(figures), figures.expiry)}


@router.get("/api/strategies/{strategy_id}/adjustment-check", response_model=AdjustmentCheckOut)
async def adjustment_check(  # noqa: PLR0913 - FastAPI dependencies, one per input
        strategy_id: int,
        db: Annotated[Any, Depends(get_db)], user_ref: Annotated[str, Depends(current_user_ref)],
        tracked_reader: Annotated[TrackedReader, Depends(get_tracked_reader)],
        market_reader: Annotated[MarketReader, Depends(get_market_reader)],
        rest_reader: Annotated[RestSpotReader, Depends(get_rest_spot_reader)],
        margin_of: Annotated[ApproachMargin, Depends(get_approach_margin)],
        ctx: Annotated[MarketContext | None, Depends(get_market_context)],
        rates: Annotated[ChargeRates | None, Depends(load_charge_rates)],
        prefs: UserPreferences, user_values: UserValuesIn,
        monitoring: Annotated[Any, Depends(get_reader)],
        results: Annotated[ResultReader, Depends(get_result_reader)],
        clock: Annotated[CheckClock, Depends(get_check_clock)],
        mode: Annotated[str, Depends(get_feed_mode)]) -> AdjustmentCheckOut:
    rates = rates if isinstance(rates, ChargeRates) else None
    if checks_itself(mode):
        from ofo_app.adjustment_readers import read_market  # noqa: PLC0415 - imports routes.adjustment
        # a stalled price source never holds the page: one budget for both reads, then "not live" (Lane Q2 leftover 1)
        market_reader, rest_reader = price_budget.budgeted(market_reader, rest_reader, not_live_market=read_market)
        run = await as_in_process(db, user_ref, strategy_id, await run_check(
            strategy_id, db=db, user_ref=user_ref, tracked_reader=tracked_reader, market_reader=market_reader,
            rest_reader=rest_reader, margin_of=margin_of, ctx=ctx, rates=rates, prefs=prefs, user_values=user_values))
        return run.out
    return (await worker_check(strategy_id, db=db, user_ref=user_ref, tracked_reader=tracked_reader, ctx=ctx,
                               rates=rates, prefs=prefs, user_values=user_values, monitoring=monitoring,
                               results=results, clock=clock)).out


@dataclass(frozen=True)
class WorkerCheck:
    """What the screens show of the worker's check of one strategy (``worker_check``)."""

    out: AdjustmentCheckOut
    resolved: check.Resolved
    tracked: Any
    found: check_results.CheckResult | None = None  # the shown check; None = no check is shown
    #: the monitoring answer; None = nothing is checked (no plan, or the user's pause), so it was not asked
    entry: monitoring_state.Entry | None = None
    #: the time the check was read at (the route's clock)
    now: datetime.datetime | None = None


async def worker_check(  # noqa: PLR0913 - the route's inputs, passed on
        strategy_id: int, *, db: Any, user_ref: str, tracked_reader: TrackedReader, ctx: MarketContext | None,
        rates: ChargeRates | None, prefs: Any, user_values: Any, monitoring: Any, results: ResultReader,
        clock: CheckClock) -> WorkerCheck:
    """The ONE reading of the worker's check for a screen (REQ-165 AC-6): the adjustment check and Plan watch."""
    rates = rates if isinstance(rates, ChargeRates) else None
    tracked = await tracked_of(strategy_id, db, user_ref, tracked_reader, rates)
    stype = check.entry_type(tracked, check.listed_of(ctx))  # D-04
    resolved = await check.resolve(db, user_ref, strategy_id, stype)
    now = await clock(db)
    reply = reply_head(strategy_id, stype, resolved)
    reply["paused"] = await pause_in_force(db, user_ref, strategy_id, now)
    wording = render_explanation("adjust_check_flag_system" if resolved.is_system else "adjust_check_flag_user")
    today = now.astimezone(IST).date()
    if resolved.body is None or reply["paused"] is not None:  # nothing is checked: the open records only
        reply["results"] = await record_rows(db, user_ref, strategy_id, wording, today)  # no "As of": no check
        return WorkerCheck(reply_of(reply), resolved, tracked, now=now)
    fingerprint = await inputs_fingerprint(db, user_ref, strategy_id, resolved=resolved, tracked=tracked,
                                           prefs=prefs, user_values=user_values, rates=rates, now=now)
    await release_connection(db)  # D-36 (c): the bus is waited on without the request's database connection
    entry = (await monitoring([strategy_id], now)).get(strategy_id) or monitoring_state.Entry(
        strategy_id, monitoring_state.PAUSED, monitoring_state.NOT_LISTED, "", None)
    if entry.status != monitoring_state.ACTIVE:
        reply["monitoring"] = compose({strategy_id: entry}, [strategy_id], now)[0]
    found = None
    if entry.status == monitoring_state.ACTIVE or entry.reason not in NO_RESULT_REASONS:
        found = await results(strategy_id, now, fingerprint)
        # the worker's own word, not the entry's: a pause added by the exit report leaves the worker watching
        if found is not None and (entry.status == monitoring_state.ACTIVE or entry.worker_active) \
                and check_results.too_old(found.at, found.every, now):
            found = None  # watching, yet no check for this long: never shown as current
        if found is None:
            reply["not_checked_text"] = render_explanation("adjust_check_not_checked_yet")
    elif entry.reason == monitoring_state.NOT_LISTED:  # alive, and no check of it yet
        reply["not_checked_text"] = render_explanation("adjust_check_not_checked_yet")
    if found is None:
        reply["results"] = await record_rows(db, user_ref, strategy_id, wording, today)
    else:
        reply |= await result_reply(db, user_ref, strategy_id, resolved, found, now)
    return WorkerCheck(reply_of(reply), resolved, tracked, found, entry, now)


async def run_check(  # noqa: PLR0913 - the route's inputs, passed on
        strategy_id: int, *, db: Any, user_ref: str, tracked_reader: TrackedReader, market_reader: MarketReader,
        rest_reader: RestSpotReader, margin_of: ApproachMargin, ctx: MarketContext | None,
        rates: ChargeRates | None, prefs: Any, user_values: Any) -> CheckRun:
    # measurement only (REQ-049 AC-4): per-request price and margin ms on the request log line; same calls, same answers
    market_reader = step_timing.timed("price", market_reader)
    rest_reader = step_timing.timed("price", rest_reader)
    margin_of = step_timing.timed("margin", margin_of)
    from ofo_app.adjustment_readers import entry_facts_in  # noqa: PLC0415 - imports routes.adjustment
    rates = rates if isinstance(rates, ChargeRates) else None
    tracked = await tracked_of(strategy_id, db, user_ref, tracked_reader, rates)
    await release_connection(db)  # D-36 (c): market and REST reads wait on the broker
    market = await market_reader(tracked, ctx)
    spot = await index_spot_of(market, rest_reader, tracked.position.underlying, ctx)
    listed = check.listed_of(ctx)
    stype = check.entry_type(tracked, listed)  # D-04
    resolved = await check.resolve(db, user_ref, strategy_id, stype)
    reply = reply_head(strategy_id, stype, resolved) | {
        "as_of": market.now, "as_of_text": render_explanation("check_as_of", time=market.now)}
    fresh = False if tracked.contract_gone else check.prices_fresh(ctx)  # #126: a gone contract has no live price
    reply["paused"] = await pause_in_force(db, user_ref, strategy_id, market.now)
    if resolved.body is None or reply["paused"] is not None:  # A-38: paused -> shown with its end, not evaluated
        return CheckRun(reply_of(reply), body=resolved.body, tracked=tracked, market=market,
                        spot=spot.value if spot.available else None, fresh=fresh)
    # D-36 (c): the reads above are done; give the request's connection back BEFORE the broker is waited on (the next
    # statement below starts a new transaction on a fresh checkout; rows read so far stay readable, no expiry on commit)
    await release_connection(db)
    margin = await current_margin(margin_of, tracked, market)
    # ADR-245: the carry gap in force (plan, else the user's own, else the admin default) is resolved inside state_of
    # ADR-243: the roll basis in force is resolved inside state_of too, from the same layers and the stored entry facts
    state = check.state_of(tracked, market, spot, margin, rates, fresh, resolved.body,
                           config=prefs.approach, user_values=user_values, strategy_layer=resolved.strategy_layer,
                           entry_facts=await entry_facts_in(db, strategy_id), resolved=resolved)
    # read-only (review round 2, finding 3): evaluated against the stored rule memory, NOTHING written; the background
    # worker is the one writer of rule memory and records (ADR-237 (6)), so the two never disagree about a dip
    ev, _memory = await check.evaluate_stored(db, user_ref, strategy_id, resolved.body, state, scenario_mode.current(),
                                              tracked.position, gap_until=prefs.gap_until)
    opened, dismissed, fired_at, shown = await stored_records(db, user_ref, strategy_id, ev)
    live = live_values(ev)
    wording = render_explanation("adjust_check_flag_system" if resolved.is_system else "adjust_check_flag_user")
    guards = resolved.body.get("guards")
    # ADR-305: emptied for this trade
    target_unset = target_is_unset(resolved.source, guards)
    reply |= {"stage": check.stage_out(ev.stage_name, ev.stage_index),
              "withheld": None if ev.withheld is None else render(ev.withheld),
              "results": [result_out(r, wording, opened, dismissed=dismissed, body=resolved.body,
                                    cheapest=cheapest(state), target=check.target_of(state))
                              | {"stop_text": stop_text(r, ev.limits, state.pnl, fired_at,
                                                           market.now.astimezone(IST).date())}
                              | live_fields(r.rule_id, live, fired_at, reply["as_of_text"])
                          for r in shown],
              "limits": limits_out(ev.limits, target_unset, state.max_profit_at_zero),
              "watched": watched_out(ev, shown, resolved.body, cheapest(state), pe.trade_expiry_day(state))}
    return CheckRun(reply_of(reply), state, ev, resolved.body, tracked, market,
                    spot.value if spot.available else None, fresh)
