"""Per-stage playbook evaluation (GC-ADJ2 step 1B; REQ-159 AC-1..AC-3, REQ-158 AC-2, REQ-045 AC-3, REQ-160 AC-3, F-71).

Spec basis: docs/design/playbook-body-v1.md (THE body shape and the three result types); REQ-159 AC-1 "Stages are kept
separately for weekly and monthly expiries; each stage has a user name and from and to days left"; REQ-159 AC-2 "A
trigger whose data is not available can be kept but never fires, and says why"; REQ-159 AC-3 "Triggers combine into
AND/OR rules"; ADR-216 (iron condor approved, T-19 = 1x cost); spec/findings.md F-71 (a condition already true at entry
is not a new event).

Pure: Decimal and the standard library only; no DB, no clock read, no app import. The caller states every input in a
:class:`StrategyState`; an input it could not get is ``None`` and every trigger that needs it answers
:class:`NotChecked` with the reason - never a pass, never a silent skip.

Comparisons are exact and inclusive (``le``: value <= limit, ``ge``: value >= limit), done by cross-multiplication
under a context that traps any inexact step, the way ``detection.py`` compares; a ratio is divided only for display.

F-71 memory (crossing, not level): ``memory`` maps rule id -> ``{"held_at_entry": bool, "seen_clear": bool}``. On a
rule's first check ``held_at_entry`` is the rule evaluated on ``entry_state`` (no entry state, or a rule whose entry
value cannot be computed, counts as not held). A rule that held at entry answers :class:`AlreadyTrue` until a check
finds it false; from then on it flags like any other rule. ``evaluate`` takes the memory and returns the new one.
"""
from __future__ import annotations

import dataclasses
import datetime
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Context, Decimal, DivisionByZero, Inexact, InvalidOperation, Overflow, localcontext
from fractions import Fraction
from typing import Final, Literal

from ofo import market_calendar as mc
from ofo.adjustment import leg_rules, level_watch
from ofo.adjustment import stop_lines as sl
from ofo.adjustment.approaches import (
    BOTH_SIDES,
    CALL,
    KINDS,
    PUT,
    ExitInputs,
    ExpiryMode,
    expiry_day_of,
    is_expiry_day,
    judged_expiry,
    nearer_side,
)
from ofo.adjustment.offered import offered_now
from ofo.checks import pnl_amount as rupee
from ofo.checks.outcome import Met
from ofo.checks.pnl_percent import pnl_percent
from ofo.checks.time_of_day import ON_EXPIRY, passed_day, resolve_on, time_exit_due, time_exit_parts
from ofo.engine import adjust_money
from ofo.engine import adjust_ratios as ratios
from ofo.engine.black_scholes import Greeks
from ofo.engine.legs import Action
from ofo.errors import render
from ofo.scenario.levels import ExpectedMove
from ofo.timeutil import IST

ExpiryKind = Literal["weekly", "monthly"]
Cmp = Literal["le", "ge", "lt"]
UNLIMITED: Final = "UNLIMITED"
CMP_WORDS: Final = ("le", "ge")  # the comparisons a trigger can make (``pnl_percent``)
#: T-14 (goal contract ic-e2e-paper, design decision 8): the worst whole-position P&L change from repricing at spot
#: x 1.01 and x 0.99 (same IV, same clock) through the engine (``ofo.adjustment.gamma``), as a % of the margin blocked.
#: Evaluated ONLY in scenario mode (B2 review F1): the one choke point is ``adjustment_check.with_gamma``, which fills
#: ``StrategyState.gamma`` only when ``scenario_mode.current()`` is set. No figures (live mode, or no state builder)
#: -> T-14 answers ``T14_PENDING`` exactly as before; figures that could not be valued -> ``GAMMA_UNKNOWN``.
#: Reason codes: each is a catalogue template id (backend/ofo/errors/templates.py, ``adjust_trigger_*``). The
#: evaluator returns the code and its slots; ``reason_text`` renders it through render(), the one route to a user.
P: Final = "adjust_trigger_"
T14_PENDING: Final = f"{P}t14_pending"
ALREADY_TRUE: Final = f"{P}already_true"
GAMMA_UNKNOWN: Final = f"{P}gamma_unknown"  # T-14: the 1% repricing could not be done (no model, a leg without IV)
MARGIN_UNREADABLE: Final = f"{P}margin_unreadable"  # a margin that is not a finite number
GAMMA_MOVE_PCT: Final = Decimal(1)  # T-14: the spot move, % up and down
_HUNDRED: Final = Decimal(100)
#: every step of a comparison must be exact; a rounding there would be a wrong flag at the boundary
_EXACT: Final = Context(prec=200, traps=[Inexact, InvalidOperation, DivisionByZero, Overflow])
_SHOW: Final = Context(prec=60)


#: ``Hit.beyond``'s kind when the value rests on a delta taken as 1 (ADR-268 (1)): it rides the same path as the
#: ADR-268 (2) note to the flag, the stored record and the rule line; strike and points are unused (1, 0)
DELTA_TAKEN: Final = "delta_taken"


# ---- inputs ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ShortLeg:
    """One open SELL option leg: strike, absolute delta, last price (``None`` = not available)."""

    strike: Decimal
    abs_delta: Decimal | None
    ltp: Decimal | None
    kind: str | None = None  # "CE" / "PE" (ADR-268: T-01 breached side); None = unknown, no breach check
    expiry: datetime.date | None = None  # this leg's own expiry (#640: day rules judge it); None = not stated
    delta_taken: bool = False  # ADR-268 (1): abs_delta is 1 / 0 from the intrinsic price, not an engine delta
    #: ADR-360: "weekly" / "monthly" of this leg's own expiry; "" = not known; None = not stated (the state's)
    expiry_kind: str | None = None


@dataclass(frozen=True)
class CarryFigures:
    """The carry check's content (GC-IC1 1b, S-06): the whole-trade P&L (booked plus open legs) if spot gaps
    the carry gap setting (``other.carry_gap_percent``) up / down at the next session's open, valued by the engine
    (``ofo.adjustment.carry.gap_pnl``),
    and the broker-stated overnight margin. A figure not known is None with its reason code, never a zero."""

    up: Decimal | None
    down: Decimal | None
    gap_reason: str | None = None  # why up / down are None (a catalogue reason code)
    margin: Decimal | None = None  # the broker-stated margin; None = not stated (``margin_reason``)
    margin_reason: str | None = None
    next_open: datetime.datetime | None = None  # the time the gap figures are valued at
    gap_pct: Decimal | None = None  # the gap size in force (``other.carry_gap_percent``); None = not read
    #: where ``gap_pct`` came from (ADR-245, ``ofo.settings.layers``): "this strategy" / "your setting" / "default";
    #: None when not read
    gap_source: str | None = None
    #: why the gap setting could not be read (a ``layers`` reason code naming the layer; fail closed), else None
    gap_setting_reason: str | None = None


@dataclass(frozen=True)
class GammaFigures:
    """T-14's content (design decision 8): the whole-position P&L change if spot were ``GAMMA_MOVE_PCT`` % up / down
    NOW (same IVs, the same valuation clock ``at`` for the base and both moves), valued by the engine
    (``ofo.adjustment.gamma.gamma_figures``). Booked P&L cancels out of a change. Not known -> None with ``reason``
    (a catalogue reason code), never a zero."""

    up: Decimal | None
    down: Decimal | None
    reason: str | None = None
    at: datetime.datetime | None = None  # the one clock the base and both moves are valued at
    levels: tuple[Decimal, Decimal] | None = None  # (up level, down level) repriced at


@dataclass(frozen=True)
class HeldLeg:
    """One open option leg as S-02 reads it (GC-IC1 6a): its per-unit engine Greeks (``None`` = not available),
    BUY / SELL, its lots and its own contract's lot size (``None`` = not available)."""

    greeks: Greeks | None
    side: str
    lots: int
    lot: int | None = field(kw_only=True)


@dataclass(frozen=True)
class OpenLeg:
    """One open option leg as T-05 / T-06b / T-08 read it (ADR-280): CE / PE, BUY / SELL, strike, lots, the entry
    price, the last price per unit and its own contract's lot size (``None`` = not available)."""

    kind: str  # "CE" / "PE"
    side: str  # "BUY" / "SELL"
    strike: Decimal
    lots: int
    entry: Decimal | None
    ltp: Decimal | None
    lot: int | None = field(kw_only=True)
    expiry: datetime.date | None = None  # this leg's own expiry (ADR-360: T-08 judges it); None = the trade's


@dataclass(frozen=True)
class StrategyState:
    """Everything the triggers read. Every input that can be missing is Optional (``None`` = not available)."""

    expiry_kind: ExpiryKind
    days_left: int | None = None
    hhmm: str | None = None  # IST clock time "HH:MM" of this check
    spot: Decimal | None = None
    shorts: tuple[ShortLeg, ...] = ()
    pnl: Decimal | None = None  # whole trade, open legs at LTP plus booked
    #: ADR-294 (2): ``pnl`` after charges, from ``extremes_charges.book_after_charges`` only (the app fills it); None +
    #: a reason code = not available. No rule reads it: it is words for the target alert.
    pnl_after: Decimal | None = None
    pnl_after_reason: str | None = None
    #: ADR-362 (proposed): an expired leg waits for its settlement price, so ``pnl`` and every figure of the whole trade
    #: are None for THAT reason: the rules that need them say so (``WAITING_SETTLEMENT``)
    waiting_settlement: bool = False
    max_loss: Decimal | str | None = None  # Decimal, UNLIMITED or None: the LIVE legs' (ADR-266 "loss above max loss")
    #: ADR-330 (1): the max loss of the trade AS ENTERED (the stored stop base), the one the "% of max loss" stop (T-06)
    #: is compared against and its due-day tighten amount is worked out from. None = no base = T-06 not checked; it
    #: never falls back to the live ``max_loss``.
    stop_max_loss: Decimal | str | None = None
    max_profit: Decimal | str | None = None
    max_profit_at_zero: bool = False  # #692: max_profit is only the value with the index at 0; words only, no rule
    margin: Decimal | None = None  # None = the broker did not state it
    #: B2: True when the margin reply could not be read (``margin_block`` state "failed", or a figure that is not a
    #: number); T-14 then says "could not be read" rather than "not available". Either way ``margin`` is None.
    margin_unreadable: bool = False
    premium_left: Decimal | None = None
    adjustment_cost: Decimal | None = None  # ADR-221: the cheapest offered approach's Compare cost
    adjustment_approach: str | None = None  # that approach's id (A-xx), named on the T-19 flag
    adjustment_cost_reason: str | None = None  # why no cost: a catalogue reason code (``adjust_trigger_*``)
    adjustment_unpriced: int = 0  # offered approaches left out because they could not be priced
    atm_iv: Decimal | None = None
    entry_atm_iv: Decimal | None = None
    day_open: Decimal | None = None
    prev_close: Decimal | None = None
    adjustments_used: int | None = None
    basket_count: int | None = None  # ADR-258 / ADR-358: the starting point's number; None = ``adjustments_used``
    #: ADR-358: the user's "Warn again": after an adjustment nothing is held as already true (ADR-258, ADR-296)
    warn_again: bool = False
    expiry_pnl_at_spot: Decimal | None = None  # T-02: whole-trade P&L at expiry if spot stays here
    tighten_percent: Decimal | None = None  # the due day rule's X ("Tighten every trigger by X%")
    prices_fresh: bool | None = None  # T-21: True only when the prices are fresh; None = unknown
    #: GC-IC1 1b: today's carry day kinds (``carry_day_kinds``: "beforeWeekend" / "beforeHoliday"); None = the
    #: holiday list is not known for the days it needs (never assumed a session)
    carry_days: frozenset[str] | None = None
    carry: CarryFigures | None = None  # the carry check's figures; None = not computed (no carry rule due)
    #: ADR-358 ``adjustments.missed_time_exit`` = "Stay quiet": a dated time exit whose day passed is not met. False is
    #: the registry default ("Alert me once", ADR-351)
    missed_exit_quiet: bool = False
    #: T-14's 1% repricing; None = not computed (live mode: ``with_gamma`` fills it in scenario mode only), so T-14
    #: answers ``T14_PENDING`` as before the formula existed
    gamma: GammaFigures | None = None
    #: GC-IC1 6a (ADR-240 (3)): every open option leg with its engine Greeks (S-02); None = the legs were not read
    held: tuple[HeldLeg, ...] | None = None
    today: datetime.date | None = None  # the IST session date of this check (S-12); None = not known
    entry_day: datetime.date | None = None  # the IST date the strategy was entered (first order); None = not known
    #: GC-IC1 4c (A-37, ADR-242): the user's active level watches, read on the rebuild with the gate load (never per
    #: check); () = none set
    watches: tuple[level_watch.LevelWatch, ...] = ()
    #: REQ-167 AC-4: the situation settings in force (``other.situation_net_delta_per_lot`` for S-02,
    #: ``other.situation_big_win_percent`` for S-12); None = not read, so that situation answers not checked
    s02_delta_per_lot: Decimal | None = None
    s12_percent: Decimal | None = None
    #: ADR-280: the 12 new iron condor triggers' inputs (the app fills them; None = not read, so "not checked")
    open_legs: tuple[OpenLeg, ...] | None = None
    underlying: str | None = None  # "NIFTY" / "SENSEX"
    entry_spot: Decimal | None = None
    expiry: datetime.date | None = None
    expiry_mode: ExpiryMode = ExpiryMode.EACH_LEG  # ADR-360: by which expiry each sold leg is judged
    #: the nearest leg's expiry, bought or sold (``expiry`` is the nearest SOLD leg's, ADR-360); None = not stated
    first_expiry: datetime.date | None = None
    available_margin: Decimal | None = None  # Zerodha equity net available
    vix: Decimal | None = None
    vix_prev_close: Decimal | None = None
    vix_percentile: Decimal | None = None  # 0-100 over the last 250 trading days (ADR-277 (2))
    adx: Decimal | None = None  # ADX(14) on daily index candles
    #: contract step 3 (ADR-245/247/250/251): the stop lines in force, from ``settings_in_force.stops_of`` ONLY (the
    #: evaluator owns no stop value). REQUIRED, no default: a caller that forgets the stops cannot build a state; None
    #: = not supplied, so the stop answers "not checked" (``sl.STOPS_NOT_SUPPLIED``), never a pass
    stops: sl.StopsInForce | None = field(kw_only=True)


