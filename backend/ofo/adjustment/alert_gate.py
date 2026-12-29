"""The adjustment alert gate (REQ-170 AC-1..AC-4, ADR-236): one suggestion per crossing episode.

A pure state machine, one state per strategy. Each `step` is one check: it takes the rule values read at `now`
(the caller passes `now`; the gate never reads a clock and does no I/O), builds candles of the preset's length aligned
to 09:15 IST, and judges each rule only on a candle close (the last value seen in the candle). Edge, not level: a rule
opens one record when a close is beyond its line; it re-arms only after a close clears the line by the re-arm band
AND the cool-down from the record has passed; one ladder level worse opens at once (escalation). A daily cap and a
quiet time after the open turn a would-be record into a `Held` event, never a silent drop; a plan loss stop is held by
neither, and a pause in its candle does not keep it from the next live check (Lane J 2026-11-27, gaps 1-3).

Risk exits (stop-loss, conditional exits, REQ-041 / paper triggers) never pass through this gate (AC-5): it applies to
adjustment suggestions only. The screen check and the background check share this one gate. A plan exit
(``stop_lines.PLAN_EXIT_RULES``, ADR-330 (47): the loss stops, both profit targets and the time exit) is judged on the
first check that sees it beyond its line or time, not at the candle close; one already past its level at entry waits
for the 5 minutes after entry (``entry_period_end``) and is then raised if still past it, never swallowed.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal, Union

from ofo.adjustment import leg_rules, level_watch
from ofo.adjustment.cap_scope import cap_exempt
from ofo.adjustment.gate_rows import GateRow, GateRows, Preset  # noqa: F401 - re-exported for callers
from ofo.adjustment.held_reasons import HELD_DAILY_LIMIT, HELD_QUIET_TIME, HELD_TEXT_IDS  # noqa: F401 - re-exported
from ofo.adjustment.playbook_eval import is_day_rule_id
from ofo.adjustment.popup_quiet import QUIET_PERIOD
from ofo.adjustment.stop_lines import is_plan_exit_rule
from ofo.timeutil import IST
from ofo.timeutil import SESSION_OPEN as MARKET_OPEN

#: Catalogue ids (ofo.errors.explanations is the one home of the shown words); the gate holds no English.
WORSE_THAN_LAST = "alert_record_worse_than_last"
WORSE_THAN_DISMISSED = "alert_record_worse_than_dismissed"
# The held reasons and their catalogue ids live in `held_reasons`, a neutral module the opportunities route reads
# without reaching this gate; re-exported here for the gate's callers.

Cmp = Literal["ge", "le", "bool"]
Value = Union[Decimal, bool]  # noqa: UP007


INTRADAY = Preset(timedelta(minutes=1), timedelta(minutes=5), Decimal("0.10"), 6, time(9, 20))
WEEKLY = Preset(timedelta(minutes=5), timedelta(minutes=30), Decimal("0.20"), 4, time(9, 30))
MONTHLY = Preset(timedelta(minutes=15), timedelta(hours=2), Decimal("0.25"), 2, time(9, 45))


@dataclass(frozen=True)
class RuleSpec:
    """ladder[0] = the current stage's threshold, then strictly more severe later-stage thresholds; () for bool."""

    rule_id: str
    cmp: Cmp
    ladder: tuple[Decimal, ...]
    #: GC-ICFIX: the numbers of THIS sample for a yes/no rule (its value is a bool), carried to the record it confirms
    #: so the store never reads them from a later check; None when the sample had no number (a clock rule).
    shown_value: Decimal | None = field(default=None, compare=False)
    shown_threshold: Decimal | None = field(default=None, compare=False)
    #: #709 item 7: what the check that took THIS sample knew (the worker's ``GateContext``); the gate never reads it,
    #: it only carries it onto the event the sample confirms, so a record's words never come from a later check
    sample: object = field(default=None, compare=False)
    #: ADR-330 (47): the rule is one of the plan's own exits under its own id (``stop_lines.is_plan_exit`` through
    #: ``gate_readings.readings``): it gets the stop fast path and the quiet-time and cap exemptions as a stop line does
    plan_exit: bool = field(default=False, compare=False)


