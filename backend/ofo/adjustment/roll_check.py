"""Is a roll setting consistent with the user's own alerts? (ADR-331 (3): the check on save.)

A roll that lands inside an alert sets it off again at once. So a percent roll distance must be MORE than every alert
distance in force, and a target delta must not be ABOVE any delta alert. The alerts are the user's: T-01 and T-03 of
the playbooks in force (every stage; the widest distance and the lowest delta) and the "alert distance with no
playbook". Standard library and Decimal only.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from ofo.adjustment.approaches import ROLL_TARGET_DELTA, ROLL_MARKET_PERCENT

KINDS = ("weekly", "monthly")


@dataclass(frozen=True)
class Alerts:
    """Per expiry kind: the widest alert distance in percent of spot and the lowest alert delta. None: no such alert."""

    percent: Mapping[str, Decimal | None]
    delta: Mapping[str, Decimal | None]


@dataclass(frozen=True)
class Conflict:
    basis: str  # ROLL_MARKET_PERCENT or ROLL_TARGET_DELTA
    kind: str
    value: Decimal  # the roll setting
    alert: Decimal  # the alert it would set off


def _values(body: Mapping, trigger: str, kind: str) -> Iterable[Decimal]:
    """The stated stage values of one trigger that is on; a body or value that cannot be read states none."""
    try:
        t = body["triggers"][trigger]
        if not t["on"]:
            return
        raw = list(t.get(kind) or ())
    except (KeyError, TypeError, AttributeError):
        return
    for x in raw:
        try:
            value = Decimal(str(x))
        except (InvalidOperation, ValueError):
            continue
        if value.is_finite():
            yield value


def alerts_of(bodies: Iterable[Mapping], near_level_percent: Decimal | None = None) -> Alerts:
    bodies = list(bodies)
    percent, delta = {}, {}
    for kind in KINDS:
        distances = [v for b in bodies for v in _values(b, "T-01", kind)]
        if near_level_percent is not None:
            distances.append(near_level_percent)
        deltas = [v for b in bodies for v in _values(b, "T-03", kind)]
        percent[kind] = max(distances, default=None)
        delta[kind] = min(deltas, default=None)
    return Alerts(percent, delta)


def conflicts(basis: str, percent: Mapping[str, Decimal], delta: Mapping[str, Decimal],
              alerts: Alerts) -> list[Conflict]:
    """What the roll setting of ``basis`` would set off again; other bases carry no number that can conflict."""
    if basis == ROLL_MARKET_PERCENT:
        return [Conflict(basis, k, percent[k], alerts.percent[k]) for k in KINDS
                if k in percent and alerts.percent.get(k) is not None and percent[k] <= alerts.percent[k]]
    if basis == ROLL_TARGET_DELTA:
        return [Conflict(basis, k, delta[k], alerts.delta[k]) for k in KINDS
                if k in delta and alerts.delta.get(k) is not None and delta[k] > alerts.delta[k]]
    return []