# ---- results ---------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Hit:
    """One trigger's exact comparison."""

    trigger_id: str
    value: Decimal | str
    threshold: Decimal | str
    cmp: Cmp
    fired: bool
    #: ADR-268 (2): (short kind, strike, points spot is past it) when spot is at/beyond a short; the line names it
    beyond: tuple[str, Decimal, Decimal] | None = None
    #: D-58: T-01 only, "CE" / "PE": the side whose short is nearest spot (the tested side); None = not known
    side: str | None = None
    at: datetime.date | None = None  # ADR-360: the sold leg's own expiry, when judged by another than state.expiry
    #: ADR-351: T-10b only, the plan time exit's own date when it has passed; the alert's words say so
    passed_on: datetime.date | None = None


@dataclass(frozen=True)
class Flag:
    """The rule fired: "Your rule was triggered" / "Adjustment opportunity detected"."""

    rule_id: str
    trigger_id: str
    stage_name: str | None
    value: Decimal | str
    threshold: Decimal | str
    cmp: Cmp
    members: tuple[Hit, ...] = ()
    #: ADR-268 (2): (short kind, strike, points spot is past it) when spot is at/beyond a short; the line names it
    beyond: tuple[str, Decimal, Decimal] | None = None


@dataclass(frozen=True)
class NotChecked:
    """Data missing or not evaluable: never passed (REQ-160 AC-3)."""

    rule_id: str
    trigger_id: str
    code: str
    slots: tuple[tuple[str, object], ...] = ()


@dataclass(frozen=True)
class AlreadyTrue:
    """"Already true when tracking started" (F-71)."""

    rule_id: str
    trigger_id: str
    value: Decimal | str
    threshold: Decimal | str
    code: str = ALREADY_TRUE
    cmp: Cmp | None = None  # GC-ADJ2 step 5: the lead trigger's comparison, as a Flag carries it
    #: ADR-268 (2): (short kind, strike, points spot is past it) when spot is at/beyond a short; the line names it
    beyond: tuple[str, Decimal, Decimal] | None = None
    #: ADR-258: the adjustment basket whose fill is the starting point (0 = the entry: "when tracking started")
    after: int = 0


def reason_text(code: str, slots: tuple[tuple[str, object], ...] = ()) -> str:
    """The user text of a reason code (NotChecked, AlreadyTrue, withheld), from the catalogue."""
    return render(code, **dict(slots)).what_happened


Result = Flag | NotChecked | AlreadyTrue


@dataclass(frozen=True)
class RuleValue:
    """One checked rule's value at this check, true AND false (GC-ALERT1: the alert gate reads values, not flags).

    Given for a Flag and for a rule evaluated false (``clear``) whose lead trigger has a value; never for NotChecked
    or AlreadyTrue (F-71: a condition true at entry is not a crossing). ``later`` = the lead trigger's limits at the
    later stages of this expiry kind, tightened as the current one is (a stage with no value is left out).
    """

    rule_id: str
    trigger_id: str
    value: Decimal | str
    threshold: Decimal | str
    cmp: Cmp
    fired: bool
    members: int = 1  # how many triggers the rule combines
    later: tuple[Decimal | str, ...] = ()
    yes_no: bool = False  # a day rule (GC-IC1 1a): the gate reads it yes/no, never on a ladder
    approaches: tuple[str, ...] = ()  # a day rule's approaches the record names (A-28 tested spread, A-27 far short)
    carry: CarryFigures | None = None  # a carry check's figures the record carries (GC-IC1 1b)
    #: ADR-268 (2): (short kind, strike, points spot is past it) when spot is at/beyond a short; the line names it
    beyond: tuple[str, Decimal, Decimal] | None = None
    #: item 88: every compared member of the rule (empty: a yes/no rule, its one comparison is the fields above)
    hits: tuple[Hit, ...] = ()


@dataclass(frozen=True)
class LimitNow:
    """ADR-304 / GC-ICFIX u113: the limit a rule acts on for THIS trade now, from the evaluator's own path
    (``limits_now``).
    ``threshold`` = the limit compared against now (stage, plan Target / Stop and expiry-day tightening applied; for the
    credit line the multiple); ``amount`` = a stop's rupee loss where the evaluator has one; ``later`` = the values of
    the later stages; ``tightened_by`` = the tightening X % when it is applied now; ``reason`` = the evaluator's own
    NotChecked code (``state`` "not_checked"); "already_true" = the rule is true but held since tracking started."""

    rule_id: str
    trigger_id: str
    threshold: Decimal | None
    amount: Decimal | None
    later: tuple[Decimal, ...]
    tightened_by: Decimal | None
    state: Literal["checked", "not_checked", "already_true"]
    reason: str | None
    slots: tuple[tuple[str, object], ...] = ()  # the reason's values, for its catalogue text
    after: int = 0  # ADR-296: an "already_true" row's adjustment number (the result's own ``after``; 0 = the entry)


@dataclass(frozen=True)
class Evaluation:
    stage_name: str | None
    stage_index: int | None
    results: tuple[Result, ...]
    memory: dict[str, dict[str, bool]]
    clear: tuple[str, ...] = ()  # rule ids evaluated false at this check
    withheld: str | None = None  # T-21: why no suggestion is made
    notes: tuple[str, ...] = field(default=())
    values: tuple[RuleValue, ...] = ()  # every checked rule's value, true and false (additive, GC-ALERT1)
    limits: tuple[LimitNow, ...] = ()  # the limits now of the target and stop rules, on EVERY path (``limits_now``)


# ---- body ------------------------------------------------------------------------------------------------------------
def body_from_fixture(playbooks: Mapping, family: str) -> dict:
    """The v1 body of ``family`` from ``_playbooks.json`` data (the one derivation; the seed and the tests use it)."""
    fam = playbooks["families"][family]
    greyed = {g["id"]: g["reason"] for g in fam["triggers_greyed"]}
    own = fam.get("trigger_values", {})
    triggers = {}
    for tid, t in playbooks["triggers"].items():
        entry = {"on": tid in fam["triggers_on"], "label": t["label"], "unit": t["unit"], "cmp": t["cmp"],
                 "data": t["data"],
                 "weekly": _copy(own.get(tid, {}).get("weekly") or t["weekly"]),
                 "monthly": _copy(own.get(tid, {}).get("monthly") or t["monthly"])}
        if tid in greyed:
            entry["greyed"] = greyed[tid]
        triggers[tid] = entry
    body = {
        "schema": 1,
        "strategy_type": family,
        "status": "approved" if fam["status"] == "APPROVED" else "draft",
        "stages": {k: [dict(s) for s in v] for k, v in playbooks["stages"].items()},
        "triggers": triggers,
        "rules": [{"id": tid, "any_of": [tid]} for tid in fam["triggers_on"]],
        "tightened": list(playbooks["tightened_by_day_rule"]),
        "day_rules": [dict(r) for r in fam.get("day_rules", playbooks["day_rules"])],
        "situations": [{"id": sid, **s} for sid, s in playbooks["situations"].items()],
        "guards": {**playbooks["guards"], **fam.get("guards", {})},  # a family may state its own (ADR-216, ic)
        "approaches": {k: [dict(x) if isinstance(x, dict) else x for x in v] for k, v in fam["approaches"].items()},
    }
    validate_body(body)
    return body


def _copy(values: list | None) -> list | None:
    return None if values is None else list(values)


def _no_floats(value: object, path: str) -> None:
    if isinstance(value, float):
        raise ValueError(f"a float is not allowed in a playbook body ({path} = {value!r}); write a decimal string")
    if isinstance(value, Mapping):
        for k, v in value.items():
            _no_floats(v, f"{path}.{k}")
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _no_floats(v, f"{path}[{i}]")


def _is_value(text: object, tid: str) -> bool:
    if not isinstance(text, str):
        return False
    if text == "":
        return True
    if tid == "T-10b":
        return len(text) == 5 and text[2] == ":" and text[:2].isdigit() and text[3:].isdigit()  # noqa: PLR2004
    try:
        return Decimal(text).is_finite()
    except InvalidOperation:
        return False


def validate_body(body: Mapping) -> None:  # noqa: C901, PLR0912 - one check per shape rule, kept flat
    """Refuse a body the evaluator cannot read exactly (fail closed): ValueError naming what is wrong."""
    _no_floats(body, "body")
    if body.get("schema") != 1:
        raise ValueError(f"unsupported playbook body schema {body.get('schema')!r}")
    stages = body.get("stages")
    if not isinstance(stages, Mapping) or set(stages) != {"weekly", "monthly"}:
        raise ValueError("stages must hold exactly 'weekly' and 'monthly'")
    for kind, rows in stages.items():
        if not rows:
            raise ValueError(f"{kind} has no stage")
        for s in rows:
            if not isinstance(s.get("name"), str) or not isinstance(s.get("from"), int) or \
                    not (s.get("to") is None or isinstance(s.get("to"), int)):
                raise ValueError(f"{kind} stage {s!r} needs a name, an int 'from' and an int or null 'to'")
    for tid, t in body.get("triggers", {}).items():
        for kind in ("weekly", "monthly"):
            values = t.get(kind)
            if values is None:
                continue
            if not isinstance(values, list) or len(values) != len(stages[kind]):
                raise ValueError(f"trigger {tid}: {kind} has {len(values) if isinstance(values, list) else values!r} "
                                 f"values for {len(stages[kind])} stages")
            for v in values:
                if not _is_value(v, tid):
                    raise ValueError(f"trigger {tid}: {kind} value {v!r} is not a decimal string")
    for rule in body.get("rules", []):
        kinds = [k for k in ("any_of", "all_of") if k in rule]
        if not isinstance(rule.get("id"), str) or len(kinds) != 1 or not rule[kinds[0]] or \
                not all(isinstance(m, str) for m in rule[kinds[0]]):
            raise ValueError(f"rule {rule!r} needs an id and exactly one non-empty any_of or all_of list")


def stage_of(body: Mapping, kind: ExpiryKind, days_left: int) -> int | None:
    """The stage whose from..to (inclusive; to None = open) covers ``days_left``; None when none does."""
    for i, s in enumerate(body["stages"][kind]):
        if days_left >= s["from"] and (s["to"] is None or days_left <= s["to"]):
            return i
    return None


# ---- one trigger -----------------------------------------------------------------------------------------------------
class _Missing(Exception):
    """A trigger cannot be checked: ``code`` is the reason code, ``slots`` its values."""

    def __init__(self, code: str, **slots: object) -> None:
        super().__init__(code)
        self.code = code
        self.slots = tuple(sorted(slots.items()))


def _need(value, what: str):
    if value is None:
        raise _Missing(f"{P}missing_{what}")
    return value


@dataclass(frozen=True)
class _Ctx:
    body: Mapping
    state: StrategyState
    stage: int | None
    stage_name: str | None
    gap_until: str = ""  # set by _outcomes from evaluate's required gap_until (never read before)
    #: ADR-360 (8): the one expiry whose sold legs this question is about; None = the trade has one
    leg: datetime.date | None = None


_STAGE_NAME_MAX = 80  # the PlaybookName slot's bound
_STAGE_FALLBACK = "current"


def stage_words(name: object) -> str:
    """The stage's name for the refusal sentence; a missing or unusable name reads "current", never a gap or a brace."""
    if not isinstance(name, str):
        return _STAGE_FALLBACK
    name = name.strip()
    if not name or len(name) > _STAGE_NAME_MAX or '"' in name or "{" in name or "}" in name:
        return _STAGE_FALLBACK
    return name


def _limit(c: _Ctx, tid: str) -> Decimal | str:
    """This stage's value of ``tid``, tightened by the due day rule when ``tid`` is a tightened trigger."""
    t = c.body["triggers"][tid]
    values = t.get(c.state.expiry_kind)
    if values is None:
        raise _Missing(f"{P}no_expiry_values")
    if c.stage is None:
        if c.state.days_left is None:
            raise _Missing(f"{P}missing_days_left")
        raise _Missing(f"{P}no_stage", days=c.state.days_left)
    raw = values[c.stage]
    if raw == "":
        raise _Missing(f"{P}no_stage_value", stage=stage_words(c.stage_name))
    if tid == "T-10b":
        return raw
    return _tightened(c, tid, Decimal(raw), t.get("cmp", "le"))


def _tighten_of(c: _Ctx, tid: str) -> Decimal | None:
    """The due day rule's X % when ``tid`` is a tightened trigger (the test ``_tightened`` and ``limits_now`` share)."""
    pct = c.state.tighten_percent
    return pct if pct is not None and tid in c.body.get("tightened", ()) else None


def _tightened(c: _Ctx, tid: str, lim: Decimal, cmp: str) -> Decimal:
    """``lim`` tightened by the due day rule's X % when ``tid`` is a tightened trigger (one rule for every trigger
    and for the stop lines in force)."""
    pct = _tighten_of(c, tid)
    if pct is not None:
        with localcontext(_EXACT):
            lim = lim * (1 + pct / _HUNDRED) if cmp == "le" else lim * (1 - pct / _HUNDRED)
    return lim


def _exact(tid: str, num: Decimal, den: Decimal, lim: Decimal, cmp: Cmp) -> Hit:
    """value = num / den (den > 0) against ``lim``, exact and inclusive (the one comparison every trigger and day
    rule uses)."""
    fired = isinstance(pnl_percent(num, den, lim, cmp), Met)  # the stand-alone check; a bad figure never fires
    with localcontext(_SHOW):
        value = num / den
    return Hit(tid, value, lim, cmp, fired)


def _ctx_for(c: _Ctx, expiry: datetime.date | None) -> _Ctx:
    """ADR-360: ``c`` as a sold leg of ``expiry`` is judged: its own weekly / monthly numbers, its own days left, so its
    own stage, and the expiry-day tightening only when THAT expiry is today. A kind not known -> no days left, never the
    other leg's table. The state's own expiry (or none stated) is ``c`` itself."""
    s = c.state
    if expiry is None or expiry == s.expiry:
        return c
    today = _need(s.today, "today")
    own = next((x.expiry_kind for x in s.shorts or () if x.expiry == expiry and x.expiry_kind is not None), None)
    known = s.days_left is not None if own is None else bool(own)
    state = dataclasses.replace(s, expiry=expiry, expiry_kind=own or s.expiry_kind,
                                days_left=(expiry - today).days if known else None,
                                tighten_percent=s.tighten_percent if is_expiry_day(today, expiry) else None)
    return dataclasses.replace(_context(c.body, state), gap_until=c.gap_until, leg=c.leg)


