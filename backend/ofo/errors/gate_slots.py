"""Round 9 (issue #30): typed slots for the execution safety gate's and the disconnect status's messages.

Every value is an exact engine/execution type or a closed pattern; none can carry free words. Types that live in
`ofo.execution` are imported on use, because `ofo.execution.safety` builds its messages with `render()` and so this
package must not import `ofo.execution` while it loads.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import cast

from ofo.engine.legs import Action as _Action
from ofo.engine.legs import Instrument as _EngineInstrument
from ofo.engine.legs import Leg as _Leg

from ofo.errors.slots import _IST, _MONTHS, MONEY_ABS_MAX, Count, Instrument, SlotType, Time, Underlying, _require_exact
from ofo.errors.slots import _validate_money


def _format_strike(strike: Decimal) -> str:
    return f"{strike:,}"


def _validate_strike(value: object, slot: str) -> None:
    _require_exact(value, Decimal, slot)
    assert isinstance(value, Decimal)
    if not value.is_finite() or value <= 0 or value > MONEY_ABS_MAX:
        raise ValueError(f"{slot} slot requires a finite positive strike within the cap, got {value!r}")


def _format_date(day: date) -> str:
    return f"{day.day:02d} {_MONTHS[day.month - 1]} {day.year:04d}"


@dataclass(frozen=True)
class LegValue:
    """One strategy leg as a message shows it: its 1-based number, the engine leg and its (supported) underlying."""

    number: int
    leg: _Leg
    underlying: str


def _validate_leg_value(value: object, slot: str) -> None:
    _require_exact(value, LegValue, slot)
    assert isinstance(value, LegValue)
    Count.validate(value.number)
    if value.number < 1:
        raise ValueError(f"{slot} slot requires a leg number >= 1, got {value.number}")
    _require_exact(value.leg, _Leg, f"{slot}.leg")
    Underlying.validate(value.underlying)
    leg = value.leg
    if type(leg.action) is not _Action or type(leg.instrument) is not _EngineInstrument:
        raise TypeError(f"{slot} slot requires an engine Action and Instrument")
    if leg.strike is not None:
        _validate_strike(leg.strike, f"{slot}.strike")
    _require_exact(leg.expiry, date, f"{slot}.expiry")


def _contract_text(value: LegValue) -> str:
    leg = value.leg
    what = "FUT" if leg.strike is None else f"{_format_strike(leg.strike)} {Instrument.format(leg.instrument)}"
    return f"{leg.action.value} {value.underlying} {what}"


class LegRef(SlotType):
    """A leg with its contract and expiry: "Leg 2 (SELL NIFTY 24,000 CE, expiry 30 Sep 2026)"."""

    @staticmethod
    def validate(value: object) -> None:
        _validate_leg_value(value, "LegRef")

    @staticmethod
    def format(value: LegValue) -> str:
        return f"Leg {value.number} ({_contract_text(value)}, expiry {_format_date(value.leg.expiry)})"


class LegContract(SlotType):
    """A leg's contract without its number or expiry: "SELL NIFTY 24,000 CE"."""

    @staticmethod
    def validate(value: object) -> None:
        _validate_leg_value(value, "LegContract")

    @staticmethod
    def format(value: LegValue) -> str:
        return _contract_text(value)


class Date(SlotType):
    """A calendar date, exactly `datetime.date` (not a datetime): "30 Sep 2026"."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, date, "Date")

    @staticmethod
    def format(value: date) -> str:
        return _format_date(value)


class Strikes(SlotType):
    """One or two listed strikes offered as alternatives (never applied): "23,950 or 24,050"."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, tuple, "Strikes")
        assert isinstance(value, tuple)
        if not 1 <= len(value) <= 2:
            raise ValueError(f"Strikes slot holds 1 or 2 strikes, got {len(value)}")
        for strike in value:
            _validate_strike(strike, "Strikes")

    @staticmethod
    def format(value: tuple[Decimal, ...]) -> str:
        return " or ".join(_format_strike(s) for s in value)


