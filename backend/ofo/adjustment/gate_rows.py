"""The plain data shapes of the alert gate: the stored-record rows it restores from (ADR-237 (5)) and the Preset.
Imports nothing from the gate, so the storage and settings layers can use them without pulling the gate in (the
risk-exit modules must not reach the gate: REQ-170 AC-5)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class GateRow:
    """The last stored record of one rule (ADR-237 (5)): when it opened, its threshold, and its outcome."""

    rule_id: str
    at: datetime
    threshold: Decimal | None
    dismissed: bool
    open: bool
    #: the stored record's id (#639 item 2: a dismiss read on the rebuild matches THIS record, never the rule); None =
    #: not known (a caller without ids), and a dismiss without an id matches nothing in the worker
    id: int | None = None
    #: ADR-330 (3): the open record says "no longer true since" (stored), so a restart knows it is stopped
    stopped: bool = False


@dataclass(frozen=True)
class GateRows:
    """What `restore` needs: the last record per rule and the count of records opened on `today` (IST)."""

    last: tuple[GateRow, ...]
    opened_today: int  # the records of whole-trade rules (every record, on a trade with one expiry)
    #: ADR-360 (8): the records about one sold leg's expiry, counted for that expiry alone: (expiry, count)
    legs: tuple[tuple[date, int], ...] = ()


@dataclass(frozen=True)
class Preset:
    candle: timedelta
    cooldown: timedelta
    rearm_fraction: Decimal
    daily_cap: int
    quiet_until: time