def _legs_of(c: _Ctx, legs: tuple) -> tuple:
    """The sold legs this question is about: those judged by ``c.leg``; all of them when the trade has one expiry."""
    if c.leg is None:
        return legs
    return tuple(x for x in legs if judged_expiry(x.expiry, c.state.expiry, c.state.expiry_mode) == c.leg)


def _by_own_expiry(c: _Ctx, legs: tuple, judge: Callable[[_Ctx, tuple], Hit]) -> Hit:
    """ADR-360: ``judge`` on the sold legs of the ONE expiry this question is about, under that expiry's own limits
    (``_ctx_for``). Two expiries never meet in one answer: ``_leg_questions`` asks once for each, so a leg that is
    true, or cannot be read, says nothing about the other (ADR-360 (8))."""
    own = _legs_of(c, legs)
    if not own:
        raise _Missing(f"{P}no_short_leg")
    hit = judge(_ctx_for(c, c.leg), own)
    return hit if c.leg in (None, c.state.expiry) else dataclasses.replace(hit, at=c.leg)


def _compare(c: _Ctx, tid: str, num: Decimal, den: Decimal = Decimal(1), *, breached: bool = False) -> Hit:
    """value = num / den (den > 0) against this stage's limit, exact and inclusive."""
    cmp = c.body["triggers"][tid].get("cmp")
    if cmp not in CMP_WORDS:  # #764: never "checked, not met" on a word unknown
        if not breached:  # ADR-268: a breached short is never "not checked"; T-01 reads "within", so "le"
            raise _Missing(f"{P}not_evaluated")
        cmp = "le"
    return _exact(tid, num, den, _limit(c, tid), cmp)  # type: ignore[arg-type]


def _shorts(s: StrategyState) -> tuple[ShortLeg, ...]:
    if not s.shorts:
        raise _Missing(f"{P}no_short_leg")
    return s.shorts


def short_gap_pct(spot: Decimal, shorts: tuple[ShortLeg, ...]) -> tuple[Decimal, Decimal]:
    """T-01's measure, "spot within this % of a short strike": (num, den) of the NEAREST short's |strike - spot| x 100
    / spot, kept as a fraction for the exact comparison. One function: T-01 and the expiry-day close rule use it."""
    near = min(abs(x.strike - spot) for x in shorts)  # ambiguous (two shorts): the nearest one
    return near * _HUNDRED, spot


def nearest_short_side(spot: Decimal, shorts: tuple[ShortLeg, ...]) -> str | None:
    """D-58: the tested side, "CE" or "PE": the kind of the short nearest spot; ``BOTH_SIDES`` when a call and a put
    short are exactly equally near (``approaches.nearer_side``, as ``tested_side``). None when no short states its
    kind, or the nearest one does not."""
    if not shorts:
        return None
    gap = min(abs(x.strike - spot) for x in shorts)
    near = {x.kind: x.strike for x in shorts if abs(x.strike - spot) == gap and x.kind in ("CE", "PE")}
    if len(near) == 2:  # noqa: PLR2004 - a call and a put short
        return {CALL: "CE", PUT: "PE"}.get(nearer_side(near["CE"], near["PE"], spot), BOTH_SIDES)
    return next(iter(near), None)


def short_breached(spot: Decimal, shorts: tuple[ShortLeg, ...]) -> ShortLeg | None:
    """ADR-268 (2): the short spot is AT or BEYOND (in the money): a CE with spot >= strike, a PE with spot <= strike.
    The deepest one when several; None when none (or no short states its kind)."""
    hit = [x for x in shorts if (x.kind == "CE" and spot >= x.strike) or (x.kind == "PE" and spot <= x.strike)]
    return max(hit, key=lambda x: abs(spot - x.strike)) if hit else None


def _t01(c: _Ctx) -> Hit:
    _need(c.state.spot, "spot")
    hit = _by_own_expiry(c, _shorts(c.state), _t01_of)
    both = nearest_short_side(c.state.spot, c.state.shorts) == BOTH_SIDES  # type: ignore[arg-type]
    if not both:
        return hit
    # never one side of a tie, whichever week fired: neither the side nor a breached short's own kind (the leg order)
    beyond = hit.beyond if hit.beyond is None else (BOTH_SIDES, *hit.beyond[1:])
    return dataclasses.replace(hit, side=BOTH_SIDES, beyond=beyond)


def _t01_of(c: _Ctx, shorts: tuple[ShortLeg, ...]) -> Hit:
    spot = _need(c.state.spot, "spot")
    b = short_breached(spot, shorts)
    hit = dataclasses.replace(_compare(c, "T-01", *short_gap_pct(spot, shorts), breached=b is not None),
                              side=nearest_short_side(spot, shorts))
    if b is None:
        return hit
    beyond = (str(b.kind), b.strike, abs(spot - b.strike))
    if not hit.fired:  # ADR-268 (2): at or beyond the strike flags, whatever the % gap (no distance left: value 0)
        return Hit("T-01", Decimal(0), hit.threshold, hit.cmp, True, beyond, hit.side)
    return dataclasses.replace(hit, beyond=beyond)


def _t01b(c: _Ctx) -> Hit:
    spot = _need(c.state.spot, "spot")
    return _by_own_expiry(c, _shorts(c.state),
                          lambda own, shorts: _compare(own, "T-01b", min(abs(x.strike - spot) for x in shorts)))


def _t02(c: _Ctx) -> Hit:
    pnl = _need(c.state.expiry_pnl_at_spot, "expiry_pnl")
    return Hit("T-02", pnl, Decimal(0), "lt", pnl < 0)


def sold_leg_delta(shorts: tuple[ShortLeg, ...]) -> Decimal | None:
    """T-03's measure, the sold legs' delta: the largest absolute delta (ambiguous, two shorts); None when no short is
    held or any short has no delta (never a partial answer). One function: T-03 and the guided builder's entry-guide
    line (ADR-300) both read it, so the entry warning and the later rule agree on the same number."""
    if not shorts or any(x.abs_delta is None for x in shorts):
        return None
    return max(x.abs_delta for x in shorts)


def _t03(c: _Ctx) -> Hit:
    return _by_own_expiry(c, _shorts(c.state), _t03_of)


def _t03_of(c: _Ctx, shorts: tuple[ShortLeg, ...]) -> Hit:
    delta = sold_leg_delta(shorts)
    if delta is None:
        raise _Missing(f"{P}missing_short_delta")
    hit = _compare(c, "T-03", delta)
    if delta == 1 and any(x.delta_taken and x.abs_delta == delta for x in shorts):
        return dataclasses.replace(hit, beyond=(DELTA_TAKEN, Decimal(1), Decimal(0)))
    return hit


def _finite(value, what: str) -> Decimal:
    value = _need(value, what)
    if value == UNLIMITED:
        raise _Missing(f"{P}{what}_not_finite")
    if value == 0:  # ADR-350: zero is its own reason, never "unlimited"
        raise _Missing(f"{P}{what}_zero")
    if value < 0:  # ADR-350: the ratios refuse a negative denominator (an uncaught ValueError before)
        raise _Missing(f"{P}{what}_negative")
    return value


def _t07(c: _Ctx) -> Hit:
    pnl = _need(c.state.pnl, "pnl")
    return _compare(c, "T-07", *ratios.profit_pct_of_max_profit(pnl, _finite(c.state.max_profit, "max_profit")))


def short_premium(shorts: tuple[ShortLeg, ...]) -> Decimal:
    """T-09's measure, "short premium at or below Rs X": the lowest short LTP; any short unpriced -> not checked.
    One function: T-09 and the expiry-day close rule's A-27 (catalogue: T-09 -> A-27) use it."""
    prices = [x.ltp for x in shorts]
    if any(p is None for p in prices):
        raise _Missing(f"{P}missing_short_price")
    return min(p for p in prices if p is not None)


def _t09(c: _Ctx) -> Hit:
    return _by_own_expiry(c, _shorts(c.state), lambda own, shorts: _compare(own, "T-09", short_premium(shorts)))


def trade_expiry_day(state: StrategyState) -> datetime.date | None:
    """ADR-360: the expiry this trade's expiry-day rules act on (``approaches.expiry_day_of`` on the state's legs)."""
    sold = [x.expiry or state.expiry for x in state.shorts or ()]
    return expiry_day_of(state.today, state.expiry, [d for d in sold if d is not None], state.expiry_mode)


def _any_stage_value(trigger: Mapping) -> bool:
    """True when the trigger holds a value in at least one stage of either expiry kind."""
    return any(x not in ("", None) for kind in ("weekly", "monthly") for x in (trigger.get(kind) or ()))


def _t10b(c: _Ctx) -> Hit:
    hhmm = _need(c.state.hhmm, "clock")
    today = _need(c.state.today, "today")
    _need(c.state.expiry, "expiry")
    expiry = _need(trade_expiry_day(c.state), "expiry")
    c = _ctx_for(c, expiry)  # ADR-360: the stage of the sold leg whose expiry day this is (or is waited for)
    parts = time_exit_parts(c.body.get("guards", {}).get("time_exit"))
    if parts is not None:  # ADR-330 (7): the plan's own time always; its date only picks the day (blank = expiry)
        if parts[1] == ON_EXPIRY:
            if c.state.days_left is not None:  # #860: the plan's own time is the limit; an unknown kind (no days left)
                _limit(c, "T-10b")  # must not hold it back. A stage with no T-10b value does not apply the rule
            elif not _any_stage_value(c.body["triggers"]["T-10b"]):  # FR F3 nit: an unknown kind still answers
                raise _Missing(f"{P}no_expiry_values")  # "not checked" when the trigger holds no value in ANY stage
            if not is_expiry_day(today, expiry):  # ADR-310 (2)
                raise _Missing(f"{P}waits_expiry_day", day=expiry)
        tell = not c.state.missed_exit_quiet
        due = time_exit_due(today, hhmm, resolve_on(parts[1], expiry), parts[0], tell_missed=tell)
        passed = passed_day(today, resolve_on(parts[1], expiry)) if tell and parts[1] != ON_EXPIRY else None
        return Hit("T-10b", hhmm, parts[0], "ge", due, passed_on=passed)
    lim = _limit(c, "T-10b")  # no time exit in the plan: the playbook's stage value
    if not is_expiry_day(today, expiry):  # ADR-310 (2): a time exit with no date of its own acts on expiry day only
        raise _Missing(f"{P}waits_expiry_day", day=expiry)
    return Hit("T-10b", hhmm, lim, "ge", hhmm >= lim)


def _t11(c: _Ctx) -> Hit:
    now = _need(c.state.atm_iv, "atm_iv")
    then = _need(c.state.entry_atm_iv, "entry_atm_iv")
    return _compare(c, "T-11", abs(now - then) * _HUNDRED)


def _t13(c: _Ctx) -> Hit:
    hhmm = _need(c.state.hhmm, "clock")
    if hhmm > c.gap_until:
        raise _Missing(f"{P}gap_after_open", until=c.gap_until)
    prev = _need(c.state.prev_close, "prev_close")
    if prev <= 0:
        raise _Missing(f"{P}prev_close_not_positive")
    return _compare(c, "T-13", abs(_need(c.state.day_open, "day_open") - prev) * _HUNDRED, prev)


#: Rules that count the strategy's own adjustments (the playbook row has cmp ""): the baseline restarts at each
#: adjustment (ADR-258), so the check that reaches the count is itself the baseline and "already true" would hide it.
COUNTER_RULES = frozenset({"T-18"})
TIME_TRIGGERS = frozenset({sl.TRIGGER_TIME_EXIT})  # ADR-283 (2): a clock-time rule is never "already true"


def never_held(body: Mapping) -> frozenset[str]:
    """Rule ids never held at a starting point: the counter rules (#662), every plan exit (ADR-330 (47)) and every rule
    with a clock-time trigger
    (ADR-283 (2): T-10b, or a playbook trigger whose unit is "time"): once its time has passed it warns."""
    trigs = body.get("triggers") or {}
    timed = TIME_TRIGGERS | {t for t, v in trigs.items() if isinstance(v, Mapping) and v.get("unit") == "time"}
    # Lane J gap 4 (REQ-170 AC-5): a loss stop already true at the starting point is not "already true": it alerts
    return COUNTER_RULES | sl.plan_exit_rule_ids(body) | {r["id"] for r in body.get("rules", [])
                                                           if timed & set(r.get("any_of") or r.get("all_of") or ())}


def _t18(c: _Ctx) -> Hit:
    used = _need(c.state.adjustments_used, "adjustments_used")
    mx = c.body.get("guards", {}).get("max_adjustments")
    if not isinstance(mx, int):
        raise _Missing(f"{P}missing_max_adjustments")
    return Hit("T-18", Decimal(used), Decimal(mx), "ge", used >= mx)


def _t19(c: _Ctx) -> Hit:
    left = _need(c.state.premium_left, "premium_left")
    if left < 0:
        raise _Missing(f"{P}net_long_premium")
    cost = c.state.adjustment_cost
    if cost is None:  # ADR-221: no approach offered / none priceable -> not checked, with that reason
        raise _Missing(c.state.adjustment_cost_reason or f"{P}missing_adjustment_cost")
    try:
        pair = ratios.premium_left_per_cost(left, cost)
    except ValueError:
        raise _Missing(f"{P}cost_not_positive") from None
    return _compare(c, "T-19", *pair)


def t14_margin(margin: object, unreadable: bool = False) -> Decimal:
    """The margin blocked T-14 divides by; absent, unreadable or not positive -> not checked (never a pass, never a
    division error)."""
    if margin is None:
        raise _Missing(MARGIN_UNREADABLE if unreadable else f"{P}missing_margin")
    if not isinstance(margin, Decimal) or not margin.is_finite():
        raise _Missing(MARGIN_UNREADABLE)
    if margin <= 0:
        raise _Missing(f"{P}margin_not_positive")
    return margin


