"""The check on save of ADR-331 (3): a roll setting never lands inside the user's own alert.

Read only: the user's preference values in force (inside the caller's transaction, so the value being saved is seen)
and the user's active playbook of every type. The arithmetic is ``ofo.adjustment.roll_check``.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from ofo.adjustment import preferences as prefs
from ofo.adjustment import roll_check
from ofo.adjustment.approaches import BASIS_CODES, ROLL_MARKET_PERCENT, ROLL_TARGET_DELTA
from ofo.adjustment.playbook_types import SHOWN_NAMES
from sqlalchemy import text

from ofo_app import user_preferences_store

# The active playbook of a type, read here on its own: this module is on the preference route, which must not reach the
# order code that ``playbook_store`` leads to (the order-closure wall). A test holds it equal to ``active_for``.
_ACTIVE = text("SELECT p.body::text, p.is_system, p.slug FROM public.adjustment_playbook_active a "
               "JOIN public.adjustment_playbooks p ON p.id = a.playbook_id "
               "WHERE a.user_ref = :user_ref AND a.strategy_type = :type")
_STANDARD = text("SELECT body::text, is_system, slug FROM public.adjustment_playbooks "
                 "WHERE strategy_type = :type AND is_system "
                 "ORDER BY (slug IS NOT DISTINCT FROM strategy_type || '-default') DESC, id LIMIT 1")
_CURRENT = text("SELECT body::text FROM public.system_playbook_versions WHERE strategy_type = :type "
                "ORDER BY version DESC LIMIT 1")


async def active_body(db: Any, user_ref: str, strategy_type: str) -> Mapping:
    """The alerts-bearing body of the user's active playbook of the type, else the standard one's current version. A
    missing row is a broken database and raises (never "no alert")."""
    keys = {"user_ref": user_ref, "type": strategy_type}
    row = (await db.execute(_ACTIVE, keys)).one_or_none() or (await db.execute(_STANDARD, keys)).one()
    body, is_system, slug = row
    if is_system and slug == f"{strategy_type}-default":
        body = (await db.execute(_CURRENT, keys)).scalar_one()
    return json.loads(body, parse_float=str)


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
    bodies = [await active_body(db, user_ref, t) for t in SHOWN_NAMES]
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
