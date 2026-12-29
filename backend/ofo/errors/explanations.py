# ruff: noqa: E501, PLC0415
"""Explanation templates: platform wording that is NOT an error (W-024 round 9 part 2).

Decision (orchestrator as product owner, recorded in work/W-024.md): the timeline "why did this trigger?" text is not
an error, so REQ-065 AC-2's four parts do not apply; it is still platform wording, so it comes from this fixed,
reviewed catalogue (ADR-003 Q226: "every platform message comes from a fixed, reviewed template catalogue with typed
slots"), passes the same wording check, and is pinned in the same pin file as the error templates.

Each template is one line of an explanation and names which of the three explanation fields it belongs to:
`what_triggered`, `values_seen` or `rule`. Recorded data (the user's rule text, a source name, what the broker
reported) is printed exactly as stored, quoted, and never scanned as our wording.
"""
from __future__ import annotations

import datetime
import functools
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from pathlib import Path
from types import MappingProxyType

from ofo import wording as _wording
from ofo.errors.gate_slots import (
    ClockTime,
    ContractNames,
    Date,
    PlaybookField,
    PlaybookName,
    PlaybookTriggerLabel,
    PlaybookTypeName,
    PlaybookUnit,
)
from ofo.errors.slots import Count, SlotType, _require_exact
from ofo.errors.templates import MARGIN_SHORTFALL_NEXT_ACTION, ZERODHA_BUSY_TEXT

EXPLANATION_FIELDS: tuple[str, ...] = ("what_triggered", "values_seen", "rule")


_PASSED_MAX = 4096
_PASSED: dict[str, None] = {}  # explanation texts that passed every check below (REQ-049 AC-4: one scan per text)


def check_explanation_wording(text: str, where: str) -> None:
    """The platform's own words of an explanation: the old timeline phrase list AND the shared Q226/Q230 checker."""
    from ofo.strategy.wording import find_banned_phrases

    if type(text) is str and text in _PASSED:
        _wording.is_nfkc_clean_latin("a")  # a public entry: it verifies the checker, so a remembered pass fails closed (ADR-056 (1))
        return
    if not any(ch.isalpha() for ch in text):
        return  # a template of slots and punctuation only ("{a}: {b}") holds no platform words to check
    found = find_banned_phrases(text)
    found += [hit for hit in _wording.find_advice_wording(text) if hit not in found]
    if found:
        raise ValueError(f"the platform's own answer wording contains advice phrases {found}: {text!r}")
    _wording.check_platform_text(text, where)
    if type(text) is str:  # only a PASS of an exact str is remembered; a refusal raised above and is never stored
        if len(_PASSED) >= _PASSED_MAX:
            _PASSED.clear()
        _PASSED[text] = None


# --- typed slots --------------------------------------------------------------------------------------------------

_EXPLANATION_MINT = object()


class ExplanationText(str):
    """A finished explanation line: made ONLY by `render_explanation()` (fix round, review MAJOR-1/MAJOR-2). A typed
    API field (ofo_app.api_models.CatalogueText) and the `Explained` slot accept this type and refuse a plain str, so
    text built anywhere else cannot pass as an explanation. Joining or slicing one gives a plain `str` again."""

    __slots__ = ()

    def __new__(cls, text: str, _mint: object = None) -> "ExplanationText":
        if _mint is not _EXPLANATION_MINT:
            raise TypeError("ExplanationText is made only by render_explanation()")
        return super().__new__(cls, text)


#: A recorded single value: no whitespace, at most 64 characters, so it can never carry a sentence.
_TOKEN_MAX = 64


class Recorded(SlotType):
    """A recorded VALUE printed exactly as stored (fix round, review MAJOR-1: no free text). Accepted: `int` (not
    bool), `Decimal`, a date/time, an `Enum` member's value, an `ExplanationText`, or a `str` that is one token (no
    whitespace, at most 64 characters: an id, a symbol, a code, a number). A sentence is refused: the user's own
    words go in a `UserText` slot (quoted), a nested explanation in an `Explained` slot."""

    @staticmethod
    def validate(value: object) -> None:
        if isinstance(value, BaseException):
            raise TypeError("an exception is never a slot value")
        if type(value) in (int, Decimal, datetime.date, datetime.time, datetime.datetime, ExplanationText):
            return
        if isinstance(value, Enum) and type(value.value) in (str, int):
            Recorded.validate(value.value)
            return
        if type(value) is str and value and len(value) <= _TOKEN_MAX and not any(ch.isspace() for ch in value):
            return
        raise TypeError(f"Recorded slot takes a typed value or one token, got {type(value).__name__} {value!r:.40}")

    @staticmethod
    def format(value: object) -> str:
        if isinstance(value, Enum):
            return str(value.value)
        return str.__str__(value) if isinstance(value, str) else str(value)


class Explained(SlotType):
    """A nested explanation line: exactly an `ExplanationText` from `render_explanation()`."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not ExplanationText:
            raise TypeError(f"Explained slot takes a render_explanation() result, got {type(value).__name__}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class Reason(SlotType):
    """A catalogue sentence of the evaluator's own (a `render()` result), printed as its first part (what happened):
    the reason a rule is not being checked, carried into the one line the card shows (GC-ICFIX u113, ADR-304 (3))."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.errors.model import UserFacingError  # late: the model module imports this one

        if type(value) is not UserFacingError:
            raise TypeError(f"Reason slot takes a render() result, got {type(value).__name__}")

    @staticmethod
    def format(value: object) -> str:
        return value.what_happened  # type: ignore[attr-defined]