class ShapeFamilies(SlotType):
    """Plural shape-family labels, each one the reviewed catalogue holds as a template's ``family_plural``
    (REQ-078 AC-2): "straddles, strangles, iron butterflies and iron condors". No route can pass a label of its own."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.strategy.shape_families import reviewed_family_labels

        _require_exact(value, tuple, "ShapeFamilies")
        labels = tuple(cast("tuple[object, ...]", value))
        if not labels or len(set(labels)) != len(labels) or any(type(x) is not str for x in labels):
            raise ValueError("ShapeFamilies slot holds one or more distinct family labels")
        unknown = [x for x in labels if x not in reviewed_family_labels()]
        if unknown:
            raise ValueError(f"ShapeFamilies slot takes catalogue family labels only, got {unknown}")

    @staticmethod
    def format(value: tuple[str, ...]) -> str:
        return value[0] if len(value) == 1 else f"{', '.join(value[:-1])} and {value[-1]}"


class Rupees(SlotType):
    """A rupee amount printed as given, paise included if present ("₹50,000.00"): the gate's margin figures."""

    @staticmethod
    def validate(value: object) -> None:
        _validate_money(value, "Rupees", signed=False)

    @staticmethod
    def format(value: Decimal) -> str:
        return f"₹{value:,}"


class PlainNumber(SlotType):
    """A setting's own number as typed (a percent or a delta, "0.75"), never money: finite, not negative."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, Decimal, "PlainNumber")
        number = Decimal(str(value))
        if not number.is_finite() or number < 0 or number > MONEY_ABS_MAX:
            raise ValueError(f"PlainNumber slot requires a finite number, not negative, got {value!r}")

    @staticmethod
    def format(value: Decimal) -> str:
        return f"{value:f}"


class DisplayRupees(SlotType):
    """A rupee amount in the engine's money formatter (ADR-008, lakh grouping: "₹2,96,332.80"), whole paise only; a negative balance prints with its minus."""

    @staticmethod
    def validate(value: object) -> None:
        _validate_money(value, "DisplayRupees", signed=True)

    @staticmethod
    def format(value: Decimal) -> str:
        from ofo.engine.display import format_rupees  # lazy: ofo.engine.display imports ofo.errors

        # The engine's minus sign (U+2212) fails the platform-wording Latin check, so a negative balance is
        # printed with an ASCII hyphen in front of the engine's own text for the magnitude.
        return f"-{format_rupees(-value)}" if value < 0 else format_rupees(value)


class WorstCase(SlotType):
    """A premium-free worst case at expiry: a Decimal P&L or the engine's UNLIMITED marker."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.engine import UNLIMITED

        if value is UNLIMITED:
            return
        _validate_money(value, "WorstCase", signed=True)

    @staticmethod
    def format(value: object) -> str:
        from ofo.engine import UNLIMITED

        if value is UNLIMITED:
            return "an unlimited loss"
        assert isinstance(value, Decimal)
        return f"a loss of ₹{-value:,}" if value < 0 else f"a gain of ₹{value:,}"


class VersionStateName(SlotType):
    """A strategy version's state (`ofo.execution.context.VersionState`) or None (shown as "unknown")."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.execution.context import VersionState

        if value is not None and type(value) is not VersionState:
            raise TypeError(f"VersionStateName slot requires a VersionState or None, got {type(value).__name__}")

    @staticmethod
    def format(value: object) -> str:
        return "unknown" if value is None else value.value.lower()  # type: ignore[attr-defined]