def _is_plan_exit(rule_id: str, spec: RuleSpec) -> bool:
    """ADR-330 (47): one of the plan's own exits, by its id (``PLAN_EXIT_RULES``) or by its triggers
    (``RuleSpec.plan_exit``): judged on the first check past its level or time; no quiet time or cap."""
    return spec.plan_exit or is_plan_exit_rule(rule_id)


def entry_period_end(entered_at: datetime | None, quiet: timedelta = QUIET_PERIOD) -> datetime | None:
    """ADR-330 (47): the end of the 5-minute period after entry (``popup_quiet.QUIET_PERIOD``): a plan exit
    already past its level at entry waits until then and is raised if still past it. None when the entry time is not
    known or has no time zone: no period, so an exit is never held on a guess. Pure."""
    if not isinstance(entered_at, datetime) or entered_at.tzinfo is None:
        return None
    return entered_at + quiet


def _more_severe(cmp: Cmp, a: Decimal, b: Decimal) -> bool:
    """True when `a` is strictly more severe than `b`."""
    return a > b if cmp == "ge" else a < b


def ladder_for(cmp: Cmp, current: Decimal | None, later: tuple[Decimal, ...] | list[Decimal]) -> tuple[Decimal, ...]:
    """The escalation ladder: current, then each later threshold strictly more severe than the last kept one."""
    if cmp == "bool":
        return ()
    if cmp not in ("ge", "le"):
        raise ValueError(f"the alert gate does not know the cmp {cmp!r}")
    if current is None:
        raise ValueError("a ge/le rule needs a current threshold")
    kept = [current]
    for value in later:
        if _more_severe(cmp, value, kept[-1]):
            kept.append(value)
    return tuple(kept)


@dataclass(frozen=True)
class Opened:
    rule_id: str
    at: datetime
    level: int
    threshold: Decimal | None
    value: Value
    worse: Literal["last", "dismissed"] | None = None
    shown_value: Decimal | None = None  # GC-ICFIX: the confirming sample's own numbers (see RuleSpec)
    shown_threshold: Decimal | None = None
    limit: Decimal | None = None  # the limit of the confirming sample (ladder[0], or a yes/no rule's own number)
    sample: object = field(default=None, compare=False)  # RuleSpec.sample of the confirming sample


@dataclass(frozen=True)
class Held:
    rule_id: str
    at: datetime
    reason: str
    value: Value
    level: int
    shown_value: Decimal | None = None
    shown_threshold: Decimal | None = None
    threshold: Decimal | None = None  # the rung of the held sample (a ladder rule); None for a yes/no rule
    sample: object = field(default=None, compare=False)  # RuleSpec.sample of the held sample


@dataclass(frozen=True)
class Lapsed:
    """ADR-330 (3): an open record's condition stopped (a close cleared its line by the re-arm band): "no longer true
    since". The record stays open; once per stop (a ``TrueAgain`` re-arms the next one)."""

    rule_id: str
    at: datetime
    value: Value


@dataclass(frozen=True)
class TrueAgain:
    """ADR-330 (3): the first close past the line again of a rule whose open record was marked "no longer true"; the
    record stays the same one (no cool-down, cap or quiet time applies; nothing is opened or counted)."""

    rule_id: str
    at: datetime
    value: Value


@dataclass(frozen=True)
class Escalated:
    """ADR-330 (3), REQ-170 AC-3: a close one ladder level WORSE than the rule's still-unanswered record. It updates
    that open alert (one open alert per rule); it opens no record and is not counted against the daily cap."""

    rule_id: str
    at: datetime
    level: int
    threshold: Decimal | None
    value: Value
    worse: Literal["last", "dismissed"] | None = "last"
    shown_value: Decimal | None = None
    shown_threshold: Decimal | None = None
    limit: Decimal | None = None
    sample: object = field(default=None, compare=False)


Event = Union[Opened, Held, Lapsed, TrueAgain, Escalated]  # noqa: UP007


