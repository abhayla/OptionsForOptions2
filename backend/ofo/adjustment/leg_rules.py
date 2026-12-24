"""ADR-360 (8): the rule id of ONE sold leg's expiry, so that nothing kept per rule is ever shared by two legs.

Everything the watcher remembers about a rule is kept under its rule id: "already true at the start"
(``adjustment_rule_state``), the open / dismissed / answered alert, the re-arm and the cool-down (``alert_gate``, one
open row per rule in ``adjustment_suggestions``), a held crossing, the pop-up's quiet time and the published reading. A
trade whose sold legs have different expiries therefore asks each leg's question under an id of its own:
``T-01.x261124`` = rule ``T-01`` for the sold leg(s) expiring 24 Nov 2026. A trade with one expiry keeps the plain id.
Stored in the columns that already exist (no migration): at most ``MAX_LENGTH`` characters, inside the reply's
Identifier pattern. Pure, stdlib only, a leaf: every reader of a rule id asks here, none splits the text itself.
"""
from __future__ import annotations

import datetime
import hashlib
import re
from collections.abc import Collection
from typing import Final

#: ``length(rule_id) BETWEEN 1 AND 40`` (migrations 0031, 0036); a user's own rule id may use all of it
MAX_LENGTH: Final = 40
_LEG: Final = re.compile(r"(?P<rule>.+)\.x(?P<day>[0-9]{6})")
_SUFFIX_LENGTH: Final = 8
_ROOM: Final = MAX_LENGTH - _SUFFIX_LENGTH
_DIGEST_LENGTH: Final = 8


def _short(rule_id: str) -> str:
    """``rule_id`` as it stands before a leg part: itself, or (a user's id too long for one) its start and a digest."""
    if len(rule_id) <= _ROOM:
        return rule_id
    digest = hashlib.sha256(rule_id.encode()).hexdigest()[:_DIGEST_LENGTH]
    return f"{rule_id[:_ROOM - _DIGEST_LENGTH - 1]}-{digest}"


def leg_rule_id(rule_id: str, expiry: datetime.date | None) -> str:
    """``rule_id`` asked of the sold leg(s) of ``expiry``; None = the whole trade: the rule's own id."""
    return rule_id if expiry is None else f"{_short(rule_id)}.x{expiry:%y%m%d}"


def _parts(rule_id: object) -> tuple[str, datetime.date] | None:
    found = _LEG.fullmatch(rule_id) if isinstance(rule_id, str) else None
    if found is None:
        return None
    day = found["day"]
    try:
        return found["rule"], datetime.date(2000 + int(day[:2]), int(day[2:4]), int(day[4:]))
    except ValueError:  # six digits that are no date: a plain id
        return None


def expiry_of(rule_id: object) -> datetime.date | None:
    """The expiry of the sold leg this id is about; None = the whole trade (or no such id)."""
    parts = _parts(rule_id)
    return None if parts is None else parts[1]


def base_of(rule_id: str) -> str:
    """The rule's own id without its leg (a long user id: its shortened form, see ``named_in``)."""
    parts = _parts(rule_id)
    return rule_id if parts is None else parts[0]


def family_of(rule_id: str) -> str:
    """What every id of one rule shares: the plain id (however long) and each leg's id of it give the same text. Two
    ids are of the same rule when this is equal; ``base_of`` alone differs for a user's id too long for a leg part."""
    return _short(base_of(rule_id))


def named_in(rule_id: object, ids: Collection[str]) -> str | None:
    """The one of ``ids`` (rule ids of a plan) that ``rule_id`` is, or is a leg of; None = none of them."""
    if not isinstance(rule_id, str):
        return None
    if rule_id in ids:
        return rule_id
    parts = _parts(rule_id)
    return None if parts is None else next((i for i in ids if _short(i) == parts[0]), None)