class VersionStates(SlotType):
    """A non-empty frozenset of VersionState, shown sorted and joined with "or"."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.execution.context import VersionState

        _require_exact(value, frozenset, "VersionStates")
        assert isinstance(value, frozenset)
        if not value or any(type(v) is not VersionState for v in value):
            raise TypeError("VersionStates slot requires a non-empty frozenset of VersionState")

    @staticmethod
    def format(value: frozenset) -> str:
        return " or ".join(sorted(v.value.lower() for v in value))


class DataInputName(SlotType):
    """A market-data input execution needs (`ofo.execution.context.DataInput`), e.g. "underlying price"."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.execution.context import DataInput

        if type(value) is not DataInput:
            raise TypeError(f"DataInputName slot requires a DataInput, got {type(value).__name__}")

    @staticmethod
    def format(value: object) -> str:
        return value.value.lower().replace("_", " ")  # type: ignore[attr-defined]


class DataHealthState(SlotType):
    """An unhealthy data input's health (`DataHealth.STALE`/`UNAVAILABLE`, or None for no status), as a verb phrase."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.execution.context import DataHealth

        if value is not None and type(value) is not DataHealth:
            raise TypeError(f"DataHealthState slot requires a DataHealth or None, got {type(value).__name__}")
        if value is DataHealth.HEALTHY:
            raise ValueError("DataHealthState slot describes an unhealthy input; HEALTHY is not an error")

    @staticmethod
    def format(value: object) -> str:
        from ofo.execution.context import DataHealth

        if value is None:
            return "has no status"
        return "is out of date" if value is DataHealth.STALE else "is unavailable"


#: The value of each `ofo.execution.partial.ExecutionStatus` member -> plain words. Keyed by value, so this package
#: never imports ofo.execution.partial (only the order-issuing flows may: W-026's import test).
_STATUS_WORDS = {"complete": "complete", "partial_exception": "partly executed", "in_progress": "in progress",
                 "not_executed": "not executed", "reconciliation_required": "waiting for reconciliation"}


class ExecutionStatusName(SlotType):
    """A partial-execution status, given as its `ExecutionStatus` value (a closed set), shown in plain words."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "ExecutionStatusName")
        if value not in _STATUS_WORDS:
            raise ValueError(f"ExecutionStatusName slot must be one of {sorted(_STATUS_WORDS)}, got {value!r}")

    @staticmethod
    def format(value: str) -> str:
        return _STATUS_WORDS[value]


#: An underlying symbol the platform does not support, as the context names it: letters and digits only.
_SYMBOL_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9]{0,19}")  # as typed: a wrong-case name is echoed, never rewritten


class Symbol(SlotType):
    """A market symbol outside the supported set (the unsupported-underlying message): letters and digits only."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "Symbol")
        assert isinstance(value, str)
        if not _SYMBOL_PATTERN.fullmatch(value):
            raise ValueError(f"Symbol slot must match {_SYMBOL_PATTERN.pattern!r}, got {value!r}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class Clock(SlotType):
    """A timezone-aware time shown as the 24-hour IST clock time with seconds, "10:42:17 IST" (ADR-326 (4))."""

    @staticmethod
    def validate(value: object) -> None:
        Time.validate(value)

    @staticmethod
    def format(value: datetime) -> str:
        return f"{value.astimezone(_IST).strftime('%H:%M:%S')} IST"


# --- Round 9 part 4: Strategy Guard rows and exchange contract symbols ------------------------------------------------

_CONTRACT_PATTERN = re.compile(r"[A-Z][A-Z0-9&-]{0,39}")
RISK_METRICS = ("max profit", "max loss", "breakevens", "net premium", "margin", "position")


_CONTRACT_NAME_PATTERN = re.compile(r"[A-Z][A-Z0-9&-]{0,39} [0-9]{1,2} [A-Z][a-z]{2}( [0-9]+(\.[0-9]+)? (CE|PE)| FUT)")


class ContractName(SlotType):
    """A contract as the screens print it (ofo.strategy.definition.display_contract): "NIFTY 1 Dec 25900 CE"."""

    @staticmethod
    def validate(value: object) -> None:
        if not isinstance(value, str) or not _CONTRACT_NAME_PATTERN.fullmatch(value):
            raise ValueError(f"ContractName slot must be a printed contract, got {value!r:.40}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


_MAX_NAMES = 64  # one paper order request carries at most 64 orders


class ContractNames(SlotType):
    """One to eight contracts as the screens print them, joined with "and"."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, tuple, "ContractNames")
        if not isinstance(value, tuple) or not 1 <= len(value) <= _MAX_NAMES:
            raise ValueError(f"ContractNames holds 1 to {_MAX_NAMES} contracts")
        for name in value:
            ContractName.validate(name)

    @staticmethod
    def format(value: tuple) -> str:
        return " and ".join(str.__str__(name) for name in value)