@dataclass(frozen=True)
class _Record:
    level: int
    threshold: Decimal | None
    at: datetime
    dismissed: bool = False
    final: bool = False  # answered (acted on / dismissed) or closed by the system: no longer an open record
    stopped: bool = False  # its "condition stopped" was emitted and no close past the line has come since
    unleveled: bool = False  # restored with a stored threshold but no real ladder yet: levelled at the first real close
    record_id: int | None = None  # the stored record's id (restored, or set after the open is written; #639 item 2)
    #: the (cmp, ladder) its level was taken against; a close with another ladder re-levels it (ADR-237 (8))
    ladder: tuple | None = None


@dataclass(frozen=True)
class _Hold:
    reason: str
    level: int
    threshold: Decimal | None
    unleveled: bool = False  # as _Record.unleveled
    ladder: tuple | None = None  # as _Record.ladder


@dataclass(frozen=True)
class _Pending:
    end: datetime
    value: Value
    spec: RuleSpec


@dataclass(frozen=True)
class _Rule:
    pending: _Pending | None = None
    record: _Record | None = None
    cleared: bool = False
    hold: _Hold | None = None
    #: a plan exit was read on the safe side since this gate began: its crossing is not "at entry" (ADR-330 (47))
    clear_seen: bool = False
    armed_for: str | None = None  # a dated time exit's last mark (rearm_for, ADR-351)


@dataclass(frozen=True)
class GateState:
    rules: tuple[tuple[str, _Rule], ...] = ()
    day: date | None = None
    opened_today: int = 0  # the day's records of whole-trade rules
    #: ADR-360 (8): the day's records about one sold leg's expiry, (expiry, count): one leg never uses up another's
    opened_legs: tuple[tuple[date, int], ...] = ()
    paused_at: datetime | None = None  # the latest pause seen: no candle containing it has a close (pause())

    def rule(self, rule_id: str) -> _Rule:
        return dict(self.rules).get(rule_id, _Rule())

    def counted(self, rule_id: str) -> int:
        """The records of the day the cap holds ``rule_id`` against (REQ-170 AC-4): the count a trade with ONE expiry
        would have. A leg's rule: the whole-trade records and its own expiry's; a whole-trade rule: the whole-trade
        records and those of the expiry with the most."""
        leg = leg_rules.expiry_of(rule_id)
        of_legs = [n for day, n in self.opened_legs if leg in (None, day)]
        return self.opened_today + max(of_legs, default=0)

    def count_one(self, rule_id: str) -> GateState:
        leg, legs = leg_rules.expiry_of(rule_id), dict(self.opened_legs)
        if leg is None:
            return replace(self, opened_today=self.opened_today + 1)
        return replace(self, opened_legs=tuple(sorted({**legs, leg: legs.get(leg, 0) + 1}.items())))

    def with_rule(self, rule_id: str, rule: _Rule) -> GateState:
        rules = dict(self.rules)
        rules[rule_id] = rule
        return replace(self, rules=tuple(sorted(rules.items())))


def initial_state() -> GateState:
    return GateState()


def _ist(now: datetime) -> datetime:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return now.astimezone(IST)


def _candle_end(now: datetime, candle: timedelta) -> datetime:
    anchor = datetime.combine(now.date(), MARKET_OPEN, tzinfo=IST)
    index = (now - anchor) // candle
    return anchor + candle * (index + 1)


def level_of(spec: RuleSpec, value: Value) -> int:
    """The ladder level `value` reaches (-1 = not beyond the current line)."""
    return _level(spec, value)


def _level(spec: RuleSpec, value: Value) -> int:
    if spec.cmp == "bool":
        return 0 if value is True else -1
    level = -1
    for i, thr in enumerate(spec.ladder):
        if (value >= thr) if spec.cmp == "ge" else (value <= thr):
            level = i
    return level


def _safe_by_band(spec: RuleSpec, value: Value, threshold: Decimal | None, preset: Preset) -> bool:
    """The close is on the safe side of `threshold` by the re-arm band (rearm_fraction x |threshold|)."""
    if spec.cmp == "bool" or threshold is None:
        return value is False
    if isinstance(value, bool):
        return False
    band = preset.rearm_fraction * abs(threshold)
    return value <= threshold - band if spec.cmp == "ge" else value >= threshold + band