class Quoted(SlotType):
    """Recorded text (the user's rule text, a source name, a broker answer), printed quoted: never our wording. A
    platform line stored as that text (an `ExplanationText`) is accepted and quoted the same way."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is ExplanationText:
            return
        _require_exact(value, str, "Quoted")

    @staticmethod
    def format(value: str) -> str:
        return f'"{str.__str__(value)}"'


#: REQ-134 AC-1: the name a strategy holds until the user types one (the prefill, and every row saved before
#: migration 0025). Kept in the wording door; ofo.strategy.definition re-exports it for the strategy code.
DEFAULT_STRATEGY_NAME = "New Strategy"

_USER_WORDS_MINT = object()

#: The request-parsing layer (W-024 round 10 item 3): the modules where a value the user typed first enters the
#: domain. Only code IN these modules can mint `UserWords`; each entry names the request field it parses.
REQUEST_LAYER: Mapping[str, str] = MappingProxyType({
    "ofo.admin.client_id": "the Client ID an admin types (normalise_client_id)",
    "ofo.adjustment.playbook_text": "a playbook's name the user typed (name_shown)",
    "ofo.rules.model": "a rule's name and description the user typed (Rule.shown_name)",
    "ofo.strategy.definition": "the strategy settings the user changed (rules_ref, risk_limits, preferences)",
    "ofo.strategy.stored_form": "a strategy's name the user typed (check_strategy_name)",
})


class UserWords(str):
    """The user's own words, as parsed from a request field. Made ONLY by `user_words()` called from a module of
    `REQUEST_LAYER`; a direct call raises, so text from an exception (`str(e)`) built anywhere else cannot become
    user text."""

    __slots__ = ()

    def __new__(cls, text: str, _mint: object = None) -> "UserWords":
        if _mint is not _USER_WORDS_MINT:
            raise TypeError("UserWords is made only by user_words() in the request-parsing layer")
        return super().__new__(cls, text)


def user_words(value: object) -> UserWords:
    """Mint `UserWords` from a request field's value. Callable only from a `REQUEST_LAYER` module (fail closed: an
    unknown caller is refused); an exception, a non-`str` or a blank value is refused."""
    import sys

    caller = sys._getframe(1).f_globals.get("__name__")  # noqa: SLF001 - the caller's module is the door
    if caller not in REQUEST_LAYER:
        raise TypeError(f"user_words() is callable only from the request-parsing layer, not {caller!r}")
    if isinstance(value, BaseException):
        raise TypeError("an exception is never user text")
    _require_exact(value, str, "UserText")
    if not str.__str__(value).strip():
        raise ValueError("UserText must not be blank")
    return UserWords(value, _USER_WORDS_MINT)


class UserText(Quoted):
    """The user's own words (a rule name they typed, a value they entered), quoted word for word in the labelled place
    the template gives it (ADR-003 Q226: "Zerodha's or the user's own text is only quoted, word for word, in a
    labelled field"). Round 10 item 3: the slot takes only `UserWords` (minted by the request-parsing layer) or an
    `ExplanationText` (a platform line, e.g. a default rule description); a plain `str` - e.g. `str(e)` - is refused,
    and `UserText(...)` itself raises."""

    def __new__(cls, *args: object, **kwargs: object) -> "UserText":
        raise TypeError("UserText is a slot type; user text is minted only by user_words() in the request layer")

    @staticmethod
    def validate(value: object) -> None:
        if isinstance(value, BaseException):
            raise TypeError("an exception is never a slot value")
        if type(value) is ExplanationText or type(value) is UserWords:
            return
        raise TypeError(f"UserText slot takes UserWords from the request layer, got {type(value).__name__}")


#: Plain-language names of every rule input (units as REQ-041 AC-4 / ofo.rules.inputs define them), by enum name.
INPUT_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "UNDERLYING_LEVEL": "underlying level",
    "UNDERLYING_MOVE_POINTS": "underlying move (points)",
    "UNDERLYING_MOVE_PCT": "underlying move (%)",
    "DISTANCE_TO_SHORT_STRIKE": "distance to the nearest short strike (points)",
    "DISTANCE_TO_BREAKEVEN": "distance to the nearest breakeven (points)",
    "NET_PREMIUM": "net premium (Rs)",
    "LIVE_PNL": "live P&L (Rs)",
    "PNL_PCT_OF_MAX_PROFIT": "P&L as % of max profit",
    "PNL_PCT_OF_MAX_LOSS": "loss as % of max loss",
    "DTE": "days to expiry",
    "TIME_OF_DAY": "time of day (minutes after midnight IST)",
    "IV": "implied volatility",
    "IV_PERCENTILE": "IV percentile",
    "DELTA": "delta",
    "GAMMA": "gamma",
    "THETA": "theta",
    "VEGA": "vega",
})
OP_TEXT: Mapping[str, str] = MappingProxyType({"GTE": "at or above", "GT": "above", "LTE": "at or below", "LT": "below"})
ACTION_TEXT: Mapping[str, str] = MappingProxyType({
    "ALERT_ONLY": "alert only",
    "ALERT_AND_PREPARE_ORDERS": "alert and prepare orders for your review",
})
#: The words for a rule template's direction (ofo.rules.templates.Direction) and volatility measure (InputName).
DIRECTION_TEXT: Mapping[str, str] = MappingProxyType({"AT_OR_ABOVE": "at or above", "AT_OR_BELOW": "at or below"})
MEASURE_TEXT: Mapping[str, str] = MappingProxyType({"IV": "implied volatility", "IV_PERCENTILE": "IV percentile"})
#: The four partial-execution choices a user picks (REQ-058 AC-2; the first two spelled as the requirement fixes them).
CHOICE_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "COMPLETE_STRATEGY": "Complete Strategy",
    "RETRY_FAILED_LEG": "Retry Failed Leg",
    "REVIEW_MANUALLY": "Review Manually",
    "CLOSE_PARTIAL_STRATEGY": "Exit Partial Strategy",
})
#: The order-sequence step names (ofo.execution.sequence.StepKind).
STEP_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "PROTECTION": "Place bought legs",
    "SHORT_POSITIONS": "Place sold legs",
    "OTHER": "Other legs",
})
#: The labels of the Builder's change history (W-016 / REQ-070 AC-2 to AC-4) and of the scenario and health tables.
BUILDER_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "ORIGINAL": "Original suggested setup",
    "STRIKE": "User modified strike",
    "QUANTITY": "User changed quantity",
    "ADD_LEG": "User added leg",
    "REMOVE_LEG": "User removed leg",
    "EXPIRY": "User changed expiry",
    "ALTERNATIVE": "Setup changed to alternative",
    "RESTORE": "User restored an earlier configuration",
    "UNDO": "User undid the last change",
})
#: Owner wording 2026-10-31: approach names that contain a strategy shape's name are data, not code (REQ-028 AC-5:
#: no backend module names a template); read from ofo/adjustment/approach_names_with_shape_words.json.
_APPROACH_NAMES_FILE = Path(__file__).resolve().parent.parent / "adjustment" / "approach_names_with_shape_words.json"
_SHAPE_WORD_NAMES: Mapping[str, str] = MappingProxyType(json.loads(_APPROACH_NAMES_FILE.read_text(encoding="utf-8")))
#: W-196 (REQ-155, ADR-214): the names of the iron condor adjustment approaches, by catalogue A-id (decision support).
ADJUSTMENT_APPROACH_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "A-36": "No change",
    "A-01": "Roll the untested spread to the strikes your roll setting picks (same width, same expiry)",
    "A-05": "Roll the tested spread to the strikes your roll setting picks (same width, same expiry)",
    "A-29": "Reduce the tested side",
    "A-28": "Close the tested spread",
    "A-11": _SHAPE_WORD_NAMES["A-11"],
    "A-31": "Exit the whole strategy",
})
#: ADR-238 (GC-IC1 step 2): the exit and reduce approaches the approach builder builds; their shown names are the
#: playbook editor's own labels below (one home per text), their one-line texts are in ADJUSTMENT_APPROACH_ABOUT_TEXT.
EXIT_REDUCE_BUILT: tuple[str, ...] = ("A-24", "A-25", "A-26", "A-27", "A-35")
#: ADR-239 (GC-IC1 step 3): the roll approaches the approach builder builds; names and one-line texts as above.
ROLL_BUILT: tuple[str, ...] = ("A-02", "A-04")
#: ADR-331 (4): approaches removed from the app. A stored playbook may still list one; it is never built, offered or
#: shown, and its name stays only so an old record can be read.
RETIRED_APPROACHES: tuple[str, ...] = ("A-06",)
#: GC-ADJ2 step 3 (REQ-159 AC-5, REQ-160 AC-1): the playbook editor's names of the approaches NOT in ADJUSTMENT_APPROACH_LABEL_TEXT (that table stays the one home of its ids; a test holds the two disjoint). Source: tests/fixtures/adjust_scenarios/_playbooks.json approaches.
PLAYBOOK_APPROACH_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "A-02": "Roll the tested short to the strike your roll setting picks",
    "A-03": "Roll out in time (same strikes, next expiry)",
    "A-04": "Roll up/down and out (diagonal roll)",
    "A-06": "Shift the tested spread by N strikes: a call spread up, a put spread down",
    "A-07": "Re-centre / reset around spot",
    "A-08": "Straddle-ise (move the untested short to the tested strike)",
    "A-09": "Add wings (buy far options on each side)",
    "A-10": _SHAPE_WORD_NAMES["A-10"],
    "A-12": "Convert to a (broken-wing) butterfly",
    "A-13": _SHAPE_WORD_NAMES["A-13"],
    "A-14": "Calendar / diagonal on the tested side",
    "A-15": "Ratio fix (buy back the extra short or add a far long)",
    "A-16": "Long option to debit spread",
    "A-17": "Roll a winning long up and take capital out",
    "A-18": "Gamma scalp with futures (trade futures as spot moves to stay delta-neutral)",
    "A-19": "Add a second calendar at the new spot",
    "A-20": "Delta hedge with futures",
    "A-21": "Delta hedge with a synthetic future",
    "A-22": "Debit spread in the direction of the breach",
    "A-23": "Delta-neutral helper (calculator)",
    "A-24": "Take profit, whole strategy",
    "A-25": "Take partial profit (close X%)",
    "A-26": "Buy back the decayed untested short (its wing stays)",
    "A-27": "Buy back cheap shorts",
    "A-35": "Time exit",
    "A-32": "Stop-loss per leg",
    "A-33": "Move stop to cost after one stop",
    "A-34": "Re-enter after a stop",
    "A-30": "Add lots to the tested side",
    "A-37": "Alert only / watch a level",
    "A-38": "Pause monitoring until a time",
})
#: The shown name of EVERY approach the approach builder builds (ADR-221 / ADR-238 / ADR-239): the first table's 7 plus
#: the exit, reduce and roll approaches by their playbook editor names. ONE home: the ApproachLabel slot validates on it
#: and ``approaches.NAMES`` is it (IC e2e fix-opps: the slot took only the first 7, so a T-19 line whose cheapest was
#: A-26 lost its approach and cost).
BUILT_APPROACH_NAMES: Mapping[str, str] = MappingProxyType({
    **ADJUSTMENT_APPROACH_LABEL_TEXT,
    **{a: PLAYBOOK_APPROACH_LABEL_TEXT[a] for a in (*EXIT_REDUCE_BUILT, *ROLL_BUILT)},
})
#: GC-ADJ2 step 3 (REQ-159 AC-4): each day-and-date rule kind in words.
PLAYBOOK_DAY_RULE_KIND_TEXT: Mapping[str, str] = MappingProxyType({
    "weekday": "Every week on",
    "beforeWeekend": "The last session before a weekend",
    "beforeHoliday": "The day before a market holiday",
    "afterBreak": "The first session after a weekend or holiday",
    "expiry": "Expiry day",
    "beforeExpiry": "The day before expiry",
    "monthlyWeek": "Monthly-expiry week",
    "dom": "Day of the month",
    "date": "A specific date",
    "event": "A known event day (needs the admin event list)",
    "away": "My unavailable days (fires the session before the first day)",
})
#: GC-ADJ2 step 3 (REQ-159 AC-4): each day rule action (body ``action`` index) in words.
PLAYBOOK_DAY_RULE_ACTION_TEXT: Mapping[str, str] = MappingProxyType({
    "0": "Run the carry check (overnight margin, gap loss)",
    "1": "Show reduce / partial profit / exit",
    "2": "Show add-hedge where it applies",
    "3": "Pause suggestions",
    "4": "Tighten every trigger by this %",
    "5": "Prepare an exit for review",
    "6": "Do not suggest rolls",
})
#: GC-ICFIX issue 19: the one plain sentence for a day rule whose id the code cannot read (the raw id is never shown)
DAY_RULE_GENERIC_TEXT: str = "A scheduled check for this trade"
#: GC-IC1 4c (A-37, ADR-242): a level-watch record's words by direction (pending owner read).
LEVEL_WATCH_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "above": "Watched level reached (at or above)",
    "below": "Watched level reached (at or below)",
})
#: Item 88 (ADR-350 (2), proposed; all wording pending owner read): the NEUTRAL words of a rule that is only being
#: watched or could not be checked, keyed by every trigger type: (what is measured, the kind of its figure). Never an
#: event ("reached", "crossed") and never an instruction. A type missing here is NOT listed as watched (fail closed).
QUIET_RULE_TEXT: Mapping[str, tuple[str, str]] = MappingProxyType({
    "T-01": ("Distance from spot to the nearest sold strike", "pct"),
    "T-01b": ("Points between spot and the nearest sold strike", "points"),
    "T-02": ("Profit or loss at expiry if the index stays at its current level", "rupees"),
    "T-03": ("Largest delta of a sold option", "plain"),
    "T-04": ("Net position delta per lot", "plain"),
    "T-05": ("One side's value against the other side's", "times"),
    "T-06": ("Loss as a share of max loss", "pct"),
    "T-06b": ("Loss against the credit received", "times"),
    "T-07": ("Profit as a share of max profit", "pct_before_charges"),
    "T-08": ("Highest sold option premium against its entry premium", "times"),
    "T-09": ("Lowest sold option premium", "rupees"),
    "T-10b": ("Time exit", "time"),
    "T-11": ("Change in the options' IV since entry", "points"),
    "T-11b": ("India VIX change today", "pct"),
    "T-11c": ("India VIX percentile", "pct"),
    "T-12": ("Spot move since entry, in expected moves", "sd"),
    "T-13": ("Gap at the open", "pct"),
    "T-14": ("Loss from a 1% index move as a share of margin", "pct"),
    "T-14t": ("Theta per day as a share of premium left", "pct"),
    "T-14v": ("Loss from a 1 point rise in IV as a share of max profit", "pct"),
    "T-15": ("Margin used as a share of available margin", "pct"),
    "T-16": ("Loss as a share of the margin blocked", "pct"),
    "T-18": ("Adjustments used", "count"),
    "T-19": ("Premium left to earn against the cost of the cheapest adjustment we could price", "times"),
    "T-20": ("Index level against your level", "plain"),
    "T-20b": ("Market trend reading (ADX)", "plain"),
    "stop.credit_x": ("Loss against the net credit limit", "rupees"),
    "plan.rupee_loss": ("Loss against your plan's loss stop", "rupees"),
    "plan.rupee_profit": ("Profit or loss against your plan's rupee target", "rupees"),
    "watch.level.above": ("Index level against your level", "plain"),
    "watch.level.below": ("Index level against your level", "plain"),
    "sit.S-02": ("Net position delta per lot (trending day check)", "plain"),
    "sit.S-12": ("Profit as a share of max profit (early win check)", "pct"),
    "day.5": ("Distance from spot to the nearest sold strike (expiry day check)", "pct"),
})
#: the trigger types with no watched line: (name in the not-checked list, why it is never watched)
QUIET_RULE_EXCLUDED: Mapping[str, tuple[str, str]] = MappingProxyType({
    "T-21": ("Price freshness", "a guard, not a limit: with old prices every rule is not checked"),
    "day.0": ("Carry check", "answers only when due, and is then always a flag: it has no quiet state"),
    "day.4": ("Expiry day tightening", "changes other limits: it has no reading of its own"),
})
_QUIET_UNIT: Mapping[str, str] = MappingProxyType({
    "pct": " %", "pct_before_charges": " % before charges", "points": " points", "times": " times", "sd": " SD", "plain": ""})
_QUIET_SIDE: Mapping[str, str] = MappingProxyType({"le": "at or below", "ge": "at or above", "lt": "below"})


def quiet_template_id(key: str, variant: str) -> str:
    return f"adjust_quiet_{key.replace('.', '_').replace('-', '_').lower()}_{variant}"


#: contract step 3 (ADR-247/251): the 2x-credit stop line's label on an alert (rule ``stop.credit_x``)
STOP_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "credit_x": "Loss reached 2x the net credit collected so far",
})
#: GC-ADJ2 step 3 (REQ-160 AC-1): each playbook guard key (body ``guards``) in words, shown on Limits and guards.
PLAYBOOK_GUARD_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "entry_guide": "Entry this playbook assumes",
    "hide_oi_below": "Hide strikes with open interest below",
    "hide_spread_pct_of_mid_above": "Hide strikes whose bid-ask spread is above this % of the mid price",
    "max_adjustments": "Most adjustments for one strategy",
    "order_sequence": "Order sequence",
    "profit_target_pct_of_max_profit": "Profit target (% of max profit)",
    "roll_debit_limit": "Most debit paid for one roll",
    "stop_line_pct_of_margin": "Stop line (% of margin)",
    "stop_line_pct_of_max_loss": "Stop line (% of max loss)",
    "stop_line_rule": "Stop line rule",
    "time_exit": "Time exit",
    "warn_cost_pct_of_premium_left": "Warn when an adjustment costs more than this % of the premium left",
})
#: GC-ADJ2 step 3 (REQ-160 AC-1): the plain-words summary's sentences. A doubled brace is a slot the editor fills from the body ({name} after rendering); the words are the catalogue's.
PLAYBOOK_SUMMARY_TEXT: Mapping[str, str] = MappingProxyType({
    "type_line": "{{type}}, {{kind}} expiry. Stages: {{stages}}.",
    "kind_weekly": "weekly",
    "kind_monthly": "monthly",
    "stage_open": "{{name}} ({{from}}+ days left)",
    "stage_span": "{{name}} ({{from}}-{{to}} days left)",
    "stage_single": "{{name}} ({{from}} days left)",
    "looks_head": "Looks at an adjustment when (numbers per stage):",
    "trigger": "{{label}}: {{values}}",
    "trigger_unit": "{{label}}: {{values}} {{unit}}",
    "rules_head": "Combined rules:",
    "rule_all": "{{id}}: only when {{members}} all hold",
    "joiner_and": " and ",
    "shows": "Shows {{count}} approaches.",
    "days_head": "Day rules:",
    "day_rule": "{{when}} at {{at}}: {{action}}",
    "days_none": "none",
    "plan": "Plan: {{clauses}}.",
    "plan_target": "target {{target}} % of max profit",
    "plan_stop": "stop at {{stop_words}}",
    "plan_max": "at most {{max}} adjustments",
    "plan_joiner": ", ",
    # the three stop words: the same words as the plan_stop_words_* explanations (a test holds them equal)
    "stop_loss": "{{pct}} % of max loss",
    "stop_margin": "{{margin}} % of margin",
    "stop_either": "{{pct}} % of max loss or {{margin}} % of margin, whichever comes first",
})
#: GC-ADJ1 step 3 (REQ-046 AC-3, REQ-045 AC-5): one plain line per approach, shown in the Review adjustment drawer before
#: any pick. No figure, no ranking word (ADR-003).
ADJUSTMENT_APPROACH_ABOUT_TEXT: Mapping[str, str] = MappingProxyType({
    "A-36": "Keep every leg as it is. This is the baseline the others are compared with.",
    "A-01": "Move the side that spot is moving away from closer to spot, keeping its width.",
    "A-05": "Move the side that spot is pressing on further out, keeping its width.",
    "A-29": "Close part of the side that spot is pressing on and keep the rest.",
    "A-28": "Close the whole side that spot is pressing on and keep the other side.",
    "A-11": "Move both short strikes to the strike nearest spot, keeping each wing's distance.",
    "A-31": "Close every open leg.",
    "A-24": "Close every open leg to keep the profit made so far.",
    "A-25": "Close the same part of every leg's lots and keep the rest open.",
    "A-26": "Buy back the short leg of the side spot is moving away from once most of its price is gone; its wing stays.",
    "A-27": "Buy back the short legs priced at or below your playbook's limit for this stage.",
    "A-35": "Close every open leg on expiry day from the time exit your playbook sets.",
    "A-02": "Move only the short leg of the side spot is pressing on further away; its wing stays, so the spread "
            "narrows.",
    "A-04": "Close the spread of the side spot is pressing on and open the same width in the next expiry, further "
            "away.",
    "A-06": "Move the short and wing of the side spot is pressing on by your set number of listed strikes away "
            "from spot.",
})
#: REQ-156 AC-2 (ADR-214 (2a)): each compare criterion row's shown name, in the AC-2 group order
ADJUSTMENT_CRITERION_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "credit": "Credit (+) or debit (-)",
    "cost": "Charges plus bid-ask cost",
    "cost_pct": "Cost as % of premium left",  # ADR-230 (3)
    "max_profit_change": "Change in max profit",  # ADR-230 (3)
    "margin_change": "Margin change (negative = margin freed)",
    "max_loss": "Max loss",
    "move_m2": "P&L if spot falls 2%",
    "move_m1": "P&L if spot falls 1%",
    "move_p1": "P&L if spot rises 1%",
    "move_p2": "P&L if spot rises 2%",
    "breakevens": "Breakevens",
    "max_profit": "Max profit",
    "premium_left": "Premium still left to earn",
    "pop": "POP",
    "delta": "Net delta (Rs per index point, whole position)",
    "gamma": "Gamma",
    "theta": "Theta",
    "vega": "Vega",
    "adjustments": "Adjustments used",
    "liquidity": "Strike liquidity (widest bid-ask spread)",
    "fresh": "Would you open this fresh",
})
#: REQ-156 AC-3: each row's leader in plain words (decision-support words only, ADR-003: no ranking word)
#: ADR-330 (3): what the user answers an actionable alert with, and how History names an answer (ofo.alerts)
ALERT_ANSWER_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "exit": "Exit the position", "continue": "Continue with the position", "add_legs": "Add the legs again",
    "confirm_new_shape": "Confirm the new shape", "closed_by_system": "Closed: the position ended",
    "noted": "Information",
})
ADJUSTMENT_LEADER_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "credit": "Most credit",
    "cost": "Lowest cost",
    "cost_pct": "Lowest cost for the premium left",
    "max_profit_change": "Largest rise in max profit",
    "margin_change": "Lowest margin change",  # the lowest value = frees the most margin, not "smallest"
    "max_loss": "Smallest max loss",
    "move_m2": "Highest P&L at -2%",
    "move_m1": "Highest P&L at -1%",
    "move_p1": "Highest P&L at +1%",
    "move_p2": "Highest P&L at +2%",
    "breakevens": "Widest profit range",
    "max_profit": "Highest max profit",
    "premium_left": "Most premium left",
    "pop": "Highest POP",
    "delta": "Closest to delta-neutral",
    "gamma": "Gamma closest to zero",
    "theta": "Most theta",
    "vega": "Vega closest to zero",
    "adjustments": "Fewest adjustments",
    "liquidity": "Tightest spreads",
    "fresh": "Smallest fresh max loss",
})
#: ADR-230 (3): the lines of the cost breakdown opened under the compare's cost row (approximate, Sensibull's panel order)
ADJUSTMENT_CHARGE_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "brokerage": "Brokerage charges",
    "stt": "STT",
    "exchange": "Exchange transaction charges",
    "gst": "GST",
    "stamp": "Stamp duty",
    "sebi": "SEBI turnover fee",
    "charges_total": "Total charges (approximate)",
    "bid_ask": "Bid-ask cost",
})
SCENARIO_VIEW_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "AT_EXPIRY": "At Expiry",
    "ESTIMATED_NOW": "Estimated Now",
})
HEALTH_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "HEALTHY": "No condition met",
    "WATCH": "Near a condition",
    "ADJUSTMENT_OPPORTUNITY": "Adjustment opportunity",
    "EXIT_CONDITION_REACHED": "Exit condition reached",
})
FOLLOW_UP_TEXT: Mapping[str, str] = MappingProxyType({
    "ALERT_GENERATED": "Alert generated",
    "ORDER_PREPARED": "Order prepared",
    "CONFIRMATION_REQUIRED": "Confirmation required",
    "EXECUTED": "Executed",
    "BROKER_REPORTED": "Zerodha reported",
    "RECONCILIATION_SUCCEEDED": "Reconciliation succeeded",
})


def _enum_slot(name: str, enum_loader: Callable[[], type], table: Mapping[str, str]) -> type[SlotType]:
    def validate(value: object) -> None:
        if type(value) is not enum_loader() or value.name not in table:  # type: ignore[attr-defined]
            raise TypeError(f"{name} slot requires a known {enum_loader().__name__}, got {value!r}")

    def format(value: object) -> str:
        return table[value.name]  # type: ignore[attr-defined]

    return type(name, (SlotType,), {"validate": staticmethod(validate), "format": staticmethod(format)})


def _input_name() -> type:
    from ofo.rules.inputs import InputName
    return InputName


def _op() -> type:
    from ofo.rules.conditions import Op
    return Op


def _action() -> type:
    from ofo.rules.model import RuleAction
    return RuleAction


def _follow_up() -> type:
    from ofo.timeline.catalogue import FollowUpKind
    return FollowUpKind


def _direction() -> type:
    from ofo.rules.templates import Direction
    return Direction


InputLabel = _enum_slot("InputLabel", _input_name, INPUT_LABEL_TEXT)
OpWords = _enum_slot("OpWords", _op, OP_TEXT)
ActionWords = _enum_slot("ActionWords", _action, ACTION_TEXT)
FollowUpLabel = _enum_slot("FollowUpLabel", _follow_up, FOLLOW_UP_TEXT)
DirectionWords = _enum_slot("DirectionWords", _direction, DIRECTION_TEXT)
MeasureWords = _enum_slot("MeasureWords", _input_name, MEASURE_TEXT)


class Amount(SlotType):
    """A rule threshold the user typed (a level, a rupee amount, a bound): exactly `Decimal` or `int`, finite."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) not in (Decimal, int):
            raise TypeError(f"Amount slot requires Decimal or int, got {type(value).__name__}")
        if isinstance(value, Decimal) and not value.is_finite():
            raise ValueError("Amount slot requires a finite number")

    @staticmethod
    def format(value: object) -> str:
        if isinstance(value, Decimal):  # plain notation, never 1E+3; a negative zero prints without its sign
            return f"{abs(value):f}" if value.is_zero() else f"{value:f}"
        return str(value)


class Days(SlotType):
    """A whole number of days to expiry: exactly `int`, 0 or more."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, int, "Days")
        if value < 0:  # type: ignore[operator]
            raise ValueError("Days slot requires a value >= 0")

    @staticmethod
    def format(value: int) -> str:
        return str(value)


class LegCount(SlotType):
    """How many legs a label counts (ADR-330 (36), LR-Q18): exactly `int`, 2 or more (one leg has its own singular text)."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, int, "LegCount")
        if value <= 1:  # type: ignore[operator]
            raise ValueError("LegCount slot requires a value >= 2")

    @staticmethod
    def format(value: int) -> str:
        return str(value)


class ClockHm(SlotType):
    """A time of day in IST, hours and minutes: exactly `datetime.time`."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, datetime.time, "ClockHm")

    @staticmethod
    def format(value: datetime.time) -> str:
        return value.isoformat("minutes")


class InputLabels(SlotType):
    """A non-empty tuple of rule inputs, shown by their plain-language names joined with ", "."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, tuple, "InputLabels")
        assert isinstance(value, tuple)
        if not value:
            raise ValueError("InputLabels slot requires at least one input")
        for item in value:
            InputLabel.validate(item)

    @staticmethod
    def format(value: tuple) -> str:
        return ", ".join(InputLabel.format(item) for item in value)


class YesNo(SlotType):
    """A recorded yes/no follow-up: exactly `bool`."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, bool, "YesNo")

    @staticmethod
    def format(value: bool) -> str:
        return "yes" if value else "no"



# --- W-066: the outcome's typed number slots and its closed label tables -----------------------------------------------

class Rupees(SlotType):
    """Exact money, a finite `Decimal`, printed to the paisa with Indian grouping and the rupee sign (display rules)."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, Decimal, "Rupees")
        if not value.is_finite():  # type: ignore[attr-defined]
            raise ValueError("Rupees slot requires a finite number")

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_rupees  # late: display imports this module
        return format_rupees(value)


#: ADR-362 (6) (proposed), pending owner read: the exits of a trade as the "cannot run now" line names them
EXIT_NAME_TEXT: Mapping[str, str] = MappingProxyType({
    "T-06": "Stop loss (% of max loss)", "T-16": "Stop loss (% of margin)",
    "stop.credit_x": "Stop loss (times the credit)", "plan.rupee_loss": "Stop loss in rupees",
    "T-07": "Profit target (%)", "plan.rupee_profit": "Profit target in rupees", "T-10b": "Time exit",
    "index_exit": "Index exit", "leg_stop": "Leg stop", "other": "An exit of the plan",
})


class ExitNames(SlotType):
    """The names of exits that share one reason: a tuple of keys of ``EXIT_NAME_TEXT``, at least one."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not tuple or not value or any(x not in EXIT_NAME_TEXT for x in value):
            raise TypeError("ExitNames slot takes a tuple of keys of EXIT_NAME_TEXT")

    @staticmethod
    def format(value: tuple[str, ...]) -> str:
        return ", ".join(EXIT_NAME_TEXT[x] for x in value)


class ApproachLabel(SlotType):
    """ADR-221: an adjustment approach id the app builds (``BUILT_APPROACH_NAMES``), printed as its name."""

    @staticmethod
    def validate(value: object) -> None:
        if not isinstance(value, str) or value not in BUILT_APPROACH_NAMES:
            raise TypeError(f"ApproachLabel slot requires a built approach id, got {value!r}")

    @staticmethod
    def format(value: str) -> str:
        return BUILT_APPROACH_NAMES[value]


class WholeRupees(SlotType):
    """REQ-152: a summary money figure in whole rupees, Indian grouping, no sign (net premium, margin figures)."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_whole_rupees  # late: display imports this module
        return format_whole_rupees(value, signed=False)


class SignedWholeRupees(SlotType):
    """REQ-152: a summary money figure in whole rupees, Indian grouping, "+" on profit, U+2212 on loss, "0" for zero."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_whole_rupees  # late: display imports this module
        return format_whole_rupees(value, signed=True)


class SignedRupeesPaisa(SlotType):
    """GC-TP fix1 (ADR-209): a signed paper P&L with the unit word, to the paisa: ``+Rs 962.00`` (REQ-089 AC-3 shape)."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_signed_paisa  # late: display imports this module
        shown = format_signed_paisa(value)
        sign = shown[0] if shown[0] in "+\u2212" else ""
        return f"{sign}Rs {shown[len(sign):]}"  # +Rs 962.00, (minus sign)Rs 1,100.45, Rs 0.00


class SignedPaisa(SlotType):
    """GC-UI D-B48: a paper P&L figure to the paisa, Indian grouping, "+" on profit, U+2212 on loss, "0.00" for zero."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_signed_paisa  # late: display imports this module
        return format_signed_paisa(value)


class WholePoints(SlotType):
    """REQ-152 / D-A04: an index level in whole points with Indian grouping and no currency sign."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_whole_points  # late: display imports this module
        return format_whole_points(value)


class OiCount(SlotType):
    """GC-UI D-B16: an open interest, a whole contract count of 0 or more (never a bool), in the drawer's compact Indian
    form ("62,075", "74.9L", "1.23Cr"); a real 0 prints "0"."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, int, "OiCount")
        if value < 0:  # type: ignore[operator]
            raise ValueError("OiCount slot requires a count of 0 or more")

    @staticmethod
    def format(value: int) -> str:
        from ofo.engine.display import format_oi_compact  # late: display imports this module
        return format_oi_compact(value)


class SignedPercent(SlotType):
    """REQ-153: a percent to one decimal, half-up, with "+" / U+2212; only a true zero is "0.0" with no sign (F-4)."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_signed_percent  # late: display imports this module
        return format_signed_percent(value)


class Points(SlotType):
    """An index level in points, a finite `Decimal`, Indian grouping and no currency sign (display rules)."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_points  # late: display imports this module
        return format_points(value)


class IndexLevel(SlotType):
    """An index or trigger level, a finite `Decimal`, Indian grouping, always two decimals, no currency sign."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_index_level  # late: display imports this module
        return format_index_level(value)


class TargetValue(SlotType):
    """A clamped what-if target (REQ-084 AC-2): a timezone-aware date-time in IST words, "3 Nov, 15:30 IST", or an
    index level as `IndexLevel` prints it, "23,000.00"."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is datetime.datetime:
            HourMinute.validate(value)
        else:
            IndexLevel.validate(value)

    @staticmethod
    def format(value: datetime.datetime | Decimal) -> str:
        if isinstance(value, datetime.datetime):
            ist = value.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
            return f"{ist.day} {_MONTH_NAMES[ist.month]}, {HourMinute.format(value)} IST"
        return IndexLevel.format(value)


#: The wording parts of a `LevelRegions` / `ExceptLevels` slot (ADR-072; issue #172), pinned as `labels:level_region`
#: so a changed word needs a new pin ("pending owner read").
LEVEL_REGION_TEXT: Mapping[str, str] = MappingProxyType({
    "at": "at {lo}", "below": "below {hi}", "above": "above {lo}", "between": "between {lo} and {hi}",
    "except": "{region} (except exactly {levels})", "and": "{rest} and {last}", "or": "{rest} or {last}",
})


class ExceptLevels(SlotType):
    """A non-empty, strictly ascending tuple of `Points` levels in plain notation: printed "X", "X and Y", "X, Y and Z"
    (the exact zero points inside a loss; issue #172)."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not tuple or not value:
            raise TypeError(f"ExceptLevels slot takes a non-empty tuple, got {type(value).__name__}")
        for level in value:
            Points.validate(level)
            if "E" in str(level).upper():
                raise ValueError(f"a level is written in plain notation, got {level!r:.40}")
        if any(not value[i - 1] < value[i] for i in range(1, len(value))):
            raise ValueError("except levels must be strictly ascending")

    @staticmethod
    def format(value: tuple) -> str:
        parts = [Points.format(level) for level in value]
        return parts[0] if len(parts) == 1 else LEVEL_REGION_TEXT["and"].format(rest=", ".join(parts[:-1]),
                                                                                  last=parts[-1])


class LevelRegions(SlotType):
    """A non-empty tuple of level intervals ``(lower, upper)`` or ``(lower, upper, excepts)``, each bound a `Points`
    value or None (an open end, never both None) and ``excepts`` an `ExceptLevels` value strictly inside the interval:
    printed "below X", "between X and Y", "above X", with " (except exactly Z)" after a region that has excepts, joined
    "a, b or c" (ADR-072; issue #172)."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not tuple or not value:
            raise TypeError(f"LevelRegions slot takes a non-empty tuple, got {type(value).__name__}")
        for item in value:
            if type(item) is not tuple or len(item) not in (2, 3) or item[0] is None and item[1] is None:
                raise TypeError(f"a level region is (lower, upper[, excepts]) with at least one bound, got {item!r:.40}")
            for bound in item[:2]:
                if bound is not None:
                    Points.validate(bound)
            for bound in item[:2]:
                if bound is not None and "E" in str(bound).upper():
                    raise ValueError(f"a level bound is written in plain notation, got {bound!r:.40}")
            if item[0] is not None and item[1] is not None and item[0] > item[1]:
                raise ValueError(f"a level region needs lower <= upper, got {item!r:.40}")
            if len(item) == 3:
                ExceptLevels.validate(item[2])
                if any((item[0] is not None and z <= item[0]) or (item[1] is not None and z >= item[1])
                       for z in item[2]):
                    raise ValueError(f"an except level lies strictly inside its region, got {item!r:.60}")
        last = len(value) - 1
        for i, (lo, hi, *_) in enumerate(value):
            if lo is None and i != 0:
                raise ValueError("only the first level region may have an open lower end")
            if hi is None and i != last:
                raise ValueError("only the last level region may have an open upper end")
            if i and value[i - 1][1] is not None and lo is not None and not value[i - 1][1] < lo:
                raise ValueError("level regions must be in order, without overlap, duplicates or touching ends")

    @staticmethod
    def format(value: tuple) -> str:
        text = LEVEL_REGION_TEXT
        parts = []
        for lo, hi, *excepts in value:
            lo_t = None if lo is None else Points.format(lo)
            hi_t = None if hi is None else Points.format(hi)
            key = "at" if lo is not None and lo == hi else "below" if lo is None else "above" if hi is None else "between"
            part = text[key].format(lo=lo_t, hi=hi_t)
            if excepts:
                part = text["except"].format(region=part, levels=ExceptLevels.format(excepts[0]))
            parts.append(part)
        return parts[0] if len(parts) == 1 else text["or"].format(rest=", ".join(parts[:-1]), last=parts[-1])


class SignedAmount(SlotType):
    """A finite `Decimal` printed with an explicit sign (+16.7)."""

    @staticmethod
    def validate(value: object) -> None:
        Rupees.validate(value)

    @staticmethod
    def format(value: Decimal) -> str:
        return f"{abs(value):+f}" if value.is_zero() else f"{value:+f}"  # plain notation, never +1E+2 or -0


class HourMinute(SlotType):
    """A timezone-aware time as the IST hour and minute, "09:20" (the data-label wording)."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, datetime.datetime, "HourMinute")
        if value.tzinfo is None or value.utcoffset() is None:  # type: ignore[attr-defined]
            raise ValueError("HourMinute slot requires a timezone-aware datetime")

    @staticmethod
    def format(value: datetime.datetime) -> str:
        return value.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%H:%M")


class ClockSeconds(SlotType):
    """A timezone-aware time as the 24-hour IST clock time with seconds, "10:42:17 IST" (ADR-326 (4); one formatter: Clock)."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.errors.gate_slots import Clock
        Clock.validate(value)

    @staticmethod
    def format(value: datetime.datetime) -> str:
        from ofo.errors.gate_slots import Clock
        return Clock.format(value)


_DAY_NAMES = dict(enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")))
_MONTH_NAMES = dict(zip(range(1, 13), ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), strict=True))


class DayLabel(SlotType):
    """A calendar day as "Monday 30 Nov" (ADR-330 (60): the market-closed Exit line): exactly `datetime.date`."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, datetime.date, "DayLabel")

    @staticmethod
    def format(value: datetime.date) -> str:
        # #875: English names from a table, never strftime (its day and month names follow the host locale)
        return f"{_DAY_NAMES[value.weekday()]} {value.day} {_MONTH_NAMES[value.month]}"


class ClockHms(SlotType):
    """A timezone-aware time as the 24-hour IST clock time with seconds, "14:12:05" (D-17, ADR-322 point 2)."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.errors.gate_slots import Clock
        Clock.validate(value)

    @staticmethod
    def format(value: datetime.datetime) -> str:
        return value.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%H:%M:%S")


@dataclass(frozen=True)
class EarlierDay:
    """A time from an earlier day than the answer's own: printed with its date ("8 Oct, 15:29:59"), so Thursday's price
    is never read as today's (ADR-330 (36), review F1)."""

    at: datetime.datetime


class ClockHmsOrDated(SlotType):
    """The ClockHms time, or an ``EarlierDay`` printed "8 Oct, 15:29:59" (no leading zero on the day, as ``DayMonth``)."""

    @staticmethod
    def validate(value: object) -> None:
        if isinstance(value, EarlierDay):
            value = value.at
        ClockHms.validate(value)

    @staticmethod
    def format(value: object) -> str:
        if isinstance(value, EarlierDay):
            ist = value.at.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
            return f"{ist.day} {_MONTH_NAMES[ist.month]}, {ist.strftime('%H:%M:%S')}"
        return ClockHms.format(value)  # type: ignore[arg-type]


class LegGroups(SlotType):
    """The "as of" clauses of a mixed after-close banner, one per day (#817): a tuple of 2 or more (leg count, time)
    pairs, the time as ``ClockHmsOrDated``."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, tuple, "LegGroups")
        if len(value) <= 1:  # type: ignore[arg-type]  # one group has its own templates
            raise ValueError("LegGroups slot requires 2 or more groups")
        for count, at in value:  # type: ignore[attr-defined]
            _require_exact(count, int, "LegGroups count")
            if count < 1:
                raise ValueError("LegGroups count must be 1 or more")
            ClockHmsOrDated.validate(at)

    @staticmethod
    def format(value: tuple) -> str:
        return "; ".join(f"{n} {'leg' if n == 1 else 'legs'} as of {ClockHmsOrDated.format(at)}" for n, at in value)


class UnderlyingName(SlotType):
    """An index name, closed to the catalogue's underlyings (NIFTY, SENSEX): never a free token (W-066 round 2)."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.instruments.catalogue import SUPPORTED_UNDERLYINGS
        _require_exact(value, str, "UnderlyingName")
        if value not in SUPPORTED_UNDERLYINGS:
            raise ValueError(f"UnderlyingName slot must be one of {sorted(SUPPORTED_UNDERLYINGS)}, got {value!r}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


_INSTRUMENT_REF = re.compile(r"[A-Z][A-Z_]{0,15}:[0-9]{1,12}")
#: A Kite trading symbol (NIFTY2610822800CE, SENSEX26OCTFUT; the instrument dump also holds ARE&M, BAJAJ-AUTO).
_TRADING_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&-]{0,39}")


class InstrumentRef(SlotType):
    """An instrument identity in the platform's form `SEGMENT:token` (NSE_FO:44624): a pattern, no free token."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "InstrumentRef")
        if not _INSTRUMENT_REF.fullmatch(value):  # type: ignore[arg-type]
            raise ValueError(f"InstrumentRef slot requires SEGMENT:token, got {value!r:.40}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class LegRef(SlotType):
    """A leg named by its trading symbol (upper case letters and digits) or by its `SEGMENT:token` identity."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "LegRef")
        if not (_INSTRUMENT_REF.fullmatch(value) or _TRADING_SYMBOL.fullmatch(value)):  # type: ignore[arg-type]
            raise ValueError(f"LegRef slot requires a trading symbol or SEGMENT:token, got {value!r:.40}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class LegRefs(SlotType):
    """A non-empty tuple of `LegRef`, joined with ", " by the formatter."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not tuple or not value:
            raise TypeError(f"LegRefs slot takes a non-empty tuple, got {type(value).__name__}")
        for item in value:
            LegRef.validate(item)

    @staticmethod
    def format(value: tuple) -> str:
        return ", ".join(LegRef.format(item) for item in value)


class HealthWord(SlotType):
    """A data-health state: exactly a `DataHealth` member (never a string)."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.rules.inputs import DataHealth
        if type(value) is not DataHealth:
            raise TypeError(f"HealthWord slot requires a DataHealth, got {type(value).__name__}")

    @staticmethod
    def format(value: Enum) -> str:
        return str(value.value)


class ExpiryDate(SlotType):
    """A contract expiry: exactly a `datetime.date`, printed ISO."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, datetime.date, "ExpiryDate")

    @staticmethod
    def format(value: datetime.date) -> str:
        return value.isoformat()


class DayMonth(SlotType):
    """A contract date as day and month, no year: exactly a `datetime.date`, printed "24 Nov" (REQ-146 AC-5)."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, datetime.date, "DayMonth")

    @staticmethod
    def format(value: datetime.date) -> str:
        return f"{value.day:02d} {_MONTH_NAMES[value.month]}"


def _cell_enums() -> tuple[type, ...]:
    from ofo.engine.legs import Action, Instrument
    from ofo.table.model import LegStatus
    return (Action, Instrument, LegStatus)


class CellText(SlotType):
    """A text table cell: a leg number (`int`), an expiry (`date`) or a member of a closed enum (Action, Instrument,
    LegStatus). Never a string: money, points and numbers have their own cell templates."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is int and value >= 0:
            return
        if type(value) is datetime.date:
            return
        if type(value) in _cell_enums():
            return
        raise TypeError(f"CellText slot takes a leg number, a date or a closed enum member, got {type(value).__name__}")

    @staticmethod
    def format(value: object) -> str:
        if isinstance(value, Enum):
            return str(value.value)
        return value.isoformat() if isinstance(value, datetime.date) else str(value)


#: The 21 fixed table column headings (REQ-035 AC-2), by `ofo.table.columns.ColumnId` name.
COLUMN_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "LEG": "Leg", "ACTION": "Action", "INSTRUMENT": "Instrument", "EXPIRY": "Expiry", "STRIKE": "Strike",
    "QUANTITY": "Quantity", "ENTRY_PRICE": "Entry Price", "LTP": "LTP", "ENTRY_VALUE": "Entry Value",
    "CURRENT_VALUE": "Current Value", "UNREALIZED_PNL": "Unrealised P&L", "PNL_PERCENT": "P&L %", "IV": "IV",
    "DELTA": "Delta", "GAMMA": "Gamma", "THETA": "Theta", "DECAY": "Decay", "VEGA": "Vega", "LOWER_BE": "Lower Breakeven",
    "UPPER_BE": "Upper Breakeven", "STATUS": "Status",
})

#: GC-ADJ2 1A (REQ-158 AC-1; docs/design/playbook-body-v1.md "Strategy types"): each playbook strategy type's shown
#: name, by key, in the design note's order. ofo.adjustment.playbook_types holds the keys and reads the names here.
_PLAYBOOK_TYPE_LABELS_FILE = Path(__file__).resolve().parent.parent / "adjustment" / "playbook_type_labels.json"
PLAYBOOK_TYPE_LABEL_TEXT: Mapping[str, str] = MappingProxyType(
    json.loads(_PLAYBOOK_TYPE_LABELS_FILE.read_text(encoding="utf-8")))  # data, not code: no strategy name typed here

#: GC-ADJ2 step 4 (REQ-161 AC-1, AC-2; mockup screen 4): the fixed words of the strategy plan sheet and the tracking
#: panel's Plan entry, by key. Each is one reviewed template `plan_sheet_<key>`; the browser prints what the server sends.
NO_PLAN_TEXT = "No plan: nothing is watched for this strategy"  # ADR-330 (11): replaces "default rules apply"
PLAN_SHEET_LABEL_TEXT: Mapping[str, str] = MappingProxyType({
    "title": "When tracking starts: this strategy's plan", "playbook": "Playbook", "target": "Target",
    "stop": "Stop",
    "target_rupees": "Target (Rs)", "stop_rupees": "Stop (Rs)",  # ADR-330 (5): the same level typed in rupees
    "max_adjustments": "Max adjustments", "time_exit": "Time exit",
    "time_exit_on": "Time exit date (blank = expiry day)",  # ADR-330 (7): any trading day, one date and one time
    "customise": "Customise triggers", "use_as_is": "Use playbook as is", "save": "Save plan", "close": "Close",
    "reset": "Reset to playbook",  # ADR-330 (9), (32), P8 (pending owner read)
    "reset_confirm": ("Reset to playbook puts back this playbook's conditions only. The levels you typed on the sheet "
                      "(profit target, rupee target, rupee stop, time exit, the adjustment limit) and the plan's "
                      "settings stay as you set them. Reset the conditions?"),
    "reset_put_back": "Put back to the playbook's values:",  # T2-19 (pending owner read)
    "reset_put_back_off": "Switched on again:",
    "reset_put_back_none": "Nothing differed from the playbook, so nothing was put back.",
    "plan_entry": "Plan", "edit": "Edit plan", "no_plan": NO_PLAN_TEXT, "set_plan": "Set plan",
    "hour": "Hour", "minute": "Minute",
})

#: Why a table cell has no value (the cell's `reason`), by key. Each is one reviewed template `table_reason_<key>`.
TABLE_REASON_TEXT: Mapping[str, str] = MappingProxyType({
    "not_applicable": "not applicable",
    "not_available": "not available",
    "no_ltp": "no LTP for this leg",
    "entry_zero": "entry value is zero",
    "no_iv": "no implied volatility for this leg",
    "fut_no_strike": "a futures leg has no strike",
    "fut_no_iv": "a futures leg has no implied volatility",
    "no_scenario": "no scenario view is available",
    "no_status": "no status is available for this leg",
    "not_all_ltp": "not every leg has an LTP",
    "max_loss_multi_expiry": "max loss is exact only for a single-expiry strategy",
    "max_loss_unlimited": "max loss is unlimited",
    "max_loss_zero": "max loss before charges is zero",  # #951 (ADR-337): the table's basis (pending owner read)
    "not_all_iv": "not every leg has an implied volatility",
    "futures_notional": "a premium and a futures value cannot be added",
    "no_lower_be": "no lower breakeven",
    "no_upper_be": "no upper breakeven",
    "no_health": "no strategy health is available",
    "not_same_quantity": "the legs have different quantities, so there is no single per-unit figure",
    "no_next_open": "time decay cannot be shown: the next market open is not known",
})


def _column_id() -> type:
    from ofo.table.columns import ColumnId
    return ColumnId


def _strategy_health() -> type:
    from ofo.table.model import StrategyHealth
    return StrategyHealth


def _scenario_view() -> type:
    from ofo.scenario.views import View
    return View


ColumnLabel = _enum_slot("ColumnLabel", _column_id, COLUMN_LABEL_TEXT)
HealthLabel = _enum_slot("HealthLabel", _strategy_health, HEALTH_LABEL_TEXT)
ScenarioViewLabel = _enum_slot("ScenarioViewLabel", _scenario_view, SCENARIO_VIEW_LABEL_TEXT)


@functools.lru_cache(maxsize=1)
def _reviewed_template_texts() -> frozenset[str]:
    from ofo.strategy.loader import load_templates

    return frozenset(text for t in load_templates() for text in (t.name, t.description))


class TemplateText(SlotType):
    """A name or description of a strategy template that the reviewed catalogue (ofo.strategy.loader, wording-checked at
    load) holds, word for word (W-117). Any other string is refused, so a route cannot pass its own sentence."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not str or value not in _reviewed_template_texts():
            raise TypeError("TemplateText slot takes a template name or description held by the strategy catalogue")

    @staticmethod
    def format(value: object) -> str:
        return str(value)



@functools.lru_cache(maxsize=1)
def _registry_texts() -> frozenset[str]:
    from ofo import settings as registry_mod

    return frozenset(text for s in registry_mod.registry().values()
                     for text in (s.label, s.what_it_changes, s.group, *(words for _, words in s.choices)))


_RISK_FREE_RATE_TERM = re.compile(r"risk-free (?:interest )?rate", re.IGNORECASE)


class RegistryText(SlotType):
    """A group name, label, choice words or "what it changes" line of the settings registry (REQ-167 AC-1; ``registry.json`` is
    code-reviewed data). Any string the registry does not hold is refused, and a held one is re-checked against the
    wording rules, so a route cannot pass its own sentence."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not str or value not in _registry_texts():
            raise TypeError("RegistryText slot takes a group, label or what-it-changes text held by the settings registry")
        # "risk-free" is on the advice list ("a risk-free trade"); here it is the finance term "risk-free interest rate"
        # (ADR-056), the one use allowed, so only that phrase is set aside before the check
        check_explanation_wording(_RISK_FREE_RATE_TERM.sub("interest rate", value), "settings registry text")

    @staticmethod
    def format(value: object) -> str:
        return str(value)


_SOURCE_URL = re.compile(r"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]{1,290}")


class SourceUrl(SlotType):
    """The web address a charge rate set was read from, printed as stored: one token, http(s), URL characters only (no
    space, so it can never carry a sentence), at most 300 characters."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not str or _SOURCE_URL.fullmatch(value) is None:
            raise TypeError("SourceUrl slot takes one http(s) address of URL characters, at most 300 long")

    @staticmethod
    def format(value: object) -> str:
        return str(value)


# --- the catalogue ------------------------------------------------------------------------------------------------

class Values(SlotType):
    """A list of recorded values or explanation lines, joined with ", " by the formatter (never by a caller): a
    non-empty tuple whose items each pass `Recorded`, or one `ExplanationText` (e.g. a "none" line)."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is ExplanationText:
            return
        if type(value) is not tuple or not value:
            raise TypeError(f"Values slot takes a non-empty tuple, got {type(value).__name__}")
        for item in value:
            Recorded.validate(item)

    @staticmethod
    def format(value: object) -> str:
        if type(value) is ExplanationText:
            return str.__str__(value)
        return ", ".join(Recorded.format(item) for item in value)  # type: ignore[union-attr]


class LegacyRecorded(SlotType):
    """KNOWN GAP (fix round, review MAJOR-1): the old free `str` slot, kept ONLY for the templates in
    `LEGACY_SLOT_TEMPLATES`, whose callers are in backend/ofo/engine and backend/ofo/scenario (owned by W-060 while it
    is open). tests/errors/test_explanation_slots.py pins that set so it can only shrink."""

    @staticmethod
    def validate(value: object) -> None:
        if isinstance(value, BaseException):
            raise TypeError("an exception is never a slot value")
        if type(value) not in (str, int, Decimal, ExplanationText):
            raise TypeError(f"slot requires str, int or Decimal, got {type(value).__name__}")

    @staticmethod
    def format(value: object) -> str:
        return str(value)


LEGACY_SLOT_TEMPLATES: frozenset[str] = frozenset({"estimate_line", "estimate_assume_iv",
                                                   "estimate_assume_valued"})
JOIN_SEPARATORS: frozenset[str] = frozenset({", ", "; ", " | ", " "})


@dataclass(frozen=True)
class ExplanationTemplate:
    """One reviewed line of an explanation: its field, its text (`{slot}` placeholders) and typed slots."""

    id: str
    field: str
    text: str
    slots: Mapping[str, type[SlotType]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.field not in EXPLANATION_FIELDS:
            raise ValueError(f"explanation field must be one of {EXPLANATION_FIELDS}, got {self.field!r}")
        object.__setattr__(self, "slots", MappingProxyType(dict(self.slots)))


def approach_name_id(approach_id: str) -> str:
    """The template id of an adjustment approach's shown name (``A-36`` -> ``adjust_approach_name_a_36``)."""
    return "adjust_approach_name_" + approach_id.lower().replace("-", "_")


def approach_about_id(approach_id: str) -> str:
    """The template id of an approach's one-line text (``A-36`` -> ``adjust_approach_about_a_36``)."""
    return "adjust_approach_about_" + approach_id.lower().replace("-", "_")


#: the control that moved a leg onto another contract, in the words of the reason (item 10)
_LEG_MOVE_REASONS: Mapping[str, str] = MappingProxyType({
    "expiry": "you changed the expiry", "shift": "Shift moved the leg to another contract",
    "width": "Width moved the leg to another contract", "hedge": "Hedge moved the leg to another contract",
    "step": "you moved the strike"})

def _quiet_templates() -> tuple[ExplanationTemplate, ...]:
    """One template per watched trigger type and comparison (pending owner read)."""
    out: list[ExplanationTemplate] = []
    for key, (name, kind) in QUIET_RULE_TEXT.items():
        if kind == "time":
            slots = {"value": ClockTime, "limit": ClockTime, "day": Date}
            out += [ExplanationTemplate(quiet_template_id(key, variant), "values_seen",
                                        "Time now: {value}; " + words + " is {limit} on {day}", slots)
                    for variant, words in (("plan", "your plan's time exit"), ("stage", "the rule's clock time"))]
            continue
        for cmp, side in _QUIET_SIDE.items():
            if kind == "count":
                value, limit, unit = Count, Count, ""
            elif kind == "rupees":
                value, limit, unit = Rupees, Rupees, ""
            else:
                value, limit, unit = PlaybookField, PlaybookField, _QUIET_UNIT[kind]
            text = f"{name}: now {{value}}{unit}; your rule: {side} {{limit}}{unit}"
            slots = {"value": value, "limit": limit}
            out.append(ExplanationTemplate(quiet_template_id(key, cmp), "values_seen", text, slots))
            if key == "T-01":  # ADR-268 (2): at or beyond a sold strike, never a 0 % distance
                for kind_ in ("CE", "PE"):
                    past = (f"{name}: spot is at or beyond the sold {{strike}} {kind_} by {{points}} points; "
                            f"your rule: {side} {{limit}}{unit}")
                    out.append(ExplanationTemplate(
                        quiet_template_id(key, f"{cmp}_beyond_{kind_.lower()}"), "values_seen", past,
                        {"strike": WholePoints, "points": Points, "limit": limit}))
            if key == "T-19":
                priced = text + "; that cost: {cost}"
                out.append(ExplanationTemplate(quiet_template_id(key, f"{cmp}_cost"), "values_seen", priced,
                                               slots | {"cost": Rupees}))
                out.append(ExplanationTemplate(quiet_template_id(key, f"{cmp}_unpriced"), "values_seen",
                                               priced + ". {count} could not be priced.",
                                               slots | {"cost": Rupees, "count": Count}))
    return tuple(out)


_EXPLANATIONS: tuple[ExplanationTemplate, ...] = (
    ExplanationTemplate("why_triggered", "what_triggered", "Your rule was triggered: {rule_text} ({kind} rule {rule_id}).",
                        {"rule_text": Quoted, "kind": Recorded, "rule_id": Recorded}),
    ExplanationTemplate("why_condition_met", "values_seen",
                        "Condition met: {input} was {value}, {op} the threshold {threshold}.",
                        {"input": InputLabel, "value": Recorded, "op": OpWords, "threshold": Recorded}),
    ExplanationTemplate("why_no_condition", "values_seen",
                        "Condition met: this rule has no market condition; it applies as soon as it is checked."),
    ExplanationTemplate("why_not_available", "values_seen", "Not available when checked: {inputs}.",
                        {"inputs": InputLabels}),
    ExplanationTemplate("why_checked_at", "values_seen", "Checked at: {time}.", {"time": Recorded}),
    ExplanationTemplate("why_market_data", "values_seen", "Market data: source {source}, status {health}.",
                        {"source": Quoted, "health": Recorded}),
    ExplanationTemplate("why_active_version", "rule", "Active strategy version: {version}.", {"version": Recorded}),
    ExplanationTemplate("why_planned_version", "rule",
                        "Active strategy version: none (not yet executed); evaluated against planned version "
                        "{version}.", {"version": Recorded}),
    ExplanationTemplate("why_action", "rule", "The rule's chosen action: {action}.", {"action": ActionWords}),
    ExplanationTemplate("why_follow_up_missing", "rule", "{follow_up}: not recorded.", {"follow_up": FollowUpLabel}),
    ExplanationTemplate("why_follow_up_yes_no", "rule", "{follow_up}: {answer}.",
                        {"follow_up": FollowUpLabel, "answer": YesNo}),
    ExplanationTemplate("why_follow_up_answer", "rule", "{follow_up}: {answer}.",
                        {"follow_up": FollowUpLabel, "answer": Quoted}),
    # Rule labels (ofo.rules.templates, REQ-041 AC-2/AC-3): the description a rule shows in lists and in "why".
    ExplanationTemplate("rule_label_enter_now", "rule", "Enter now"),
    ExplanationTemplate("rule_label_underlying_level", "rule", "Underlying {direction} {level}",
                        {"direction": DirectionWords, "level": Amount}),
    ExplanationTemplate("rule_label_underlying_range", "rule", "Underlying between {low} and {high}",
                        {"low": Amount, "high": Amount}),
    ExplanationTemplate("rule_label_net_credit", "rule", "Net credit at least Rs {target}", {"target": Amount}),
    ExplanationTemplate("rule_label_net_debit", "rule", "Net debit at most Rs {target}", {"target": Amount}),
    ExplanationTemplate("rule_label_volatility_between", "rule", "{measure} between {low} and {high}",
                        {"measure": MeasureWords, "low": Amount, "high": Amount}),
    ExplanationTemplate("rule_label_volatility_at_or_above", "rule", "{measure} at or above {low}",
                        {"measure": MeasureWords, "low": Amount}),
    ExplanationTemplate("rule_label_volatility_at_or_below", "rule", "{measure} at or below {high}",
                        {"measure": MeasureWords, "high": Amount}),
    ExplanationTemplate("rule_label_time_window", "rule", "Between {start} and {end} IST",
                        {"start": ClockHm, "end": ClockHm}),
    ExplanationTemplate("rule_label_profit_target", "rule", "Profit target {amount}", {"amount": Amount}),
    ExplanationTemplate("rule_label_max_loss", "rule", "Max loss {amount}", {"amount": Amount}),
    ExplanationTemplate("rule_label_days_to_expiry", "rule", "{days} days to expiry or fewer", {"days": Days}),
    # Order-sequence margin notes (ofo.execution.sequence): shown with the prepared order sequence.
    ExplanationTemplate("margin_note_no_planner", "values_seen", "margin impact unknown — not used (no margin planner)"),
    ExplanationTemplate("margin_note_planner_failed", "values_seen",
                        "margin impact unknown — not used (the margin planner failed)"),
    ExplanationTemplate("margin_note_used", "values_seen",
                        "margin impact was used to decide which leg goes first within a step; it has not been "
                        "checked against Zerodha"),
    ExplanationTemplate("margin_note_not_used", "values_seen", "margin impact unknown — not used"),
    ExplanationTemplate("margin_note_not_needed", "values_seen",
                        "margin impact not needed: no step contains more than one leg"),
    # Pre-execution risk flags (ofo.execution.safety): warnings shown beside a passed gate, not errors.
    ExplanationTemplate("flag_unlimited_loss", "values_seen",
                        "This strategy's possible loss has no upper limit if the market moves far enough."),
    ExplanationTemplate("flag_multi_expiry", "values_seen",
                        "This strategy has legs on more than one expiry; its exact at-expiry maximum loss cannot "
                        "be computed."),
    ExplanationTemplate("flag_charges_unavailable", "values_seen",
                        "A charges estimate is not available for this strategy."),
    ExplanationTemplate("flag_stale_on_exit", "values_seen", "Prices shown may be stale — confirm to continue."),
    ExplanationTemplate("flag_price_band_unknown_on_exit", "values_seen",
                        "We could not check this exit's price against today's price band — confirm to continue."),
    ExplanationTemplate("flag_expiry_day_entry", "values_seen",
                        "{symbol} expires today. Bought on its expiry day it gives no margin offset against a "
                        "short leg that expires later.", {"symbol": LegRef}),
    ExplanationTemplate("flag_expiry_day_short", "values_seen",
                        "{symbol} is a short leg that expires today. Selling it on its expiry day carries extra "
                        "expiry-day margin (an extra 2% on short options) and no margin offset against a later-expiry "
                        "leg.", {"symbol": LegRef}),
    ExplanationTemplate("flag_expiry_day_future", "values_seen",
                        "{symbol} is a future that expires today. A position taken on its expiry day gets no margin "
                        "offset against a leg that expires later. Futures expiry is cash-settled.", {"symbol": LegRef}),
    ExplanationTemplate("confirm_expiry_day_short", "values_seen",
                        "{symbols}: short leg(s) that expire today. Selling on the expiry day carries extra "
                        "expiry-day margin (an extra 2% on short options) and no margin offset against a later-expiry "
                        "leg.", {"symbols": LegRefs}),
    ExplanationTemplate("flag_expiry_day_future_short", "values_seen",
                        "{symbol} is a short future that expires today. Selling it on its expiry day gets no margin "
                        "offset against a leg that expires later. Futures expiry is cash-settled.",
                        {"symbol": LegRef}),
    ExplanationTemplate("confirm_expiry_day_short_future", "values_seen",
                        "{symbols}: short future(s) that expire today, with no margin offset against a later-expiry "
                        "leg. Futures expiry is cash-settled.", {"symbols": LegRefs}),
    ExplanationTemplate("confirm_to_continue", "values_seen", "Confirm to continue."),
    # --- round 9 part 5: platform wording that was built inline (admin, estimate, review, rules, labels) -----------
    ExplanationTemplate("label_client_id", "values_seen", "Client ID"),
    ExplanationTemplate("client_id_not_valid", "values_seen",
                        "{value} is not a Client ID (expected 6 characters: 2 letters + 4 digits or 3 letters + 3 "
                        "digits, e.g. AB1234 or ABC123)", {"value": UserText}),
    ExplanationTemplate("import_row_ref", "values_seen", "row {number} ({category})",
                        {"number": Recorded, "category": Recorded}),
    ExplanationTemplate("import_refused", "values_seen", "import of {file} refused; unresolved: {rows}",
                        {"file": Recorded, "rows": Values}),
    ExplanationTemplate("import_row_duplicate", "values_seen", "{client_id} also appears on row {row}",
                        {"client_id": Recorded, "row": Recorded}),
    ExplanationTemplate("import_row_inactive", "values_seen",
                        "{client_id} is on the list but INACTIVE; reactivate or exclude this row",
                        {"client_id": Recorded}),
    ExplanationTemplate("import_row_already", "values_seen", "{client_id} is already on the list",
                        {"client_id": Recorded}),
    ExplanationTemplate("import_row_new", "values_seen", "{client_id} will be added", {"client_id": Recorded}),
    ExplanationTemplate("import_row_excluded", "values_seen", "excluded by admin"),
    ExplanationTemplate("import_row_reactivated", "values_seen", "{client_id} will be reactivated",
                        {"client_id": Recorded}),
    ExplanationTemplate("estimate_line", "values_seen", "Estimated {label}: {value} (estimate; assumes {assumptions})",
                        {"label": LegacyRecorded, "value": LegacyRecorded, "assumptions": LegacyRecorded}),
    ExplanationTemplate("estimate_label_pnl_now", "values_seen", "P&L now at {underlying} {level}",
                        {"underlying": Recorded, "level": Recorded}),
    ExplanationTemplate("estimate_ivs_none", "values_seen", "none (futures only)"),
    ExplanationTemplate("estimate_assume_model", "values_seen", "{model} model", {"model": Recorded}),
    ExplanationTemplate("estimate_assume_iv", "values_seen", "IV {ivs}", {"ivs": LegacyRecorded}),
    ExplanationTemplate("estimate_assume_rate", "values_seen", "rate {rate}", {"rate": Recorded}),
    ExplanationTemplate("estimate_assume_valued", "values_seen", "valued {time}", {"time": LegacyRecorded}),
    ExplanationTemplate("estimate_model_name", "values_seen",
                        "Black-Scholes-Merton (European options). Dividend yield is estimated from option "
                        "prices; \"estimated from spot\" is shown when no forward price is "
                        "available."),  # ADR-061, ADR-063
    ExplanationTemplate("alternative_choice_reason", "values_seen",
                        "User chose {chosen} {instrument} instead of unavailable {original} {instrument} ({code})",
                        {"chosen": Recorded, "instrument": Recorded, "original": Recorded, "code": Recorded}),
    ExplanationTemplate("review_note_undetermined", "values_seen", "{leg}: {reason}",
                        {"leg": Recorded, "reason": Recorded}),
    ExplanationTemplate("review_note_naked", "values_seen", "{legs}: {units} sold units have no bought leg (naked)",
                        {"legs": Values, "units": Recorded}),
    ExplanationTemplate("review_unknown_multi_expiry", "values_seen",
                        "legs expire on different dates; exact at-expiry values do not exist"),
    ExplanationTemplate("review_unknown_no_ltp", "values_seen", "not every leg has a current price (LTP)"),
    ExplanationTemplate("review_unknown_margin", "values_seen", "the margin estimate is unavailable"),
    ExplanationTemplate("source_note_instrument_list", "values_seen",
                        "Zerodha's public instrument list (no login required); the source of every contract, lot "
                        "size, tick size and strike in the instrument list."),
    ExplanationTemplate("rule_alert", "what_triggered", "Your rule was triggered: {rule} ({detail}).",
                        {"rule": UserText, "detail": Explained}),
    ExplanationTemplate("rule_no_condition_detail", "values_seen", "no condition"),
    ExplanationTemplate("rule_cannot_decide", "values_seen", "cannot be decided without: {inputs}",
                        {"inputs": Values}),
    ExplanationTemplate("rule_input_state", "values_seen", "{input} ({state})", {"input": Recorded, "state": Recorded}),
    ExplanationTemplate("rule_observation", "values_seen", "{input} {value} {op} {threshold}",
                        {"input": Recorded, "value": Recorded, "op": Recorded, "threshold": Recorded}),
    ExplanationTemplate("plan_no_exit_rule", "rule",
                        "No exit rule is defined. This strategy is still monitored, but no exit alert of yours "
                        "will fire."),
    ExplanationTemplate("plan_no_adjustment_rule", "rule",
                        "No adjustment rule is defined. This strategy is still monitored; the platform may point out "
                        "an adjustment opportunity, but no rule of yours will trigger."),
    ExplanationTemplate("scenario_estimated_unavailable", "values_seen",
                        "Estimated Now is unavailable: no implied volatility for {legs}", {"legs": LegRefs}),
    # The caption is the PAIR "<underlying> at expiry | You make/lose" (Q227): two reviewed halves, joined by " | ".
    ExplanationTemplate("scenario_caption_left", "values_seen", "{underlying} at expiry", {"underlying": UnderlyingName}),
    ExplanationTemplate("scenario_caption_right", "values_seen", "You make/lose"),
    ExplanationTemplate("strike_part", "values_seen", " {strike}", {"strike": Recorded}),
    ExplanationTemplate("strike_none", "values_seen", ""),
    ExplanationTemplate("contract_description", "values_seen", "{underlying}{strike} {instrument} {expiry}",
                        {"underlying": Recorded, "strike": Explained, "instrument": Recorded, "expiry": Recorded}),
    # REQ-151 (U23): a contract as the screens print it, "NIFTY 3 Nov 22650 PE" (the strike and CE/PE only on an option)
    ExplanationTemplate("contract_display", "values_seen", "{underlying} {day} {month}{strike} {instrument}",
                        {"underlying": Recorded, "day": Recorded, "month": Recorded, "strike": Explained, "instrument": Recorded}),
    ExplanationTemplate("leg_description", "values_seen", "{action}{strike} {instrument} {expiry} x{quantity}",
                        {"action": Recorded, "strike": Explained, "instrument": Recorded, "expiry": Recorded,
                         "quantity": Recorded}),
    ExplanationTemplate("change_underlying", "values_seen", "underlying {old} -> {new}",
                        {"old": Recorded, "new": Recorded}),
    ExplanationTemplate("change_leg_removed", "values_seen", "removed leg {leg}", {"leg": Recorded}),
    ExplanationTemplate("change_leg_added", "values_seen", "added leg {leg}", {"leg": Recorded}),
    ExplanationTemplate("change_quantity", "values_seen", "quantity of {leg} was {before}",
                        {"leg": Recorded, "before": Recorded}),
    ExplanationTemplate("change_field", "values_seen", "{map} {name}: {old} -> {new}",
                        {"map": Recorded, "name": Recorded, "old": Recorded, "new": Recorded}),
    ExplanationTemplate("change_rules_ref", "values_seen", "rules reference: {old} -> {new}",
                        {"old": Recorded, "new": Recorded}),
    ExplanationTemplate("change_value_unset", "values_seen", "not set"),
    ExplanationTemplate("change_legs_reordered", "values_seen", "legs reordered"),
    ExplanationTemplate("change_entries_repriced", "values_seen", "planned entry prices repriced"),
    ExplanationTemplate("change_replaced_unreadable", "values_seen", "definition replaced, the previous one could not be compared"),
    ExplanationTemplate("change_summary_unreadable", "values_seen", "this change could not be shown"),
    ExplanationTemplate("change_restored", "values_seen", "restored entry {seq}", {"seq": Recorded}),
    # REQ-134 AC-1: a strategy's name as the API shows it - the user's own words, quoted word for word (ADR-003)
    ExplanationTemplate("strategy_name_shown", "values_seen", "{name}", {"name": UserText}),
    # GC-ADJ2 step 2 (REQ-158 AC-3): a playbook's name as the API shows it - the user's own words (ADR-003)
    ExplanationTemplate("playbook_name_shown", "values_seen", "{name}", {"name": UserText}),
    ExplanationTemplate("change_renamed", "values_seen", "Renamed from {old} to {new}",
                        {"old": UserText, "new": UserText}),
    # ADR-330 (31): a delete and its Undo are history entries (the times come from the entry, not from this text)
    ExplanationTemplate("change_deleted", "values_seen", "Deleted"),
    ExplanationTemplate("change_undeleted", "values_seen", "Restored"),
    ExplanationTemplate("rule_label_days_to_expiry_from", "rule", "{days} days to expiry or fewer, from {time} IST",
                        {"days": Days, "time": ClockHm}),
    # --- W-066 (issue #151, REQ-034 AC-7): every text of the outcome API, with typed slots --------------------------
    ExplanationTemplate("outcome_not_connected", "values_seen", "Draft — Live data not connected"),
    # Lane B3 I-202 (O-P-03): a RUNNING paper trade (it has open orders) is not a draft: its figures are not live
    ExplanationTemplate("outcome_running_not_live", "values_seen", "Prices are not live"),
    # REQ-077 AC-9: no live data, At Expiry numbers from the user's own prices (never a live price)
    ExplanationTemplate("outcome_from_entries", "values_seen", "From your prices — no live data"),
    # REQ-133 AC-3: the feed just (re)connected and no price frame arrived yet, inside the staleness limit: no number
    ExplanationTemplate("outcome_waiting_first_price", "values_seen", "Waiting for the first live price"),
    ExplanationTemplate("outcome_from_entries_centre", "values_seen",
                        "There is no live index price, so the levels are centred on your strike {level}.",
                        {"level": Points}),
    ExplanationTemplate("outcome_from_entries_no_estimate", "values_seen",
                        "Estimated Now needs live prices, which are not available. At Expiry is shown from your "
                        "prices."),
    # REQ-084 AC-2 / AC-5 (owner 2026-10-29, question tool "Approve all three"): the what-if target's three sentences
    ExplanationTemplate("target_estimate_label", "values_seen",
                        "Estimate from the pricing model at your target, not a forecast."),
    ExplanationTemplate("target_clamped", "values_seen", "Target moved to the nearest allowed value: {value}.",
                        {"value": TargetValue}),
    # u507: the basis the "Greeks at target" figures are on, the same words as the Greeks card's column head
    ExplanationTemplate("target_greeks_basis", "values_seen", "Per position"),
    ExplanationTemplate("target_greeks_basis_units", "values_seen", "Per position, {count} units", {"count": Count}),
    ExplanationTemplate("target_greeks_no_time_left", "values_seen",
                        "No Greeks at expiry: the options have no time left."),
    # GC-TP R-19a (REQ-144 AC-1..AC-4, Sensibull 020): the Projected badge and the Target block's two captions
    ExplanationTemplate("target_badge_profit", "values_seen", "Profit at target: Rs {amount}", {"amount": WholeRupees}),
    ExplanationTemplate("target_badge_loss", "values_seen", "Loss at target: Rs {amount}", {"amount": WholeRupees}),
    ExplanationTemplate("target_badge_zero", "values_seen", "Projected P/L: {amount}", {"amount": WholeRupees}),
    ExplanationTemplate("target_badge_unavailable", "values_seen", "Estimate not available"),
    ExplanationTemplate("target_badge_no_target", "values_seen", "No target is set."),
    ExplanationTemplate("target_badge_percent_unavailable", "values_seen",
                        "% of margin needed not available: Zerodha margin could not be read"),
    ExplanationTemplate("target_days_to_expiry", "values_seen", "{days}D to expiry", {"days": Days}),
    ExplanationTemplate("target_move_no_spot", "values_seen",
                        "The move from spot is not available: there is no live index price."),
    # D-37: beside a "-" Target / Date readout while the prices are not live (pending owner read)
    ExplanationTemplate("target_not_live", "values_seen", "not shown while prices are not live"),
    # GC-TP R-18 (ADR-209): the line naming the booked P&L a paper strategy's target figures include
    # ADR-330 (36) (LR-Q18, owner 26 Nov 2026): a trade after the close with legs frozen at the close AND legs first priced
    # later; the later legs carry the time they have. Singular and plural; the one function is closed_label (outcome.py).
    # ADR-330 (60) (owner 27 Nov 2026 evening; pending owner read): the Exit dialog's one line while the market is closed.
    ExplanationTemplate("exit_market_closed", "values_seen",
                        "The market is closed. Exits can be placed from 09:15 on {day}.", {"day": DayLabel}),
    ExplanationTemplate("exit_market_closed_no_day", "values_seen",
                        "The market is closed. Exits can be placed when it opens."),
    # Lane FD4 hand-over (28 Nov 2026), pending owner read: the same line for ORDERS (the Add to Paper dialog; it must not
    # say "Exits"); ``ofo_app/exit_market.entries_sentence`` renders them beside ``exit_market_closed``
    ExplanationTemplate("exit_market_closed_entries", "values_seen",
                        "The market is closed. Orders can be placed from 09:15 on {day}.", {"day": DayLabel}),
    ExplanationTemplate("exit_market_closed_entries_no_day", "values_seen",
                        "The market is closed. Orders can be placed when it opens."),
    ExplanationTemplate("closed_prices_mixed_one", "values_seen",
                        "Market closed. Prices are from {frozen}; 1 leg as of {later}.",
                        {"frozen": ClockHmsOrDated, "later": ClockHmsOrDated}),
    ExplanationTemplate("closed_prices_mixed_many", "values_seen",
                        "Market closed. Prices are from {frozen}; {count} legs as of {later}.",
                        {"frozen": ClockHmsOrDated, "later": ClockHmsOrDated, "count": LegCount}),
    ExplanationTemplate("closed_prices_mixed_groups", "values_seen",
                        "Market closed. Prices are from {frozen}; {groups}.",
                        {"frozen": ClockHmsOrDated, "groups": LegGroups}),
    ExplanationTemplate("target_includes_booked", "values_seen", "includes {amount} booked", {"amount": SignedRupeesPaisa}),
    ExplanationTemplate("target_booked_unreadable", "values_seen",
                        "Booked profit and loss could not be read, so these figures are for the open legs only."),
    # W-071 (owner-approved 2026-10-15): the reprice prompt of a reopened draft leg; frontend REPRICE_PROMPT.
    ExplanationTemplate("draft_leg_needs_reprice", "values_seen", "This leg was saved without a planned entry. Reprice it to see its numbers."),
    ExplanationTemplate("outcome_refused", "values_seen", "Outcome cannot be shown"),
    ExplanationTemplate("outcome_reason_no_provider", "values_seen", "no live market data provider is connected"),
    ExplanationTemplate("outcome_margin_pending", "values_seen",
                        "Margin from Zerodha is not shown yet; it needs your Zerodha login."),
    # ADR-099: Zerodha's margin for the planned orders on the outcome screen (information, not advice: ADR-003)
    # GC-UI D-A47: two wordings, chosen on the server by the ADR-094 top-up (margin_gate.basket_requirement). Top-up
    # 0: Zerodha's figure already includes the bought legs' premium and nothing was added, so no addition is named.
    ExplanationTemplate("outcome_margin_checked", "values_seen",
                        "Zerodha's own margin figure is {broker_needed}, which already includes the premium of the "
                        "legs you buy; {available} is available in your Zerodha account.",
                        {"broker_needed": Rupees, "available": Rupees}),
    ExplanationTemplate("outcome_margin_checked_top_up", "values_seen",
                        "Zerodha's own margin figure is {broker_needed}. Your planned entry prices are above "
                        "Zerodha's, which adds about {top_up}, so about {needed} is needed (an estimate). "
                        "{available} is available in your Zerodha account.",
                        {"broker_needed": Rupees, "top_up": Rupees, "needed": Rupees, "available": Rupees}),
    # REQ-055 AC-4: the Builder's shortfall line, decided on the server (Margin.shortfall); text only, no action
    ExplanationTemplate("outcome_margin_short", "values_seen",
                        "Zerodha's own margin figure is {broker_needed}, which already includes the premium of the "
                        "legs you buy; {available} is available in your account. " + MARGIN_SHORTFALL_NEXT_ACTION,
                        {"broker_needed": Rupees, "available": Rupees}),
    ExplanationTemplate("outcome_margin_short_top_up", "values_seen",
                        "Zerodha's own margin figure is {broker_needed}. Your planned entry prices are above "
                        "Zerodha's, which adds about {top_up}, so about {needed} is needed (an estimate). "
                        "{available} is available in your account. " + MARGIN_SHORTFALL_NEXT_ACTION,
                        {"broker_needed": Rupees, "top_up": Rupees, "needed": Rupees, "available": Rupees}),
    ExplanationTemplate("outcome_margin_unreadable", "values_seen",
                        "Margin from Zerodha could not be read just now, so no margin figure is shown."),
    ExplanationTemplate("outcome_margin_empty", "values_seen",  # an EMPTY answer: outcome page and adjustment route
                        "Zerodha returned no margin figure for this basket."),
    ExplanationTemplate("outcome_margin_empty_funds", "values_seen",  # the available-funds read stated no figure
                        "Zerodha returned no available-funds figure for this account."),
    ExplanationTemplate("outcome_margin_busy", "values_seen", ZERODHA_BUSY_TEXT),  # REQ-118 AC-3
    ExplanationTemplate("outcome_margin_no_basket", "values_seen",
                        "Margin from Zerodha is shown when every leg is a listed Zerodha contract."),
    # REQ-155 (ADR-214): the adjustment approaches answer; every outside source's state worded here, never in the route
    ExplanationTemplate("adjust_pop_held", "values_seen",
                        "POP not available: the probability figure is held until its legal review is answered."),
    ExplanationTemplate("adjust_pop_no_volatility", "values_seen",
                        "POP not available: no implied volatility or time to expiry for this expiry."),
    ExplanationTemplate("adjust_pop_no_forward", "values_seen", "POP not available: no forward price for this expiry."),
    ExplanationTemplate("adjust_pop_different_expiries", "values_seen",
                        "POP not available: the legs are on different expiries."),
    ExplanationTemplate("adjust_pop_spot_stale_or_missing", "values_seen",
                        "POP not available: the spot is stale or missing."),
    ExplanationTemplate("adjust_margin_not_available", "values_seen", "Margin not available: {reason}",
                        {"reason": Explained}),
    # GC-ICGUIDE g23 (REQ-046 AC-2, #647): the drawer's margin utilisation and each held option's IV / OI / LTP
    ExplanationTemplate("adjust_current_na", "values_seen", "not available: {reason}", {"reason": Explained}),
    ExplanationTemplate("adjust_current_older", "values_seen", "{value} (older price)", {"value": Explained}),
    ExplanationTemplate("adjust_current_leg", "values_seen", "{action} {strike} {kind}",
                        {"action": Recorded, "strike": Recorded, "kind": Recorded}),
    ExplanationTemplate("adjust_current_leg_line", "values_seen", "IV {iv}, OI {oi}, LTP {ltp}",
                        {"iv": Explained, "oi": Explained, "ltp": Explained}),
    ExplanationTemplate("adjust_current_util_no_margin", "values_seen",
                        "this strategy's margin is not available"),
    ExplanationTemplate("adjust_current_util_no_funds", "values_seen",
                        "Zerodha's available funds were not read"),
    ExplanationTemplate("adjust_current_util_no_room", "values_seen",
                        "Zerodha stated no usable available funds"),
    ExplanationTemplate("adjust_current_iv_absent", "values_seen",
                        "no implied volatility could be worked out for this option"),
    ExplanationTemplate("adjust_current_oi_absent", "values_seen",
                        "no live source gave open interest for this option"),
    ExplanationTemplate("adjust_current_ltp_absent", "values_seen", "no live price for this option"),
    ExplanationTemplate("adjust_current_loss_absent", "values_seen",
                        "the current position's max loss was not worked out"),
    # GC-ADJ2 1C (REQ-045 AC-1, Q252): the adjustment check's two flag labels and the playbook type's shown name
    ExplanationTemplate("adjust_check_flag_system", "what_triggered", "Adjustment opportunity detected"),
    ExplanationTemplate("adjust_check_flag_user", "what_triggered", "Your rule was triggered"),
    ExplanationTemplate("adjust_check_type_name", "values_seen", "{name}", {"name": PlaybookTypeName}),
    # a playbook stage's name as the user typed it ("Last day"): it has spaces, so it is catalogue text, not an id
    ExplanationTemplate("adjust_check_stage_name", "values_seen", "{name}", {"name": PlaybookName}),
    # ADR-300 (applies ADR-216; GC-ICFIX P2): the guided builder's entry-guide line, a fact with both numbers
    ExplanationTemplate("entry_guide_breaks_call", "values_seen",
                        "Sold call delta {delta}; the entry guide of the default rule set ({rule_set}) "
                        "is {low} to {high}.",
                        {"delta": Amount, "rule_set": PlaybookName, "low": Amount, "high": Amount}),
    ExplanationTemplate("entry_guide_breaks_put", "values_seen",
                        "Sold put delta {delta}; the entry guide of the default rule set ({rule_set}) "
                        "is {low} to {high}.",
                        {"delta": Amount, "rule_set": PlaybookName, "low": Amount, "high": Amount}),
    ExplanationTemplate("entry_guide_breaks_call_partial", "values_seen",
                        "Sold call delta {delta}; the entry guide of the default rule set ({rule_set}) "
                        "is {low} to {high}. The other sold leg could not be checked.",
                        {"delta": Amount, "rule_set": PlaybookName, "low": Amount, "high": Amount}),
    ExplanationTemplate("entry_guide_breaks_put_partial", "values_seen",
                        "Sold put delta {delta}; the entry guide of the default rule set ({rule_set}) "
                        "is {low} to {high}. The other sold leg could not be checked.",
                        {"delta": Amount, "rule_set": PlaybookName, "low": Amount, "high": Amount}),
    ExplanationTemplate("entry_guide_breaks_both", "values_seen",
                        "Sold put delta {put} and sold call delta {call}; the entry guide of the default rule set "
                        "({rule_set}) is {low} to {high}.",
                        {"put": Amount, "call": Amount, "rule_set": PlaybookName, "low": Amount, "high": Amount}),
    ExplanationTemplate("entry_guide_unchecked", "values_seen", "Could not check against the entry guide."),
    # GC-ADJ2 step 5 (REQ-112 AC-2/AC-6, REQ-162): suggestion outcomes, dismiss reasons and the inbox's fixed words
    ExplanationTemplate("suggestion_outcome_open", "values_seen", "Open"),
    ExplanationTemplate("suggestion_outcome_dismissed", "values_seen", "You dismissed this"),
    ExplanationTemplate("suggestion_outcome_acted_on", "values_seen", "Acted on"),
    ExplanationTemplate("suggestion_outcome_acted_on_paper", "values_seen", "Acted on - Paper - not sent to Zerodha"),
    # ADR-330 (81): the same two states of a position held at the user's broker carry no "Paper"
    ExplanationTemplate("suggestion_outcome_acted_on_held", "values_seen", "Acted on - Not sent to Zerodha"),
    ExplanationTemplate("suggestion_outcome_completed", "values_seen", "Completed"),
    ExplanationTemplate("suggestion_outcome_partly_completed", "values_seen", "Partly completed"),
    ExplanationTemplate("suggestion_outcome_lapsed", "values_seen", "Lapsed"),
    ExplanationTemplate("suggestion_lapsed_condition_stopped", "values_seen", "The condition stopped holding"),
    ExplanationTemplate("suggestion_lapsed_strategy_closed", "values_seen", "The strategy closed"),
    ExplanationTemplate("suggestion_lapsed_not_monitored", "values_seen", "The strategy is no longer monitored"),
    ExplanationTemplate("suggestion_lapsed_contract_expired", "values_seen", "The contracts have expired"),
    ExplanationTemplate("suggestion_lapsed_position_changed", "values_seen", "The position changed"),
    # ADR-330 (71), the warning before an exit made at the broker is recorded; new wording, pending owner read
    ExplanationTemplate("exit_record_leaves_sold_bare", "values_seen",
                        "After this exit, sold lots with no bought option protecting them: {lots}, on {legs}.",
                        {"lots": Count, "legs": ContractNames}),
    ExplanationTemplate("exit_risk_then_record", "values_seen", "{first}\n{second}",
                        {"first": Explained, "second": Explained}),
    # ADR-359, new wording, pending owner read
    ExplanationTemplate("suggestion_lapsed_leg_closed", "values_seen", "The leg was closed"),
    ExplanationTemplate("suggestion_lapsed_superseded_by_worse", "values_seen", "A worse reading of the same rule replaced it"),
    ExplanationTemplate("suggestion_dismiss_expected_within_plan", "values_seen", "Expected and within my plan"),
    ExplanationTemplate("suggestion_dismiss_will_act_later", "values_seen", "I will act later"),
    ExplanationTemplate("suggestion_dismiss_not_relevant", "values_seen", "Not relevant"),
    ExplanationTemplate("suggestion_dismiss_other", "values_seen", "Other"),
    ExplanationTemplate("suggestion_group_count", "what_triggered", "{count} adjustment conditions triggered",
                        {"count": Count}),
    # D-30: the counters count conditions (records), the list counts rows (groups): both units named side by side
    ExplanationTemplate("suggestion_counts_units", "values_seen",
                        "Counters count conditions, not rows. Conditions: {conditions}. Rows: {rows}. One row can hold "
                        "several conditions.", {"conditions": Count, "rows": Count}),
    ExplanationTemplate("suggestion_inbox_empty", "values_seen", "No adjustment opportunities"),
    # GC-MU A3 (ADR-230 (2)): the Live Strategies card mark, singular for one
    ExplanationTemplate("suggestion_open_count_one", "values_seen", "1 adjustment opportunity"),
    ExplanationTemplate("suggestion_open_count", "values_seen", "{count} adjustment opportunities", {"count": Count}),
    ExplanationTemplate("adjust_condition_line", "values_seen", "{label}: {value} {unit} (rule {threshold} {unit})",
                        {"label": PlaybookTriggerLabel, "value": PlaybookField, "unit": PlaybookUnit,
                         "threshold": PlaybookField}),
    # ADR-294 / ADR-245: the profit target compares profit BEFORE charges; the line names the limit used and the basis
    ExplanationTemplate("adjust_condition_line_before_charges", "values_seen",
                        "{label}: {value} {unit} before charges (rule {threshold} {unit})",
                        {"label": PlaybookTriggerLabel, "value": PlaybookField, "unit": PlaybookUnit,
                         "threshold": PlaybookField}),
    # ADR-294 (2) (GC-ICFIX u103): the target alert's sentence, the figure it used and the after-charges result beside it
    ExplanationTemplate("adjust_target_reached", "values_seen",
                        "Profit before charges {before} reached your target of {pct}%; after charges {after}",
                        {"before": SignedRupeesPaisa, "pct": Amount, "after": SignedRupeesPaisa}),
    ExplanationTemplate("adjust_target_reached_no_after", "values_seen",
                        "Profit before charges {before} reached your target of {pct}%; after charges not available: "
                        "{reason}", {"before": SignedRupeesPaisa, "pct": Amount, "reason": Explained}),
    ExplanationTemplate("adjust_condition_line_plain", "values_seen", "{label}: {value} (rule {threshold})",
                        {"label": PlaybookTriggerLabel, "value": PlaybookField, "threshold": PlaybookField}),
    # #650: a trigger whose value is rupees (T-02: the expiry P&L at spot) or a count (T-18: adjustments used) has no
    # unit word in its playbook row; its value is shown in its own unit, not as a 4-decimal number
    ExplanationTemplate("adjust_condition_line_rupees", "values_seen", "{label}: {value} (rule {threshold})",
                        {"label": PlaybookTriggerLabel, "value": Rupees, "threshold": Rupees}),
    # GC-ICFIX H: T-02's figure is the whole trade's profit or loss at expiry if the index stays at its current level,
    # compared with zero; the label alone ("Spot crosses a breakeven") read as a spot price
    ExplanationTemplate("adjust_condition_line_t02", "values_seen",
                        "{label}: profit or loss at expiry if the index stays at its current level {value} "
                        "(rule: below {threshold})",
                        {"label": PlaybookTriggerLabel, "value": Rupees, "threshold": Rupees}),
    ExplanationTemplate("adjust_condition_line_count", "values_seen", "{label}: {value} (rule {threshold})",
                        {"label": PlaybookTriggerLabel, "value": Count, "threshold": Count}),
    # a clock trigger (unit "time", T-10b): its value and threshold are clock times, no unit word
    ExplanationTemplate("adjust_condition_line_time", "values_seen", "{label}: {value} (rule {threshold})",
                        {"label": PlaybookTriggerLabel, "value": ClockTime, "threshold": ClockTime}),
    # ADR-268 (1): the decided words, after the rule line
    ExplanationTemplate("adjust_condition_line_delta_taken", "values_seen",
                        "{line}; delta taken as 1: the option trades at intrinsic value", {"line": Explained}),
    # ADR-268 (2): a T-01 short at or beyond its strike: no % gap is left to show, the line says how far past it is
    ExplanationTemplate("adjust_condition_line_t01_beyond_ce", "values_seen",
                        "{label}: spot is beyond the sold {strike} CE by {points} points",
                        {"label": PlaybookTriggerLabel, "strike": WholePoints, "points": Points}),
    ExplanationTemplate("adjust_condition_line_t01_beyond_pe", "values_seen",
                        "{label}: spot is beyond the sold {strike} PE by {points} points",
                        {"label": PlaybookTriggerLabel, "strike": WholePoints, "points": Points}),
    # ADR-330 (7), 27 Nov 10:28 (pending owner read): the alert of the PLAN's own time exit names it as such
    ExplanationTemplate("adjust_condition_line_plan_time_exit", "values_seen",
                        "Time exit reached: the plan's time exit is {threshold}", {"threshold": ClockTime}),
    # ADR-351 (wording pending owner read): the plan's dated time exit whose day passed before any check saw it
    ExplanationTemplate("adjust_condition_line_time_exit_passed", "values_seen",
                        "Time exit date has passed: your plan's time exit was {threshold} on {day}. "
                        "The trade is still open.",
                        {"threshold": ClockTime, "day": Date}),
    # ADR-351 (wording pending owner read): the plan watch names the planned time before it is reached
    ExplanationTemplate("adjust_condition_line_time_exit_on", "values_seen", "Time exit at {threshold} on {day}",
                        {"threshold": ClockTime, "day": Date}),
    ExplanationTemplate("adjust_condition_line_time_exit_expiry", "values_seen",
                        "Time exit at {threshold} on expiry day", {"threshold": ClockTime}),
    ExplanationTemplate("adjust_condition_line_plan_time_exit_live", "values_seen",  # ADR-362 (proposed), pending owner read
                        "Time exit reached for the legs still trading: the plan's time exit is {threshold}. A leg of "
                        "this trade has expired and stays open here: settlement price not available",
                        {"threshold": ClockTime}),
    # D-58 (pending owner read): after an adjustment the T-01 line says which side is tested (its short is nearer spot)
    *_quiet_templates(),  # item 88: the watched lines' own neutral words
    # D-58 in the watched lines' own words (pending owner read)
    ExplanationTemplate("adjust_quiet_side_put", "values_seen", "{line} (nearest sold strike: put side)",
                        {"line": Explained}),
    ExplanationTemplate("adjust_quiet_side_call", "values_seen", "{line} (nearest sold strike: call side)",
                        {"line": Explained}),
    ExplanationTemplate("adjust_condition_side_put", "values_seen", "{line} (put side tested)", {"line": Explained}),
    ExplanationTemplate("adjust_condition_side_call", "values_seen", "{line} (call side tested)", {"line": Explained}),
    ExplanationTemplate("adjust_condition_side_both", "values_seen", "{line} (both sides equally near)",
                        {"line": Explained}),
    # ADR-360 (8): on a trade whose sold legs have two expiries each line says which sold leg it is about
    ExplanationTemplate("adjust_condition_leg_expiry", "values_seen", "{line} (sold leg expiring {day})",
                        {"line": Explained, "day": Date}),
    # ADR-361 (6): a one-side approach offered for both sides
    ExplanationTemplate("adjust_approach_tied_call", "values_seen",
                        "{name}: call side (both sides are equally near the index)", {"name": Explained}),
    ExplanationTemplate("adjust_approach_tied_put", "values_seen",
                        "{name}: put side (both sides are equally near the index)", {"name": Explained}),
    # Lane O 27 Nov, item 2 (pending owner read): an alert row whose record has no worded condition shows the rule's kind
    # and its figures, never the trade's name alone
    ExplanationTemplate("alert_rule_fallback_valued", "values_seen", "{label}: {value} (rule {threshold})",
                        {"label": PlaybookTriggerLabel, "value": PlaybookField, "threshold": PlaybookField}),
    # last resort (fail visible): the trigger id alone when no line can carry its value
    ExplanationTemplate("adjust_condition_line_id", "values_seen", "{label}", {"label": PlaybookTriggerLabel}),
    # ADR-221: the T-19 flag line names the cheapest approach the playbook offers and its Compare cost
    ExplanationTemplate("adjust_condition_line_t19", "values_seen",
                        "{label}: {value} (rule {threshold}); cheapest adjustment we could price: {approach}, "
                        "cost {cost}",
                        {"label": PlaybookTriggerLabel, "value": PlaybookField, "threshold": PlaybookField,
                         "approach": ApproachLabel, "cost": Rupees}),
    ExplanationTemplate("adjust_condition_line_t19_unpriced", "values_seen",
                        "{label}: {value} (rule {threshold}); cheapest adjustment we could price: {approach}, "
                        "cost {cost}. {count} could not be priced.",
                        {"label": PlaybookTriggerLabel, "value": PlaybookField, "threshold": PlaybookField,
                         "approach": ApproachLabel, "cost": Rupees, "count": Count}),
    ExplanationTemplate("plan_target_words", "values_seen", "{pct} % of max profit", {"pct": PlaybookField}),
    ExplanationTemplate("plan_target_words_at_zero", "values_seen",
                        "{pct} % of max profit (if the index falls to 0)", {"pct": PlaybookField}),
    ExplanationTemplate("plan_stop_words_loss", "values_seen", "{pct} % of max loss", {"pct": PlaybookField}),
    ExplanationTemplate("plan_stop_words_margin", "values_seen", "{margin} % of margin", {"margin": PlaybookField}),
    ExplanationTemplate("plan_stop_words_either", "values_seen",
                        "{pct} % of max loss or {margin} % of margin, whichever comes first",
                        {"pct": PlaybookField, "margin": PlaybookField}),
    ExplanationTemplate("plan_stop_words_credit", "values_seen", "{multiple}x the credit received",
                        {"multiple": PlaybookField}),
    # ADR-330 (5) / owner Q3: a rupee level is the whole trade, before charges, the per-lot figure beside it
    ExplanationTemplate("plan_level_rupees", "values_seen",
                        "Rs {rupees} for the whole trade (Rs {per_lot} per lot), before charges",
                        {"rupees": Amount, "per_lot": Amount}),
    ExplanationTemplate("plan_level_rupees_whole", "values_seen", "Rs {rupees} for the whole trade, before charges",
                        {"rupees": Amount}),
    ExplanationTemplate("plan_stop_words_rupees", "values_seen", "a loss of Rs {rupees} ({pct} % of max loss)",
                        {"rupees": Amount, "pct": Amount}),
    ExplanationTemplate("plan_stop_words_rupees_plain", "values_seen", "a loss of Rs {rupees}", {"rupees": Amount}),
    ExplanationTemplate("plan_stop_words_or", "values_seen", "{a} or {b}", {"a": Explained, "b": Explained}),
    ExplanationTemplate("plan_stop_words_or3", "values_seen", "{a}, {b} or {c}",
                        {"a": Explained, "b": Explained, "c": Explained}),
    ExplanationTemplate("plan_stop_words_first", "values_seen", "{words}, whichever comes first",
                        {"words": Explained}),
    # Hotfix plan-read-1127 (pending owner read): the plan sheet's stop is not shown when the expiry kind is not known
    ExplanationTemplate("plan_stop_kind_not_known", "values_seen",
                        "Stop not shown: whether this trade expires weekly or monthly is not known right now"),
    ExplanationTemplate("plan_stop_kind_catalogue_unreadable", "values_seen",
                        "Stop not shown: the contract list could not be read, so the expiry type is not known"),
    # ADR-330 (19)(b) (pending owner read): the trade's number and nearest expiry beside its (quoted) name in alert lists
    ExplanationTemplate("alert_strategy_label", "values_seen", "{name} (#{number}, {day} {month})",
                        {"name": Explained, "number": Recorded, "day": Recorded, "month": Recorded}),
    ExplanationTemplate("alert_strategy_label_no_expiry", "values_seen", "{name} (#{number})",
                        {"name": Explained, "number": Recorded}),
    # ADR-330 (25) / LP-4 (pending owner read): a rupee stop above the stop base's max loss; informs, never blocks.
    ExplanationTemplate("plan_stop_above_max_loss", "values_seen",
                        "This stop (Rs {stop}) is above the trade's max loss (Rs {loss}), so it cannot be reached.",
                        {"stop": WholeRupees, "loss": WholeRupees}),
    # the same line when both figures print as the same whole rupees: each to the paisa, so they read differently.
    ExplanationTemplate("plan_stop_above_max_loss_paise", "values_seen",
                        "This stop ({stop}) is above the trade's max loss ({loss}), so it cannot be reached.",
                        {"stop": Rupees, "loss": Rupees}),
    # GC-ICFIX u113 round 3 (ADR-304 (3), ADR-294, ADR-296): the one sentence each limit row of the rule check carries.
    # The percent and the rupee amount are the evaluator's own numbers; a rule that is not checked prints its reason and no number.
    ExplanationTemplate("limit_target", "values_seen", "Target: profit of {pct} % of max profit, before charges",
                        {"pct": Amount}),
    # #692: the max profit under the % is only the value with the index at 0
    ExplanationTemplate("limit_target_at_zero", "values_seen",
                        "Target: profit of {pct} % of max profit (if the index falls to 0), before charges",
                        {"pct": Amount}),
    ExplanationTemplate("limit_stop_loss", "values_seen", "Stop: loss of {pct} % of max loss ({amount})",
                        {"pct": Amount, "amount": Rupees}),
    ExplanationTemplate("limit_stop_loss_plain", "values_seen", "Stop: loss of {pct} % of max loss", {"pct": Amount}),
    ExplanationTemplate("limit_stop_credit", "values_seen", "Stop: loss of {multiple} x credit ({amount})",
                        {"multiple": Amount, "amount": Rupees}),
    ExplanationTemplate("limit_stop_credit_plain", "values_seen", "Stop: loss of {multiple} x credit",
                        {"multiple": Amount}),
    # ADR-330 (5): a typed rupee level is a limit row of its own (whole trade, before charges, Q3)
    ExplanationTemplate("limit_target_rupees", "values_seen", "Target: profit of {amount}, before charges",
                        {"amount": Rupees}),
    ExplanationTemplate("limit_stop_rupees", "values_seen", "Stop: loss of {amount}, before charges",
                        {"amount": Rupees}),
    ExplanationTemplate("limit_later", "values_seen", "{line}; {pct} % nearer expiry", {"line": Explained, "pct": Amount}),
    ExplanationTemplate("limit_tightened", "values_seen", "{line}; tightened by {pct} % today",
                        {"line": Explained, "pct": Amount}),
    ExplanationTemplate("limit_already_true", "values_seen",
                        "{line}. Already true: alerts after it clears and crosses again", {"line": Explained}),
    ExplanationTemplate("limit_target_off", "values_seen", "Target: not being checked: {reason}", {"reason": Reason}),
    ExplanationTemplate("limit_stop_off", "values_seen", "Stop: not being checked: {reason}", {"reason": Reason}),
    # GC-ICFIX u141-u143 (ADR-304 (3), ADR-296, ADR-305): the check's own read time, the stop warning's rupee lines and the two
    # limit sentences that name their cause (no Target typed for this trade; already true after adjustment N).
    ExplanationTemplate("limit_target_none", "values_seen", "Target: no target is set for this trade"),
    ExplanationTemplate("limit_already_true_after", "values_seen",
                        "{line}. Already true after adjustment {n}: alerts after it clears and crosses again",
                        {"line": Explained, "n": Amount}),
    ExplanationTemplate("check_as_of", "values_seen", "As of {time} IST", {"time": ClockHms}),
    # REQ-165 AC-6: the worker's check shown on the screen (pending owner read): one of an earlier day names its day,
    # and a strategy the worker has not checked yet says so
    ExplanationTemplate("check_as_of_day", "values_seen", "As of {date}, {time} IST",
                        {"date": Date, "time": ClockHms}),
    ExplanationTemplate("adjust_check_not_checked_yet", "values_seen", "Not checked yet."),
    ExplanationTemplate("contract_list_earlier", "values_seen",
                        "Contract list of {day}. Today's list loads at about {time}.",
                        {"day": DayMonth, "time": HourMinute}),
    ExplanationTemplate("alert_fired_at", "what_triggered", "Fired at {time}", {"time": HourMinute}),
    ExplanationTemplate("alert_no_longer_true_since", "values_seen", "no longer true since {time}",
                        {"time": HourMinute}),
    # ADR-330 (3), REQ-170 AC-3: the open alert says a later reading of the same rule is worse than the one it fired at
    ExplanationTemplate("alert_worse_than_fired", "values_seen",
                        "Worse than when it fired: {value} {unit} (fired at {fired} {unit})",
                        {"value": PlaybookField, "unit": PlaybookUnit, "fired": PlaybookField}),
    ExplanationTemplate("alert_worse_than_fired_plain", "values_seen",
                        "Worse than when it fired: {value} (fired at {fired})",
                        {"value": PlaybookField, "fired": PlaybookField}),
    # ADR-330 (3), owner Q2b: an unanswered alert whose trade closed first stays in History with this line
    ExplanationTemplate("alert_closed_trade_closed", "values_seen", "Closed by system: the trade closed at {time}",
                        {"time": HourMinute}),
    ExplanationTemplate("alert_closed_leg_closed", "values_seen", "Closed by system: the leg was closed at {time}",
                        {"time": HourMinute}),
    # ADR-330 (2) (b), (33), P7 page flow (pending owner read): the side_closed row's words and its confirmation
    # one sentence per closed side; the shape is a strategy template's own name through the reviewed TemplateText slot
    # (Lane J 26 Nov: two new slot types would need the pinned slot-type
    # review of tests_app/test_identifier_and_slots.py); the route uses it only when the shape data names that shape
    ExplanationTemplate("alert_side_closed_text_call", "values_seen",
                        "The call side of this trade is closed. Add the legs again, or confirm the new shape: "
                        "this strategy will change from its entry shape to {shape}.", {"shape": TemplateText}),
    ExplanationTemplate("alert_side_closed_text_put", "values_seen",
                        "The put side of this trade is closed. Add the legs again, or confirm the new shape: "
                        "this strategy will change from its entry shape to {shape}.", {"shape": TemplateText}),
    # ADR-330 (2) (a), P10 (pending owner read): a plan rule that needs a closed side, in the Plan watch's reason field;
    # one sentence per side, no slot (as the side-closed alert sentence)
    ExplanationTemplate("plan_watch_side_not_applicable_call", "values_seen", "Not applicable: the call side is closed"),
    ExplanationTemplate("plan_watch_side_not_applicable_put", "values_seen", "Not applicable: the put side is closed"),
    *(ExplanationTemplate(f"alert_answer_{key}", "values_seen", text)  # ADR-330 (3): each answer's label, as the page shows it
      for key, text in ALERT_ANSWER_LABEL_TEXT.items()),
    ExplanationTemplate("stop_fired_loss", "values_seen",
                        "Stop reached: loss now {loss} ({loss_pct} % of max loss); stop line {stop} ({stop_pct} % of max loss)",
                        {"loss": Rupees, "loss_pct": Amount, "stop": Rupees, "stop_pct": Amount}),
    ExplanationTemplate("stop_fired_credit", "values_seen",
                        "Stop reached: loss now {loss}; stop line {stop} ({multiple} x credit)",
                        {"loss": Rupees, "stop": Rupees, "multiple": Amount}),
    ExplanationTemplate("stop_held_loss", "values_seen",
                        "Stop was reached earlier: loss then {loss_pct} % of max loss; "
                        "stop line {stop_pct} % of max loss",
                        {"loss_pct": Amount, "stop_pct": Amount}),
    ExplanationTemplate("stop_held_credit", "values_seen",
                        "Stop was reached earlier: loss then {loss}; stop line {stop}",
                        {"loss": Rupees, "stop": Rupees}),
    ExplanationTemplate("stop_fired_at", "values_seen", "{line}; seen by the check at {time} IST",
                        {"line": Explained, "time": HourMinute}),
    # issue 19: a stop read on a later day than the one it was reached on names that day (the server decides "today")
    ExplanationTemplate("stop_fired_on", "values_seen", "{line}; seen by the check on {date} at {time} IST",
                        {"line": Explained, "date": Date, "time": HourMinute}),
    ExplanationTemplate("adjust_spot_from_feed", "values_seen", "Spot from the live feed"),
    ExplanationTemplate("adjust_spot_from_rest_quote", "values_seen", "Spot from a one-time price request"),
    ExplanationTemplate("adjust_spot_from_last_close", "values_seen", "Spot from the last close"),
    ExplanationTemplate("adjust_spot_not_available", "values_seen",
                        "Spot not available (live feed: {feed}; one-time price request: {rest}; last close: {close}), so no "
                        "After is computed.", {"feed": Explained, "rest": Explained, "close": Explained}),
    ExplanationTemplate("adjust_spot_why_absent", "values_seen", "nothing is held"),
    ExplanationTemplate("adjust_spot_why_feed_absent", "values_seen", "the feed is not connected"),
    ExplanationTemplate("adjust_spot_why_rest_quote_absent", "values_seen", "no quote was requested"),
    ExplanationTemplate("adjust_spot_why_last_close_absent", "values_seen", "no close is stored"),
    ExplanationTemplate("adjust_spot_why_rest_quote_failed", "values_seen", "the quote request failed"),
    ExplanationTemplate("adjust_spot_why_rest_quote_empty", "values_seen", "the quote had no price"),
    ExplanationTemplate("adjust_spot_why_feed_not_finite", "values_seen", "the feed's last price was not a number"),
    ExplanationTemplate("adjust_spot_why_no_price", "values_seen", "it carried no price"),
    ExplanationTemplate("adjust_spot_why_no_time", "values_seen", "it carried no time"),
    ExplanationTemplate("adjust_spot_why_tick_in_future", "values_seen", "its time is in the future"),
    ExplanationTemplate("adjust_spot_why_after_close", "values_seen", "it was made after the market closed"),
    ExplanationTemplate("adjust_spot_why_stale", "values_seen", "its last price is too old"),
    ExplanationTemplate("adjust_spot_why_rest_stale", "values_seen", "its last price is too old"),
    ExplanationTemplate("adjust_spot_why_not_finite", "values_seen", "its last price was not a number"),
    ExplanationTemplate("adjust_spot_why_not_found", "values_seen", "it does not know this contract"),
    ExplanationTemplate("adjust_spot_why_failed", "values_seen", "the read failed"),
    ExplanationTemplate("adjust_spot_why_empty", "values_seen", "the quote had no price"),
    ExplanationTemplate("adjust_spot_why_unknown", "values_seen", "reason not given"),
    ExplanationTemplate("adjust_booked_unknown", "values_seen",
                        "The booked P&L of this strategy could not be read, so no whole-trade figure is shown."),
    ExplanationTemplate("adjust_charges_unknown", "values_seen",
                        "Charges not available, so the figures after charges are not shown."),
    ExplanationTemplate("adjust_unknown_approach", "values_seen", "{approach} is not an approach this screen builds.",
                        {"approach": Recorded}),
    ExplanationTemplate("adjust_available_spot_missing", "values_seen",
                        "Not checked now: the spot is not available, so no approach can be built."),
    ExplanationTemplate("adjust_needs_one_expiry", "values_seen",
                        "The whole-trade After needs every open leg on one expiry."),
    ExplanationTemplate("outcome_feed_disconnected", "values_seen",
                        "Live market data disconnected. Last updated: {time}. Live strategy monitoring is paused.",
                        {"time": ClockSeconds}),
    ExplanationTemplate("data_label_stale", "values_seen", "stale since {time} IST", {"time": HourMinute}),
    ExplanationTemplate("data_label_delayed", "values_seen", "delayed, as of {time} IST", {"time": HourMinute}),
    ExplanationTemplate("label_estimated_from_spot", "values_seen", "estimated from spot"),
    ExplanationTemplate("leg_label_symbol", "values_seen", "{symbol}: {label}",
                        {"symbol": LegRef, "label": Explained}),
    ExplanationTemplate("leg_label_no_quote", "values_seen", "no live quote"),
    ExplanationTemplate("leg_label_quote_unusable", "values_seen", "quote {health}; not used", {"health": HealthWord}),
    ExplanationTemplate("leg_label_quote_no_price", "values_seen", "quote has no last price"),
    ExplanationTemplate("leg_label_no_iv", "values_seen", "no implied volatility for this price"),
    # W-125 (REQ-079 AC-4, ADR-150 (2) verbatim): on every leg placed by the fixed rule, until its strike is edited.
    ExplanationTemplate("ready_made_fixed_rule_label", "rule", "Strikes placed by a fixed rule — change them"),
    # ADR-262: the delta method had no greeks, so the user's points setting placed the condor. Pending owner read.
    ExplanationTemplate("ready_made_condor_delta_unreached", "values_seen",
                        "Live prices do not reach the chosen delta, so the sold strikes were placed {points} points "
                        "from the index.", {"points": WholePoints}),
    ExplanationTemplate("ready_made_condor_points_fallback", "values_seen",
                        "No live option prices to choose strikes by delta, so the sold strikes were placed "
                        "{points} points from the index.", {"points": WholePoints}),
    ExplanationTemplate("outcome_problem_leg", "values_seen", "Instrument {leg} cannot be used: {why}", {"leg": InstrumentRef, "why": Explained}),
    ExplanationTemplate("outcome_why_not_in_snapshot", "values_seen", "not in today's instrument list"),
    ExplanationTemplate("outcome_why_unknown_instrument", "values_seen", "unknown instrument"),
    # D-64: an unusable leg named as the trader knows it ("NIFTY 13 Oct 22600 CE"), never by its raw instrument id
    ExplanationTemplate("outcome_problem_leg_named", "values_seen", "{leg} cannot be used: {why}",
                        {"leg": Explained, "why": Explained}),
    ExplanationTemplate("outcome_problem_leg_unknown", "values_seen", "A leg cannot be used: {why}", {"why": Explained}),
    ExplanationTemplate("outcome_why_expired", "values_seen", "expired"),
    ExplanationTemplate("outcome_why_other_underlying", "values_seen",
                        "the contract is on {contract_on}, the strategy is on {underlying}",
                        {"contract_on": UnderlyingName, "underlying": UnderlyingName}),
    ExplanationTemplate("outcome_why_leg_input", "values_seen", "this leg cannot be valued from the data received"),
    ExplanationTemplate("outcome_why_forward", "values_seen",
                        "a reference price for this expiry could not be worked out from option prices"),
    ExplanationTemplate("outcome_forward_error", "values_seen", "reference price for {expiry}: {why}",
                        {"expiry": ExpiryDate, "why": Explained}),
    ExplanationTemplate("outcome_spot_missing", "values_seen",
                        "the {underlying} index value is missing; the outcome cannot be shown",
                        {"underlying": UnderlyingName}),
    ExplanationTemplate("outcome_spot_unusable", "values_seen",
                        "the {underlying} spot is {health}; the calculation cannot be done",
                        {"underlying": UnderlyingName, "health": HealthWord}),
    ExplanationTemplate("outcome_forward_refused", "values_seen",
                        "a reference price is missing or was based on different inputs, so the outcome cannot be "
                        "shown"),
    ExplanationTemplate("summary_lose_unlimited", "values_seen",
                        "Your loss has no fixed limit if {index} rises far enough by expiry.", {"index": UnderlyingName}),
    ExplanationTemplate("summary_lose_at_most", "values_seen", "At most {amount} at expiry, before charges and taxes.", {"amount": Rupees}),
    ExplanationTemplate("summary_lose_at_most_with_charges", "values_seen",
                        "At most {amount} at expiry, including about {charges} of charges and taxes.",
                        {"amount": Rupees, "charges": Rupees}),
    # ADR-366 (proposed): on the trade's expiry day the loss is still the one at expiry; the charges counted in it are
    # those already paid plus the estimated cost to close now
    ExplanationTemplate("summary_lose_at_most_exit_now", "values_seen",
                        "At most {amount} at expiry, counting about {charges} of charges and taxes as if exited now.",
                        {"amount": Rupees, "charges": Rupees}),
    ExplanationTemplate("placed_worst_result_exit_now", "values_seen",
                        "Worst result at expiry: {amount}, counting about {charges} of charges and taxes as if exited "
                        "now.", {"amount": SignedRupeesPaisa, "charges": Rupees}),
    # ADR-341, wording ADR-354 (#959): a placed trade whose worst result is above zero; the figure and its sign are the Max Loss tile's
    ExplanationTemplate("placed_worst_result_with_charges", "values_seen",
                        "Worst result at expiry: {amount}, after about {charges} of charges and taxes.",
                        {"amount": SignedRupeesPaisa, "charges": Rupees}),
    ExplanationTemplate("placed_worst_result", "values_seen",
                        "Worst result at expiry: {amount}, before charges and taxes.", {"amount": SignedRupeesPaisa}),
    ExplanationTemplate("summary_lose_exercise_stt_note", "values_seen",
                        "Holding a bought option to expiry in the money adds STT on its value. STT is not "
                        "charged if the option is exited before expiry."),
    ExplanationTemplate("summary_make_unlimited", "values_seen",
                        "Your profit has no fixed limit if {index} rises far enough by expiry.", {"index": UnderlyingName}),
    ExplanationTemplate("summary_make_none", "values_seen", "This strategy cannot make money at expiry."),
    # issue #713 (ADR-346 proposed): a Max Profit at or below zero only because of the charges says so, both amounts named
    ExplanationTemplate("summary_make_none_after_charges", "values_seen",
                        "If you exit before expiry, charges and taxes of about {charges} use up all of the {before} "
                        "this strategy can make.", {"charges": Rupees, "before": Rupees}),
    # ADR-366 (proposed): a Max Profit above zero that the tile shows as 0 says why beside it
    ExplanationTemplate("summary_make_under_half", "values_seen",
                        "If you exit before expiry, charges and taxes of about {charges} leave at most {amount} of the "
                        "{before} this strategy can make.", {"charges": Rupees, "amount": Rupees, "before": Rupees}),
    ExplanationTemplate("summary_make_under_half_before_charges", "values_seen",
                        "This strategy can make at most {amount}, before charges and taxes.", {"amount": Rupees}),
    # ... and beside the expiry-day pair (ADR-320 (2)) both sentences describe the "If exited now" figure
    ExplanationTemplate("summary_make_none_exit_now", "values_seen",
                        "If exited now, charges and taxes of about {charges} use up all of the {before} this strategy "
                        "can make.", {"charges": Rupees, "before": Rupees}),
    ExplanationTemplate("summary_make_at_most_exit_now", "values_seen",
                        "At most {amount} if exited now, including about {charges} of charges and taxes.",
                        {"amount": Rupees, "charges": Rupees}),
    # G-065 (REQ-148 AC-4/AC-6, ADR-143 (1), REQ-083 AC-3): legs on more than one expiry have no exact at-expiry payoff;
    # the worst-case line is ADR-143's own words, also the At Expiry chart's reason
    ExplanationTemplate("mixed_expiry_worst_case", "values_seen",
                        "Maximum loss: the loss for this strategy cannot be estimated."),
    # ADR-364 (5) (proposed): units with no cover, whatever the cause; the lower side's loss ends with the index at
    # zero, so it never says "no limit"
    ExplanationTemplate("no_cover_call", "values_seen",
                        "{units} of the sold call units have no cover, so the loss on that side has no limit.",
                        {"units": Recorded}),
    ExplanationTemplate("no_cover_call_side_future", "values_seen",
                        "{units} of the sold futures units have no cover, so the loss on that side has no limit.",
                        {"units": Recorded}),
    ExplanationTemplate("no_cover_call_and_future", "values_seen",
                        "{units} of the sold call and sold futures units have no cover, so the loss on that side has no limit.",
                        {"units": Recorded}),
    ExplanationTemplate("no_cover_put", "values_seen",
                        "{units} of the sold put units have no cover, so the loss on that side keeps growing until "
                        "{index} is at zero.", {"units": Recorded, "index": UnderlyingName}),
    ExplanationTemplate("no_cover_put_side_future", "values_seen",
                        "{units} of the bought futures units have no cover, so the loss on that side keeps growing until "
                        "{index} is at zero.", {"units": Recorded, "index": UnderlyingName}),
    ExplanationTemplate("no_cover_put_and_future", "values_seen",
                        "{units} of the sold put and bought futures units have no cover, so the loss on that side keeps growing until "
                        "{index} is at zero.", {"units": Recorded, "index": UnderlyingName}),
    ExplanationTemplate("summary_make_mixed_expiry", "values_seen",
                        "The most this strategy can make cannot be estimated: its legs are on more than one expiry."),
    ExplanationTemplate("summary_start_mixed_expiry", "values_seen",
                        "Where losses start cannot be estimated: the legs are on more than one expiry."),
    ExplanationTemplate("summary_reward_risk_none", "values_seen", "No fixed maximum"),
    # REQ-081 (W-154): the money summary. No return, gain, expected or promise wording (ADR-003, ADR-164).
    ExplanationTemplate("money_premium_get", "values_seen", "Get {amount}", {"amount": Rupees}),
    ExplanationTemplate("money_premium_pay", "values_seen", "Pay {amount}", {"amount": Rupees}),
    ExplanationTemplate("money_premium_futures", "values_seen", "premium and futures value cannot be added"),
    ExplanationTemplate("money_price_missing", "values_seen", "a planned price is missing for at least one leg"),
    ExplanationTemplate("money_value_price_missing", "values_seen",
                        "a live price is missing for at least one leg or for the index"),
    ExplanationTemplate("money_basis_plan", "values_seen", "At plan prices"),
    ExplanationTemplate("money_basis_paper", "values_seen", "At paper fill prices"),
    ExplanationTemplate("money_basis_mixed", "values_seen",
                        "At paper fill prices for {fills} of {total} legs; the rest at their entered prices",
                        {"fills": Count, "total": Count}),
    ExplanationTemplate("money_basis_none", "values_seen",
                        "At their entered prices: none of {total} legs is a paper fill", {"total": Count}),
    ExplanationTemplate("money_basis_unread", "values_seen", "At their entered prices (the paper book could not be read)"),
    ExplanationTemplate("money_plan_changed", "values_seen",
                        "Plan credit not shown: the plan's lots differ from the paper position"),
    ExplanationTemplate("money_plan_get", "values_seen", "Plan: Get {amount} at plan prices", {"amount": Rupees}),
    ExplanationTemplate("money_plan_pay", "values_seen", "Plan: Pay {amount} at plan prices", {"amount": Rupees}),
    ExplanationTemplate("money_value_label", "values_seen", "value of the options, not P&L"),
    ExplanationTemplate("money_time_value_live", "values_seen", "at live prices, as of {time}", {"time": ClockHms}),
    ExplanationTemplate("money_time_value_live_untimed", "values_seen", "at live prices, time not given"),
    ExplanationTemplate("money_time_value_closed", "values_seen", "at the last close prices, as of {time}",
                        {"time": ClockHms}),
    ExplanationTemplate("money_time_value_closed_untimed", "values_seen", "at the last close prices"),
    ExplanationTemplate("money_charges_label", "values_seen", "estimate"),
    ExplanationTemplate("money_reward_risk_zero_loss", "values_seen", "max loss is 0"),
    ExplanationTemplate("placed_reward_risk_worst_above_zero", "values_seen", "the worst result at expiry is above zero"),
    ExplanationTemplate("money_reward_risk_no_charges", "values_seen",
                        "the charges could not be priced, so the ratio is not shown"),
    ExplanationTemplate("money_charges_exercise_stt", "values_seen",
                        "STT on exercise: {pct}% of the value of a bought option that finishes in the money. "
                        "It depends on where the index settles, so it is not in this total.", {"pct": Amount}),
    ExplanationTemplate("money_reward_risk_multi_expiry", "values_seen",
                        "no maximum loss for legs on different expiries"),
    # REQ-081 AC-9/AC-11 (ADR-207 (8)): the percent basis is the margin needed; the label is only "% of margin needed"
    ExplanationTemplate("money_margin_percent", "values_seen", "{pct}% of margin needed", {"pct": Amount}),
    ExplanationTemplate("money_margin_percent_small", "values_seen", "less than 0.1% of margin needed"),
    ExplanationTemplate("summary_make_at_most", "values_seen", "At most {amount} at expiry, before charges and taxes.", {"amount": Rupees}),
    ExplanationTemplate("summary_make_at_most_with_charges", "values_seen",
                        "At most {amount} at expiry, including about {charges} of charges and taxes.",
                        {"amount": Rupees, "charges": Rupees}),
    # #692 item 1: the maximum is reached only with the index at 0 (a lone bought put, a sold future)
    ExplanationTemplate("summary_make_at_most_at_zero", "values_seen",
                        "At most {amount} at expiry, if {index} falls to 0, before charges and taxes.",
                        {"amount": Rupees, "index": UnderlyingName}),
    ExplanationTemplate("summary_make_at_most_at_zero_with_charges", "values_seen",
                        "At most {amount} at expiry, if {index} falls to 0, including about {charges} of charges and "
                        "taxes.",
                        {"amount": Rupees, "charges": Rupees, "index": UnderlyingName}),
    # ... the same figure beside the expiry-day pair (ADR-320 (2), ADR-346 (5)): it counts an exit now
    ExplanationTemplate("summary_make_at_most_at_zero_exit_now", "values_seen",
                        "At most {amount} if exited now, if {index} falls to 0, including about {charges} of charges and "
                        "taxes.",
                        {"amount": Rupees, "charges": Rupees, "index": UnderlyingName}),
    ExplanationTemplate("summary_start_regions", "values_seen", "If {index} ends {regions} at expiry.",
                        {"index": UnderlyingName, "regions": LevelRegions}),
    ExplanationTemplate("summary_start_touch", "values_seen", "At every level except exactly {levels} at expiry.",
                        {"levels": ExceptLevels}),
    # GC-UI D-A46: charges known; the levels are the pre-charges payoff's breakevens (spec sections 1 and 3)
    ExplanationTemplate("summary_start_regions_with_charges", "values_seen",
                        "If {index} ends {regions} at expiry, before about {charges} of charges and taxes.",
                        {"index": UnderlyingName, "regions": LevelRegions, "charges": Rupees}),
    ExplanationTemplate("summary_start_touch_with_charges", "values_seen",
                        "At every level except exactly {levels} at expiry, before about {charges} of charges and "
                        "taxes.", {"levels": ExceptLevels, "charges": Rupees}),
    # #951 (ADR-337 proposed, pending owner read): this answer is about the payoff before charges (ADR-072), and charges
    # can turn it into a loss, so it always names them: the amount when priced, the plain phrase when it was not
    ExplanationTemplate("summary_start_never", "values_seen", "At no level at expiry, before charges and taxes."),
    ExplanationTemplate("summary_start_never_with_charges", "values_seen",
                        "At no level at expiry, before about {charges} of charges and taxes.", {"charges": Rupees}),
    ExplanationTemplate("summary_start_everywhere", "values_seen",
                        "At every level at expiry."),
    # #957 (ADR-338 proposed, pending owner read): the same answers for a WHOLE TRADE (booked P&L in): its breakevens are
    # after charges (ADR-263, D-16), so these levels are too, and each sentence says so (or that they are before charges)
    ExplanationTemplate("whole_start_regions_with_charges", "values_seen",
                        "If {index} ends {regions} at expiry, including about {charges} of charges and taxes.",
                        {"index": UnderlyingName, "regions": LevelRegions, "charges": Rupees}),
    ExplanationTemplate("whole_start_regions", "values_seen",
                        "If {index} ends {regions} at expiry, before charges and taxes.",
                        {"index": UnderlyingName, "regions": LevelRegions}),
    ExplanationTemplate("whole_start_touch_with_charges", "values_seen",
                        "At every level except exactly {levels} at expiry, including about {charges} of charges and "
                        "taxes.", {"levels": ExceptLevels, "charges": Rupees}),
    ExplanationTemplate("whole_start_touch", "values_seen",
                        "At every level except exactly {levels} at expiry, before charges and taxes.",
                        {"levels": ExceptLevels}),
    ExplanationTemplate("whole_start_everywhere_with_charges", "values_seen",
                        "At every level at expiry, including about {charges} of charges and taxes.",
                        {"charges": Rupees}),
    ExplanationTemplate("whole_start_everywhere", "values_seen",
                        "At every level at expiry, before charges and taxes."),
    ExplanationTemplate("whole_start_never_with_charges", "values_seen",
                        "At no level at expiry, after about {charges} of charges and taxes.", {"charges": Rupees}),
    # ADR-366 (proposed): the same levels on the trade's expiry day, their charges those of an exit now
    ExplanationTemplate("whole_start_regions_exit_now", "values_seen",
                        "If {index} ends {regions} at expiry, counting about {charges} of charges and taxes as if exited "
                        "now.", {"index": UnderlyingName, "regions": LevelRegions, "charges": Rupees}),
    ExplanationTemplate("whole_start_touch_exit_now", "values_seen",
                        "At every level except exactly {levels} at expiry, counting about {charges} of charges and taxes "
                        "as if exited now.", {"levels": ExceptLevels, "charges": Rupees}),
    ExplanationTemplate("whole_start_everywhere_exit_now", "values_seen",
                        "At every level at expiry, counting about {charges} of charges and taxes as if exited now.",
                        {"charges": Rupees}),
    ExplanationTemplate("whole_start_never_exit_now", "values_seen",
                        "At no level at expiry, counting about {charges} of charges and taxes as if exited now.",
                        {"charges": Rupees}),
    ExplanationTemplate("whole_trade_booked", "values_seen",
                        "Whole trade: the booked P&L of {amount} is included.", {"amount": SignedRupeesPaisa}),
    ExplanationTemplate("scenario_view_label", "values_seen", "{view}", {"view": ScenarioViewLabel}),
    ExplanationTemplate("table_column_label", "values_seen", "{column}", {"column": ColumnLabel}),
    # D-12 (ADR-320 (1)): on expiry day theta per day is replaced by the time value left until the close, in rupees
    ExplanationTemplate("table_column_decay_left_today", "values_seen", "Decay left today (Rs)", {}),
    ExplanationTemplate("decay_left_today_text", "values_seen", "Decay left today: {amount}", {"amount": Rupees}),
    # D-08 (ADR-268 (1)): the basis of an estimate that valued an expiry-day leg at intrinsic (joined like a data label)
    ExplanationTemplate("estimate_intrinsic_basis", "values_seen",
                        "a leg with no time value left at the live price is valued at its intrinsic value", {}),
    ExplanationTemplate("scenario_header_plain", "values_seen", "{level}", {"level": Points}),
    ExplanationTemplate("scenario_header_current", "values_seen", "CURRENT {level}", {"level": Points}),
    ExplanationTemplate("scenario_header_zero_pnl", "values_seen", "0-P&L {level}", {"level": Points}),
    ExplanationTemplate("scenario_header_current_zero_pnl", "values_seen", "CURRENT 0-P&L {level}",
                        {"level": Points}),
    ExplanationTemplate("summary_whole_rupees", "values_seen", "{amount}", {"amount": WholeRupees}),
    ExplanationTemplate("summary_whole_rupees_signed", "values_seen", "{amount}", {"amount": SignedWholeRupees}),
    ExplanationTemplate("summary_paisa_signed", "values_seen", "{amount}", {"amount": SignedPaisa}),
    # GC-TP step 8a (REQ-109 AC-10): a paper strategy's Charges, to the paisa, beside its P&L
    ExplanationTemplate("paper_charges", "values_seen", "{amount}", {"amount": Rupees}),
    # GC-TP step 7a (ADR-207 (5), REQ-109 AC-8): the paper stop-loss texts - the stop order's reason and the alert
    ExplanationTemplate("paper_stop_reason_index", "what_triggered",
                        "Stop-loss on the index: {underlying} crossed {direction} {level}",
                        {"underlying": UnderlyingName, "direction": Recorded, "level": IndexLevel}),
    ExplanationTemplate("paper_stop_reason_leg", "what_triggered", "Stop-loss: {contract} crossed {direction} {level}",
                        {"contract": Explained, "direction": Recorded, "level": IndexLevel}),
    # D-22 / D-71 (owner decision 2026-11-24; REQ-109 AC-7, AC-8): a stop's and a settlement's record names the index value
    # at that moment, or says it was not available (never a guess)
    ExplanationTemplate("paper_stop_reason_index_at", "values_seen", "{what}; {underlying} was at {level} at that moment",
                        {"what": Explained, "underlying": UnderlyingName, "level": IndexLevel}),
    ExplanationTemplate("paper_stop_reason_index_unknown", "values_seen",
                        "{what}; the index value at that moment was not available", {"what": Explained}),
    ExplanationTemplate("paper_settle_reason", "values_seen", "Paper - settled at expiry: {underlying} closed at {level}",
                        {"underlying": UnderlyingName, "level": IndexLevel}),
    ExplanationTemplate("paper_settle_reason_plain", "values_seen", "Paper - settled at expiry"),
    ExplanationTemplate("paper_settle_history_body", "values_seen",
                        "{what}; settled {prices}. A paper settlement only: no order was sent to Zerodha.",
                        {"what": Explained, "prices": Explained}),
    # F-94 (ADR-082 (2)): the paper book's Max Profit / Max Loss say whether the round-trip charges are inside them
    ExplanationTemplate("paper_extremes_with_charges", "values_seen",
                        "Maximum profit and maximum loss include about {charges} of charges and taxes.",
                        {"charges": Rupees}),
    ExplanationTemplate("paper_extremes_before_charges", "values_seen",
                        "Maximum profit and maximum loss are before charges and taxes: the charges could not be "
                        "priced."),
    # D-16 (ADR-263): the paper book's breakevens say what is inside them (the booked P&L always; the charges Max Profit carries)
    ExplanationTemplate("paper_breakevens_with_charges", "values_seen",
                        "Breakevens include the booked P&L and about {charges} of charges and taxes.",
                        {"charges": Rupees}),
    ExplanationTemplate("paper_breakevens_before_charges", "values_seen",
                        "Breakevens include the booked P&L and are before charges and taxes: the charges could not be "
                        "priced."),
    # D-10 (ADR-306 (5)): a fully closed trade shows its result, not two equal maxima
    # (the result is the after-charges maximum when the charges are known, else the before-charges one: each says so)
    ExplanationTemplate("paper_closed_result", "values_seen", "Closed: result {result} after charges.",
                        {"result": Rupees}),
    ExplanationTemplate("paper_closed_result_before", "values_seen", "Closed: result {result} before charges.",
                        {"result": Rupees}),
    # D-63: the net Greeks of a two-expiry trade add legs of different expiries
    ExplanationTemplate("paper_greeks_across_expiries", "values_seen", "Greeks are summed across {count} expiries.",
                        {"count": Count}),
    # ADR-256: the exit confirm list, when the legs left open can lose more than before (a sold option lost its bought one)
    ExplanationTemplate("paper_exit_widens_loss", "values_seen",
                        "After these orders, maximum loss: {before} before, {after} after.",
                        {"before": Explained, "after": Explained}),
    # ADR-330 (6): the Stops panel line before a leg stop is saved (figures are the loss sizes, no sign)
    # UX-A03 (28 Nov 2026), pending owner read: a leg stop that HAS fired, in the past tense;
    # wrap with stop_fired_at / stop_fired_on for "seen by the check at <time> IST"
    ExplanationTemplate("paper_leg_stop_fired", "values_seen",
                        "Stop fired: {leg} reached {level}; max loss at that point Rs {figure}",
                        {"leg": Explained, "level": IndexLevel, "figure": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_fired_unlimited", "values_seen",
                        "Stop fired: {leg} reached {level}; there was no fixed maximum loss at that point",
                        {"leg": Explained, "level": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_fired_unknown", "values_seen",
                        "Stop fired: {leg} reached {level}; the maximum loss at that point was not worked out",
                        {"leg": Explained, "level": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_widens_loss", "values_seen",
                        "If this stop fires, max loss becomes Rs {after} (now Rs {before}).",
                        {"before": IndexLevel, "after": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_unlimited_loss", "values_seen",
                        "If this stop fires, there is no fixed maximum loss (now Rs {before}).",
                        {"before": IndexLevel}),
    # the same line when the book's "max loss" figure is a profit (positive): never printed as a loss
    ExplanationTemplate("paper_leg_stop_from_profit", "values_seen",
                        "If this stop fires, max loss becomes Rs {after} (now a profit: at least Rs {before}).",
                        {"before": IndexLevel, "after": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_unlimited_from_profit", "values_seen",
                        "If this stop fires, there is no fixed maximum loss (now a profit: at least Rs {before}).",
                        {"before": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_to_profit", "values_seen",
                        "If this stop fires, the book shows a profit of at least Rs {after} (now max loss Rs {before}).",
                        {"before": IndexLevel, "after": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_still_profit", "values_seen",
                        "If this stop fires, the book shows a profit of at least Rs {after} (now at least Rs {before}).",
                        {"before": IndexLevel, "after": IndexLevel}),
    # ADR-330 (55): a leg stop that leaves a sold option bare is three short lines, each fact on its own line
    ExplanationTemplate("paper_leg_stop_bare_one", "values_seen",
                        "If this stop fires, the sold {leg} is left without protection.", {"leg": Explained}),
    # issue #825 (ADR-347 proposed): a sold leg that keeps part of its cover
    ExplanationTemplate("paper_leg_stop_bare_part", "values_seen",
                        "If this stop fires, the sold {leg} has {bare} of {sold} lots without protection.",
                        {"leg": Explained, "bare": Count, "sold": Count}),
    ExplanationTemplate("paper_leg_stop_less_cover_one", "values_seen",
                        "If this stop fires, the sold {leg} is left with less protection.", {"leg": Explained}),
    ExplanationTemplate("paper_leg_stop_bare_many", "values_seen",
                        "If this stop fires, these sold options are left with less protection: {legs}.",
                        {"legs": Explained}),
    ExplanationTemplate("paper_leg_stop_now_loss", "values_seen", "Max loss now: Rs {amount}.",
                        {"amount": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_now_profit", "values_seen",
                        "Max loss now: none (the book shows a profit of at least Rs {amount}).",
                        {"amount": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_then_zero", "values_seen",
                        "Max loss then: Rs {amount} (worst case: {index} at zero).",
                        {"amount": IndexLevel, "index": UnderlyingName}),
    ExplanationTemplate("paper_leg_stop_then_profit", "values_seen",
                        "Max loss then: none (the book shows a profit of at least Rs {amount}).",
                        {"amount": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_then_unlimited", "values_seen",
                        "Max loss then: no upper limit (worst case: {index} keeps rising).", {"index": UnderlyingName}),
    ExplanationTemplate("paper_leg_stop_three_lines", "values_seen", "{first}\n{second}\n{third}",
                        {"first": Explained, "second": Explained, "third": Explained}),
    ExplanationTemplate("paper_leg_stop_now_unlimited", "values_seen", "Max loss now: no upper limit.", {}),
    ExplanationTemplate("paper_leg_stop_then_loss", "values_seen", "Max loss then: Rs {amount}.",
                        {"amount": IndexLevel}),
    ExplanationTemplate("paper_leg_stop_now_unknown", "values_seen", "Max loss now: could not be worked out.", {}),
    ExplanationTemplate("paper_leg_stop_then_unknown", "values_seen", "Max loss then: could not be worked out.", {}),
    # ADR-330 (57): the one read-only line of a closed trade: what the plan was and how the trade ended
    ExplanationTemplate("plan_final_stop", "values_seen", "stop Rs {amount}", {"amount": WholeRupees}),
    ExplanationTemplate("plan_final_stop_none", "values_seen", "no stop", {}),
    ExplanationTemplate("plan_final_stop_unknown", "values_seen", "stop not available", {}),
    ExplanationTemplate("plan_final_target", "values_seen", "target Rs {amount}", {"amount": WholeRupees}),
    ExplanationTemplate("plan_final_target_none", "values_seen", "no target", {}),
    ExplanationTemplate("plan_final_target_unknown", "values_seen", "target not available", {}),
    ExplanationTemplate("plan_final_levels", "values_seen", "Plan: {stop}, {target}.",
                        {"stop": Explained, "target": Explained}),
    ExplanationTemplate("plan_final_no_plan", "values_seen", "No plan was set for this trade.", {}),
    ExplanationTemplate("plan_final_how_exit", "values_seen", "your exit", {}),
    ExplanationTemplate("plan_final_how_stop", "values_seen", "your stop", {}),
    ExplanationTemplate("plan_final_how_settle", "values_seen", "expiry settlement", {}),
    ExplanationTemplate("plan_final_end_at", "values_seen", "Closed by {how} at {time}.",
                        {"how": Explained, "time": ClockHm}),
    ExplanationTemplate("plan_final_end_on", "values_seen", "Closed by {how} on {day} at {time}.",
                        {"how": Explained, "day": DayMonth, "time": ClockHm}),
    ExplanationTemplate("plan_final_end_no_time", "values_seen", "Closed by {how}.", {"how": Explained}),
    ExplanationTemplate("plan_final_end_unknown", "values_seen", "How this trade ended is not recorded.", {}),
    ExplanationTemplate("plan_final_line", "values_seen", "{plan} {end}", {"plan": Explained, "end": Explained}),
    ExplanationTemplate("paper_exit_less_protected", "values_seen",
                        "Sold option with less protection: {legs}.", {"legs": Explained}),
    # Lane RA2 item 9 (new wording, pending the owner's read): the same two lines for an index exit that HAS fired, in the
    # past tense (the preview above says "After these orders"; a fired exit's record says what happened)
    ExplanationTemplate("paper_exit_fired_loss", "values_seen",
                        "After the exit, maximum loss was {before} before and {after} after.",
                        {"before": Explained, "after": Explained}),
    ExplanationTemplate("paper_exit_fired_less_protected", "values_seen",
                        "A sold option was left with less protection: {legs}.", {"legs": Explained}),
    ExplanationTemplate("paper_exit_warning_join", "values_seen", "{first} {second}",
                        {"first": Explained, "second": Explained}),
    ExplanationTemplate("paper_trigger_level", "values_seen", "{level}", {"level": IndexLevel}),
    # P10 (ADR-330 (13)): the labels of the Plan watch lines for the Stops-panel triggers, and the heading they sit under
    ExplanationTemplate("plan_watch_index_above", "values_seen", "Index exit above {level}", {"level": IndexLevel}),
    ExplanationTemplate("plan_watch_index_below", "values_seen", "Index exit below {level}", {"level": IndexLevel}),
    # Lane O 27 Nov, items 5 and 6 (pending owner read): the stop line says the side (rises / falls), the level and,
    # when a live price is known, the price now, so "price above 135.00" beside a price of 113.10 cannot be misread
    ExplanationTemplate("plan_watch_leg_above", "values_seen",
                        "Leg stop on {leg}: fires when the price rises above {level}",
                        {"leg": Explained, "level": IndexLevel}),
    ExplanationTemplate("plan_watch_leg_below", "values_seen",
                        "Leg stop on {leg}: fires when the price falls below {level}",
                        {"leg": Explained, "level": IndexLevel}),
    ExplanationTemplate("plan_watch_leg_above_now", "values_seen",
                        "Leg stop on {leg}: fires when the price rises above {level}; price now {now}",
                        {"leg": Explained, "level": IndexLevel, "now": IndexLevel}),
    ExplanationTemplate("plan_watch_leg_below_now", "values_seen",
                        "Leg stop on {leg}: fires when the price falls below {level}; price now {now}",
                        {"leg": Explained, "level": IndexLevel, "now": IndexLevel}),
    ExplanationTemplate("plan_watch_armed_heading", "values_seen", "Armed in the Stops panel", {}),
    # ADR-340 (PROPOSED, pending owner read): an armed stop the monitor claims, or whose claim cannot be read, with no
    # live price on this screen: it must not read "Paused" for something the screen cannot know
    ExplanationTemplate("plan_watch_stop_may_act", "values_seen", "Cannot show live price. Your stop may still act.",
                        {}),
    # D-03 (ADR-317 (7)): an index exit set before an adjustment stays armed; the row names the new short strike
    ExplanationTemplate("paper_exit_set_before_call", "values_seen",
                        "Exit above {level} was set before this change; your new short call is {strike}. Check this level.",
                        {"level": IndexLevel, "strike": Points}),
    ExplanationTemplate("paper_exit_set_before_no_call", "values_seen",
                        "Exit above {level} was set before this change; you no longer hold a short call. Check this level.",
                        {"level": IndexLevel}),
    ExplanationTemplate("paper_exit_set_before_put", "values_seen",
                        "Exit below {level} was set before this change; your new short put is {strike}. Check this level.",
                        {"level": IndexLevel, "strike": Points}),
    ExplanationTemplate("paper_exit_set_before_no_put", "values_seen",
                        "Exit below {level} was set before this change; you no longer hold a short put. Check this level.",
                        {"level": IndexLevel}),
    ExplanationTemplate("paper_exit_confirm_call", "values_seen",
                        "Exit above {level} stays armed at its level; after this change your short call will be {strike}. Check this level.",
                        {"level": Points, "strike": Points}),
    ExplanationTemplate("paper_exit_confirm_no_call", "values_seen",
                        "Exit above {level} stays armed at its level; after this change you will hold no short call. Check this level.",
                        {"level": Points}),
    ExplanationTemplate("paper_exit_confirm_put", "values_seen",
                        "Exit below {level} stays armed at its level; after this change your short put will be {strike}. Check this level.",
                        {"level": Points, "strike": Points}),
    ExplanationTemplate("paper_exit_confirm_no_put", "values_seen",
                        "Exit below {level} stays armed at its level; after this change you will hold no short put. Check this level.",
                        {"level": Points}),
    ExplanationTemplate("paper_leg_stop_removed_on_move", "values_seen",
                        "The stop on {contract} will be removed; set a new one after the move.", {"contract": Explained}),
    # ADR-257: a leg stop on a sold option and its wing (pending owner read)
    ExplanationTemplate("paper_stop_wing_box", "values_seen", "also close its wing ({wing})", {"wing": Explained}),
    ExplanationTemplate("paper_stop_closes_wing", "values_seen", "Closes {leg} and its wing {wing}.",
                        {"leg": Explained, "wing": Explained}),
    ExplanationTemplate("paper_stop_closes_leg_only", "values_seen", "Closes {leg} only.", {"leg": Explained}),
    ExplanationTemplate("paper_stop_closes_wing_gone", "values_seen",
                        "Closes {leg} only: it has no open wing now.", {"leg": Explained}),
    ExplanationTemplate("paper_stop_closes_wing_kept", "values_seen",
                        "Closes {leg} only: its hedge is kept for another sold leg.", {"leg": Explained}),
    ExplanationTemplate("paper_stop_wing_kept", "what_triggered",
                        "Its hedge was kept because another sold leg needs it.", {}),
    ExplanationTemplate("paper_stop_wing_kept_with_line", "what_triggered",
                        "{line} Its hedge was kept because another sold leg needs it.", {"line": Explained}),
    ExplanationTemplate("paper_stop_wing_gone", "what_triggered",
                        "Its wing was no longer open, so only the sold leg was closed.", {}),
    ExplanationTemplate("paper_stop_wing_gone_with_line", "what_triggered",
                        "{line} Its wing was no longer open, so only the sold leg was closed.", {"line": Explained}),
    ExplanationTemplate("paper_exit_set_before_unchecked", "values_seen",
                        "This exit could not be checked against your current legs. Check this level.", {}),
    # ADR-330 (19)(b): the one label every alert title carries: the name with the trade's number and, when the trade has
    # exactly one expiry, that expiry: Short Iron Condor (#172, 1 Dec)
    ExplanationTemplate("alert_title_unnamed", "values_seen", "Strategy {id}", {"id": Recorded}),
    # ADR-330 (3b), (6): the message of a fired Stops-panel exit (History only); the line is the ADR-330 (6) max-loss line
    ExplanationTemplate("stop_fired_note", "what_triggered", "{body}", {"body": Explained}),
    ExplanationTemplate("stop_fired_note_with_line", "what_triggered", "{body} {line}",
                        {"body": Explained, "line": Explained}),
    # ADR-330 (44): a paper exit that could not run because a contract has no live price; it stays set
    ExplanationTemplate("exit_not_run_no_price", "what_triggered",
                        "Your exit at {level} could not run: {contract} has no live price. It is still set.",
                        {"level": IndexLevel, "contract": Explained}),
    # ADR-342 (proposed; #777), pending owner read: the contract's price never comes back; and the name of a contract
    # that has no stored row
    ExplanationTemplate("exit_not_run_not_listed", "what_triggered",
                        "Your exit at {level} cannot run: {contract} is no longer listed for trading, so it has no "
                        "price. It is still set and will not run while the contract is not listed; you can cancel "
                        "it.",
                        {"level": IndexLevel, "contract": Explained}),
    ExplanationTemplate("paper_contract_of_this_trade", "values_seen", "a contract of this trade", {}),
    # ADR-362 (proposed), pending owner read: an index exit past an expired leg that waits for its settlement price
    ExplanationTemplate("expired_leg_waiting", "values_seen",
                        "{legs} has expired: settlement price not available. It stays open here until the official "
                        "index close is read.", {"legs": Explained}),
    ExplanationTemplate("expired_legs_waiting", "values_seen",
                        "{legs} have expired: settlement price not available. They stay open here until the official "
                        "index close is read.", {"legs": Explained}),
    ExplanationTemplate("expired_leg_was_cover", "values_seen",
                        "{waiting} An expired leg was cover for {sold}, which you sold; this exit closed that sold leg "
                        "too.", {"waiting": Explained, "sold": Explained}),
    ExplanationTemplate("expired_leg_was_cover_many", "values_seen",
                        "{waiting} An expired leg was cover for {sold}, which you sold; this exit closed those sold "
                        "legs too.", {"waiting": Explained, "sold": Explained}),
    ExplanationTemplate("expired_leg_was_cover_real", "values_seen",
                        "{waiting} An expired leg was cover for {sold}, which you sold; that sold leg now has units "
                        "with no cover and is among the legs of this exit.",
                        {"waiting": Explained, "sold": Explained}),
    ExplanationTemplate("expired_leg_was_cover_many_real", "values_seen",
                        "{waiting} An expired leg was cover for {sold}, which you sold; those sold legs now have units "
                        "with no cover and are among the legs of this exit.",
                        {"waiting": Explained, "sold": Explained}),
    ExplanationTemplate("exit_ran_on_live_legs", "values_seen",
                        "Only the legs still trading were exited. {waiting}", {"waiting": Explained}),
    ExplanationTemplate("exit_reached_on_live_legs", "values_seen",
                        "This exit covers only the legs still trading. {waiting}", {"waiting": Explained}),
    ExplanationTemplate("exit_not_run_expired", "what_triggered",
                        "Your exit at {level} did not run: nothing it covers is still trading. {waiting} You can "
                        "cancel the exit.", {"level": IndexLevel, "waiting": Explained}),
    ExplanationTemplate("paper_settle_reason_typed", "values_seen",
                        "Expired worthless: recorded at 0.00 by you"),
    ExplanationTemplate("paper_alert_title", "what_triggered", "Paper strategy — {name}", {"name": Explained}),
    ExplanationTemplate("paper_alert_leg", "values_seen", "{contract} at {price}",
                        {"contract": Explained, "price": Explained}),
    ExplanationTemplate("paper_alert_legs", "values_seen", "{rest}, {leg}", {"rest": Explained, "leg": Explained}),
    ExplanationTemplate("paper_alert_body", "what_triggered",
                        "{what}; exited {count} legs at {prices}. A paper exit only: no order "
                        "was sent to Zerodha.",
                        {"what": Explained, "count": Recorded, "prices": Explained}),
    # #614: exactly one exited leg is never "1 legs"; a leg stop's reason already names the contract
    ExplanationTemplate("paper_alert_body_one", "what_triggered",
                        "{what}; exited at {price}. A paper exit only: no order was sent to Zerodha.",
                        {"what": Explained, "price": Explained}),
    ExplanationTemplate("paper_alert_body_one_named", "what_triggered",
                        "{what}; exited {leg}. A paper exit only: no order was sent to Zerodha.",
                        {"what": Explained, "leg": Explained}),
    # Lane R1 (28 Nov 2026; ADR-330 (73)), pending owner read: a REAL position's reached stop. A record is stored;
    # nothing is exited or sent to Zerodha. Same three shapes as the paper bodies above.
    ExplanationTemplate("real_alert_body_one", "what_triggered",
                        "{what}; price then {price}, nothing exited. Not sent to Zerodha. Place it in Kite.",
                        {"what": Explained, "price": Explained}),
    ExplanationTemplate("real_alert_body_one_named", "what_triggered",
                        "{what}; {leg}, nothing exited. Not sent to Zerodha. Place it in Kite.",
                        {"what": Explained, "leg": Explained}),
    ExplanationTemplate("real_alert_body", "what_triggered",
                        "{what}; {count} legs, {prices}, nothing exited. Not sent to Zerodha. Place it in Kite.",
                        {"what": Explained, "count": Recorded, "prices": Explained}),
    ExplanationTemplate("stop_fired_note_real", "what_triggered",
                        "{body}",
                        {"body": Explained}),
    ExplanationTemplate("stop_fired_note_real_with_line", "what_triggered",  # ADR-362 (proposed), pending owner read
                        "{body} {line} For a typed-in position you keep, the stop is set again once the price comes back across its level.",
                        {"body": Explained, "line": Explained}),
    # the one line a stored record carries (the field contract's record.text), by action
    ExplanationTemplate("real_record_exit", "values_seen",
                        "Exit stored {time} at {price}. Not sent to Zerodha. Place it in Kite.",
                        {"time": HourMinute, "price": Explained}),
    # ADR-362 (proposed), pending owner read: a typed-in position's expired leg recorded at 0.00
    ExplanationTemplate("real_record_expired_zero", "values_seen",
                        "Recorded at 0.00 in the app only. The contract has expired: nothing to place in Kite."),
    ExplanationTemplate("real_record_add", "values_seen",
                        "Add stored {time} at {price}. Not sent to Zerodha. Place it in Kite.",
                        {"time": HourMinute, "price": Explained}),
    ExplanationTemplate("real_record_open", "values_seen",
                        "Open stored {time} at {price}. Not sent to Zerodha. Place it in Kite.",
                        {"time": HourMinute, "price": Explained}),
    ExplanationTemplate("real_record_stop", "values_seen",
                        "Stop stored {time} at {price}. When it is reached you get an alert. Nothing is sent to "
                        "Zerodha. Place the exit in Kite.", {"time": HourMinute, "price": Explained}),
    ExplanationTemplate("real_record_stop_fired", "values_seen",
                        "Stop reached {time} at {price}. Nothing was exited. Not sent to Zerodha. Place it in Kite.",
                        {"time": HourMinute, "price": Explained}),
    # the Exit dialog's sentence for a real position, and what follows the press
    ExplanationTemplate("real_exit_dialog", "rule",
                        "This stores your exit in the app as a record and a reminder. It does not place an order and "
                        "does not change your Zerodha position. Place it in Kite."),
    ExplanationTemplate("real_exit_stored", "rule",
                        "Exit stored. Not sent to Zerodha. Place it in Kite. This position stays open here until "
                        "Zerodha shows it closed."),
    ExplanationTemplate("real_stop_stored", "rule",
                        "Stop stored for this real position. When it is reached you get an alert. Nothing is sent to "
                        "Zerodha. Place the exit in Kite."),
    ExplanationTemplate("real_add_stored", "rule", "Add stored. Not sent to Zerodha. Place it in Kite."),
    ExplanationTemplate("summary_breakeven_level", "values_seen", "{level}", {"level": WholePoints}),
    ExplanationTemplate("summary_breakeven_percent", "values_seen", "{level} ({percent}%)",
                        {"level": WholePoints, "percent": SignedPercent}),
    ExplanationTemplate("cell_dash", "values_seen", "\u2014"),
    # GC-UI step 4 (REQ-083 AC-4, REQ-137 AC-1/AC-3): the SD table and bands, and the payoff table's limits
    ExplanationTemplate("sd_move", "values_seen", "{points} ({percent}%)", {"points": Amount, "percent": Amount}),
    ExplanationTemplate("sd_label", "values_seen", "{n}SD", {"n": Recorded}),
    ExplanationTemplate("sd_no_iv", "values_seen",
                        "The standard deviation needs the at-the-money implied volatility, which is not available."),
    ExplanationTemplate("sd_no_spot", "values_seen",
                        "The standard deviation needs a live index price, which is not available."),
    ExplanationTemplate("payoff_table_too_many_rows", "values_seen",
                        "This range has too many rows at a {step}-point interval. Pick a wider interval.",
                        {"step": Amount}),
    # GC-UI D-B16 / D-B17 (REQ-083 AC-5, AC-6): the payoff chart's OI bars; the AC-6 line always opens with the
    # requirement's own words, then the reason. Today's OI change (D-B18) is Later: no template for it.
    ExplanationTemplate("outcome_oi_count", "values_seen", "{count}", {"count": OiCount}),
    ExplanationTemplate("outcome_oi_read_at", "values_seen", "Open interest (OI) data at {time} IST",
                        {"time": HourMinute}),
    ExplanationTemplate("outcome_oi_nearest_expiry", "values_seen",
                        "OI is shown for the nearest expiry, {expiry}.", {"expiry": ExpiryDate}),
    ExplanationTemplate("outcome_oi_not_connected", "values_seen",
                        "OI not available for this expiry: live data is not connected."),
    ExplanationTemplate("outcome_oi_not_streaming", "values_seen",
                        "OI not available for this expiry: its strikes are not streaming."),
    ExplanationTemplate("outcome_oi_stale", "values_seen",
                        "OI not available for this expiry: live market data is stale."),
    ExplanationTemplate("outcome_oi_no_strikes", "values_seen",
                        "OI not available for this expiry: no listed strike is inside the chart's range."),
    ExplanationTemplate("cell_rupees", "values_seen", "{amount}", {"amount": Rupees}),
    ExplanationTemplate("cell_rupees_cr", "values_seen", "{amount} credit", {"amount": Rupees}),
    ExplanationTemplate("cell_rupees_dr", "values_seen", "{amount} debit", {"amount": Rupees}),
    ExplanationTemplate("cell_points", "values_seen", "{value}", {"value": Points}),
    ExplanationTemplate("cell_percent", "values_seen", "{value}%", {"value": Amount}),
    ExplanationTemplate("cell_percent_signed", "values_seen", "{value}%", {"value": SignedAmount}),
    ExplanationTemplate("cell_number", "values_seen", "{value}", {"value": Amount}),
    ExplanationTemplate("cell_text", "values_seen", "{value}", {"value": CellText}),
    # N-28 (ADR-330 (27), owner 2026-11-26): a closed leg's exit over several exit orders; count is a whole number
    ExplanationTemplate("closed_exit_average", "values_seen", "{value} (avg of {count})",
                        {"value": Amount, "count": Days}),
    ExplanationTemplate("cell_health", "values_seen", "{health}", {"health": HealthLabel}),
    # GC-UI step 5 (REQ-091 AC-2..AC-5, ADR-203, F-64): the Strategy Chart's source, future label, notes and reasons
    ExplanationTemplate("price_history_source", "values_seen", "Zerodha's historical 1-minute candles"),
    ExplanationTemplate("price_history_future_label", "values_seen", "{underlying} {expiry} FUT",
                        {"underlying": UnderlyingName, "expiry": DayMonth}),
    ExplanationTemplate("price_history_leg_listed_from", "values_seen", "{leg} listed from {date}; showing {days} days",
                        {"leg": LegRef, "date": ExpiryDate, "days": Days}),
    ExplanationTemplate("price_history_leg_ended_on", "values_seen",
                        "{leg} has no prices after {date}; the chart ends there", {"leg": LegRef, "date": ExpiryDate}),
    ExplanationTemplate("price_history_leg_not_listed", "values_seen", "{leg} has no prices in this window.",
                        {"leg": LegRef}),
    ExplanationTemplate("price_history_no_future_candles", "values_seen",
                        "The index future has no prices in this window."),
    ExplanationTemplate("price_history_all_gaps", "values_seen",
                        "No minute in this window has a price for every leg."),
    ExplanationTemplate("price_history_no_session", "values_seen", "Connect Zerodha to see the strategy chart."),
    ExplanationTemplate("price_history_kite_refused", "values_seen",
                        "Zerodha did not return the price history. Try again later."),
    ExplanationTemplate("price_history_future_not_in_catalogue", "values_seen",
                        "No index future is listed in the stored instrument list."),
    # GC-UI step 9 F4: a saved leg's quantity is not a whole number of lots at today's lot size (lot size changed)
    ExplanationTemplate("price_history_quantity_not_whole_lots", "values_seen",
                        "{leg}: the saved quantity is not a whole number of lots at today's lot size.",
                        {"leg": LegRef}),
    # D-51 (ADR-330 (43), REQ-091 AC-8): every leg of the strategy is closed, so there is nothing to chart
    ExplanationTemplate("price_history_no_open_legs", "values_seen",
                        "This strategy has no open legs, so there is no strategy chart."),
    # W-102: the Execute reply's cost when no charge rate set could be read (charges null, never a default)
    ExplanationTemplate("execute_cost_charges_not_included", "values_seen",
                        "Charges and taxes are not included: the charge rates could not be read."),
    # GC-TP R-20 / R-15 (ADR-210, owner-approved 2026-10-29): why a paper or what-if figure is a dash; one per reason code
    # GC-ICFIX u103 round 2 (ADR-276 (4), ADR-294 (2)): a real-book strategy: no charges paid on broker orders are read
    ExplanationTemplate("paper_reason_charges_not_read", "values_seen",
                        "Charges paid on broker orders are not read by this app, so the result after charges "
                        "is not shown."),
    ExplanationTemplate("paper_reason_not_priced", "values_seen",
                        "Charges not shown: an order's value could not be worked out."),
    ExplanationTemplate("paper_reason_model_refused", "values_seen",
                        "Decay not shown: the pricing model could not value a leg."),
    ExplanationTemplate("current_legs_unreadable", "values_seen", "The current legs could not be read. The legs shown are as saved."),
    ExplanationTemplate("market_closed_settles", "values_seen",
                        "Market closed. Open legs that expire today settle at {time}.", {"time": ClockHm}),
    ExplanationTemplate("stop_past_last_close", "values_seen",
                        "The last close is already past this level, so this exit may close the trade at the open."),
    ExplanationTemplate("stop_past_last_close_real", "values_seen",
                        "The last close is already past this level, so this stop may be reached at the open."),
    # ADR-343 (proposed; #840), pending owner read: a leg stop saved on the profit side of its leg
    ExplanationTemplate("stop_profit_side_sold", "values_seen",
                        "This stop is on the profit side of a sold leg: it exits the leg when the price falls to "
                        "{level}. It does not limit a loss.", {"level": IndexLevel}),
    ExplanationTemplate("stop_profit_side_sold_real", "values_seen",
                        "This stop is on the profit side of a sold leg: it is reached when the price falls to "
                        "{level}. It does not limit a loss.", {"level": IndexLevel}),
    ExplanationTemplate("stop_profit_side_bought", "values_seen",
                        "This stop is on the profit side of a bought leg: it exits the leg when the price rises to "
                        "{level}. It does not limit a loss.", {"level": IndexLevel}),
    ExplanationTemplate("stop_profit_side_bought_real", "values_seen",
                        "This stop is on the profit side of a bought leg: it is reached when the price rises to "
                        "{level}. It does not limit a loss.", {"level": IndexLevel}),
    ExplanationTemplate("expired_awaiting_settlement", "values_seen",
                        "Expired contracts are awaiting settlement. These legs stay open until a settlement price is "
                        "read."),
    ExplanationTemplate("paper_reason_contract_retired", "values_seen",
                        "This contract has expired and is no longer traded."),
    ExplanationTemplate("paper_reason_contract_delisted", "values_seen", "The exchange has removed this contract."),
    ExplanationTemplate("paper_reason_token_reassigned", "values_seen",
                        "The exchange now uses this contract's code for a different contract, so its price is not "
                        "shown."),
    ExplanationTemplate("paper_reason_contract_missing", "values_seen",
                        "This contract is not in today's contract list, so its price is not shown."),
    ExplanationTemplate("paper_reason_whatif_stale", "values_seen",
                        "Stale: this target figure uses prices older than expected and may be out of date."),
    # words that were already in the product (moved from the browser, unchanged): the paused book and the extremes
    ExplanationTemplate("paper_reason_prices_not_live", "values_seen", "Paper P&L paused - prices not live"),
    ExplanationTemplate("held_reason_prices_not_live", "values_seen", "P&L paused - prices not live"),
    # ADR-311: an open leg with no live price - its cell, and the line naming it (an expired contract is called expired)
    ExplanationTemplate("leg_no_price", "values_seen", "no price"),
    ExplanationTemplate("unpriced_leg", "values_seen", "{contract}", {"contract": Explained}),
    ExplanationTemplate("unpriced_leg_expired", "values_seen", "{contract} (expired)", {"contract": Explained}),
    ExplanationTemplate("unpriced_legs", "values_seen", "No price for: {legs}.", {"legs": Explained}),
    ExplanationTemplate("unpriced_legs_expired", "values_seen", "Expired contracts have no price: {legs}.",
                        {"legs": Explained}),
    # D-40 (ADR-324): the practice page's header totals leave out a strategy whose open contract has expired
    # D-68 (ADR-320 point 6; pending owner read): the header's Today total when no real trade was opened or closed today
    ExplanationTemplate("paper_today_none", "values_seen", "No trades opened or closed today."),
    ExplanationTemplate("paper_totals_left_out_one", "values_seen", "1 strategy left out: its contract has expired."),
    ExplanationTemplate("paper_totals_left_out_many", "values_seen",
                        "{count} strategies left out: their contracts have expired.", {"count": Count}),
    # P11 (ADR-330 (10), owner Q11): the Paper totals keep closed trades and say how many
    ExplanationTemplate("paper_totals_closed_one", "values_seen",
                        "Includes 1 closed strategy."),
    ExplanationTemplate("paper_totals_closed_many", "values_seen",
                        "Includes {count} closed strategies.",
                        {"count": Count}),
    # AC-R06 / N-46 (ADR-324 (1) to (3), wording new, pending owner read): a strategy with no live price is left out of the
    # header figures and counted, as an expired one is; the line names the reason(s) of the strategies left out
    ExplanationTemplate("paper_totals_left_out_unpriced_one", "values_seen",
                        "1 strategy left out: its price is not live."),
    ExplanationTemplate("paper_totals_left_out_unpriced_many", "values_seen",
                        "{count} strategies left out: their prices are not live.", {"count": Count}),
    ExplanationTemplate("paper_totals_left_out_mixed", "values_seen",
                        "{count} strategies left out: their contracts have expired or their prices are not live.",
                        {"count": Count}),
    ExplanationTemplate("paper_reason_multi_expiry", "values_seen",
                        "Profit left and Loss left are not worked out: the open contracts have different expiries."),
    ExplanationTemplate("paper_extremes_prices_not_live", "values_seen",
                        "Profit left and Loss left are not worked out: prices are not live."),
    # REQ-156 (ADR-214 (2a)): the approach compare's cell texts and the reason beside every "-"
    ExplanationTemplate("adjust_cmp_rupees", "values_seen", "{amount}", {"amount": Rupees}),
    ExplanationTemplate("adjust_cmp_value", "values_seen", "{value}", {"value": Recorded}),
    ExplanationTemplate("adjust_cmp_percent", "values_seen", "{value}%", {"value": Recorded}),
    ExplanationTemplate("adjust_cmp_unlimited", "values_seen", "Unlimited"),
    ExplanationTemplate("adjust_cmp_dash", "values_seen", "-"),
    ExplanationTemplate("adjust_cmp_breakevens", "values_seen", "{levels} (profit range {width} points)",
                        {"levels": Recorded, "width": Points}),
    ExplanationTemplate("adjust_cmp_breakeven_below", "values_seen", "Profit below {level}, no lower end",
                        {"level": IndexLevel}),
    ExplanationTemplate("adjust_cmp_breakeven_above", "values_seen", "Profit above {level}, no upper end",
                        {"level": IndexLevel}),
    ExplanationTemplate("adjust_cmp_no_breakeven_loss", "values_seen", "No breakeven: a loss at every level"),
    ExplanationTemplate("adjust_cmp_no_breakeven_profit", "values_seen", "No breakeven: a profit at every level"),
    ExplanationTemplate("adjust_cmp_adjustments", "values_seen", "{used} used; no plan maximum set",
                        {"used": Recorded}),
    ExplanationTemplate("adjust_cmp_adjustments_of", "values_seen", "{used} of {max}",
                        {"used": Recorded, "max": Recorded}),
    # ADR-318 (2): a trading row at or over the plan maximum shows its true count and says so; (3): Exit all shows none
    ExplanationTemplate("adjust_cmp_adjustments_over", "values_seen",
                        "{used} of {max}; this would be adjustment {used}, over your plan maximum of {max}",
                        {"used": Recorded, "max": Recorded}),
    ExplanationTemplate("adjust_cmp_adjustments_exit", "values_seen", "Not an adjustment: closes every open leg"),
    ExplanationTemplate("adjust_cmp_fresh", "values_seen", "Max profit {profit}, max loss {loss}",
                        {"profit": Explained, "loss": Explained}),
    ExplanationTemplate("adjust_cmp_no_price", "values_seen", "Not available: {leg} has no current price.",
                        {"leg": Recorded}),
    # C12 (REQ-148, GC-ICGUIDE g14): legs on two expiries are valued at the nearer expiry close (an estimate)
    ExplanationTemplate("adjust_cmp_rupees_estimated", "values_seen", "{amount} (estimated at the nearer expiry)",
                        {"amount": Rupees}),
    ExplanationTemplate("adjust_cmp_near_no_iv", "values_seen",
                        "Not available: {leg} has no implied volatility to value it at the nearer expiry.",
                        {"leg": LegRef}),
    ExplanationTemplate("adjust_cmp_curve_estimated", "values_seen", "estimated at the nearer expiry"),
    # ADR-307 (2): beside every nearer-expiry estimate curve; the flat ends are not the most that can be lost
    ExplanationTemplate("adjust_cmp_curve_estimate_note", "values_seen",
                        "This curve is an estimate at the nearer expiry only. The later leg stays open after that date, "
                        "so the loss shown is not a limit, and the maximum loss cannot be estimated."),
    ExplanationTemplate("adjust_cmp_near_no_rate", "values_seen",
                        "Not available: no interest rate was read to value the later expiry's legs."),
    ExplanationTemplate("adjust_cmp_no_bid_ask", "values_seen", "Not available: {leg} has no bid or no ask.",
                        {"leg": Recorded}),
    ExplanationTemplate("adjust_cmp_no_greeks", "values_seen", "Not available: no Greeks for {leg}.",
                        {"leg": Recorded}),
    ExplanationTemplate("adjust_cmp_no_new_leg", "values_seen", "Not available: this approach opens no new leg."),
    ExplanationTemplate("adjust_cmp_nothing_open", "values_seen", "Not available: no leg stays open."),
    # ADR-215: the Greeks-after rows of an approach that leaves no open leg (exit); shown, and it cannot lead them
    ExplanationTemplate("adjust_cmp_no_position_left", "values_seen", "No position left after exit"),
    # D-21 (ADR-320 (3)): the "What changes" block, before against after, no verdict word. Labels of the eight measures
    ExplanationTemplate("adjust_wc_title", "values_seen", "What changes"),
    ExplanationTemplate("adjust_wc_row_profit_range", "values_seen", "Profit range"),
    ExplanationTemplate("adjust_wc_row_breakeven_distance", "values_seen", "Distance from the index to each breakeven"),
    ExplanationTemplate("adjust_wc_row_pop", "values_seen", "Probability of profit"),
    ExplanationTemplate("adjust_wc_row_max_profit", "values_seen", "Max profit"),
    ExplanationTemplate("adjust_wc_row_max_loss", "values_seen", "Max loss"),
    ExplanationTemplate("adjust_wc_row_credit", "values_seen", "Credit or debit of this adjustment"),
    ExplanationTemplate("adjust_wc_row_margin", "values_seen", "Margin"),
    ExplanationTemplate("adjust_wc_row_net_delta", "values_seen", "Net delta (Rs per index point, whole position)"),
    ExplanationTemplate("adjust_wc_dir_up", "values_seen", "up"),
    ExplanationTemplate("adjust_wc_dir_down", "values_seen", "down"),
    ExplanationTemplate("adjust_wc_dir_same", "values_seen", "unchanged"),
    ExplanationTemplate("adjust_wc_dir_na", "values_seen", "not available"),
    ExplanationTemplate("adjust_wc_not_available", "values_seen", "Not available"),
    ExplanationTemplate("adjust_wc_credit", "values_seen", "Credit {amount}", {"amount": Rupees}),
    ExplanationTemplate("adjust_wc_debit", "values_seen", "Debit {amount}", {"amount": Rupees}),
    ExplanationTemplate("adjust_wc_no_trade", "values_seen", "No trade"),
    ExplanationTemplate("adjust_wc_below", "values_seen", "{level} is {distance} points below the index",
                        {"level": IndexLevel, "distance": Points}),
    ExplanationTemplate("adjust_wc_above", "values_seen", "{level} is {distance} points above the index",
                        {"level": IndexLevel, "distance": Points}),
    ExplanationTemplate("adjust_wc_at", "values_seen", "{level} is at the index", {"level": IndexLevel}),
    ExplanationTemplate("adjust_wc_join", "values_seen", "{first}; {second}", {"first": Explained, "second": Explained}),
    ExplanationTemplate("adjust_wc_no_breakeven", "values_seen",
                        "Not available: there is no breakeven, so there is no distance to measure."),
    ExplanationTemplate("adjust_wc_unknown", "values_seen", "Not available: no figure was worked out for this approach."),
    ExplanationTemplate("adjust_wc_reason_before", "values_seen", "Before: {reason}", {"reason": Explained}),
    ExplanationTemplate("adjust_wc_reason_after", "values_seen", "After: {reason}", {"reason": Explained}),
    ExplanationTemplate("adjust_wc_reason_both", "values_seen", "Before and after: {reason}", {"reason": Explained}),
    # D-21 (ADR-320 (3)): the one plain reason line where a number moves against the action's name; facts, no verdict
    ExplanationTemplate("adjust_wc_reason_side", "values_seen",
                        "This removes credit from the {closed} side, so the {remaining} spread becomes the largest loss.",
                        {"closed": Recorded, "remaining": Recorded}),
    # D-61 (ADR-320 point 5; pending owner read): the buy-back of the untested short leaves a long option with no short
    ExplanationTemplate("adjust_lone_long", "values_seen",
                        "This trade now has a long {kind} with no short against it; its result now depends on direction.",
                        {"kind": Recorded}),
    ExplanationTemplate("adjust_wc_lines", "values_seen", "{first} {second}", {"first": Explained, "second": Explained}),
    ExplanationTemplate("adjust_wc_reason_credit", "values_seen",
                        "This removes credit that was held against the loss, so the maximum loss is higher than before."),
    ExplanationTemplate("adjust_wc_reason_exit", "values_seen",
                        "Closing now books today's prices as final, so the loss it locks in is higher than the "
                        "maximum loss of the position held to expiry."),
    ExplanationTemplate("adjust_cmp_low_oi", "values_seen",
                        "{value}% (Zerodha may refuse fresh orders in {legs} if its open interest is too low; this app could not check that)",
                        {"value": Recorded, "legs": LegRefs}),
    # GC-MU A1 (ADR-230 (1)): flags beside a strike that breaks a saved liquidity limit, or whose open interest is unknown
    ExplanationTemplate("adjust_flag_below_liquidity", "values_seen", "Below your liquidity limit"),
    ExplanationTemplate("adjust_flag_oi_unknown", "values_seen", "OI not known"),
    # #624 item 1: the playbook's limits could not be read, so none was applied (said in the reply, never a silent skip)
    ExplanationTemplate("adjust_limits_not_applied", "values_seen", "limits not applied: playbook unreadable"),
    # ADR-297 (D4): at the plan's adjustment maximum the offer screen says so, and each withheld approach carries the reason
    ExplanationTemplate("adjust_limit_reached", "values_seen", "Adjustment limit reached ({used} of {max})",
                        {"used": Recorded, "max": Recorded}),
    ExplanationTemplate("adjust_limit_reason", "values_seen", "plan maximum of {max} reached", {"max": Recorded}),
    # ADR-272 / issues 79, 87, 77: how old the prices behind a Compare reply are (a stale reply names its age and is not ranked)
    ExplanationTemplate("adjust_prices_stale", "values_seen",
                        "Prices are {minutes} min old (last update {time} IST): figures below are not live.",
                        {"minutes": Recorded, "time": HourMinute}),
    ExplanationTemplate("adjust_prices_not_live_recent", "values_seen",
                        "Prices are not live (last update {time} IST): figures below are not live.",
                        {"time": HourMinute}),
    ExplanationTemplate("adjust_prices_unknown_age", "values_seen",
                        "Prices are not live (no recent update): figures below are not live."),
    ExplanationTemplate("adjust_prices_as_of", "values_seen", "as of {time}", {"time": HourMinute}),
    ExplanationTemplate("adjust_prices_from", "values_seen", "prices from {time}", {"time": ClockHms}),
    # D-25 (ADR-294 (4)): Take profit's basis, both figures named
    ExplanationTemplate("adjust_take_profit_basis", "values_seen",
                        "Whole trade closed at the planned prices: {before} before charges (the figure the profit test "
                        "used), {after} after charges.", {"before": Rupees, "after": Rupees}),
    ExplanationTemplate("adjust_prepare_wait_fresh", "values_seen", "Wait for fresh prices"),
    ExplanationTemplate("adjust_checks_paused_prices", "values_seen",
                        "Adjustment checks are paused: prices are not live (since {time}).", {"time": HourMinute}),
    ExplanationTemplate("adjust_checks_paused_prices_unknown", "values_seen",
                        "Adjustment checks are paused: prices are not live."),
    ExplanationTemplate("adjust_cmp_flagged", "values_seen", "{value}% ({flag}: {legs})",
                        {"value": Recorded, "flag": Explained, "legs": LegRefs}),
    ExplanationTemplate("adjust_cmp_flagged_both", "values_seen", "{value}% ({flag}: {legs}; {flag2}: {legs2})",
                        {"value": Recorded, "flag": Explained, "legs": LegRefs, "flag2": Explained,
                         "legs2": LegRefs}),
    # GC-MU A2 (ADR-230 (3)): the reasons beside the two new cost rows, and the cost breakdown's line names
    ExplanationTemplate("adjust_cmp_no_premium_left", "values_seen", "Not available: no premium is left to earn."),
    # GC-IC1 step 10 round 4 (REQ-159 AC-6): the playbook's cost warning level, applied to the cost % row (numbers only)
    ExplanationTemplate("adjust_cmp_cost_warning", "values_seen",
                        "Cost is {value}% of the premium left; your playbook warns above {limit}%.",
                        {"value": Recorded, "limit": Recorded}),
    ExplanationTemplate("adjust_cmp_cost_warning_off", "values_seen",
                        "Cost warning not applied: the playbook's warning level is not set or cannot be read."),
    ExplanationTemplate("adjust_cmp_max_profit_unlimited", "values_seen",
                        "Not available: max profit is unlimited before or after."),
    ExplanationTemplate("adjust_cmp_before_max_profit_unknown", "values_seen",
                        "Not available: the max profit of the current legs is not worked out."),
    *(ExplanationTemplate(f"adjust_cmp_charge_{key}", "values_seen", text)
      for key, text in ADJUSTMENT_CHARGE_LABEL_TEXT.items()),
    ExplanationTemplate("adjust_cmp_adjustments_unknown", "values_seen",
                        "Not available: the paper book does not record adjustments yet."),
    ExplanationTemplate("adjust_cmp_margin_before_unknown", "values_seen",
                        "Not available: the margin of the current legs is not available."),
    # GC-TP fix1 (ADR-211 (5)): the breakeven dash of a card on legs with different expiries; "Exited" moved unchanged
    # from the browser (EXITED_TEXT), the reason beside every figure of a fully exited strategy
    ExplanationTemplate("paper_breakeven_multi_expiry", "values_seen",
                        "Breakeven is exact only for a single-expiry strategy"),
    ExplanationTemplate("paper_reason_exited", "values_seen", "Exited"),
    ExplanationTemplate("paper_extremes_unknown", "values_seen", "Profit left and Loss left could not be calculated."),
    # GC-ADJ2 step 1A (REQ-158 AC-4): deleting the active playbook says the system one is active again
    ExplanationTemplate("playbook_system_active_again", "values_seen", "{type}: the system playbook is active again",
                        {"type": PlaybookTypeName}),
    # GC-ICFIX issue 7 (REQ-158 AC-6): "Customise triggers" from a trade edits that trade's own rules only
    ExplanationTemplate("plan_rules_name", "values_seen",
                        "Rules for this trade only ({type}). Your other trades and your playbooks are not changed.",
                        {"type": PlaybookTypeName}),
    # GC-ADJ2 step 3 (REQ-160 AC-3, AC-4): the playbook Test step's two fixed sentences
    ExplanationTemplate("playbook_test_no_strategy", "values_seen", "No current {type} strategy to test against",
                        {"type": PlaybookTypeName}),
    ExplanationTemplate("playbook_test_past_out_of_v1", "values_seen",
                        "Testing against past expiries is not in this version: it needs licensed historical option "
                        "data."),
    ExplanationTemplate("catalogue_template_name", "values_seen", "{text}", {"text": TemplateText}),
    ExplanationTemplate("catalogue_template_description", "values_seen", "{text}", {"text": TemplateText}),
    *(ExplanationTemplate(f"plan_sheet_{key}", "values_seen", text)  # REQ-161: the plan sheet's fixed words
      for key, text in PLAN_SHEET_LABEL_TEXT.items()),
    *(ExplanationTemplate(f"table_reason_{key}", "values_seen", text) for key, text in TABLE_REASON_TEXT.items()),
    *(ExplanationTemplate(approach_name_id(key), "values_seen", text)  # REQ-155: each approach's shown name
      for key, text in ADJUSTMENT_APPROACH_LABEL_TEXT.items()),
    *(ExplanationTemplate(approach_name_id(key), "values_seen", PLAYBOOK_APPROACH_LABEL_TEXT[key])  # ADR-238
      for key in (*EXIT_REDUCE_BUILT, *ROLL_BUILT, *RETIRED_APPROACHES)),
    *(ExplanationTemplate(approach_about_id(key), "values_seen", text)  # REQ-046 AC-3: each approach's one-line text
      for key, text in ADJUSTMENT_APPROACH_ABOUT_TEXT.items()),
    *(ExplanationTemplate(f"playbook_approach_{key.lower().replace('-', '_')}", "values_seen", text)
      for key, text in PLAYBOOK_APPROACH_LABEL_TEXT.items()),  # GC-ADJ2 step 3: the editor's labels
    *(ExplanationTemplate(f"playbook_day_kind_{key}", "values_seen", text) for key, text in PLAYBOOK_DAY_RULE_KIND_TEXT.items()),
    *(ExplanationTemplate(f"playbook_day_action_{key}", "values_seen", text)
      for key, text in PLAYBOOK_DAY_RULE_ACTION_TEXT.items()),
    *(ExplanationTemplate(f"playbook_summary_{key}", "values_seen", text) for key, text in PLAYBOOK_SUMMARY_TEXT.items()),
    *(ExplanationTemplate(f"playbook_guard_{key}", "values_seen", text) for key, text in PLAYBOOK_GUARD_LABEL_TEXT.items()),
    *(ExplanationTemplate(f"adjust_cmp_row_{key}", "values_seen", text)  # REQ-156: each criterion row's name
      for key, text in ADJUSTMENT_CRITERION_LABEL_TEXT.items()),
    *(ExplanationTemplate(f"adjust_cmp_lead_{key}", "values_seen", text)  # REQ-156 AC-3: each row's leader words
      for key, text in ADJUSTMENT_LEADER_LABEL_TEXT.items()),
    # GC-ADJ2 step 6 (REQ-163 AC-1, AC-3, AC-2): the adjustment history's fixed words
    ExplanationTemplate("adjust_history_paper_fill", "values_seen", "Paper - not sent to Zerodha"),
    ExplanationTemplate("adjust_history_held_fill", "values_seen", "Not sent to Zerodha"),
    ExplanationTemplate("adjust_history_own_change", "values_seen", "Your own change"),
    ExplanationTemplate("adjust_history_why_unreadable", "values_seen",
                        "From an adjustment opportunity whose condition could not be read"),
    ExplanationTemplate("adjust_history_pending", "values_seen", "pending"),
    ExplanationTemplate("adjust_history_no_plan_max", "values_seen", "No plan maximum is set for this strategy."),
    ExplanationTemplate("completed_figures_unavailable", "values_seen",
                        "Not available: this strategy's orders could not be read right now."),
    ExplanationTemplate("adjust_history_fill_confirmed", "values_seen", "Filled - confirmed by Zerodha"),
    ExplanationTemplate("adjust_history_fill_unconfirmed", "values_seen", "Not yet confirmed by Zerodha"),
    ExplanationTemplate("adjust_history_fill_failed", "values_seen", "Could not read Zerodha's answer; check this order in Kite"),
    ExplanationTemplate("adjust_history_col_fill", "values_seen", "Zerodha"),
    ExplanationTemplate("adjust_history_no_option_leg", "values_seen", "No option leg is open, so no premium is left."),
    # GC-SET step 2 (REQ-167 AC-2, AC-5): the Settings page's registry words and its refusal reasons
    ExplanationTemplate("settings_registry_text", "values_seen", "{text}", {"text": RegistryText}),
    ExplanationTemplate("settings_source_url", "values_seen", "{url}", {"url": SourceUrl}),
    ExplanationTemplate("settings_refused_unknown", "rule", "There is no setting with that name."),
    ExplanationTemplate("settings_refused_not_a_number", "rule",
                        "{label} must be a number, for example {example}.",
                        {"label": RegistryText, "example": Recorded}),
    ExplanationTemplate("settings_refused_not_whole", "rule", "{label} must be a whole number.",
                        {"label": RegistryText}),
    ExplanationTemplate("settings_refused_not_a_time", "rule",
                        "{label} is a time of day written as HHMM, for example {example} for {shown}.",
                        {"label": RegistryText, "example": Recorded, "shown": Recorded}),
    ExplanationTemplate("settings_refused_fraction_unit", "rule",
                        "{label} is a fraction. Enter {suggested} for {entered}%.",
                        {"label": RegistryText, "suggested": Recorded, "entered": Recorded}),
    # REQ-168 AC-4: every near-level alert line names the alert distance it used (the user's preference)
    ExplanationTemplate("adjust_near_short_strike_line", "values_seen",
                        "Index {index} is within {threshold}% of the short strike {level} ({distance}% away).",
                        {"index": Recorded, "threshold": Recorded, "level": Recorded, "distance": Recorded}),
    # #951 (ADR-337) (pending owner read): the watched level is the open legs' breakeven at entry prices, before charges
    ExplanationTemplate("adjust_near_breakeven_line", "values_seen",
                        "Index {index} is within {threshold}% of the open legs' breakeven before charges {level} ({distance}% away).",
                        {"index": Recorded, "threshold": Recorded, "level": Recorded, "distance": Recorded}),
    ExplanationTemplate("adjust_preference_refused_unknown", "rule", "There is no adjustment preference with that name."),
    # REQ-154 AC-4 (issue 751, ADR-339): why a stored builder draft or setting could not be read (pending owner read)
    ExplanationTemplate("builder_state_unreadable", "rule",
                        "The stored copy is not in a form this version of the app can read."),
    # ADR-264 (2): the admin turned "Users may change this" off (pending owner read)
    ExplanationTemplate("adjust_preference_refused_locked", "rule",
                        "{label} is set by your administrator, so your own value cannot be changed.",
                        {"label": RegistryText}),
    # GC-ALERT1 (REQ-170 AC-6): a user may lower an alert daily limit, never raise it above the admin's
    ExplanationTemplate("adjust_preference_refused_above_cap", "rule",
                        "{label} can be at most {limit}, the limit your administrator set. Enter {limit} or less.",
                        {"label": RegistryText, "limit": Recorded}),
    # ADR-331 (3): a save that would let a roll set an alert off again is refused (pending owner read)
    ExplanationTemplate("adjust_preference_refused_roll_alert", "rule",
                        "Not saved. Your alert fires within {alert}% of a sold strike, so a roll to {value}% would set "
                        "it off again at once. The roll distance must be more than {alert}%.",
                        {"alert": Recorded, "value": Recorded}),
    ExplanationTemplate("adjust_preference_refused_roll_delta", "rule",
                        "Not saved. Your delta alert fires at {alert}, so a roll to delta {value} would set it off "
                        "again at once. The target delta must be {alert} or less.",
                        {"alert": Recorded, "value": Recorded}),
    ExplanationTemplate("adjust_preference_refused_roll_alert_trade", "rule",
                        "Not saved. One of your open trades has its own alert within {alert}% of a sold strike, so a "
                        "roll to {value}% on that trade would set it off again at once. Change that trade's alert "
                        "first, or keep the roll distance above {alert}%.",
                        {"alert": Recorded, "value": Recorded}),
    ExplanationTemplate("adjust_preference_refused_roll_delta_trade", "rule",
                        "Not saved. One of your open trades has its own delta alert at {alert}, so a roll to delta "
                        "{value} on that trade would set it off again at once. Change that trade's alert first, or "
                        "keep the target delta at {alert} or less.",
                        {"alert": Recorded, "value": Recorded}),
    ExplanationTemplate("adjust_preference_refused_roll_points", "rule",
                        "Not saved. Your points alert fires within {points} points of a sold strike, which is {alert}% "
                        "of NIFTY's last close, so a roll to {value}% would set it off again at once.",
                        {"points": Recorded, "alert": Recorded, "value": Recorded}),
    ExplanationTemplate("adjust_preference_refused_roll_points_trade", "rule",
                        "Not saved. One of your open trades has its own points alert at {points} points, which is "
                        "{alert}% of NIFTY's last close, so a roll to {value}% on that trade would set it off again at "
                        "once.", {"points": Recorded, "alert": Recorded, "value": Recorded}),
    ExplanationTemplate("adjust_roll_tighten_note", "rule",
                        "That alert figure includes your expiry-day tightening.", {}),
    ExplanationTemplate("adjust_roll_by_delta", "rule",
                        "Picked by target delta, {value} or less ({whose}). Roll method: {source}.",
                        {"value": Recorded, "whose": Explained, "source": Explained}),
    ExplanationTemplate("adjust_roll_by_percent", "rule",
                        "Picked {value}% from the market ({whose}). Roll method: {source}.",
                        {"value": Recorded, "whose": Explained, "source": Explained}),
    ExplanationTemplate("adjust_roll_by_entry", "rule",
                        "Picked at the distance from the market at entry, {value} points. Roll method: {source}.",
                        {"value": Recorded, "source": Explained}),
    ExplanationTemplate("adjust_roll_by_points", "rule",
                        "No delta in the price list, so picked {value} points from the market ({whose}). Roll method: "
                        "{source}.", {"value": Recorded, "whose": Explained, "source": Explained}),
    ExplanationTemplate("adjust_roll_source_strategy", "rule", "this trade's own setting", {}),
    ExplanationTemplate("adjust_roll_source_user", "rule", "your setting", {}),
    ExplanationTemplate("adjust_roll_source_default", "rule", "the standard setting", {}),
    ExplanationTemplate("adjust_roll_value_user", "rule", "your number", {}),
    ExplanationTemplate("adjust_roll_value_default", "rule", "the standard number", {}),
    # GC-ALERT1 (REQ-170 AC-4, ADR-236 (2)): an alert record's words and a held alert's reason (pending owner read);
    # the alert gate's constants are tested equal to these texts (tests/strategy/test_alert_texts.py)
    ExplanationTemplate("alert_record_worse_than_last", "what_triggered", "Worse than the last one"),
    ExplanationTemplate("alert_record_worse_than_dismissed", "what_triggered", "Worse than the one you dismissed"),
    ExplanationTemplate("alert_held_daily_limit", "rule", "held: daily limit"),
    ExplanationTemplate("alert_held_quiet_time", "rule", "held: quiet time"),
    # GC-ALERT1 (REQ-170 Q-AD-2): the strategy's alert style, automatic or pinned by the user (pending owner read)
    # GC-IC1 4a (A-38): the user's pause of adjustment checks until a time (pending owner read)
    ExplanationTemplate("monitor_pause_label", "rule", "Pause adjustment checks"),
    # Lane Y item 1: the monitoring badge and its reasons (REQ-115 AC-4/AC-6, REQ-049); pending owner read
    # ADR-330 (64): what a real position's row offers while real order placing is on hold; pending owner read
    # Lane R1 (ADR-330 (73)), pending owner read: replaces "Real position: exit and protect it in Kite. ..."
    ExplanationTemplate("position_kind_real", "rule", "Real position. Zerodha shows its quantity and P&L. Exits and stops you store here are not sent. Place them in Kite."),
    ExplanationTemplate("position_kind_unknown", "rule", "Cannot tell whether this is a real or a paper position, so Exit and Stops are not shown. Check it in Kite."),
    ExplanationTemplate("monitoring_badge", "rule", "Monitoring paused"),
    ExplanationTemplate("monitoring_health_unknown", "rule", "Health unknown"),
    ExplanationTemplate("monitoring_since", "rule", "Since {time}", {"time": ClockHm}),
    # ADR-340 (PROPOSED), pending owner read: the plain line shown only while the worker's heartbeat is fresh
    ExplanationTemplate("monitoring_watcher_running", "rule", "Background watcher running, last reported {time} IST",
                        {"time": ClockHms}),
    ExplanationTemplate("monitoring_why_no_bus", "rule",
                        "Not being watched here: this server is not set up to share prices with its background worker, so it cannot tell."),
    ExplanationTemplate("monitoring_why_workers_down", "rule", "Not being watched: no worker has reported in the last 2 minutes."),
    ExplanationTemplate("monitoring_why_state_unreadable", "rule", "Not being watched: the worker's report cannot be read."),
    ExplanationTemplate("monitoring_why_no_plan", "rule", "No plan: nothing is watched for this strategy"),
    ExplanationTemplate("monitoring_why_not_listed", "rule", "Not being watched: the worker does not list this trade."),
    # FE hand-over (28 Nov 2026), pending owner read: one plain sentence for each new reason of the "not being watched" state
    ExplanationTemplate("monitoring_why_index_not_live", "rule", "Not being watched: the index price is not live, so the index exit cannot run."),
    ExplanationTemplate("monitoring_why_leg_not_live", "rule", "Not being watched: a leg's price is not live, so its stop cannot run."),
    ExplanationTemplate("monitoring_why_exit_not_priced", "rule", "Not being watched: an exit has no price to compare with, so it cannot run."),
    ExplanationTemplate("monitoring_why_index_exits_not_run", "rule", "Not being watched: the index exits are not running right now."),
    # Lane FD2 hand-over (28 Nov 2026), pending owner read: the pause when no exit rule can be checked because the expiry kind is unknown
    ExplanationTemplate("monitoring_why_expiry_kind_unknown", "rule",
                        "Every exit rule is not checked because whether this trade expires weekly or monthly is not known."),
    # ADR-362 (proposed), pending owner read
    ExplanationTemplate("monitoring_why_waiting_settlement", "rule",
                        "The plan's exits are paused: a leg has expired and its settlement price is not available, so this trade's P&L is not known."),
    # ADR-362 (6) (proposed), pending owner read: which exits of a trade cannot run now, each with its reason
    ExplanationTemplate("monitoring_why_no_exit_can_run", "rule", "None of this trade's exits can run now."),
    ExplanationTemplate("monitoring_exits_off", "rule", "Cannot run now. {exits}", {"exits": Explained}),
    ExplanationTemplate("monitoring_exit_off", "rule", "{exit}: {reason}", {"exit": ExitNames, "reason": Reason}),
    ExplanationTemplate("monitoring_exit_off_index_not_live", "rule", "{exit}: The index price is not live.",
                        {"exit": ExitNames}),
    ExplanationTemplate("monitoring_exit_off_leg_not_live", "rule", "{exit}: Its leg has no live price.",
                        {"exit": ExitNames}),
    ExplanationTemplate("monitoring_exit_off_exit_not_priced", "rule",
                        "{exit}: A leg it would close has no live price.", {"exit": ExitNames}),
    ExplanationTemplate("monitoring_exit_off_leg_expired", "rule", "{exit}: What it would close has expired.",
                        {"exit": ExitNames}),
    ExplanationTemplate("monitoring_exit_off_unknown", "rule", "{exit}: The reason is not known.",
                        {"exit": ExitNames}),
    # Lane FE3 (28 Nov 2026), pending owner read: the remaining reasons of the "not being watched" state
    ExplanationTemplate("monitoring_why_exits_not_checked_yet", "rule", "Not being watched: the exits have not been checked yet."),
    ExplanationTemplate("monitoring_why_book_not_read", "rule", "Not being watched: the book could not be read, so the exits cannot run."),
    ExplanationTemplate("monitoring_why_exit_not_applicable", "rule",
                        "Watching this real position. An alert only; nothing is sent."),
    ExplanationTemplate("monitoring_why_stale", "rule", "The last price is too old, so no rule can fire."),
    ExplanationTemplate("monitoring_why_disconnected", "rule", "The price feed is not connected, so no rule can fire."),
    ExplanationTemplate("monitoring_why_leg_missing", "rule", "A leg of this trade has no price, so no rule can fire."),
    ExplanationTemplate("monitoring_why_check_failed", "rule", "The check could not run, so no rule can fire."),
    ExplanationTemplate("monitoring_why_market_closed", "rule", "The market is closed."),
    ExplanationTemplate("monitoring_why_user_paused", "rule", "Adjustment checks are paused until the time you set."),
    ExplanationTemplate("monitoring_why_unknown", "rule", "Not being watched: the reason is not known."),
    ExplanationTemplate("monitor_pause_none", "rule", "Adjustment checks are running. Stop-losses and exits always run."),
    ExplanationTemplate("monitor_pause_until", "rule", "Adjustment checks paused until {time}. Stop-losses and exits still run.", {"time": ClockHm}),
    ExplanationTemplate("monitor_pause_ended", "rule", "The pause ended at {time}. Adjustment checks are running again.", {"time": ClockHm}),
    ExplanationTemplate("monitor_pause_refused_not_a_time", "rule", "Enter the end of the pause as a time, like 10:30."),
    ExplanationTemplate("monitor_pause_refused_in_past", "rule", "Pick a time later today than now."),
    ExplanationTemplate("monitor_pause_refused_after_close", "rule", "Pick a time at or before the market close, 15:30."),
    # GC-IC1 4c (A-37): a refused level watch (pending owner read)
    ExplanationTemplate("level_watch_refused_not_a_number", "rule", "Enter the level as a number above zero, like 23800."),
    # GC-IC1 4a (A-23, A-38 on the check): pending owner read
    ExplanationTemplate("playbook_situation_guidance", "rule", "Guidance"),  # ADR-240 (1): S-03, S-04, S-05
    # issue 658 (ADR-245): the words a playbook rule's carry gap is shown with - the value in force, or none
    ExplanationTemplate("playbook_carry_gap_value", "rule", "your carry gap of {gap}% up or down", {"gap": Amount}),
    ExplanationTemplate("playbook_carry_gap_unread", "rule", "your carry gap"),
    ExplanationTemplate("delta_neutral_label", "rule", "Delta-neutral figures (a calculation, not a suggestion to trade)"),
    ExplanationTemplate("delta_neutral_not_known", "rule", "Net delta is not known: a leg has no implied volatility now."),
    ExplanationTemplate("monitor_pause_shown", "rule", "Adjustment checks paused until {time}.", {"time": ClockHm}),
    ExplanationTemplate("alert_style_label", "rule", "Alert style"),
    ExplanationTemplate("alert_style_name_intraday", "rule", "Intraday"),
    ExplanationTemplate("alert_style_name_weekly", "rule", "Weekly"),
    ExplanationTemplate("alert_style_name_monthly", "rule", "Monthly"),
    ExplanationTemplate("alert_style_automatic_now", "rule", "Automatic (now {style})", {"style": Explained}),
    ExplanationTemplate("alert_style_automatic_unknown", "rule", "Automatic (not known yet)"),
    ExplanationTemplate("alert_style_several_expiries", "rule",
                        "This strategy has legs on more than one expiry, so its alert style cannot be picked by "
                        "itself. Pin a style."),
    ExplanationTemplate("alert_style_expiry_unknown", "rule",
                        "This strategy's expiry type or days to expiry could not be read, so its alert style cannot "
                        "be picked by itself. Pin a style."),
    ExplanationTemplate("alert_style_refused_unknown", "rule",
                        "That is not an alert style. Pick Automatic, Intraday, Weekly or Monthly."),
    ExplanationTemplate("settings_refused_out_of_range", "rule",
                        "{label} must be between {low} and {high} ({unit}).",
                        {"label": RegistryText, "low": Recorded, "high": Recorded, "unit": Recorded}),
    # ADR-375 (proposed): an admin default the standard alerts would be set off by (pending owner read)
    ExplanationTemplate("settings_refused_roll_alert", "rule",
                        "Not saved. A standard alert fires within {alert}% of a sold strike, so a default roll "
                        "distance of {value}% would set it off again at once. The roll distance must be more than "
                        "{alert}%.", {"alert": Recorded, "value": Recorded}),
    ExplanationTemplate("settings_refused_roll_delta", "rule",
                        "Not saved. A standard delta alert fires at {alert}, so a default roll to delta {value} would "
                        "set it off again at once. The target delta must be {alert} or less.",
                        {"alert": Recorded, "value": Recorded}),
    ExplanationTemplate("settings_refused_roll_points", "rule",
                        "Not saved. A standard points alert fires within {points} points of a sold strike, which is "
                        "{alert}% of NIFTY's last close, so a default roll distance of {value}% would set it off again "
                        "at once.", {"points": Recorded, "alert": Recorded, "value": Recorded}),
    ExplanationTemplate("settings_roll_tighten_note", "rule",
                        "That alert figure includes the standard expiry-day tightening.", {}),
    ExplanationTemplate("settings_refused_note_too_long", "rule", "The note must be at most {max} characters.",
                        {"max": Count}),
    ExplanationTemplate("settings_refused_back_dated", "rule",
                        "A setting takes effect now or later; an earlier time would change figures already shown."),
    ExplanationTemplate("settings_refused_time_invalid", "rule",
                        "The effective time needs a date, a time and a time zone."),
    ExplanationTemplate("settings_refused_same_time", "rule",
                        "Another value already takes effect at exactly that time; pick another time."),
    ExplanationTemplate("settings_refused_charges_value", "rule",
                        "{field} is not an allowed number. Enter a number, for example 0.001.", {"field": Recorded}),
    ExplanationTemplate("settings_refused_charges_source", "rule",
                        "The source must be the web address, starting with https://, where the rates were read."),
    ExplanationTemplate("settings_refused_charges_future", "rule",
                        "A charge rate set cannot be dated {date}: that day has not come yet. Use today's date or an "
                        "earlier day.", {"date": Recorded}),
    ExplanationTemplate("settings_refused_charges_date", "rule",
                        "A charge rate set dated {date} cannot be added: that date already has a set, or it is older "
                        "than the newest set. Use a later date.", {"date": Recorded}),
    # REQ-169 (ADR-222 (10)): the admin's system playbook versions refused (pending owner read)
    ExplanationTemplate("system_playbook_refused_reason", "rule",
                        "A new system playbook version needs a reason: say why the numbers change."),
    ExplanationTemplate("system_playbook_refused_stale", "rule",
                        "Another change was saved first: this system playbook is now at version {version}. Reload "
                        "it, then save again.", {"version": Recorded}),
    ExplanationTemplate("system_playbook_refused_version", "rule",
                        "Version {version} of this system playbook is not stored.", {"version": Recorded}),
    ExplanationTemplate("system_playbook_refused_approved", "rule",
                        "This system playbook is already approved."),
    # Lane S (REQ-044 AC-3; ADR-330 (10), (24)): the Real P&L figure
    # and the reason it is not shown
    ExplanationTemplate("real_pnl_caption", "values_seen", "Zerodha, as at {time} IST", {"time": Recorded}),
    ExplanationTemplate("real_pnl_excludes", "rule",
                        "Excludes contracts not in a strategy here and contracts closed today."),
    ExplanationTemplate("real_pnl_total_empty", "rule", "No real positions are open in your strategies."),
    ExplanationTemplate("real_pnl_total_partial", "rule",
                        "{missing} of {total} contracts have no figure, so no total is shown.",
                        {"missing": Count, "total": Count}),
    ExplanationTemplate("real_pnl_not_available", "rule",
                        "Zerodha's reply for {contract} lacks a figure needed to check its P&L; no figure is shown.",
                        {"contract": Recorded}),
    ExplanationTemplate("real_pnl_mismatch", "rule",
                        "Zerodha's P&L for {contract} does not match its own trade values; no figure is shown.",
                        {"contract": Recorded}),
    ExplanationTemplate("real_pnl_shared", "rule",
                        "This contract is shared (with another strategy or outside lots); Zerodha reports one P&L "
                        "for the whole contract, so no split is shown."),
    ExplanationTemplate("real_pnl_part_closed", "rule",
                        "Part of {contract} was closed today on Zerodha and is reported apart, so no figure is shown "
                        "for it.", {"contract": Recorded}),
    ExplanationTemplate("real_pnl_pending", "rule", "This contract is not yet confirmed, so no P&L is shown."),
    ExplanationTemplate("real_pnl_stale", "rule",
                        "Zerodha was last read more than {seconds} seconds ago, so no figure is shown until it is "
                        "read again.", {"seconds": Count}),
    # Lane O 27 Nov, item 10 (UX-16, UX-24; pending owner read): a typed price a move replaced says the captured price
    # and the reason; one pair per control that moves a leg
    *(ExplanationTemplate(f"leg_edit_replaced_by_{key}", "values_seen",
                          "Your price for leg {number} was replaced by the captured price {price}, because "
                          + reason + ".", {"number": Count, "price": IndexLevel})
      for key, reason in _LEG_MOVE_REASONS.items()),
    *(ExplanationTemplate(f"leg_edit_removed_by_{key}", "values_seen",
                          "Your price for leg {number} was removed, because " + reason
                          + " and the new contract has no live price right now.", {"number": Count})
      for key, reason in _LEG_MOVE_REASONS.items()),
)

EXPLANATIONS: Mapping[str, ExplanationTemplate] = MappingProxyType({t.id: t for t in _EXPLANATIONS})

#: Every fixed label an explanation can print (checked by tests/errors/test_template_pins.py and pinned there).
LABEL_TABLES: Mapping[str, Mapping[str, str]] = MappingProxyType({
    "input": INPUT_LABEL_TEXT, "op": OP_TEXT, "action": ACTION_TEXT, "follow_up": FOLLOW_UP_TEXT,
    "direction": DIRECTION_TEXT, "measure": MEASURE_TEXT, "choice": CHOICE_LABEL_TEXT, "step": STEP_LABEL_TEXT,
    "builder": BUILDER_LABEL_TEXT, "scenario_view": SCENARIO_VIEW_LABEL_TEXT, "health": HEALTH_LABEL_TEXT,
    "column": COLUMN_LABEL_TEXT, "table_reason": TABLE_REASON_TEXT, "level_region": LEVEL_REGION_TEXT,
    "adjustment_approach": ADJUSTMENT_APPROACH_LABEL_TEXT, "adjustment_approach_about": ADJUSTMENT_APPROACH_ABOUT_TEXT,
    "adjustment_criterion": ADJUSTMENT_CRITERION_LABEL_TEXT, "adjustment_leader": ADJUSTMENT_LEADER_LABEL_TEXT,
    "playbook_type": PLAYBOOK_TYPE_LABEL_TEXT, "playbook_approach": PLAYBOOK_APPROACH_LABEL_TEXT,
    "playbook_day_kind": PLAYBOOK_DAY_RULE_KIND_TEXT, "playbook_day_action": PLAYBOOK_DAY_RULE_ACTION_TEXT,
    "playbook_summary": PLAYBOOK_SUMMARY_TEXT, "plan_sheet": PLAN_SHEET_LABEL_TEXT,
    "playbook_guard": PLAYBOOK_GUARD_LABEL_TEXT, "level_watch": LEVEL_WATCH_LABEL_TEXT,
    "stop": STOP_LABEL_TEXT, "exit_name": EXIT_NAME_TEXT, "alert_answer": ALERT_ANSWER_LABEL_TEXT,
})


def _make_render_explanation() -> Callable[..., ExplanationText]:
    snapshot = {t.id: (t.text, tuple(t.slots.items())) for t in _EXPLANATIONS}
    check = check_explanation_wording
    mint = _EXPLANATION_MINT

    def render_explanation(template_id: str, **slots: object) -> ExplanationText:
        """The only way to build an explanation line: fill `template_id`'s typed slots. Fails closed on an unknown
        id, a missing/extra slot or a wrong slot type; re-checks the fixed words on every call."""
        if template_id not in snapshot:
            raise ValueError(f"unknown explanation template id {template_id!r}")
        text, slot_types = snapshot[template_id]
        expected = {name for name, _ in slot_types}
        if set(slots) != expected:
            raise ValueError(f"explanation {template_id!r} needs slots {sorted(expected)}, got {sorted(slots)}")
        check(text.format(**{name: "" for name in expected}), f"explanation {template_id}")
        formatted = {}
        for name, slot_type in slot_types:
            slot_type.validate(slots[name])
            formatted[name] = slot_type.format(slots[name])
        return ExplanationText(text.format(**formatted), mint)

    return render_explanation


render_explanation = _make_render_explanation()
del _make_render_explanation


# Earlier texts a STORED line may still hold, per template id (read-back only, never rendered). When a template whose
# rendered text a store keeps changes wording, the old text goes here (tests/errors/test_restored_former_texts.py pins).
RESTORED_FORMER_TEXTS: dict[str, tuple[str, ...]] = {
    "paper_alert_title": ("Paper strategy - {name}",),  # before the #629 wording (GC-IC1 step 7)
    # before ADR-355 (7): a stored reached-stop alert keeps its words
    "real_alert_body_one": ("{what}; exit stored at {price}. Not sent to Zerodha. Place it in Kite.",),
    "real_alert_body_one_named": ("{what}; exit stored: {leg}. Not sent to Zerodha. Place it in Kite.",),
    "real_alert_body": ("{what}; exit stored for {count} legs at {prices}. Not sent to Zerodha. Place it in Kite.",),
}


def restore_explanation(template_id: str, stored: str) -> ExplanationText:
    """A line a `render_explanation()` call made earlier and a store kept (GC-TP 7a: a paper alert's title and body) read
    back as an explanation. Only a string that fits the template's fixed words, in order, is restored; anything else
    (a hand-written or edited row) is refused, so a store cannot smuggle its own sentence through a response."""
    found = next((t for t in _EXPLANATIONS if t.id == template_id), None)
    if found is None:
        raise ValueError(f"unknown explanation template id {template_id!r}")
    if type(stored) is str:
        for text in (found.text, *RESTORED_FORMER_TEXTS.get(template_id, ())):
            pieces = re.split(r"\{[a-z_]+\}", text)
            shape = ".+?".join(re.escape(piece) for piece in pieces)
            if re.fullmatch(shape, stored, re.DOTALL) is not None:
                return ExplanationText(stored, _EXPLANATION_MINT)
    raise ValueError(f"stored text does not fit explanation template {template_id!r}")


def join_explanations(parts: tuple[ExplanationText, ...] | list[ExplanationText], sep: str = ", ") -> ExplanationText:
    """Explanation lines joined into one: every part must be a `render_explanation()` result, the separator one of
    `JOIN_SEPARATORS`. So a joined line is still an `ExplanationText` and still holds only catalogue words."""
    if sep not in JOIN_SEPARATORS:
        raise ValueError(f"separator must be one of {sorted(JOIN_SEPARATORS)}, got {sep!r}")
    parts = tuple(parts)
    for part in parts:
        if type(part) is not ExplanationText:
            raise TypeError(f"join_explanations takes render_explanation() results, got {type(part).__name__}")
    return ExplanationText(sep.join(parts), _EXPLANATION_MINT)


def strike_text(strike: Decimal | None) -> ExplanationText:
    """The optional strike part of a contract or leg description: " 23600", or nothing for a future."""
    if strike is None:
        return render_explanation("strike_none")
    return render_explanation("strike_part", strike=format(strike.normalize(), "f"))