def _t14(c: _Ctx) -> Hit:
    """The worst of the up and down 1% P&L changes, as a loss % of the margin blocked, >= this stage's value."""
    g = c.state.gamma
    if g is None:  # not computed: live mode (scenario-only, review F1), so "not checked yet" exactly as before
        raise _Missing(T14_PENDING)
    if g.reason is not None or g.up is None or g.down is None:
        raise _Missing(g.reason or GAMMA_UNKNOWN)
    margin = t14_margin(c.state.margin, c.state.margin_unreadable)
    worst = min(g.up, g.down)
    with localcontext(_EXACT):
        num = -worst * _HUNDRED
    return _compare(c, "T-14", num, margin)


# ---- ADR-280: the 12 new iron condor triggers -------------------------------------------------------------------
def _t04(c: _Ctx) -> Hit:
    """ADR-280 (1), ADR-348: |net delta| / units of the largest leg (S-02's engine measure), >= the limit."""
    held = c.state.held
    if not held or any(x.greeks is None for x in held):
        raise _Missing(MISSING_LEG_DELTA)  # never a missing delta read as 0
    _need_lot_sizes(held)
    try:
        pair = ratios.net_delta_per_lot(tuple((x.greeks, Action(x.side), x.lots, x.lot) for x in held if x.greeks))
    except ValueError:
        raise _Missing(MISSING_LEG_DELTA) from None
    return _compare(c, "T-04", *pair)


def _need_lot_sizes(legs: Sequence[HeldLeg | OpenLeg]) -> None:
    """Every leg's own lot size is known; one that is not -> not checked, never another leg's lot size."""
    if any(type(x.lot) is not int or x.lot <= 0 for x in legs):
        raise _Missing(f"{P}missing_lot_size")


def _open_legs(c: _Ctx) -> tuple[OpenLeg, ...]:
    legs = c.state.open_legs
    if not legs:
        raise _Missing(f"{P}missing_open_legs")
    _need_lot_sizes(legs)
    return legs


def _t05(c: _Ctx) -> Hit:
    """ADR-280 (2): the larger side's value / the smaller's (SELL LTP - BUY LTP, x units, per CE / PE side)."""
    legs = _open_legs(c)
    if any(x.ltp is None for x in legs):
        raise _Missing(f"{P}missing_leg_price")
    try:
        pair = ratios.side_value_ratio(tuple((x.kind, Action(x.side), x.lots, x.lot, x.ltp) for x in legs))
    except ValueError:
        raise _Missing(f"{P}side_value_not_positive") from None
    return _compare(c, "T-05", *pair)


def _t06b(c: _Ctx) -> Hit:
    """ADR-280 (3): loss (max(-pnl, 0)) / the credit received (net entry premium x units); no credit -> not checked."""
    legs = _open_legs(c)
    if any(x.entry is None for x in legs):
        raise _Missing(f"{P}missing_leg_entry")
    pnl = _need(c.state.pnl, "pnl")
    try:
        credit = ratios.credit_received(tuple((Action(x.side), x.lots, x.lot, x.entry) for x in legs))
        pair = ratios.loss_per_credit(pnl, credit)
    except ValueError:
        raise _Missing(f"{P}no_credit") from None
    return _compare(c, "T-06b", *pair)


def _t08(c: _Ctx) -> Hit:
    """ADR-280 (4): the highest LTP / entry over the SOLD legs (the largest fraction, compared unrounded)."""
    legs = c.state.open_legs
    if legs is None:
        raise _Missing(f"{P}missing_open_legs")
    sold = _legs_of(c, tuple(x for x in legs if x.side == Action.SELL.value))
    if not sold:
        raise _Missing(f"{P}no_short_leg")
    if any(x.ltp is None for x in sold):
        raise _Missing(f"{P}missing_short_price")
    if any(x.entry is None for x in sold):
        raise _Missing(f"{P}missing_leg_entry")
    if any(x.entry <= 0 for x in sold if x.entry is not None):
        raise _Missing(f"{P}entry_not_positive")
    return _by_own_expiry(c, sold, _t08_of)


def _t08_of(c: _Ctx, sold: tuple[OpenLeg, ...]) -> Hit:
    ltp, entry = max(((x.ltp, x.entry) for x in sold), key=lambda p: Fraction(p[0]) / Fraction(p[1]))
    return _compare(c, "T-08", ltp, entry)


def _t11b(c: _Ctx) -> Hit:
    """ADR-280 (5): (VIX now - previous close) x 100 / previous close, >= the limit (a rise only)."""
    now = _need(c.state.vix, "vix")
    prev = _need(c.state.vix_prev_close, "vix_prev_close")
    if prev <= 0:
        raise _Missing(f"{P}vix_prev_close_not_positive")
    return _compare(c, "T-11b", (now - prev) * _HUNDRED, prev)


_NIFTY: Final = "NIFTY"
_SENSEX: Final = "SENSEX"


def _t11c(c: _Ctx) -> Hit:
    """ADR-280 (6): the India VIX percentile (0-100, ADR-277 (2)); India VIX is a NIFTY index, so SENSEX is not
    checked (no SENSEX volatility index) and an index that is neither is not checked."""
    underlying = _need(c.state.underlying, "underlying")
    if underlying == _SENSEX:
        raise _Missing(f"{P}sensex_no_vix")
    if underlying != _NIFTY:
        raise _Missing(f"{P}missing_underlying")
    pct = _need(c.state.vix_percentile, "vix_percentile")
    if not pct.is_finite() or not 0 <= pct <= _HUNDRED:
        raise _Missing(f"{P}vix_percentile_unusable")
    return _compare(c, "T-11c", pct)


def _t12(c: _Ctx) -> Hit:
    """ADR-280 (7): |spot - entry spot| / one SD, SD = ExpectedMove(entry ATM IV, calendar days entry -> expiry)
    .exact_points(entry spot) (THE expected-move formula)."""
    spot = _need(c.state.spot, "spot")
    entry_spot = _need(c.state.entry_spot, "entry_spot")
    iv = _need(c.state.entry_atm_iv, "entry_atm_iv")
    expiry = _need(c.state.expiry, "expiry")
    if c.state.entry_day is None:
        raise _Missing(MISSING_ENTRY_DAY)
    try:
        sd = ExpectedMove(iv, (expiry - c.state.entry_day).days).exact_points(entry_spot)
    except ValueError:
        raise _Missing(f"{P}expected_move_unusable") from None
    if not sd > 0:  # an entry spot of 0 or less
        raise _Missing(f"{P}expected_move_unusable")
    return _compare(c, "T-12", abs(spot - entry_spot), sd)


def _held_total(c: _Ctx) -> Greeks:
    """The position's Greeks in rupees: per unit x lots x each leg's own lot size x sign, summed (the engine)."""
    held = c.state.held
    if not held or any(x.greeks is None for x in held):
        raise _Missing(f"{P}missing_leg_greeks")
    _need_lot_sizes(held)
    try:
        return ratios.position_total(tuple((x.greeks, Action(x.side), x.lots, x.lot) for x in held if x.greeks))
    except ValueError:
        raise _Missing(f"{P}missing_leg_greeks") from None


def _t14t(c: _Ctx) -> Hit:
    """ADR-280 (8): theta per calendar day in rupees x 100 / premium left, <= the limit (decay too slow)."""
    total = _held_total(c)
    left = _need(c.state.premium_left, "premium_left")
    if left <= 0:
        raise _Missing(f"{P}no_premium_left")
    return _compare(c, "T-14t", total.theta * _HUNDRED, left)


def _t14v(c: _Ctx) -> Hit:
    """ADR-280 (9): the loss a +1 volatility point would cause (max(-vega in rupees, 0)) x 100 / max profit."""
    total = _held_total(c)
    max_profit = _finite(c.state.max_profit, "max_profit")
    return _compare(c, "T-14v", max(-total.vega, Decimal(0)) * _HUNDRED, max_profit)


def _t15(c: _Ctx) -> Hit:
    """ADR-280 (10): margin blocked x 100 / (that margin + Zerodha's available margin, equity net)."""
    margin = t14_margin(c.state.margin, c.state.margin_unreadable)
    available = _need(c.state.available_margin, "available_margin")
    try:
        pair = ratios.margin_used_pct(margin, available)
    except ValueError:
        raise _Missing(f"{P}margin_room_not_positive") from None
    return _compare(c, "T-15", *pair)


def _t20(c: _Ctx) -> Hit:
    """ADR-280 (11): spot crossing a level watch the user set, by the watch rules' own answer (ADR-242,
    ``level_watch.answer``; no second level store); no watch -> not checked. Value = spot, threshold = the level
    (the first watch reached, else the first watch)."""
    if not c.state.watches:
        raise _Missing(f"{P}no_level_watch")
    spot = _need(c.state.spot, "spot")
    hits = [Hit("T-20", spot, w.level, level_watch.CMP[w.direction],  # type: ignore[arg-type]
                level_watch.answer(w, spot) is True) for w in c.state.watches]
    return next((h for h in hits if h.fired), hits[0])


_ADX_MAX: Final = Decimal(100)


def _t20b(c: _Ctx) -> Hit:
    """ADR-280 (12): ADX(14) on daily index candles, >= the limit (trending)."""
    adx = _need(c.state.adx, "adx")
    if not adx.is_finite() or not 0 <= adx <= _ADX_MAX:
        raise _Missing(f"{P}adx_unusable")
    return _compare(c, "T-20b", adx)


_EVALUATORS: Final[dict[str, Callable[[_Ctx], Hit]]] = {
    "T-01": _t01, "T-01b": _t01b, "T-02": _t02, "T-03": _t03, "T-07": _t07, "T-09": _t09,
    "T-10b": _t10b, "T-11": _t11, "T-13": _t13, "T-14": _t14, "T-18": _t18, "T-19": _t19,
    "T-04": _t04, "T-05": _t05, "T-06b": _t06b, "T-08": _t08, "T-11b": _t11b, "T-11c": _t11c, "T-12": _t12,
    "T-14t": _t14t, "T-14v": _t14v, "T-15": _t15, "T-20": _t20, "T-20b": _t20b,
}
#: ADR-280: a trigger whose body says its data is "vix" / "hist" / "user" is checked when it has an evaluator here
#: (the inputs come on StrategyState; a missing one answers not checked with its own reason)
_EVALUATED_DATA: Final = frozenset({"vix", "hist", "user"})
_T21: Final = "T-21"


def _trigger(c: _Ctx, tid: str) -> Hit | _Missing:  # noqa: PLR0911 - one answer per reason a trigger is not checked
    """A Hit, or the reason it is not checked. A stop trigger (T-06 / T-16) in ANY rule, a mixed one included, is
    answered from its stop line in force, never from the body's values (ADR-252)."""
    if tid in sl.STOP_TRIGGERS:
        return _stop_answer(c, tid)
    t = c.body["triggers"].get(tid)
    if t is None:
        return _Missing(f"{P}unknown")
    if t.get("greyed"):
        return _Missing(f"{P}greyed")
    if not t.get("on"):
        return _Missing(f"{P}switched_off")
    data = t.get("data", "ok")
    if data != "ok" and not (data in _EVALUATED_DATA and tid in _EVALUATORS):
        return _Missing(f"{P}data_unavailable")
    fn = _EVALUATORS.get(tid)
    if fn is None:
        return _Missing(f"{P}not_evaluated")
    try:
        return fn(c)
    except _Missing as e:
        return e


# ---- rules -----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Outcome:
    rule_id: str
    lead: str  # the trigger the result names
    hits: tuple[Hit, ...] = ()
    reason: str | None = None  # NotChecked code
    slots: tuple[tuple[str, object], ...] = ()
    fired: bool = False
    rule: Mapping | None = None  # the part of the body's rule this answers, under the body's own id (``_Question``)


@dataclass(frozen=True)
class _Question:
    """One thing asked of a body rule: ``rule`` = its members asked here (the body's own id), ``rule_id`` = the id all
    its memory and alerts are kept under, ``leg`` = the expiry whose sold legs it is about (None: the whole trade)."""

    rule: Mapping
    rule_id: str
    leg: datetime.date | None = None


#: the triggers that read a sold leg (ADR-360 (1)); every other one reads the whole trade
LEG_TRIGGERS: Final = frozenset({"T-01", "T-01b", "T-03", "T-08", "T-09"})


def sold_expiries(state: StrategyState) -> tuple[datetime.date, ...]:
    """The expiries the trade's sold legs are judged by, in date order (one under the whole-trade setting)."""
    sold = [*(x.expiry for x in state.shorts or ()),
            *(x.expiry for x in state.open_legs or () if x.side == Action.SELL.value)]
    judged = {judged_expiry(x, state.expiry, state.expiry_mode) for x in sold}
    return tuple(sorted(d for d in judged if d is not None))


def judged_apart(state: StrategyState, known: Iterable[str] = ()) -> bool:
    """ADR-360 (8): each sold leg's questions are kept apart: the sold legs have two expiries now, or ``known`` (the
    rule ids this trade ever remembered) says they had, so the leg left after the first expiry keeps its own memory
    and never takes up an alert of the leg that is gone. Never under the whole-trade setting."""
    return state.expiry_mode is ExpiryMode.EACH_LEG and (
        len(sold_expiries(state)) > 1 or any(leg_rules.expiry_of(k) is not None for k in known))