def _line(spec: RuleSpec, threshold: Decimal | None) -> Decimal | None:
    """The rule's LINE (ladder[0]) that "stopped" / "true again" are judged against (ADR-330 (3), ADR-237 (4)); the
    record's own (escalated) step only feeds the worse figures. No real ladder: the stored threshold."""
    return spec.ladder[0] if spec.cmp != "bool" and spec.ladder else threshold


def _refresh(rule_id: str, rule: _Rule, pend: _Pending, level: int, preset: Preset) -> tuple[_Rule, list[Event]]:
    """Apply a close to the clear mark, the record's lapse and the held episode before deciding."""
    rec, hold = rule.record, rule.hold
    events: list[Event] = []
    line = _line(pend.spec, rec.threshold) if rec is not None else None
    if rec is not None and not rule.cleared and _safe_by_band(pend.spec, pend.value, line, preset):
        rule = replace(rule, cleared=True)
        if not (rec.dismissed or rec.final or rec.stopped):
            # ADR-242 (3): a watched level keeps one record per crossing episode: the clear closes it (final), so
            # the rule re-arms; every other record stays open, marked "no longer true" (ADR-330 (3))
            watched = rule_id.startswith(level_watch.RULE_PREFIX)
            rule = replace(rule, record=replace(rec, final=True) if watched else replace(rec, stopped=True))
            events.append(Lapsed(rule_id, pend.end, pend.value))
    if hold is not None and (
        _safe_by_band(pend.spec, pend.value, _line(pend.spec, hold.threshold), preset)  # the LINE's band (ADR-237 (4))
        or level > hold.level
        or (hold.reason == HELD_QUIET_TIME and pend.end.time() > preset.quiet_until)
    ):
        rule = replace(rule, hold=None)
    return rule, events


def _unleveled(spec: RuleSpec | None, threshold: Decimal | None) -> bool:
    """A stored threshold with no real ladder to level it against (no spec, or the yes/no placeholder of a rule not
    checked at the restoring check): its level is not known yet (review #2 of 0036)."""
    return threshold is not None and (spec is None or spec.cmp == "bool")


def _ladder_key(spec: RuleSpec | None) -> tuple | None:
    """What a level is relative to: the comparison and the ladder (None: no real ladder, a yes/no placeholder)."""
    return None if spec is None or spec.cmp == "bool" else (spec.cmp, spec.ladder)


def _stale(kept: _Record | _Hold, key: tuple) -> bool:
    return kept.unleveled or (kept.ladder is not None and kept.ladder != key)


def _leveled(rule: _Rule, spec: RuleSpec) -> _Rule:
    """Level a record / hold against the ladder this close carries, by the restore rule (``_restored_level``): a
    restored one at the first real (ge / le) ladder, and ANY one whose ladder changed since it was levelled - a
    playbook change or a STAGE change (days left, expiry kind) alike (ADR-237 (8)). The stored THRESHOLD is kept,
    never replaced by the placeholder's. A yes/no close leaves it as it is (it cannot escalate a number)."""
    key = _ladder_key(spec)
    if key is None:
        return rule
    rec, hold = rule.record, rule.hold
    if rec is not None and _stale(rec, key):
        rule = replace(rule, record=replace(rec, level=_restored_level(spec, rec.threshold), unleveled=False,
                                            ladder=key))
    if hold is not None and _stale(hold, key):
        rule = replace(rule, hold=replace(hold, level=max(_restored_level(spec, hold.threshold), 0), unleveled=False,
                                          ladder=key))
    return rule


def _close(state: GateState, rule_id: str, pend: _Pending, preset: Preset,
           hold_until: datetime | None = None) -> tuple[GateState, list[Event]]:
    t, value, spec = pend.end, pend.value, pend.spec
    if state.day != t.date():
        state = replace(state, day=t.date(), opened_today=0, opened_legs=())
    level = _level(spec, value)
    rule, lapsed = _refresh(rule_id, _leveled(replace(state.rule(rule_id), pending=None), spec), pend, level, preset)
    state = state.with_rule(rule_id, rule)
    state, events = _decide(state, rule_id, rule, pend, level, preset, hold_until)
    return state, lapsed + events


