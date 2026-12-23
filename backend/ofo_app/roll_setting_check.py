"""The check on save of ADR-331 (3): a roll setting never lands inside the user's own alert.

Read only: the user's preference values in force (inside the caller's transaction, so the value being saved is seen)
and the user's active playbook of every type. The arithmetic is ``ofo.adjustment.roll_check``.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ofo.adjustment import preferences as prefs
from ofo.adjustment import roll_check
from ofo.adjustment.approaches import BASIS_CODES, ROLL_TARGET_DELTA, ROLL_MARKET_PERCENT
from ofo.adjustment.playbook_types import SHOWN_NAMES

from ofo_app import playbook_store, user_preferences_store

_PERCENT = {prefs.ROLL_PERCENT_WEEKLY: "weekly", prefs.ROLL_PERCENT_MONTHLY: "monthly"}
_DELTA = {prefs.SHORT_DELTA_WEEKLY: "weekly", prefs.SHORT_DELTA_MONTHLY: "monthly"}
#: the preference keys whose save can put a roll inside an alert
CHECKED = frozenset({*_PERCENT, *_DELTA, prefs.ROLL_BASIS, prefs.NEAR_LEVEL_PERCENT})


def _percent(values: Mapping) -> dict:
    return {kind: values[key] for key, kind in _PERCENT.items()}


def _delta(values: Mapping) -> dict:
    return {kind: values[key] for key, kind in _DELTA.items()}


async def preference_conflict(db: Any, user_ref: str, key: str) -> roll_check.Conflict | None:
    """The first conflict the just-written preference ``key`` makes, else None. A roll number the user is editing is
    judged whatever their basis; a change of basis or of the alert distance is judged for the basis in force."""
    if key not in CHECKED:
        return None
    values = await user_preferences_store.values_for(db, user_ref)
    bodies = [(await playbook_store.active_for(db, user_ref, t)).body for t in SHOWN_NAMES]
    alerts = roll_check.alerts_of(bodies, values[prefs.NEAR_LEVEL_PERCENT])
    percent, delta = _percent(values), _delta(values)
    basis = BASIS_CODES.get(values[prefs.ROLL_BASIS])
    if key in _PERCENT:
        basis, percent = ROLL_MARKET_PERCENT, {_PERCENT[key]: values[key]}
    elif key in _DELTA:
        basis, delta = ROLL_TARGET_DELTA, {_DELTA[key]: values[key]}
    if basis is None:
        return None
    return next(iter(roll_check.conflicts(basis, percent, delta, alerts)), None)


async def playbook_conflict(db: Any, user_ref: str, body: Mapping) -> roll_check.Conflict | None:
    """The first conflict between the alerts of a playbook (or a trade's own rules) being saved and the user's roll
    setting in force, else None."""
    values = await user_preferences_store.values_for(db, user_ref)
    basis = BASIS_CODES.get(values[prefs.ROLL_BASIS])
    if basis is None:
        return None
    found = roll_check.conflicts(basis, _percent(values), _delta(values), roll_check.alerts_of([body]))
    return next(iter(found), None)