def _questions(body: Mapping, rule: Mapping, state: StrategyState, apart: bool) -> list[_Question]:
    """ADR-360 (8), the ONE place a rule becomes the questions asked. One expiry: the rule itself, as before. Legs
    judged apart: a question's id is the rule and a day, so the members are gathered BY that day and two questions can
    never share an id (the gate keeps one reading per id: of two, a "true" would be lost). An any_of rule's members: one
    that reads a sold leg goes to each leg's expiry, the time exit to the expiry day it acts on (``_exit_day``; that
    day's sold legs' own question when they have one, as on a trade with only them), every other one to no day, the
    plain id (asked with each leg it would warn once a leg). An all_of rule is never split: all of it goes to each leg's
    expiry, or without a member that reads one to its time exit's day."""
    members = tuple(rule.get("any_of") or rule["all_of"])
    expiries = sold_expiries(state) if apart else ()
    if not expiries:
        return [_Question(rule, rule["id"])]
    kind = "all_of" if "all_of" in rule else "any_of"
    whole = kind == "all_of"
    leg_days = expiries if any(m in LEG_TRIGGERS for m in members) else ()
    exit_day = _exit_day(body, members, state)
    asked: dict[datetime.date | None, list[str]] = {}
    for m in members:
        if m in LEG_TRIGGERS or (whole and leg_days):
            days: tuple[datetime.date | None, ...] = leg_days
        else:
            days = (exit_day if whole or m == sl.TRIGGER_TIME_EXIT else None,)
        for day in days:
            asked.setdefault(day, []).append(m)
    order = sorted(asked, key=lambda d: (d is None, d or datetime.date.min))
    return [_Question({"id": rule["id"], kind: asked[d]}, leg_rules.leg_rule_id(rule["id"], d),
                      d if d in leg_days else None) for d in order]


def _exit_day(body: Mapping, members: tuple[str, ...], state: StrategyState) -> datetime.date | None:
    """The expiry day a rule naming the time exit acts on; None for a rule without one, and for a plan's time exit with
    a date of its own (one day whatever expires)."""
    parts = time_exit_parts((body.get("guards") or {}).get("time_exit"))
    dated = parts is not None and parts[1] != ON_EXPIRY
    return trade_expiry_day(state) if sl.TRIGGER_TIME_EXIT in members and not dated else None


def _rule(c: _Ctx, rule: Mapping, whole: Mapping | None = None) -> _Outcome:
    """``whole`` = the body's rule when ``rule`` is only the part of it one question asks (``_questions``)."""
    rid = rule["id"]
    members = rule.get("any_of") or rule["all_of"]
    # ADR-351: a passed date is met only by a rule that is the time exit alone. Inside a combined rule it would stay
    # true for ever and hide the other members (a loss stop); ``_missed_exit_outcome`` tells it instead
    named = (whole or rule).get("any_of") or (whole or rule)["all_of"]
    if set(named) != {sl.TRIGGER_TIME_EXIT}:
        c = dataclasses.replace(c, state=dataclasses.replace(c.state, missed_exit_quiet=True))
    answers = [(m, _trigger(c, m)) for m in members]
    missing = [(m, a) for m, a in answers if isinstance(a, _Missing)]
    hits = tuple(a for _, a in answers if isinstance(a, Hit))
    if "all_of" in rule:
        if missing:  # a NotChecked member makes an all_of rule NotChecked, never fired; it names that member
            return _Outcome(rid, missing[0][0], hits, missing[0][1].code, missing[0][1].slots)
        return _Outcome(rid, members[0], hits, fired=all(h.fired for h in hits))
    fired = [h for h in hits if h.fired]
    if fired:
        return _Outcome(rid, fired[0].trigger_id, hits, fired=True)
    if missing:  # nothing fired, but a member could not be checked: not a pass
        return _Outcome(rid, missing[0][0], hits, missing[0][1].code, missing[0][1].slots)
    return _Outcome(rid, members[0], hits)


def _context(body: Mapping, state: StrategyState) -> _Ctx:
    stage = None if state.days_left is None else stage_of(body, state.expiry_kind, state.days_left)
    name = None if stage is None else body["stages"][state.expiry_kind][stage]["name"]
    return _Ctx(body, state, stage, name)


def limit_in_force(body: Mapping, state: StrategyState, tid: str) -> Decimal | None:
    """ADR-331 (5): the value ``tid`` acts on at ``state``'s stage, tightened as the check tightens it, for a reader
    outside the check. The trigger off, or no value that can be read -> None."""
    try:
        if not body["triggers"][tid]["on"]:
            return None
        value = _limit(_context(body, state), tid)
    except (_Missing, KeyError, TypeError, IndexError, ArithmeticError):
        return None
    return value if isinstance(value, Decimal) else None


def _withheld(state: StrategyState) -> str | None:
    if state.today is not None and _status(state.today, None) is mc.MarketStatus.NO_CALENDAR:
        return f"{P}withheld_no_calendar"  # before the stale reason: a year the calendar lacks reads stale too
    if state.prices_fresh is not True:
        return f"{P}withheld_stale" if state.prices_fresh is False else f"{P}withheld_fresh_unknown"
    if state.spot is None:
        return f"{P}withheld_no_spot"
    return None


def _later(c: _Ctx, tid: str) -> tuple[Decimal | str, ...]:
    """The limits of ``tid`` at the stages after this one (same tightening); a stage without a value is skipped."""
    if tid in sl.STOP_TRIGGERS:  # the line in force carries its later figures (a flat line: none)
        line = _line(c.state, tid)
        return () if line is None or line.figure is None else tuple(_tightened(c, tid, x, "ge") for x in line.later)
    if c.stage is None or sl.is_stop_rule(tid) or tid in sl.RUPEE_RULES:  # one amount each, not per stage
        return ()
    out = []
    for i in range(c.stage + 1, len(c.body["stages"][c.state.expiry_kind])):
        try:
            out.append(_limit(dataclasses.replace(c, stage=i), tid))
        except _Missing:
            continue
    return tuple(out)


def _value_of(c: _Ctx, rule: Mapping | None, o: _Outcome) -> RuleValue | None:
    lead = next((h for h in o.hits if h.trigger_id == o.lead), None)
    if lead is None:
        return None
    members = len((rule or {}).get("any_of") or (rule or {}).get("all_of") or [o.lead])
    return RuleValue(o.rule_id, lead.trigger_id, lead.value, lead.threshold, lead.cmp, o.fired, members,
                     _later(_ctx_for(c, lead.at), lead.trigger_id), beyond=lead.beyond, hits=o.hits)


#: ADR-362 (proposed): the reason of a rule that needs the whole trade's money while an expired leg is not settled
WAITING_SETTLEMENT: Final = f"{P}waiting_settlement"
_WHOLE_TRADE_MONEY: Final = frozenset(
    f"{P}{x}" for x in ("missing_pnl", "missing_expiry_pnl", "missing_max_loss", "missing_max_profit"))


def _say_waiting(state: StrategyState, ev: Evaluation) -> Evaluation:
    """While an expired leg waits for its price, every rule and limit row that lacks the whole trade's money gives that
    one reason in place of "not available" (every rule family passes here; no other reason is touched)."""
    if not state.waiting_settlement:
        return ev
    return dataclasses.replace(
        ev,
        results=tuple(dataclasses.replace(r, code=WAITING_SETTLEMENT, slots=())
                      if isinstance(r, NotChecked) and r.code in _WHOLE_TRADE_MONEY else r for r in ev.results),
        limits=tuple(dataclasses.replace(x, reason=WAITING_SETTLEMENT, slots=())
                     if x.reason in _WHOLE_TRADE_MONEY else x for x in ev.limits))


def _outcomes(body: Mapping, state: StrategyState, gap_until: str,
              apart: bool = False) -> tuple[_Ctx, str | None, list[_Outcome]]:
    replaced = sl.rupee_loss_is_the_stop(body)
    if replaced:  # ADR-330 (5)(a): the plan's one loss stop is the rupee level; T-06 is not a second stop
        body = _without_t06(body)
    c = dataclasses.replace(_context(body, state), gap_until=gap_until)
    why = _withheld(state)
    out = []
    for rule in body.get("rules", []):
        members = rule.get("any_of") or rule["all_of"]
        if set(members) <= sl.STOP_TRIGGERS:  # a stop: answered from the stop lines in force, never the body
            out.append(_stop_rule(c, rule, why))
            continue
        for q in _questions(body, rule, state, apart):
            asked = q.rule.get("any_of") or q.rule["all_of"]
            if why is not None:
                answer = _Outcome(q.rule_id, asked[0], reason=why)
            elif asked == [_T21]:  # the T-21 guard: prices are fresh, so its condition is false
                answer = _Outcome(q.rule_id, _T21)
            else:
                answer = _rule(dataclasses.replace(c, leg=q.leg), q.rule, rule)
            out.append(dataclasses.replace(answer, rule_id=q.rule_id, rule=q.rule))
    named = {m for rule in body.get("rules", []) for m in (rule.get("any_of") or rule["all_of"])}
    skipped = {sl.TRIGGER_MAX_LOSS} if replaced else set()  # the rupee stop is the plan's one stop
    for tid in sorted(sl.STOP_TRIGGERS - named - skipped):  # an active line no rule names is still checked (ADR-252)
        line = _line(state, tid)
        if line is not None and line.active:
            out.append(_stop_rule(c, {"id": tid, "any_of": [tid]}, why))
    out.extend(_missed_exit_outcome(c, why))
    out.extend(_credit_outcome(state, why))
    out.extend(_rupee_outcomes(body, state, why))
    return c, why, out


def _missed_exit_outcome(c: _Ctx, why: str | None) -> list[_Outcome]:
    """ADR-351: the plan's passed time exit when T-10b is only inside combined rules: one outcome of its own, added only
    when it has something to say, so every other rule's result is untouched."""
    rid = sl.MISSED_EXIT_RULE
    if why is not None or rid not in sl.time_exit_rule_ids(c.body):
        return []
    o = _rule(c, {"id": rid, "any_of": [sl.TRIGGER_TIME_EXIT]})
    return [o] if o.fired and any(h.passed_on is not None for h in o.hits) else []


def _without_t06(body: Mapping) -> dict:
    """The rupee loss IS the plan's one loss stop (``plan.rupee_loss`` carries its alert), so a rule made of T-06 alone
    is dropped (it would alert twice). T-06 inside a mixed rule is NOT dropped: ``_stop_answer`` answers it from the
    rupee level, so an all_of rule still needs the loss and an any_of rule still fires on it (review F6)."""
    return {**body, "rules": [r for r in body.get("rules", [])
                              if set(r.get("any_of") or r.get("all_of") or ()) != {sl.TRIGGER_MAX_LOSS}]}


def _rupee_loss_answer(c: _Ctx) -> Hit | _Missing:
    """T-06 when the rupee level is the stop (ADR-330 (5)(a)): the same ``pnl_amount`` check, as a Hit named T-06."""
    guards = c.body.get("guards")
    level = rupee.level_of(guards.get(sl.RUPEE_LOSS_KEY) if isinstance(guards, Mapping) else None)
    answer = rupee.pnl_amount(level, c.state.pnl, rupee.LOSS)  # type: ignore[arg-type]
    if isinstance(answer, rupee.NotComputable):
        return _Missing(f"{P}missing_pnl")
    return Hit(sl.TRIGGER_MAX_LOSS, -c.state.pnl, level, "ge", isinstance(answer, rupee.Met))  # type: ignore[operator,arg-type]


def _rupee_outcomes(body: Mapping, state: StrategyState, why: str | None) -> list[_Outcome]:
    """ADR-330 (5): the plan's rupee loss stop / profit target, whole trade before charges (Q3), through ``pnl_amount``.
    No level typed (absent or blank) -> no rule; a level that cannot be read -> not checked (fail closed); no P&L ->
    not checked, never "not met". A met level is a Flag like every other rule: it alerts, nothing exits."""
    guards = body.get("guards")
    guards = guards if isinstance(guards, Mapping) else {}
    out: list[_Outcome] = []
    for rid, key, side in ((sl.RUPEE_LOSS_RULE, sl.RUPEE_LOSS_KEY, rupee.LOSS),
                           (sl.RUPEE_PROFIT_RULE, sl.RUPEE_PROFIT_KEY, rupee.PROFIT)):
        raw = guards.get(key)
        try:
            level = rupee.level_of(raw if isinstance(raw, str) else (None if raw is None else str(type(raw))))
        except ValueError:
            out.append(_Outcome(rid, rid, reason=sl.NOT_CHECKED_OTHER))
            continue
        if level is None:
            continue
        if why is not None:
            out.append(_Outcome(rid, rid, reason=why))
            continue
        answer = rupee.pnl_amount(level, state.pnl, side)
        if isinstance(answer, rupee.NotComputable):
            out.append(_Outcome(rid, rid, reason=f"{P}missing_pnl"))
            continue
        met = isinstance(answer, rupee.Met)
        shown = state.pnl if side == rupee.PROFIT else -state.pnl  # type: ignore[operator]
        out.append(_Outcome(rid, rid, (Hit(rid, shown, level, "ge", met),), fired=met))
    return out


def _line(state: StrategyState, tid: str) -> sl.StopInForce | None:
    kind = sl.LINE_OF_TRIGGER.get(tid)
    return next((x for x in (state.stops.lines if state.stops is not None else ()) if x.kind == kind), None)


def _stop_hit(c: _Ctx, tid: str, line: sl.StopInForce) -> Hit:
    """The max-loss / margin stop: the loss as % of max loss / of margin against the line's % in force (tightened by
    the due day rule exactly as before), exact and inclusive."""
    if tid == sl.TRIGGER_MARGIN:
        margin = _need(c.state.margin, "margin")
        pnl = _need(c.state.pnl, "pnl")
        try:
            num, den = ratios.loss_pct_of_margin(pnl, margin)
        except ValueError:
            raise _Missing(f"{P}margin_not_positive") from None
    else:
        pnl = _need(c.state.pnl, "pnl")
        num, den = ratios.loss_pct_of_max_loss(pnl, _finite(c.state.stop_max_loss, "max_loss"))  # the entry's (ADR-330)
        live = _need(c.state.max_loss, "max_loss")  # ADR-266: the LIVE legs; a loss above their max loss is not real
        if live not in (UNLIMITED, 0):  # unlimited live loss: no bound to exceed
            _finite(live, "max_loss")  # ADR-350: below zero is not checked, with its reason
            live_num, live_den = ratios.loss_pct_of_max_loss(pnl, live)
            if live_num > live_den * 100:
                raise _Missing(f"{P}inconsistent_prices")
    return _exact(tid, num, den, _stop_threshold(c, tid, line), "ge")


def _stop_threshold(c: _Ctx, tid: str, line: sl.StopInForce) -> Decimal:
    """The % a stop is compared against: the line's figure tightened by the due day rule (the comparison and
    ``limits_now`` both read it here)."""
    return _tightened(c, tid, line.figure, "ge")  # type: ignore[arg-type]