def _in_entry_hold(rule_id: str, rule: _Rule, spec: RuleSpec, t: datetime, hold_until: datetime | None) -> bool:
    """ADR-330 (47): a plan exit past its level at entry (never read on the safe side since) raises nothing inside the
    5 minutes after entry. Nothing is recorded or dropped, so the first check after them judges it as any other."""
    return hold_until is not None and t < hold_until and not rule.clear_seen and _is_plan_exit(rule_id, spec)


def _decide(  # noqa: PLR0913 - one close's inputs
    state: GateState, rule_id: str, rule: _Rule, pend: _Pending, level: int, preset: Preset,
    hold_until: datetime | None = None,
) -> tuple[GateState, list[Event]]:
    t, value, spec = pend.end, pend.value, pend.spec
    rec, hold = rule.record, rule.hold
    if level < 0 or _in_entry_hold(rule_id, rule, spec, t, hold_until):
        return state.with_rule(rule_id, rule), []
    if rec is not None and not (rec.dismissed or rec.final):
        return _on_open_record(state, rule_id, rule, rec, pend, level)
    armed = rec is None or (rule.cleared and t >= rec.at + preset.cooldown)
    if armed:
        worse = None
    elif level > rec.level:
        worse = "dismissed" if rec.dismissed else "last"
    else:
        return state.with_rule(rule_id, rule), []
    threshold = spec.ladder[level] if spec.ladder else None
    reason = None
    stop = _is_plan_exit(rule_id, spec)
    if t.time() <= preset.quiet_until and not stop:  # ADR-330 (47): a plan exit opens at once, quiet time or not
        reason = HELD_QUIET_TIME
    elif state.counted(rule_id) >= preset.daily_cap and not cap_exempt(rule_id, plan_exit=stop):
        reason = HELD_DAILY_LIMIT
    if reason is not None:
        if hold is not None and hold.reason == reason and level <= hold.level:
            return state.with_rule(rule_id, rule), []
        rule = replace(rule, hold=_Hold(reason, level, threshold, ladder=_ladder_key(spec)))
        return state.with_rule(rule_id, rule), [Held(rule_id, t, reason, value, level, spec.shown_value,
                                                    spec.shown_threshold, threshold, spec.sample)]
    rule = replace(rule, record=_Record(level, threshold, t, ladder=_ladder_key(spec)), cleared=False, hold=None)
    state = state.with_rule(rule_id, rule)
    if not cap_exempt(rule_id, plan_exit=stop):  # ADR-267: a watch / day rule is not counted against the cap
        state = state.count_one(rule_id)
    limit = spec.ladder[0] if spec.ladder else spec.shown_threshold
    return state, [Opened(rule_id, t, level, threshold, value, worse, spec.shown_value,
                                spec.shown_threshold, limit, spec.sample)]


def _on_open_record(  # noqa: PLR0913 - one close's inputs
    state: GateState, rule_id: str, rule: _Rule, rec: _Record, pend: _Pending, level: int,
) -> tuple[GateState, list[Event]]:
    """ADR-330 (3): a close past the line while the rule's record is still unanswered. It never re-opens and never
    counts: a record marked stopped says "true again" at once; one ladder level worse says "escalated"."""
    t, value, spec = pend.end, pend.value, pend.spec
    events: list[Event] = []
    if rec.stopped:
        rule = replace(rule, record=replace(rec, stopped=False), cleared=False)
        rec = rule.record
        events.append(TrueAgain(rule_id, t, value))
    if level > rec.level:
        threshold = spec.ladder[level] if spec.ladder else None
        rule = replace(rule, record=replace(rec, level=level, threshold=threshold, stopped=False), cleared=False)
        limit = spec.ladder[0] if spec.ladder else spec.shown_threshold
        events = [e for e in events if not isinstance(e, TrueAgain)]  # the escalation says it too (same row update)
        events.append(Escalated(rule_id, t, level, threshold, value, "last", spec.shown_value, spec.shown_threshold,
                                limit, spec.sample))
    return state.with_rule(rule_id, rule), events


