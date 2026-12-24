"""D-67 (ADR-326 (5)): when an adjustment pop-up is raised. The ONE place that decides it; the reply of
GET /adjustment-opportunities carries the answer (``popup_due``) and the browser only obeys it.

A rule that was already true when the trade was entered is not raised as a pop-up in the first 5 minutes after entry
(the figure of the REQ-170 alert cool-down). After that, if it is still open, it is raised as before. A rule that became
true after entry is raised at once. Only the pop-up waits: the record, its rule and the bell's count are unchanged.

"Already true at entry" (owner, 25 Nov 2026: any rule first found true within 5 minutes of entry, never seen false) =
- ``seen_clear`` False: no check has ever found the rule false (``playbook_store.rule_states``);
- the record opened (``shown_at``) 0 to under 5 minutes after the strategy's entry (its first order,
  ``adjustment_readers.entered_at``);
- and now is before entry + 5 minutes.

Every answer state that is not that: entry time unknown, rule memory absent, a clock that does not
agree (record before entry, no time zone) -> due at once. Fail open toward telling the trader: a pop-up that comes
early costs a glance, one that never comes costs a missed adjustment. ``now`` is the app clock the order times were
written with (the scenario's clock in scenario mode), never the real one.
"""
from __future__ import annotations

import datetime
from collections.abc import Mapping
from decimal import Decimal
from typing import Final

#: ADR-326 (5), REQ-170 cool-down: the same 5 minutes (the default of the user's setting, ADR-358)
QUIET_PERIOD = datetime.timedelta(minutes=5)
SETTING: Final = "adjustments.entry_quiet_minutes"
MAX_MINUTES: Final = 375  # one trading day; the registry's own maximum


def quiet_period(values: Mapping[str, Decimal] | None) -> datetime.timedelta:
    """ADR-358: the trade owner's quiet period after entry. Absent or unreadable -> ``QUIET_PERIOD``, never a raise."""
    raw = None if values is None else values.get(SETTING)
    if isinstance(raw, Decimal) and raw.is_finite() and 0 <= raw <= MAX_MINUTES and raw == int(raw):
        return datetime.timedelta(minutes=int(raw))
    return QUIET_PERIOD


def hold_period(quiet: datetime.timedelta, *, plan_exit: bool) -> datetime.timedelta:
    """ADR-358, ADR-330 (47): how long after entry a rule is held. THE one function every hold goes through (the alert
    gate and the pop-up): the user's ``quiet`` period, and for a plan exit (every loss stop is one) never longer than
    ``QUIET_PERIOD``, whatever the setting. A mixed rule that carries an exit is a plan exit."""
    return min(quiet, QUIET_PERIOD) if plan_exit else quiet


def _aware(*times: datetime.datetime | None) -> bool:
    return all(isinstance(t, datetime.datetime) and t.tzinfo is not None for t in times)


def popup_due(*, entry_at: datetime.datetime | None, shown_at: datetime.datetime, seen_clear: bool | None,
              now: datetime.datetime, quiet: datetime.timedelta = QUIET_PERIOD) -> bool:
    """True when the pop-up for this open record is raised now."""
    if entry_at is None or seen_clear is None or seen_clear:
        return True  # unknown entry, unknown memory, or the rule was false at a check after entry: at once
    if not _aware(entry_at, shown_at, now):
        return True
    opened_after = shown_at - entry_at
    if opened_after < datetime.timedelta(0) or opened_after >= quiet:
        return True  # not a rule that was true at entry (or another clock): as before
    return now >= entry_at + quiet
