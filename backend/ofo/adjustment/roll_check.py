"""Is a roll setting consistent with the user's own alerts? (ADR-331 (3): the check on save.)

A roll that lands inside an alert sets it off again at once. So a percent roll distance must be MORE than every alert
distance in force, and a target delta must not be ABOVE any delta alert. The alerts are the user's: T-01 and T-03 of
the playbooks in force (every stage; the widest distance and the lowest delta) and the "alert distance with no
playbook". The points alert (T-01b) is compared through an index level, and the expiry-day "tighten every trigger"
rule widens the last stage, which is the one in force on expiry day. Standard library and Decimal only.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, InvalidOperation

from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import ROLL_MARKET_PERCENT, ROLL_TARGET_DELTA
from ofo.money import PAISE

KINDS = ("weekly", "monthly")
_HUNDRED = Decimal(100)
_PLACES = 4
_NONE = Decimal(0)
_SHOWN = Decimal("0.0001")
_FARTHEST = Decimal(1_000_000)  # points: beyond any index level; a larger typed number compares and reads as this


@dataclass(frozen=True)
class Alerts:
    """Per expiry kind: the widest alert distance in percent of spot and the lowest alert delta. None: no such alert."""

    percent: Mapping[str, Decimal | None]
    delta: Mapping[str, Decimal | None]
    points: Mapping[str, Decimal | None] = field(default_factory=dict)
    level: Decimal | None = None  # the index level the points alert is compared at; None: not compared


@dataclass(frozen=True)
class Conflict:
    basis: str  # ROLL_MARKET_PERCENT or ROLL_TARGET_DELTA
    kind: str
    value: Decimal  # the roll setting
    alert: Decimal  # the alert it would set off
    points: Decimal | None = None  # a points alert: ``alert`` is then its percent of the level, rounded up
    expiry_day: bool = False  # it clashes only through the expiry-day tightening


def _number(raw: object) -> Decimal | None:
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return None
    return value if value.is_finite() else None


def _tighten(body: Mapping, trigger: str) -> Decimal | None:
    """The largest X % among the expiry-day "tighten every trigger" rules that can ever act on ``trigger``; else None.
    The worker takes the first listed rule that is due, so a rule acts only when it is earlier than every rule
    listed above it."""
    widest: Decimal | None = None
    first = None
    try:
        if trigger not in body.get("tightened", ()):
            return None
        for rule in body.get("day_rules", []):
            at = rule.get("at")
            if not (rule.get("on") and pe.day_rule_acts(rule) and rule.get("action") == pe.DAY_ACTION_TIGHTEN
                    and rule.get("when") == "expiry" and rule.get("percent") and at) or (first and at >= first):
                continue
            first = at
            x = _number(rule["percent"])
            if x is not None and x > 0 and (widest is None or x > widest):
                widest = x
    except (TypeError, AttributeError):
        return None
    return widest


def _on_expiry_day(body: Mapping, kind: str, raw: list) -> Decimal | None:
    """The value of the stage that covers day 0 (stage order is the user's own, not the calendar's)."""
    try:
        at = pe.stage_of(body, kind, 0)  # type: ignore[arg-type]
    except (KeyError, TypeError):
        return None
    return _number(raw[at]) if at is not None and at < len(raw) else None


def _values(body: Mapping, trigger: str, kind: str, *, tighten: bool = True) -> Iterable[Decimal]:
    """The stated stage values of one trigger that is on, and its expiry-day tightened value; a body or value that
    cannot be read states none."""
    try:
        t = body["triggers"][trigger]
        if not t["on"]:
            return
        raw = list(t.get(kind) or ())
    except (KeyError, TypeError, AttributeError):
        return
    for x in raw:
        if (value := _number(x)) is not None:
            yield value
    pct = _tighten(body, trigger) if tighten else None
    if pct is not None and (last := _on_expiry_day(body, kind, raw)) is not None:
        yield last * (1 - pct / _HUNDRED) if t.get("cmp") == "ge" else last * (1 + pct / _HUNDRED)


def alerts_of(bodies: Iterable[Mapping], near_level_percent: Decimal | None = None,
              level: Decimal | None = None, *, tighten: bool = True) -> Alerts:
    bodies = list(bodies)
    percent, delta, points = {}, {}, {}
    for kind in KINDS:
        distances = [v for b in bodies for v in _values(b, "T-01", kind, tighten=tighten)]
        if near_level_percent is not None:
            distances.append(near_level_percent)
        percent[kind] = max(distances, default=None)
        delta[kind] = min((v for b in bodies for v in _values(b, "T-03", kind, tighten=tighten)), default=None)
        widest = max((v for b in bodies for v in _values(b, "T-01b", kind, tighten=tighten)), default=None)
        points[kind] = None if widest is None else min(widest, _FARTHEST)
    return Alerts(percent, delta, points, level)


def _shown(value: Decimal, rounding: str) -> Decimal:
    """``value`` as a message states it: at most four decimals (the comparison itself stays exact)."""
    exponent = value.as_tuple().exponent
    return value.quantize(_SHOWN, rounding).normalize() if isinstance(exponent, int) and exponent < -_PLACES else value


def _stated(value: Decimal, rounding: str) -> Decimal:
    """An alert figure as a message can state it: never below zero (a tightening of 100 % or more) or absurdly large."""
    return _shown(min(max(value, _NONE), _FARTHEST), rounding)


def _inside(kind: str, roll: Decimal, alerts: Alerts) -> Iterable[Conflict]:
    """Every distance alert a percent roll would set off again: the percent one, and the points one at the level. All of
    them: the caller drops those already stored, so a first one must not hide the next."""
    alert = alerts.percent.get(kind)
    if alert is not None and roll <= alert:
        yield Conflict(ROLL_MARKET_PERCENT, kind, roll, _stated(alert, ROUND_CEILING))
    points, level = alerts.points.get(kind), alerts.level
    if points is not None and level and roll * level <= points * _HUNDRED:
        yield Conflict(ROLL_MARKET_PERCENT, kind, roll, (points * _HUNDRED / level).quantize(PAISE, ROUND_CEILING),
                       _shown(points, ROUND_CEILING))


def conflicts(basis: str, percent: Mapping[str, Decimal], delta: Mapping[str, Decimal],
              alerts: Alerts) -> list[Conflict]:
    """What the roll setting of ``basis`` would set off again; other bases carry no number that can conflict."""
    if basis == ROLL_MARKET_PERCENT:
        return [found for k in KINDS if k in percent for found in _inside(k, percent[k], alerts)]
    if basis == ROLL_TARGET_DELTA:
        return [Conflict(basis, k, delta[k], _stated(alerts.delta[k], ROUND_FLOOR)) for k in KINDS
                if k in delta and alerts.delta.get(k) is not None and delta[k] > alerts.delta[k]]
    return []