def _stop_answer(c: _Ctx, tid: str) -> Hit | _Missing:  # noqa: PLR0911 - one answer per reason a stop is not checked
    if tid == sl.TRIGGER_MAX_LOSS and sl.rupee_loss_is_the_stop(c.body):
        return _rupee_loss_answer(c)
    t = c.body.get("triggers", {}).get(tid) or {}
    if t.get("greyed"):
        return _Missing(f"{P}greyed")
    if t.get("data", "ok") != "ok":
        return _Missing(f"{P}data_unavailable")
    if c.state.stops is None:
        if c.state.days_left is None:  # #861: no days left = the expiry kind is not known (state_of): name THAT fact
            return _Missing(sl.not_checked_code(sl.EXPIRY_KIND_UNKNOWN))
        return _Missing(sl.STOPS_NOT_SUPPLIED)
    line = _line(c.state, tid)
    if line is None or not line.active:
        return _Missing(f"{P}switched_off")
    if line.figure is None:
        return _Missing(sl.not_checked_code(line.reason))
    try:
        return _stop_hit(c, tid, line)
    except _Missing as e:
        return e


def _stop_rule(c: _Ctx, rule: Mapping, why: str | None) -> _Outcome:
    """A body rule whose members are stop triggers (T-06 / T-16): answered from the stop lines in force, never from
    the body's values (contract step 3); same rule id, same lead, same memory."""
    rid = rule["id"]
    members = rule.get("any_of") or rule["all_of"]
    if why is not None:
        return _Outcome(rid, members[0], reason=why)
    answers = [(m, _stop_answer(c, m)) for m in members]
    missing = [(m, x) for m, x in answers if isinstance(x, _Missing)]
    hits = tuple(x for _, x in answers if isinstance(x, Hit))
    fired = [h for h in hits if h.fired]
    if "all_of" in rule:
        if missing:
            return _Outcome(rid, missing[0][0], hits, missing[0][1].code, missing[0][1].slots)
        return _Outcome(rid, members[0], hits, fired=all(h.fired for h in hits))
    if fired:
        return _Outcome(rid, fired[0].trigger_id, hits, fired=True)
    if missing:
        return _Outcome(rid, missing[0][0], hits, missing[0][1].code, missing[0][1].slots)
    return _Outcome(rid, members[0], hits)


def _credit_outcome(state: StrategyState, why: str | None) -> list[_Outcome]:
    """ADR-247/251: the 2x-credit line (new plans only, ADR-250): the loss (``max(-pnl, 0)``) against the line's rupee
    amount, exact and inclusive; no amount -> "not checked" with its reason (fail closed)."""
    line = _credit_line_of(state)
    if line is None or not line.active:
        return []
    rid = sl.CREDIT_RULE
    if why is not None:
        return [_Outcome(rid, rid, reason=why)]
    if line.amount is None or line.amount <= 0:
        return [_Outcome(rid, rid, reason=sl.not_checked_code(line.reason))]
    if state.pnl is None:
        return [_Outcome(rid, rid, reason=f"{P}missing_pnl")]
    loss = max(-state.pnl, Decimal(0))
    fired = loss >= line.amount
    return [_Outcome(rid, rid, (Hit(rid, loss, line.amount, "ge", fired),), fired=fired)]


def evaluate(body: Mapping, state: StrategyState,  # noqa: PLR0913 - one check's inputs
             memory: Mapping[str, Mapping[str, bool]] | None = None,
             entry_state: StrategyState | None = None, *, gap_until: str, legs_apart: bool = False) -> Evaluation:
    """Evaluate every rule of ``body`` on ``state``; pure (takes the F-71 memory, returns the new one). ``gap_until``
    is the user's gap-at-open window end "HH:MM" (REQ-168 AC-1; required, never defaulted). A rule not computable
    on ``entry_state`` is not held at entry: never its value at the first check (round 3, finding
    rule-entry-baseline-taken-at-first-check: a first-check fallback held every Greek / premium rule true now).
    ``legs_apart`` = this trade's sold legs were judged apart at an earlier starting point (``judged_apart``)."""
    validate_body(body)
    if not isinstance(gap_until, str) or not re.fullmatch(r"[0-2][0-9]:[0-5][0-9]", gap_until):
        raise ValueError(f"gap_until must be HH:MM, got {gap_until!r}")
    apart = judged_apart(state, memory or ()) or (legs_apart and state.expiry_mode is ExpiryMode.EACH_LEG)
    c, why, outcomes = _outcomes(body, state, gap_until, apart)
    entry = None
    new = {k: dict(v) for k, v in (memory or {}).items()}
    results: list[Result] = []
    clear = []
    values: list[RuleValue] = []
    rules = {r["id"]: r for r in body.get("rules", [])}
    never = never_held(body)
    for o in outcomes:
        body_id = o.rule_id if o.rule is None else o.rule["id"]
        if o.rule_id not in new:
            if entry is None:
                entry = _entry_held(body, entry_state, gap_until, apart)
            # #662: a counter rule's crossing is the event, whatever the baseline held (never held at entry)
            new[o.rule_id] = {"held_at_entry": bool(entry.get(o.rule_id, False)) and body_id not in never,
                              "seen_clear": False}
        mem = new[o.rule_id]
        if o.reason is not None:
            results.append(NotChecked(o.rule_id, o.lead, o.reason, o.slots))
        elif not o.fired:
            mem["seen_clear"] = True
            clear.append(o.rule_id)
            rv = _value_of(c, rules.get(body_id), o)  # the whole rule: a part of an OR reads yes/no too
            if rv is not None:
                values.append(rv)
        else:
            lead = next((h for h in o.hits if h.trigger_id == o.lead), o.hits[0])
            if mem["held_at_entry"] and not mem["seen_clear"] and body_id not in never and not _speaks_again(state):
                results.append(AlreadyTrue(o.rule_id, lead.trigger_id, lead.value, lead.threshold, cmp=lead.cmp,
                                               beyond=lead.beyond, after=_after(state)))
            else:
                stage_name = _ctx_for(c, lead.at).stage_name  # ADR-360: the stage the fired leg was judged by
                results.append(Flag(o.rule_id, lead.trigger_id, stage_name, lead.value, lead.threshold, lead.cmp,
                                    o.hits, lead.beyond))
                rv = _value_of(c, rules.get(body_id), o)  # the whole rule: a part of an OR reads yes/no too
                if rv is not None:
                    values.append(rv)
    _add_day_rules(body, state, why, c.stage_name, (results, clear, values),
                   _t09_now(c), apart)
    # a leg's day rule is remembered too (F-71 does not read it: never held, "seen clear" so its pop-up never waits),
    # so the trade is still known to have had two expiries when only the later leg is left (``judged_apart``)
    new |= {v.rule_id: {"held_at_entry": False, "seen_clear": True} for v in values
            if is_day_rule_id(v.rule_id) and leg_rules.expiry_of(v.rule_id) is not None}
    _add_situation_rules(body, state, why, c.stage_name, (results, clear, values), (new, entry_state))
    _add_watch_rules(state, why, c.stage_name, (results, clear, values))
    return _say_waiting(state, Evaluation(c.stage_name, c.stage, tuple(results), new, tuple(clear), why,
                                          values=tuple(values), limits=limits_now(body, state, results)))


def _rule_of(body: Mapping, tid: str) -> str:
    return next((r["id"] for r in body.get("rules", []) if tid in (r.get("any_of") or r.get("all_of") or ())), tid)


_LimitFigures = tuple[Decimal | None, Decimal | None, tuple[Decimal, ...], Decimal | None]  # LimitNow threshold, amount, later, tightened_by


def _limit_row(rid: str, tid: str, why: str | None, held: Mapping[str, int], reason: str | None,  # noqa: PLR0913
               figures: _LimitFigures = (None, None, (), None), slots: tuple = ()) -> LimitNow:
    state: Literal["checked", "not_checked", "already_true"] = "checked"
    reason = why or reason  # the withheld reason first, as ``_outcomes`` does
    slots = () if why else slots
    if reason is not None:
        state = "not_checked"
    elif rid in held:
        state = "already_true"
    threshold, amount, later, tightened_by = figures
    return LimitNow(rid, tid, threshold, amount, later, tightened_by, state, reason, slots,
                    held[rid] if state == "already_true" else 0)


def limits_now(body: Mapping, state: StrategyState, results: tuple[Result, ...] = ()) -> tuple[LimitNow, ...]:
    """ADR-304: the limits the target (T-07), the % of max loss stop (T-06) and the 2x-credit stop act on for this trade
    NOW, taken from the evaluator's own pieces (``_limit`` / ``_tightened`` / ``_stop_threshold`` / ``_stop_answer`` /
    ``_credit_outcome``) so a screen can never state another number than the one compared. ``results`` (the
    evaluation's) marks a rule true since tracking started ``already_true``. A trigger the body lacks has no row."""
    c = _context(body, state)
    why = _withheld(state)
    held = {r.rule_id: r.after for r in results if isinstance(r, AlreadyTrue)}
    out: list[LimitNow] = []
    guards = body.get("guards")
    guards = guards if isinstance(guards, Mapping) else {}
    rupee_rows = {o.rule_id: o for o in _rupee_outcomes(body, state, why)}
    replaced = {sl.TRIGGER_MAX_LOSS: sl.RUPEE_LOSS_RULE, "T-07": sl.RUPEE_PROFIT_RULE}
    for tid in ("T-07", sl.TRIGGER_MAX_LOSS):
        if _rupee_level_of(guards, replaced[tid]) is not None:  # the rupee level replaces the percent row (review F2)
            continue
        t = body.get("triggers", {}).get(tid)
        line = _line(state, tid) if tid in sl.STOP_TRIGGERS else None
        if t is None and line is None:
            continue
        ans = _trigger(c, tid)
        hit = ans if isinstance(ans, Hit) else None
        amount = None
        if tid in sl.STOP_TRIGGERS:
            usable = line is not None and line.active and line.figure is not None
            threshold = hit.threshold if hit else (_stop_threshold(c, tid, line) if usable else None)  # type: ignore[arg-type]
            amount = line.amount if usable else None  # type: ignore[union-attr]
            if amount is not None and _tighten_of(c, tid) is not None and isinstance(state.stop_max_loss, Decimal):
                amount = adjust_money.stop_at_pct(state.stop_max_loss, threshold)  # type: ignore[arg-type]
        else:
            threshold = hit.threshold if hit else None
            if hit is None and t.get("on") and not t.get("greyed"):  # type: ignore[union-attr]
                try:
                    threshold = _limit(c, tid)
                except _Missing:
                    threshold = None
        if not isinstance(threshold, Decimal):
            threshold = None
        later = () if threshold is None else tuple(x for x in _later(c, tid) if isinstance(x, Decimal))
        tight = None if threshold is None else _tighten_of(c, tid)
        out.append(_limit_row(_rule_of(body, tid), tid, why, held, ans.code if isinstance(ans, _Missing) else None,
                              (threshold, amount, later, tight), ans.slots if isinstance(ans, _Missing) else ()))
    out.extend(_rupee_limit_rows(guards, rupee_rows, held))
    credit = _credit_outcome(state, why)
    for o in credit:
        line = _credit_line_of(state)
        hit = o.hits[0] if o.hits else None
        out.append(_limit_row(o.rule_id, o.rule_id, None, held, o.reason,
                              (line.figure if line is not None and line.amount is not None else None,
                               hit.threshold if hit and isinstance(hit.threshold, Decimal) else
                               (line.amount if line is not None else None), (), None), o.slots))
    return tuple(out)


def _rupee_limit_rows(guards: Mapping, rows: Mapping[str, _Outcome], held: Mapping[str, int]) -> list[LimitNow]:
    """A readable rupee level is a limit row of its own: threshold = amount = the level (review F2)."""
    out = []
    for rid in (sl.RUPEE_PROFIT_RULE, sl.RUPEE_LOSS_RULE):
        level, o = _rupee_level_of(guards, rid), rows.get(rid)
        if level is not None and o is not None:
            out.append(_limit_row(rid, rid, None, held, o.reason, (level, level, (), None), o.slots))
    return out


def _rupee_level_of(guards: Mapping, rid: str) -> Decimal | None:
    """The readable rupee level of rupee rule ``rid`` (None: none typed, or one that cannot be read)."""
    key = sl.RUPEE_LOSS_KEY if rid == sl.RUPEE_LOSS_RULE else sl.RUPEE_PROFIT_KEY
    raw = guards.get(key)
    try:
        return rupee.level_of(raw) if isinstance(raw, str) else None
    except ValueError:
        return None


def _credit_line_of(state: StrategyState) -> sl.StopInForce | None:
    return next((x for x in (state.stops.lines if state.stops is not None else ()) if x.kind == sl.STOP_CREDIT), None)


def _speaks_again(state: StrategyState) -> bool:
    """ADR-358: the user chose "Warn again" and the trade has a basket after its entry (a part exit that is not counted
    as an adjustment is one too); at the entry F-71 holds for everyone."""
    baskets = state.basket_count if state.basket_count is not None else state.adjustments_used
    return state.warn_again and bool(baskets)


def _after(state: StrategyState) -> int:
    """The adjustment basket a held rule's starting point belongs to (ADR-258 wording); 0 = the entry or unread."""
    # ADR-358: the basket number (as the rule memory's starting point): a part exit that does not count is a basket too
    n = state.adjustments_used if state.basket_count is None else state.basket_count
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else 0


def _entry_held(body: Mapping, entry_state: StrategyState | None, gap_until: str, apart: bool) -> dict[str, bool]:
    """rule id -> held at entry, on ``entry_state`` only (a rule not computable there is absent: not held)."""
    if entry_state is None:
        return {}
    return {x.rule_id: x.fired for x in _outcomes(body, entry_state, gap_until, apart)[2] if x.reason is None}