def step(
    state: GateState,
    *,
    now: datetime,
    preset: Preset,
    readings: Mapping[str, tuple[RuleSpec, Value | None]],
    entry_hold_until: datetime | None = None,
) -> tuple[GateState, list[Event]]:
    """One check at `now`: process every candle close that is due, then record this check's samples.

    A rule missing from `readings` gives no sample; a value of None (not readable) gives no sample either, so a
    candle with only None has no close. An empty `readings` still processes due closes. `entry_hold_until`
    (``entry_period_end``, ADR-330 (47)): until then a plan exit already past its level when this gate first saw it is
    not raised; it is raised at the first check after, if still past its level.
    """
    now = _ist(now)
    events: list[Event] = []
    state = _drop_samples_of_gone_legs(state, readings)
    due = sorted(
        (rule.pending.end, rule_id)
        for rule_id, rule in state.rules
        if rule.pending is not None and now >= rule.pending.end
    )
    for _, rule_id in due:
        state, evs = _close(state, rule_id, state.rule(rule_id).pending, preset, entry_hold_until)
        events.extend(evs)
    end = _candle_end(now, preset.candle)
    # this candle saw a pause: no sample, so it has no close (pause()). Lane J gap 2 (REQ-170 AC-5): a loss stop is
    # still judged on THIS check, which is live (the worker steps with readings only after a fresh read; a stale or
    # missing price pauses and gives none, ADR-016): a pause never keeps a stop past its line silent
    paused = state.paused_at is not None and state.paused_at >= end - preset.candle
    for rule_id in sorted(readings):
        spec, value = readings[rule_id]
        if value is None:
            continue
        exit_ = _is_plan_exit(rule_id, spec)
        crossed = _level(spec, value) >= 0
        if exit_ and not crossed and not state.rule(rule_id).clear_seen:
            state = state.with_rule(rule_id, replace(state.rule(rule_id), clear_seen=True))
        stop_now = exit_ and crossed
        if paused:
            if stop_now:
                state, evs = _close(state, rule_id, _Pending(now, value, spec), preset, entry_hold_until)
                events.extend(evs)
            continue
        rule = state.rule(rule_id)
        pending = _Pending(end, value, spec)
        state = state.with_rule(rule_id, replace(rule, pending=pending))
        if stop_now:
            # REQ-170 AC-5: a stop beyond its line is judged now; its sample stays for the candle close
            state, evs = _close(state, rule_id, _Pending(now, value, spec), preset, entry_hold_until)
            events.extend(evs)
            state = state.with_rule(rule_id, replace(state.rule(rule_id), pending=pending))
    state, gone = _asked_no_more(state, now, readings)
    return state, events + gone


def _drop_samples_of_gone_legs(state: GateState, readings: Mapping[str, tuple[RuleSpec, Value | None]]) -> GateState:
    """ADR-360 (8): a waiting sample of one sold leg's question, when this check asks the same rule but no longer of
    that leg (the leg was closed before the candle did), is dropped: its close would open an alert about a leg that is
    gone. A question asked but not readable is in ``readings`` with None and keeps its sample; a check that does not ask
    the rule at all (empty ``readings``) keeps it too. A day rule that cannot be read is asked under its plain id, so
    for a day rule only an answer that was read says the leg is gone."""
    asked = {leg_rules.family_of(rid) for rid, (_spec, v) in readings.items()
             if v is not None or not is_day_rule_id(rid)}
    for rule_id, rule in state.rules:
        if (rule.pending is not None and rule_id not in readings and leg_rules.expiry_of(rule_id) is not None
                and leg_rules.family_of(rule_id) in asked):
            state = state.with_rule(rule_id, replace(rule, pending=None))
    return state


