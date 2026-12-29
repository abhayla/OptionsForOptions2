"""The check on save of ADR-331 (3): a roll setting never lands inside the user's own alert.

Read only: the user's preference values in force (inside the caller's transaction, so the value being saved is seen)
and the user's active playbook of every type. The arithmetic is ``ofo.adjustment.roll_check``.
"""
from __future__ import annotations

import dataclasses
import datetime
import json
from collections.abc import Callable, Mapping
from decimal import Decimal, InvalidOperation
from functools import partial
from typing import Any

from ofo.adjustment import preferences as prefs
from ofo.adjustment import roll_check
from ofo.adjustment.approaches import BASIS_CODES, ROLL_MARKET_PERCENT, ROLL_TARGET_DELTA
from ofo.adjustment.playbook_types import SHOWN_NAMES
from ofo.settings import layers
from sqlalchemy import text

from ofo_app import settings_store, user_preferences_store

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
    return await _body_of(db, row, keys)


async def standard_body(db: Any, strategy_type: str) -> Mapping:
    """The standard playbook's alerts of the type (its current version): what a user with none of their own has."""
    keys = {"type": strategy_type}
    return await _body_of(db, (await db.execute(_STANDARD, keys)).one(), keys)


async def _body_of(db: Any, row: Any, keys: Mapping) -> Mapping:
    body, is_system, slug = row
    if is_system and slug == f"{keys['type']}-default":
        body = (await db.execute(_CURRENT, keys)).scalar_one()
    return json.loads(body, parse_float=str)


# A trade's own rules are its plan copy (ADR-245, ADR-330 (11)): the alerts watched on it, over the user's settings.
_PLANS = text("SELECT p.body::text FROM public.strategy_adjustment_plans p "
              "JOIN public.strategies s ON s.id = p.strategy_id "
              "WHERE s.user_ref = :user_ref AND s.deleted_at IS NULL AND s.status <> 'closed' ORDER BY p.strategy_id")


def _own(body: Mapping) -> Mapping:
    found = body.get(layers.PLAN_SETTINGS) if isinstance(body, Mapping) else None
    return found if isinstance(found, Mapping) else {}


def _effective(values: Mapping, body: Mapping) -> dict:
    """The roll settings in force on one trade: its own where they read as a number, else the user's."""
    out = dict(values)
    locked = getattr(getattr(values, "own", None), "locked", ())  # ADR-264 (2): the admin value, not the plan's
    for key, raw in _own(body).items():
        if key in CHECKED and key not in locked:
            try:
                out[key] = Decimal(str(raw))
            except (InvalidOperation, ValueError):
                continue
    return out


def _in_force(values: Mapping, body: Mapping, level: Decimal | None) -> list[roll_check.Conflict]:
    """Every conflict between one set of alerts and the roll setting actually in force over it."""
    values = _effective(values, body)
    basis = BASIS_CODES.get(values[prefs.ROLL_BASIS])
    if basis is None:
        return []
    return _found(basis, _percent(values), _delta(values), partial(roll_check.alerts_of, [body], level=level))


def _found(basis: str, percent: Mapping, delta: Mapping,
           alerts_for: Callable[..., roll_check.Alerts]) -> list[roll_check.Conflict]:
    """The conflicts with these alerts, each marked when only the expiry-day tightening makes it."""
    def at(tighten: bool) -> list[roll_check.Conflict]:
        return roll_check.conflicts(basis, percent, delta, alerts_for(tighten=tighten))
    plain = {(c.kind, c.alert, c.points) for c in at(False)}
    return [dataclasses.replace(c, expiry_day=(c.kind, c.alert, c.points) not in plain) for c in at(True)]


def _trade_conflict(values: Mapping, body: Mapping, key: str, level: Decimal | None) -> roll_check.Conflict | None:
    """What a just-written preference ``key`` does to one trade's own rules: nothing when the trade has its own value
    of that key, or has its own alerts only and the key is the no-playbook alert distance."""
    if key in _own(body) or key == prefs.NEAR_LEVEL_PERCENT:
        return None
    wanted = ((ROLL_MARKET_PERCENT, _PERCENT[key]) if key in _PERCENT
              else (ROLL_TARGET_DELTA, _DELTA[key]) if key in _DELTA else None)  # one number: its own basis and kind
    return next((c for c in _in_force(values, body, level) if wanted in (None, (c.basis, c.kind))), None)


# The level the points alert is compared at: NIFTY's last stored close (the lower index, so the stricter of the two).
_LEVEL = text("SELECT price FROM public.last_close WHERE instrument_id = 'NSE_INDEX:1001' "
              "ORDER BY trade_date DESC LIMIT 1")