# ---- day rules (GC-IC1 step 1a; REQ-159 AC-4, REQ-170) -----------------------------------------------------------
#: A day rule is reported as a rule of its own, id ``day.<when>.<HHMM>.<action>`` (from the rule's content, so a
#: reordered day_rules list keeps every id; GC-IC1 1a review B3). It goes to the alert gate as a yes/no value
#: (``RuleValue.yes_no``), so a record is opened only by ``alert_gate.step`` (edge, not level: one record per
#: episode). F-71 memory does not apply: the rule is checked only from its time on, so the time reaching ``at`` is
#: itself the event.
#: Not due (not expiry day, or before ``at``) -> no answer at all: no reading, so no record and no false clear.
DAY_RULE_PREFIX: Final = "day."
LEGACY_DAY_RULE_PREFIX: Final = "day:"  # ids stored before GC-IC1 fix (colons fail the Identifier pattern); read only
DAY_ACTION_PREPARE_EXIT: Final = 5  # PLAYBOOK_DAY_RULE_ACTION_TEXT["5"], "Prepare an exit for review"
DAY_RULE_INCOMPLETE: Final = f"{P}day_rule_incomplete"
CLOSE_WITHIN_KEY: Final = "close_if_short_within_pct"
TESTED_SPREAD: Final = "A-28"
FAR_SHORT: Final = "A-27"
_HHMM: Final = re.compile(r"[0-2][0-9]:[0-5][0-9]")


@dataclass(frozen=True)
class DayAnswer:
    """One due day rule's answer: a ``hit`` (value = the nearest short's distance from spot in %, threshold = the
    rule's %, ``le``) or a NotChecked ``reason``; ``approaches`` named when it fired."""

    rule_id: str
    action: int
    hit: Hit | None = None
    reason: str | None = None
    slots: tuple[tuple[str, object], ...] = ()
    approaches: tuple[str, ...] = ()
    leg: datetime.date | None = None  # ADR-360: the sold legs' expiry it was answered for; None = no sold leg's


#: the id of a day rule that cannot be named (a malformed ``at``, ``when`` or ``action``): inside the Identifier
#: pattern, matches no rule (``day_rule_action`` refuses it), so a stored bad body never reaches the check route.
DAY_RULE_UNNAMEABLE: Final = f"{DAY_RULE_PREFIX}invalid"
_ID_PART: Final = re.compile(r"[A-Za-z0-9_-]{1,20}")


def day_rule_id(rule: Mapping) -> str:
    """The stable id of a day rule: its kind, time and action (``day.expiry.1430.5``). Fail closed: a part that is not
    a plain token (``at`` not HH:MM, a missing kind or action) -> ``DAY_RULE_UNNAMEABLE``, never an id outside the
    Identifier pattern."""
    at, when, action = rule.get("at"), rule.get("when"), rule.get("action")
    if (not isinstance(at, str) or not _HHMM.fullmatch(at) or not isinstance(when, str)
            or not _ID_PART.fullmatch(when) or type(action) is not int or not 0 <= action <= 99):  # noqa: PLR2004
        return DAY_RULE_UNNAMEABLE
    return f"{DAY_RULE_PREFIX}{when}.{at.replace(':', '')}.{action}"


def is_day_rule_id(rule_id: object) -> bool:
    return isinstance(rule_id, str) and rule_id.startswith((DAY_RULE_PREFIX, LEGACY_DAY_RULE_PREFIX))


def day_rule_action(body: Mapping | None, rule_id: object) -> int | None:
    """The action index of the day rule ``rule_id`` names in ``body``; None when it names none."""
    if not is_day_rule_id(rule_id) or rule_id == DAY_RULE_UNNAMEABLE or not isinstance(body, Mapping):
        return None
    rule_id = leg_rules.base_of(rule_id)  # type: ignore[arg-type]
    rules = body.get("day_rules")
    for rule in rules if isinstance(rules, list) else []:
        if isinstance(rule, Mapping) and day_rule_id(rule) == rule_id:
            action = rule.get("action")
            return action if type(action) is int else None
    return None


def _decimal_text(value: object) -> Decimal | None:
    """A non-negative finite decimal string -> its Decimal; anything else (a float, a word, None) -> None."""
    if not isinstance(value, str):
        return None
    try:
        d = Decimal(value)
    except InvalidOperation:
        return None
    return d if d.is_finite() and d >= 0 else None


def close_within_of(rule: Mapping) -> Decimal | None:
    """The close-within % of a complete expiry-day close rule; None when its time or % is absent or unreadable."""
    at = rule.get("at")
    return _decimal_text(rule.get(CLOSE_WITHIN_KEY)) if isinstance(at, str) and _HHMM.fullmatch(at) else None


def user_close_within(body: Mapping) -> Decimal | None:
    """ADR-361: the user's close-within % (the widest of the switched-on expiry-day close rules, each read as the alert
    reads it, ``close_within_of``); None when there is none."""
    rules = body.get("day_rules")
    stated = [pct for rule in (rules if isinstance(rules, list) else [])
              if isinstance(rule, Mapping) and rule.get("on") is True and rule.get("when") == "expiry"
              and rule.get("action") == DAY_ACTION_PREPARE_EXIT and (pct := close_within_of(rule)) is not None]
    return max(stated, default=None)


def _expiry_close(t09: tuple[Decimal, Cmp] | None, rule: Mapping, rid: str,  # noqa: PLR0911 - one answer per reason
                  state: StrategyState, why: str | None) -> DayAnswer | None:
    """``when: expiry`` + ``close_if_short_within_pct`` P: on expiry day from ``at``, True when a short's strike is
    within P% of spot (|strike - spot| * 100 <= P * spot, exact). None = not due (no reading at all)."""
    at, pct = rule.get("at"), close_within_of(rule)
    if pct is None:
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, reason=DAY_RULE_INCOMPLETE)
    if state.days_left is None:
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, reason=f"{P}missing_days_left")
    # ADR-360: a sold leg is judged on its OWN expiry day; no expiry stated: the trade's (days_left 0)
    own_today = tuple(x for x in state.shorts or () if x.expiry is not None and is_expiry_day(state.today, x.expiry)
                      and judged_expiry(x.expiry, state.expiry, state.expiry_mode) == x.expiry)
    if state.days_left != 0 and not own_today and not is_expiry_day(state.today, state.first_expiry):
        return None
    if state.hhmm is None:
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, reason=f"{P}missing_clock")
    if state.hhmm < at:
        return None
    if why is not None:
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, reason=why)
    if state.spot is None:
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, reason=f"{P}missing_spot")
    if not state.shorts:
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, reason=f"{P}no_short_leg")
    # #640: only the shorts expiring today can fire. None of them (rolled to a later week, only a bought leg expires
    # today): the rule reads "not met", a real reading, so an alert it opened before the roll clears
    due = tuple(x for x in state.shorts if x in own_today or (state.days_left == 0 and (
        x.expiry is None or state.expiry is None or (state.today is None and x.expiry == state.expiry))))
    hit = _exact(rid, *short_gap_pct(state.spot, due or state.shorts), pct, "le")  # T-01's measure: nearest short
    leg = (state.today or state.expiry) if due else None
    if not (due and hit.fired):
        return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, dataclasses.replace(hit, fired=False), leg=leg)
    far = _far_short_named(t09, dataclasses.replace(state, shorts=due), pct)
    return DayAnswer(rid, DAY_ACTION_PREPARE_EXIT, hit, approaches=(TESTED_SPREAD, *((FAR_SHORT,) if far else ())),
                     leg=leg)


def _far_short_named(t09: tuple[Decimal, Cmp] | None, state: StrategyState, pct: Decimal) -> bool:
    """A-27 (ADR-238 (4)) for the shorts NOT within ``pct`` (each read with T-01's measure), when T-09's measure on
    them (lowest LTP, any unpriced -> not named) passes T-09's own comparison against T-09's threshold of the CURRENT
    stage (iron condor weekly Rs 3 / 3 / 2, ``le``): one value, no second body key. T-09 off or absent -> not named."""
    if t09 is None or state.spot is None:
        return False
    below, cmp = t09
    spot = state.spot
    others = tuple(x for x in state.shorts if not _exact("T-01", *short_gap_pct(spot, (x,)), pct, "le").fired)
    if not others:
        return False
    try:
        return _exact("T-09", short_premium(others), Decimal(1), below, cmp).fired
    except _Missing:
        return False


def day_answers(body: Mapping, state: StrategyState, why: str | None = None,
                t09: tuple[Decimal, Cmp] | None = None) -> tuple[DayAnswer, ...]:
    """Every switched-on day rule this version checks, answered on ``state`` (the one function: ``evaluate`` calls
    it for the screen and the worker alike). The expiry-day close rule (action 5) and the carry checks are
    answered here; the tighten rule (action 4) stays ``tighten_percent``; a switched-on rule whose pair is not in
    ``ACTING_DAY_PAIRS`` is answered NotChecked (``DAY_RULE_NOT_CHECKED``), never skipped."""
    out: list[DayAnswer] = []
    rules = body.get("day_rules")
    for rule in rules if isinstance(rules, list) else []:
        if not isinstance(rule, Mapping) or rule.get("on") is not True:
            continue
        when, action = rule.get("when"), rule.get("action")
        answer = None
        if when == "expiry" and action == DAY_ACTION_PREPARE_EXIT:
            answer = _expiry_close(t09, rule, day_rule_id(rule), state, why)
        elif when in CARRY_WHENS and action == DAY_ACTION_CARRY_CHECK:
            answer = _carry_check(rule, day_rule_id(rule), state)
        elif not day_rule_acts(rule):  # switched on but never acted on: "not checked", never silent
            answer = DayAnswer(day_rule_id(rule), action if type(action) is int else -1, reason=DAY_RULE_NOT_CHECKED)
        if answer is not None:
            out.append(answer)
    return tuple(out)


def _t09_now(c: _Ctx) -> tuple[Decimal, Cmp] | None:
    """T-09's threshold of the current stage and its comparison (ADR-238 (4)); None when T-09 is off, absent, or has
    no value this stage (then A-27 is not named)."""
    triggers = c.body.get("triggers")
    t = triggers.get("T-09") if isinstance(triggers, Mapping) else None
    if not isinstance(t, Mapping) or t.get("on") is not True or t.get("cmp") not in ("le", "ge"):
        return None
    try:
        lim = _limit(c, "T-09")
    except (_Missing, InvalidOperation, IndexError):
        return None
    return (lim, t["cmp"]) if isinstance(lim, Decimal) else None


def exit_inputs(body: Mapping | None, guards: Mapping | None, state: StrategyState) -> ExitInputs:
    """A-27's and A-35's playbook inputs (ADR-238 (4), (5)) for the approach builder: T-09's threshold of the CURRENT
    stage through the expiry-day rule's own reader (``_t09_now``: one value, tightened as T-09 is), the guard
    ``time_exit`` when it is a valid "HH:MM", and the check's clock ``state.hhmm``. No body (or a body this reader
    cannot read) -> no T-09; never a default."""
    t09 = None
    by_expiry: list[tuple[datetime.date, tuple[Decimal, Cmp] | None]] = []
    if isinstance(body, Mapping):
        try:
            c = _context(body, state)
            t09 = _t09_now(c)
            judged = {judged_expiry(x.expiry, state.expiry, state.expiry_mode) for x in state.shorts or ()}
            later = sorted(d for d in judged if d not in (None, state.expiry))
            by_expiry.extend((d, _t09_now(_ctx_for(c, d))) for d in later)  # ADR-360: each sold leg's own stage
        except (KeyError, TypeError, IndexError, _Missing):  # a body without these stages: no limit, never a guess
            t09, by_expiry = None, []
    parts = time_exit_parts(guards.get("time_exit") if isinstance(guards, Mapping) else None)
    out = ExitInputs(t09, None, state.hhmm, t09_by_expiry=tuple(by_expiry),
                     close_within_pct=user_close_within(body) if isinstance(body, Mapping) else None,
                     expiry_mode=state.expiry_mode)
    if parts is None:
        return out
    on = None if parts[1] == ON_EXPIRY else resolve_on(parts[1], None)
    return dataclasses.replace(out, time_exit=parts[0], time_exit_on=on, missed_exit_quiet=state.missed_exit_quiet)


def _add_day_rules(body: Mapping, state: StrategyState, why: str | None, stage_name: str | None,  # noqa: PLR0913
                   out: tuple[list[Result], list[str], list[RuleValue]],
                   t09: tuple[Decimal, Cmp] | None = None, apart: bool = False) -> None:
    """The due day rules into ``evaluate``'s results / clear / values (a yes/no value each); ``apart`` = kept per sold
    leg's expiry day (ADR-360 (8)), so the first leg's day leaves nothing that quietens the later leg's."""
    results, clear, values = out
    for d in day_answers(body, state, why, t09):
        rid = leg_rules.leg_rule_id(d.rule_id, d.leg if apart else None)
        if d.hit is None:
            results.append(NotChecked(rid, d.rule_id, d.reason or DAY_RULE_INCOMPLETE, d.slots))
            continue
        hit = d.hit
        if hit.fired:
            results.append(Flag(rid, d.rule_id, stage_name, hit.value, hit.threshold, hit.cmp, (hit,)))
        else:
            clear.append(rid)
        carry = state.carry if d.action == DAY_ACTION_CARRY_CHECK else None
        values.append(RuleValue(rid, d.rule_id, hit.value, hit.threshold, hit.cmp, hit.fired,
                                yes_no=True, approaches=d.approaches, carry=carry))


# ---- level watch (GC-IC1 step 4c; A-37, ADR-242) -----------------------------------------------------------------
#: Each active watch is a yes/no rule ``watch.level.<direction>`` (``level_watch``): value = the spot, threshold = the
#: level, ``ge`` (above) / ``le`` (below), exact and inclusive. It goes to the alert gate as a yes/no value, so the
#: gate opens one record per episode. A withheld check (stale prices) or no spot -> NotChecked: no reading, never
#: False. F-71 memory does not apply (the user set the level to be told when it is reached).
WATCH_NO_SPOT: Final = f"{P}missing_spot"


def _add_watch_rules(state: StrategyState, why: str | None, stage_name: str | None,
                     out: tuple[list[Result], list[str], list[RuleValue]]) -> None:
    results, clear, values = out
    for w in state.watches:
        rid = level_watch.rule_id(w.direction)
        reached = None if why is not None else level_watch.answer(w, state.spot)
        if reached is None or state.spot is None:
            results.append(NotChecked(rid, rid, why or WATCH_NO_SPOT))
            continue
        cmp: Cmp = level_watch.CMP[w.direction]  # type: ignore[assignment]
        hit = Hit(rid, state.spot, w.level, cmp, reached)
        if reached:
            results.append(Flag(rid, rid, stage_name, hit.value, hit.threshold, hit.cmp, (hit,)))
        else:
            clear.append(rid)
        values.append(RuleValue(rid, rid, hit.value, hit.threshold, hit.cmp, reached, yes_no=True))