def _asked_no_more(state: GateState, now: datetime,
                   readings: Mapping[str, tuple[RuleSpec, Value | None]]) -> tuple[GateState, list[Event]]:
    """ADR-360 (8), ADR-330 (3): an open record of a question this check no longer asks, because the trade's sold legs
    changed (that leg is gone, or the record is from before the trade had two expiries), says "no longer true" once
    every question the same rule IS asked now was read and is inside its line. Until one of them is, the record stays
    as it is. It only marks that record: no other id is touched, so nothing is quietened."""
    asked: dict[str, list[tuple[RuleSpec, Value | None]]] = {}
    for rule_id, reading in readings.items():
        asked.setdefault(leg_rules.family_of(rule_id), []).append(reading)
    events: list[Event] = []
    for rule_id, rule in state.rules:
        rec = rule.record
        if rule_id in readings or rec is None or rec.dismissed or rec.final or rec.stopped:
            continue
        now_asked = asked.get(leg_rules.family_of(rule_id), [])
        if not now_asked or any(v is None or _level(spec, v) >= 0 for spec, v in now_asked):
            continue
        state = state.with_rule(rule_id, replace(rule, record=replace(rec, stopped=True), cleared=True, pending=None))
        events.append(Lapsed(rule_id, now, False))
    return state, events


def silent_reason(state: GateState, rule_id: str, spec: RuleSpec, value: Value | None, *,  # noqa: PLR0911, PLR0913
                  now: datetime, entry_hold_until: datetime | None = None,
                  cooldown: timedelta | None = None) -> str | None:
    """Lane RA2 item 2 (issue 876): why a rule whose value is past its line raised nothing at this check, as a closed
    word for the worker's log (never shown to a user, never a price or a figure); None = the rule is not past its line
    (or has no reading), so there is nothing to explain. Read AFTER ``step`` on its new state and only for a rule that
    gave no event in that step: ``entry_hold`` (the 5 minutes after entry), ``alert_already_open`` (its record is
    unanswered: one open alert per rule), ``not_rearmed`` (a record was answered and no close has cleared the line
    since), ``alert_answered`` (a final record), ``cooldown`` (cleared, the cool-down given is running), ``held`` (an
    event said so already), ``waiting_for_candle_close`` (a rule judged on a close), else ``no_event``."""
    if value is None or _level(spec, value) < 0:
        return None
    rule = state.rule(rule_id)
    if _in_entry_hold(rule_id, rule, spec, _ist(now), entry_hold_until):
        return "entry_hold"
    rec = rule.record
    if rec is not None and not (rec.dismissed or rec.final):
        return "alert_already_open"
    if rec is not None and rec.final:
        return "alert_answered"
    if rec is not None and not rule.cleared:
        return "not_rearmed"
    if rec is not None and cooldown is not None and _ist(now) < rec.at + cooldown:
        return "cooldown"
    if rule.hold is not None:
        return "held"
    return "no_event" if _is_plan_exit(rule_id, spec) else "waiting_for_candle_close"


def pause(state: GateState, at: datetime) -> GateState:
    """GC-ALERT1 step 5 review round 2, finding 2: the strategy was paused (stale feed, missing leg, a failed read)
    at `at`. A candle that saw a pause was not fully watched, so it has no close, as a candle with no readable value
    has none (ADR-237 (2)): every pending candle still running at `at` is dropped (it neither opens, holds nor lapses),
    and `step` takes no sample in a candle that contains the latest pause. A pending candle that ended at or before
    `at` was fully watched and keeps its close. Pure; the caller passes `at`."""
    at = _ist(at)
    rules = tuple((rid, replace(rule, pending=None) if rule.pending is not None and rule.pending.end > at else rule)
                  for rid, rule in state.rules)
    latest = at if state.paused_at is None else max(state.paused_at, at)
    return replace(state, rules=rules, paused_at=latest)


def dismiss(state: GateState, rule_id: str, record_id: int | None = None) -> GateState:
    """ADR-236: mark the rule's last record dismissed; same-level re-opening still needs cleared + cool-down.
    ``record_id`` (#639 item 2): only when the gate's record IS that stored record; a record opened after the dismissed
    one was read (the rebuild's read window) is a different record and is left as it is. None = the rule's last record
    (a caller with no stored ids)."""
    rule = state.rule(rule_id)
    if rule.record is None or (record_id is not None and rule.record.record_id != record_id):
        return state
    return state.with_rule(rule_id, replace(rule, record=replace(rule.record, dismissed=True)))