class SideWord(SlotType):
    """A leg's side as a word: Buy or Sell."""

    @staticmethod
    def validate(value: object) -> None:
        if type(value) is not str or value not in ("Buy", "Sell"):
            raise ValueError(f"SideWord slot must be Buy or Sell, got {value!r:.20}")

    @staticmethod
    def format(value: str) -> str:
        return value


class ContractSymbol(SlotType):
    """An exchange trading symbol such as NIFTY2693024000CE: capitals, digits, `&` and `-` only, at most 40."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "ContractSymbol")
        assert isinstance(value, str)
        if not _CONTRACT_PATTERN.fullmatch(value):
            raise ValueError(f"ContractSymbol slot must match {_CONTRACT_PATTERN.pattern!r}, got {value!r}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


def _risk_cell(value: object) -> str:
    from ofo.engine import UNLIMITED

    if value is UNLIMITED:
        return "unlimited"
    if value is None:
        return "unknown"
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if isinstance(value, tuple):
        return ", ".join(f"{v:,}" for v in value) if value else "none"
    assert isinstance(value, Decimal)
    return f"{value:,}"


def _validate_risk_cell(value: object) -> None:
    from ofo.engine import UNLIMITED

    if value is UNLIMITED or value is None or isinstance(value, bool):
        return
    if type(value) is Decimal:
        if not value.is_finite() or abs(value) > MONEY_ABS_MAX:
            raise ValueError("RiskRows cell must be a finite Decimal within the money cap")
        return
    if type(value) is tuple and len(value) <= 20 and all(type(v) is Decimal and v.is_finite() for v in value):
        return
    raise TypeError(f"RiskRows cell must be a Decimal, a tuple of Decimals, UNLIMITED, None or a bool, got {value!r}")


class RiskRows(SlotType):
    """The changed rows of a Strategy Guard comparison: a tuple of (metric, before, after) with a closed metric set."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, tuple, "RiskRows")
        assert isinstance(value, tuple)
        if not 1 <= len(value) <= len(RISK_METRICS):
            raise ValueError("RiskRows needs 1..6 rows")
        for row in value:
            if type(row) is not tuple or len(row) != 3 or row[0] not in RISK_METRICS:
                raise ValueError(f"RiskRows row must be (metric, before, after) with a known metric, got {row!r}")
            _validate_risk_cell(row[1])
            _validate_risk_cell(row[2])

    @staticmethod
    def format(value: tuple) -> str:
        return "; ".join(f"{metric}: {_risk_cell(before)} -> {_risk_cell(after)}" for metric, before, after in value)


_ORDER_REF_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}")


class OrderRef(SlotType):
    """A broker order id or the platform's own order key: letters, digits and `_ . : -` only, at most 64."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "OrderRef")
        assert isinstance(value, str)
        if not _ORDER_REF_PATTERN.fullmatch(value):
            raise ValueError(f"OrderRef slot must match {_ORDER_REF_PATTERN.pattern!r}, got {value!r}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class UnitsByContract(SlotType):
    """Net units per contract: a tuple of (ContractSymbol, int) pairs, at most 100, printed as `SYMBOL: units`."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, tuple, "UnitsByContract")
        assert isinstance(value, tuple)
        if len(value) > 100:
            raise ValueError("UnitsByContract holds at most 100 pairs")
        for pair in value:
            if type(pair) is not tuple or len(pair) != 2:
                raise ValueError(f"UnitsByContract pair must be (contract, units), got {pair!r}")
            ContractSymbol.validate(pair[0])
            _require_exact(pair[1], int, "UnitsByContract units")
            if abs(pair[1]) > 1_000_000_000:
                raise ValueError("UnitsByContract units exceed the cap")

    @staticmethod
    def format(value: tuple) -> str:
        return ", ".join(f"{contract}: {units}" for contract, units in value) if value else "none"


