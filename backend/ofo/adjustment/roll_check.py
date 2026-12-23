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
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import ROLL_MARKET_PERCENT, ROLL_TARGET_DELTA

KINDS = ("weekly", "monthly")
_HUNDRED = Decimal(100)
_PAISA = Decimal("0.01")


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


def _number(raw: object) -> Decimal | None:
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return None
    return value if value.is_finite() else None


def _tighten(body: Mapping, trigger: str) -> Decimal | None:
    """X % of an armed expiry-day "tighten every trigger" rule that covers ``trigger``; else None."""
    try:
        if trigger not in body.get("tightened", ()):
            return None
        for rule in body.get("day_rules", []):
            if rule.get("on") and pe.day_rule_acts(rule) and rule.get("action") == pe.DAY_ACTION_TIGHTEN \
                    and rule.get("when") == "expiry":
                return _number(rule.get("percent"))
    except (TypeError, AttributeError):
        return None
    return None


def _values(body: Mapping, trigger: str, kind: str) -> Iterable[Decimal]:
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
    pct = _tighten(body, trigger)
    if pct is not None and raw and (last := _number(raw[-1])) is not None:
        yield last * (1 - pct / _HUNDRED) if t.get("cmp") == "ge" else last * (1 + pct / _HUNDRED)


def alerts_of(bodies: Iterable[Mapping], near_level_percent: Decimal | None = None,
              level: Decimal | None = None) -> Alerts:
    bodies = list(bodies)
    percent, delta, points = {}, {}, {}
    for kind in KINDS:
        distances = [v for b in bodies for v in _values(b, "T-01", kind)]
        if near_level_percent is not None:
            distances.append(near_level_percent)
        percent[kind] = max(distances, default=None)
        delta[kind] = min((v for b in bodies for v in _values(b, "T-03", kind)), default=None)
        points[kind] = max((v for b in bodies for v in _values(b, "T-01b", kind)), default=None)
    return Alerts(percent, delta, points, level)


def _inside(kind: str, roll: Decimal, alerts: Alerts) -> Conflict | None:
    """The distance alert a percent roll would set off again: the percent one, else the points one at the level."""
    alert = alerts.percent.get(kind)
    if alert is not None and roll <= alert:
        return Conflict(ROLL_MARKET_PERCENT, kind, roll, alert)
    points, level = alerts.points.get(kind), alerts.level
    if points is None or not level or roll * level > points * _HUNDRED:
        return None
    return Conflict(ROLL_MARKET_PERCENT, kind, roll, (points * _HUNDRED / level).quantize(_PAISA, ROUND_CEILING), points)


def conflicts(basis: str, percent: Mapping[str, Decimal], delta: Mapping[str, Decimal],
              alerts: Alerts) -> list[Conflict]:
    """What the roll setting of ``basis`` would set off again; other bases carry no number that can conflict."""
    if basis == ROLL_MARKET_PERCENT:
        return [found for k in KINDS if k in percent and (found := _inside(k, percent[k], alerts)) is not None]
    if basis == ROLL_TARGET_DELTA:
        return [Conflict(basis, k, delta[k], alerts.delta[k]) for k in KINDS
                if k in delta and alerts.delta.get(k) is not None and delta[k] > alerts.delta[k]]
    return []