# ---- carry check (GC-IC1 step 1b; REQ-159 AC-4, S-06) ------------------------------------------------------------
#: ``beforeWeekend`` / ``beforeHoliday`` + action 0 ("Run the carry check"): on such a day from ``at`` the rule reads
#: True (a yes/no gate reading; the gate opens one record per episode, so later checks the same evening hold it).
#: The record carries ``StrategyState.carry`` (the 2% gap figures at the next open and the stated margin).
#: Not due (another day, or before ``at``) -> no answer. Holiday list not known -> NotChecked, never assumed a session.
#: A Thursday before a Friday holiday is both kinds: both switched-on rules answer, one record per rule id.
DAY_ACTION_CARRY_CHECK: Final = 0  # PLAYBOOK_DAY_RULE_ACTION_TEXT["0"], "Run the carry check"
BEFORE_WEEKEND: Final = "beforeWeekend"
BEFORE_HOLIDAY: Final = "beforeHoliday"
CARRY_WHENS: Final = (BEFORE_WEEKEND, BEFORE_HOLIDAY)
HOLIDAY_LIST_UNKNOWN: Final = f"{P}holiday_list_unknown"
DAY_ACTION_TIGHTEN: Final = 4  # PLAYBOOK_DAY_RULE_ACTION_TEXT["4"], "Tighten every trigger by this %"
DAY_RULE_NOT_CHECKED: Final = f"{P}day_rule_not_checked"
#: THE table of day-rule (kind, action) pairs the worker acts on (GC-IC1 step 10 fix, REQ-159 AC-4; B8: one place).
#: ``day_answers`` and ``adjustment_check._tighten`` act only on a pair listed here; the labels route sends the same
#: list to the editor and the plan sheet, which show every other switched-on rule as "not checked". A new acting pair
#: is added here only.
ACTING_DAY_PAIRS: Final = frozenset({
    ("expiry", DAY_ACTION_PREPARE_EXIT), ("expiry", DAY_ACTION_TIGHTEN),
    (BEFORE_WEEKEND, DAY_ACTION_CARRY_CHECK), (BEFORE_HOLIDAY, DAY_ACTION_CARRY_CHECK)})


def day_rule_acts(rule: Mapping) -> bool:
    """True when the worker acts on this rule's (kind, action) pair; every other pair is stored and shown only."""
    when, action = rule.get("when"), rule.get("action")
    return isinstance(when, str) and type(action) is int and (when, action) in ACTING_DAY_PAIRS
_NOON: Final = datetime.time(12, 0)
_SATURDAY: Final = 5


def _status(day: datetime.date, holidays: mc.Holidays | None) -> mc.MarketStatus:
    """The day-level status (read at noon, inside the session hours)."""
    return mc.session_status(datetime.datetime.combine(day, _NOON, IST), holidays)


def carry_day_kinds(today: datetime.date, holidays: mc.Holidays | None = None) -> frozenset[str] | None:
    """Today's carry day kinds from the NSE holiday data (``market_calendar``; ``holidays`` for tests only).
    ``beforeWeekend``: today is a session and a Saturday lies before the next session (the generator's ``day_type``).
    ``beforeHoliday``: today is a session and the next calendar weekday is a listed holiday. Today not a session ->
    empty. None = a year the answer needs has no holiday data (``NO_CALENDAR``): not known, never a guess."""
    status = _status(today, holidays)
    if status is mc.MarketStatus.NO_CALENDAR:
        return None
    if status is not mc.MarketStatus.OPEN:  # a weekend or a holiday itself: no carry day
        return frozenset()
    opens = mc.next_open(datetime.datetime.combine(today, _NOON, IST), holidays)
    if opens is None:
        return None
    kinds: set[str] = set()
    if any((today + datetime.timedelta(days=i)).weekday() == _SATURDAY for i in range(1, (opens.date() - today).days)):
        kinds.add(BEFORE_WEEKEND)
    weekday = today + datetime.timedelta(days=1)
    while weekday.weekday() >= _SATURDAY:
        weekday += datetime.timedelta(days=1)
    after = _status(weekday, holidays)
    if after is mc.MarketStatus.NO_CALENDAR:
        return None
    if after is mc.MarketStatus.CLOSED_HOLIDAY:
        kinds.add(BEFORE_HOLIDAY)
    return frozenset(kinds)


def carry_due(body: Mapping | None, state: StrategyState) -> bool:
    """True when a switched-on carry rule is due on ``state`` (its day kind and its time): the caller computes the
    carry figures (``StrategyState.carry``) only then, so no other check pays for them."""
    return isinstance(body, Mapping) and any(
        d.hit is not None and d.action == DAY_ACTION_CARRY_CHECK for d in day_answers(body, state))


def _carry_check(rule: Mapping, rid: str, state: StrategyState) -> DayAnswer | None:
    at = rule.get("at")
    if not isinstance(at, str) or not _HHMM.fullmatch(at):
        return DayAnswer(rid, DAY_ACTION_CARRY_CHECK, reason=DAY_RULE_INCOMPLETE)
    if state.hhmm is None:
        return DayAnswer(rid, DAY_ACTION_CARRY_CHECK, reason=f"{P}missing_clock")
    if state.hhmm < at:
        return None
    if state.carry_days is None:
        return DayAnswer(rid, DAY_ACTION_CARRY_CHECK, reason=HOLIDAY_LIST_UNKNOWN)
    if rule.get("when") not in state.carry_days:
        return None
    return DayAnswer(rid, DAY_ACTION_CARRY_CHECK, Hit(rid, state.hhmm, at, "ge", True))


# ---- situation rules (GC-IC1 step 6a; REQ-159 AC-5, ADR-240 (3)) ---------------------------------------------------
#: S-02 "Trending day" and S-12 "Big win early" are rules when the playbook lists the situation (its ``situations``,
#: present in every saved body since v1; no new body key). Each answers as a yes/no gate reading, id ``sit.<S-id>``,
#: and names its approaches on the record (the gate opens one record per episode, ``alert_gate.step``).
#: The thresholds are ADR-240 (3)'s, named here until the editor exposes them; NEVER read from the body, so a body
#: saved before this step fires the same way.
SITUATION_RULE_PREFIX: Final = "sit."
LEGACY_SITUATION_RULE_PREFIX: Final = "sit:"
TRENDING_DAY: Final = "S-02"
BIG_WIN_EARLY: Final = "S-12"
#: ADR-240 (1): S-03, S-04, S-05 are GUIDANCE (shown as words, never a rule that fires); ADR-244 adds S-08 and S-09.
#: ONE server constant: the playbook reply derives each situation's ``kind`` from it; never a key stored in a body.
GUIDANCE_SITUATIONS: Final = ("S-03", "S-04", "S-05", "S-08", "S-09")


def situation_kind(situation_id: object) -> str:
    return "guidance" if situation_id in GUIDANCE_SITUATIONS else "rule"


#: ADR-240 (3) numbers are settings (REQ-167 AC-4): ``other.situation_net_delta_per_lot`` (S-02, default 0.15) and
#: ``other.situation_big_win_percent`` (S-12, default 40, entry session only), carried on ``StrategyState``
SETTING_UNAVAILABLE: Final = f"{P}situation_setting_unavailable"
S12_APPROACHES: Final = ("A-24", "A-25")  # ADR-240 (3): take profit / close the whole position
MISSING_LEG_DELTA: Final = f"{P}missing_leg_delta"
MISSING_ENTRY_DAY: Final = f"{P}missing_entry_day"
_ROLL: Final = "roll"
SITUATION_ACTION: Final = -1  # a situation rule has no day-rule action index


def situation_rule_id(situation: str) -> str:
    return f"{SITUATION_RULE_PREFIX}{situation}"


def is_situation_rule_id(rule_id: object) -> bool:
    return isinstance(rule_id, str) and rule_id.startswith((SITUATION_RULE_PREFIX, LEGACY_SITUATION_RULE_PREFIX))


def situation_of(body: Mapping | None, rule_id: object) -> Mapping | None:
    """The ``situations`` entry of ``body`` that ``rule_id`` (``sit.S-02``) names; None when it names none."""
    if not is_situation_rule_id(rule_id) or not isinstance(body, Mapping):
        return None
    sid = rule_id[len(SITUATION_RULE_PREFIX):]
    listed = body.get("situations")
    if not isinstance(listed, list):
        return None
    return next((x for x in listed if isinstance(x, Mapping) and x.get("id") == sid), None)


def _listed(body: Mapping, situation: str) -> bool:
    return situation_of(body, situation_rule_id(situation)) is not None


def _trending_day(body: Mapping, state: StrategyState, why: str | None) -> DayAnswer | None:
    """S-02: |net delta per lot| >= 0.15 (``ratios.net_delta_per_lot``, the engine sum). None = no answer: the
    playbook does not list S-02, or it offers no roll now (none on, or S-11's limit)."""
    rid = situation_rule_id(TRENDING_DAY)
    rolls = tuple(a for a in offered_now(body, state.adjustments_used) if KINDS.get(a) == _ROLL)
    if not _listed(body, TRENDING_DAY) or not rolls:
        return None
    if why is not None:
        return DayAnswer(rid, SITUATION_ACTION, reason=why)
    if state.s02_delta_per_lot is None:  # the setting was not read: never a typed stand-in
        return DayAnswer(rid, SITUATION_ACTION, reason=SETTING_UNAVAILABLE)
    if not state.held or any(x.greeks is None or x.greeks.delta is None for x in state.held):
        return DayAnswer(rid, SITUATION_ACTION, reason=MISSING_LEG_DELTA)  # never a missing delta read as 0
    try:
        num, den = ratios.net_delta_per_lot(tuple((x.greeks, Action(x.side), x.lots, x.lot) for x in state.held))
    except ValueError:
        return DayAnswer(rid, SITUATION_ACTION, reason=MISSING_LEG_DELTA)
    hit = _exact(rid, num, den, state.s02_delta_per_lot, "ge")
    return DayAnswer(rid, SITUATION_ACTION, hit, approaches=rolls if hit.fired else ())


def _big_win_early(body: Mapping, state: StrategyState, why: str | None) -> DayAnswer | None:  # noqa: PLR0911
    """S-12: on the entry session (IST date of the first order) profit >= 40% of max profit (T-07's engine ratio).
    Another session -> no answer (day 1 only). Entry day or today not known -> NotChecked, never False."""
    rid = situation_rule_id(BIG_WIN_EARLY)
    offered = offered_now(body, state.adjustments_used)
    named = tuple(a for a in S12_APPROACHES if a in offered)
    if not _listed(body, BIG_WIN_EARLY) or not named:
        return None
    if state.entry_day is None:
        return DayAnswer(rid, SITUATION_ACTION, reason=MISSING_ENTRY_DAY)
    if state.today is None:
        return DayAnswer(rid, SITUATION_ACTION, reason=f"{P}missing_clock")
    if state.today != state.entry_day:
        return None
    if why is not None:
        return DayAnswer(rid, SITUATION_ACTION, reason=why)
    if state.s12_percent is None:  # the setting was not read: never a typed stand-in
        return DayAnswer(rid, SITUATION_ACTION, reason=SETTING_UNAVAILABLE)
    try:
        pnl = _need(state.pnl, "pnl")
        hit = _exact(rid, *ratios.profit_pct_of_max_profit(pnl, _finite(state.max_profit, "max_profit")),
                     state.s12_percent, "ge")
    except _Missing as e:
        return DayAnswer(rid, SITUATION_ACTION, reason=e.code, slots=e.slots)
    return DayAnswer(rid, SITUATION_ACTION, hit, approaches=named if hit.fired else ())


def situation_answers(body: Mapping, state: StrategyState, why: str | None = None) -> tuple[DayAnswer, ...]:
    """S-02 and S-12 answered on ``state`` (the one function the screen and the worker reach through ``evaluate``)."""
    return tuple(a for a in (_trending_day(body, state, why), _big_win_early(body, state, why)) if a is not None)


def _add_situation_rules(body: Mapping, state: StrategyState, why: str | None, stage_name: str | None,  # noqa: PLR0913
                         out: tuple[list[Result], list[str], list[RuleValue]],
                         memory: tuple[dict[str, dict[str, bool]], StrategyState | None]) -> None:
    """S-02 / S-12 into ``evaluate``'s results / clear / values, a yes/no value each (as the day rules). S-02 follows
    F-71 like a trigger (``memory`` = the rule memory being built, the entry state): true at entry and not yet seen
    clear -> AlreadyTrue, not a crossing. S-12 is a day-1 event rule and has no memory."""
    results, clear, values = out
    new, entry_state = memory
    for d in situation_answers(body, state, why):
        if d.hit is None:
            results.append(NotChecked(d.rule_id, d.rule_id, d.reason or MISSING_LEG_DELTA, d.slots))
            continue
        hit = d.hit
        mem = None
        if d.rule_id == situation_rule_id(TRENDING_DAY):
            if d.rule_id not in new:
                at_entry = next((a.hit for a in situation_answers(body, entry_state) if a.rule_id == d.rule_id),
                                None) if entry_state is not None else None
                new[d.rule_id] = {"held_at_entry": bool(at_entry is not None and at_entry.fired), "seen_clear": False}
            mem = new[d.rule_id]
        if not hit.fired and mem is not None:
            mem["seen_clear"] = True
        held = mem is not None and mem["held_at_entry"] and not mem["seen_clear"] and not _speaks_again(state)
        if hit.fired and held:
            results.append(AlreadyTrue(d.rule_id, d.rule_id, hit.value, hit.threshold, cmp=hit.cmp))
            continue
        if hit.fired:
            results.append(Flag(d.rule_id, d.rule_id, stage_name, hit.value, hit.threshold, hit.cmp, (hit,)))
        else:
            clear.append(d.rule_id)
        values.append(RuleValue(d.rule_id, d.rule_id, hit.value, hit.threshold, hit.cmp, hit.fired,
                                yes_no=True, approaches=d.approaches))