async def index_level(db: Any) -> Decimal | None:
    """None: no close stored yet, so a points alert cannot be compared (the roll itself still clears it)."""
    return (await db.execute(_LEVEL)).scalar_one_or_none()


_PERCENT = {prefs.ROLL_PERCENT_WEEKLY: "weekly", prefs.ROLL_PERCENT_MONTHLY: "monthly"}
_DELTA = {prefs.SHORT_DELTA_WEEKLY: "weekly", prefs.SHORT_DELTA_MONTHLY: "monthly"}
#: the preference keys whose save can put a roll inside an alert
CHECKED = frozenset({*_PERCENT, *_DELTA, prefs.ROLL_BASIS, prefs.NEAR_LEVEL_PERCENT})


def _percent(values: Mapping) -> dict:
    return {kind: values[key] for key, kind in _PERCENT.items()}


def _delta(values: Mapping) -> dict:
    return {kind: values[key] for key, kind in _DELTA.items()}


async def preference_conflict(db: Any, user_ref: str, key: str) -> tuple[roll_check.Conflict, bool] | None:
    """The first conflict the just-written preference ``key`` makes, and whether it is with one open trade's own
    rules; else None. Against the user's playbooks a roll number being edited is judged whatever their basis, a change
    of basis or of the alert distance for the basis in force; against a trade, only what that trade would use."""
    if key not in CHECKED:
        return None
    values = await user_preferences_store.values_for(db, user_ref)
    bodies = [await active_body(db, user_ref, t) for t in SHOWN_NAMES]
    level = await index_level(db)
    found = _against_playbooks(values, bodies, key, level)
    if found is not None:
        return found, False
    values = await user_preferences_store.values_for(db, user_ref)
    for (raw,) in (await db.execute(_PLANS, {"user_ref": user_ref})).all():
        found = _trade_conflict(values, json.loads(raw, parse_float=str), key, level)
        if found is not None:
            return found, True
    return None


def _against_playbooks(values: Mapping, bodies: list, key: str,
                       level: Decimal | None) -> roll_check.Conflict | None:
    """The first conflict a new ``key`` makes between the roll setting in ``values`` and these playbooks: a roll number
    is judged whatever the basis, a change of basis or of the alert distance for the basis in force."""
    percent, delta = _percent(values), _delta(values)
    basis = BASIS_CODES.get(values[prefs.ROLL_BASIS])
    if key in _PERCENT:
        basis, percent = ROLL_MARKET_PERCENT, {_PERCENT[key]: values[key]}
    elif key in _DELTA:
        basis, delta = ROLL_TARGET_DELTA, {_DELTA[key]: values[key]}
    alerts_for = partial(roll_check.alerts_of, bodies, values[prefs.NEAR_LEVEL_PERCENT], level)
    return None if basis is None else next(iter(_found(basis, percent, delta, alerts_for)), None)


async def admin_default_conflict(db: Any, key: str, at: datetime.datetime) -> roll_check.Conflict | None:
    """ADR-375 (proposed): the first conflict the just-written admin default ``key`` makes with the STANDARD playbooks,
    under the defaults in force at ``at``; else None. Users' own values and playbooks are not judged here."""
    if key not in CHECKED:
        return None
    values = await settings_store.settings_in_force(db, at)
    bodies = [await standard_body(db, t) for t in SHOWN_NAMES]
    return _against_playbooks(values, bodies, key, await index_level(db))


async def playbook_conflicts(db: Any, user_ref: str, body: Mapping,
                             before: Mapping | None = None) -> list[roll_check.Conflict]:
    """What refuses a save of these alerts (a playbook or a trade's own rules) under the roll setting in force over
    them (a trade's own settings before the user's). With no ``before`` (made active): every conflict. Over rules being
    edited: only a clash that is new or deeper, slot by slot (``roll_check.worsened``)."""
    values = await user_preferences_store.values_for(db, user_ref)
    level = await index_level(db)
    if before is None:
        return _in_force(values, body, level)
    days = roll_check.days_of((before, body))
    return roll_check.worsened(_clashes(values, before, days, level), _clashes(values, body, days, level))


def _clashes(values: Mapping, body: Mapping, days: Mapping, level: Decimal | None) -> dict:
    values = _effective(values, body)
    basis = BASIS_CODES.get(values[prefs.ROLL_BASIS])
    if basis is None:
        return {}
    rolls = _percent(values) if basis == ROLL_MARKET_PERCENT else _delta(values)
    return roll_check.clashes(basis, rolls, body, days, level)
