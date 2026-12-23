"""The user's own alert lines a roll must land outside of (ADR-331 (5)).

Spec basis: ADR-331 (5) ("the roll takes the first strike going away from the market that meets the setting AND is
outside them ... the user's own alert settings in force for that strategy and stage, never a number of the system's");
ADR-268 (T-01: spot within X % of a short strike fires at ``<=``); T-03 (a short's delta fires at ``>=``). The values
are read from the playbook in force through the check's own stage and tighten rules (``playbook_eval``), so a roll and
its alert can never disagree. With no playbook, the user's "alert distance with no playbook" preference.
Standard library and Decimal only.
"""
from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation

from ofo.adjustment import playbook_eval as pe
from ofo.adjustment.approaches import AlertLines


def _one(body: Mapping, state: pe.StrategyState, trigger: str) -> Decimal | None:
    try:
        if not body["triggers"][trigger]["on"]:
            return None
        value = pe._limit(pe._context(body, state), trigger)  # noqa: SLF001 - the check's own stage + tighten reading
    except (pe._Missing, KeyError, TypeError, IndexError, InvalidOperation):  # noqa: SLF001
        return None
    return value if isinstance(value, Decimal) else None


def from_playbook(body: Mapping, state: pe.StrategyState) -> AlertLines:
    """The lines of ``body`` at ``state``'s expiry kind, days left and tighten percent."""
    return AlertLines(_one(body, state, "T-01"), _one(body, state, "T-01b"), _one(body, state, "T-03"))