_PLAYBOOK_FIELD = re.compile(r"[A-Za-z0-9_.\-]{1,80}")
_PLAYBOOK_NAME_MAX = 80  # = ofo.adjustment.playbook_types.NAME_MAX (a test pins it)


class PlaybookName(SlotType):
    """A playbook name the user typed (REQ-158 AC-3), trimmed, 1..80 characters, shown as typed: the user's own
    words, never ours. `user_text`: the builder masks exactly this span for the wording scan (the template
    around it is still scanned)."""

    user_text = True

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "PlaybookName")
        if (not isinstance(value, str) or not value or value != value.strip() or len(value) > _PLAYBOOK_NAME_MAX
                or '"' in value):
            raise ValueError("PlaybookName slot needs a trimmed name of 1 to 80 characters, no double quote")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


_TRIGGER_LABEL_MAX = 120
_TRIGGER_UNIT = re.compile(r"[A-Za-z%/]{1,12}")


class PlaybookTriggerLabel(SlotType):
    """A trigger's label as its playbook body holds it ("Spot within this % of a short strike"; the user may edit it),
    trimmed, 1..120 characters, no control character, no double quote, shown as it stands (GC-ADJ2 item 1: a condition
    line names its trigger in words). `user_text`: the builder masks exactly this span for the wording scan."""

    user_text = True

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "PlaybookTriggerLabel")
        if (not isinstance(value, str) or not value or value != value.strip() or len(value) > _TRIGGER_LABEL_MAX
                or '"' in value or any(not c.isprintable() for c in value)):
            raise ValueError("PlaybookTriggerLabel slot needs a trimmed printable label of 1 to 120 characters")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class PlaybookUnit(SlotType):
    """A trigger's unit as its playbook body holds it (%, pts, x, Rs, SD, delta/lot): 1..12 letters, % or /."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "PlaybookUnit")
        if not isinstance(value, str) or not _TRIGGER_UNIT.fullmatch(value):
            raise ValueError(f"PlaybookUnit slot must match {_TRIGGER_UNIT.pattern!r}, got {value!r:.20}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class PlaybookTypeName(SlotType):
    """A playbook strategy type's shown name, closed to the twelve of ofo.adjustment.playbook_types (REQ-158 AC-1)."""

    @staticmethod
    def validate(value: object) -> None:
        from ofo.errors.explanations import PLAYBOOK_TYPE_LABEL_TEXT  # noqa: PLC0415 - explanations imports this
        _require_exact(value, str, "PlaybookTypeName")
        if value not in PLAYBOOK_TYPE_LABEL_TEXT.values():
            raise ValueError(f"PlaybookTypeName slot must be a shown type name, got {value!r:.40}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


class PlaybookField(SlotType):
    """The path of a playbook body field (triggers.T-01.weekly.2): a pattern, no free words."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "PlaybookField")
        if not _PLAYBOOK_FIELD.fullmatch(value):  # type: ignore[arg-type]
            raise ValueError(f"PlaybookField slot must match {_PLAYBOOK_FIELD.pattern!r}, got {value!r:.40}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)


_CLOCK_TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


class ClockTime(SlotType):
    """A clock time HH:MM (IST), as a clock trigger's value and threshold hold it (T-10b "Clock time reached")."""

    @staticmethod
    def validate(value: object) -> None:
        _require_exact(value, str, "ClockTime")
        if not _CLOCK_TIME.fullmatch(value):  # type: ignore[arg-type]
            raise ValueError(f"ClockTime slot must be HH:MM, got {value!r:.40}")

    @staticmethod
    def format(value: str) -> str:
        return str.__str__(value)