def answered(state: GateState, rule_id: str, record_id: int | None = None) -> GateState:
    """The rule's record was answered (acted on) or closed by the system: it is no longer an open record, so the rule
    re-arms as before (cleared by the band + cool-down). ``record_id`` as ``dismiss``."""
    rule = state.rule(rule_id)
    if rule.record is None or (record_id is not None and rule.record.record_id != record_id):
        return state
    return state.with_rule(rule_id, replace(rule, record=replace(rule.record, final=True)))


def rearm_for(state: GateState, rule_id: str, mark: str) -> GateState:
    """ADR-351: what ``rule_id`` (a dated time exit) has to say is now ``mark`` (its date-time, and whether that day has
    passed). When the mark is new to this gate the record is forgotten, so a true condition opens once more; the STORE
    decides whether that is a new alert, new words on the open one, or nothing (``raise_time_exit``)."""
    rule = state.rule(rule_id)
    if rule.armed_for == mark:
        return state
    # a sample still waiting for its candle close was taken under the old mark (yesterday's words): dropped too
    return state.with_rule(rule_id, replace(rule, pending=None, record=None, cleared=False, armed_for=mark))


def _restored_level(spec: RuleSpec | None, threshold: Decimal | None) -> int:
    """The current ladder's level of a stored threshold: the most severe rung the stored one reaches; -1 when it is
    less severe than the current line (the stage moved on: a close beyond the current line is then worse)."""
    if spec is None or spec.cmp == "bool" or threshold is None:
        return 0
    level = -1
    for i, thr in enumerate(spec.ladder):
        if thr == threshold or _more_severe(spec.cmp, threshold, thr):
            level = i
    return level


def restore(rows: GateRows, today: date, specs: Mapping[str, RuleSpec]) -> GateState:
    """ADR-237 (5): the gate state on worker start. Cleared is not stored, so every rule counts as not cleared (quiet
    at the same level; an escalation still opens, worded by the dismissed flag); the day's count keeps the cap.
    `specs` = each rule's current RuleSpec (from the first readings); a rule without one restores at level 0."""
    if rows.opened_today < 0:
        raise ValueError("opened_today cannot be negative")
    state = replace(GateState(), day=today, opened_today=rows.opened_today, opened_legs=rows.legs)
    for row in rows.last:
        spec = specs.get(row.rule_id)
        rec = _Record(_restored_level(spec, row.threshold), row.threshold, _ist(row.at),
                      dismissed=row.dismissed, final=not row.open, unleveled=_unleveled(spec, row.threshold),
                      record_id=row.id, ladder=_ladder_key(spec), stopped=row.stopped and row.open)
        state = state.with_rule(row.rule_id, _Rule(record=rec, cleared=rec.stopped))
    return state


def restore_held(state: GateState, rule_id: str, reason: str, threshold: Decimal | None,
                 spec: RuleSpec | None) -> GateState:
    """GC-ALERT1 wire-b item 5: a crossing held today (a stored held row newer than the rule's last record) is
    restored as the rule's held episode, so a restarted worker writes no second Held row for the same episode. The
    episode ends as any hold does (cleared by the band, one level worse, the quiet time over)."""
    if reason not in (HELD_DAILY_LIMIT, HELD_QUIET_TIME):
        raise ValueError(f"unknown held reason {reason!r}")
    level = max(_restored_level(spec, threshold), 0)
    hold = _Hold(reason, level, threshold, unleveled=_unleveled(spec, threshold), ladder=_ladder_key(spec))
    return state.with_rule(rule_id, replace(state.rule(rule_id), hold=hold))


def with_record_id(state: GateState, rule_id: str, record_id: int) -> GateState:
    """The stored id of the rule's record the gate just opened (the store answers it after the write); pure."""
    rule = state.rule(rule_id)
    if rule.record is None:
        return state
    return state.with_rule(rule_id, replace(rule, record=replace(rule.record, record_id=record_id)))


def is_dismissed(state: GateState, rule_id: str) -> bool | None:
    """Whether the rule's last record in the gate is dismissed; None when the gate holds no record for it."""
    rec = state.rule(rule_id).record
    return None if rec is None else rec.dismissed
