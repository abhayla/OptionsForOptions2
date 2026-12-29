"""ADR-330 (7): the plan's time exit, any trading day. Pure: today and the IST clock are passed in, never read."""
from __future__ import annotations

import datetime
import re
from collections.abc import Mapping
from typing import Final

from ofo.market_calendar import MarketStatus, session_status
from ofo.timeutil import IST

ON_EXPIRY: Final = "expiry"  # the stored `on` for "blank date = expiry day" (Q9)


CLOCK: Final = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")  # one home: the save and the readers share it
DATE: Final = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def is_hhmm(text: str) -> bool:
    return CLOCK.fullmatch(text) is not None


def day_of(text: str) -> datetime.date | None:
    if DATE.fullmatch(text) is None:
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def time_exit_parts(raw: object) -> tuple[str, str] | None:
    """(at "HH:MM", on "expiry" | "YYYY-MM-DD") of a stored guard; a plain "HH:MM" reads as on expiry (no data
    migration). Anything else (absent, empty, unreadable) -> None: no time exit, never a guess."""
    if isinstance(raw, str):
        return (raw, ON_EXPIRY) if is_hhmm(raw) else None
    if isinstance(raw, Mapping):
        at, on = raw.get("at"), raw.get("on") or ON_EXPIRY
        if isinstance(at, str) and is_hhmm(at) and isinstance(on, str) and (on == ON_EXPIRY or day_of(on) is not None):
            return at, on
    return None


def _exchange_closed(day: datetime.date) -> bool:
    """The calendar positively says ``day`` is a weekend or a holiday (a year with no data is not judged)."""
    noon = datetime.datetime.combine(day, datetime.time(12, 0), IST)
    return session_status(noon) in (MarketStatus.CLOSED_WEEKEND, MarketStatus.CLOSED_HOLIDAY)


def passed_day(today: datetime.date | None, on: datetime.date | None) -> datetime.date | None:
    """``on`` when it has passed and ``today`` is a trading day (ADR-351); else None."""
    if today is None or on is None or not on < today or _exchange_closed(today):
        return None
    return on


def time_exit_due(today: datetime.date | None, now_hhmm: str | None, on: datetime.date | None, at: str, *,
                  tell_missed: bool) -> bool:
    """Met on the chosen day at or after ``at``; and, when ``tell_missed``, on every later trading day (the day passed
    with no check, ADR-351: the gate raises it once), never on a later day the market is closed, never before the day.
    ``tell_missed`` is the user's ``adjustments.missed_time_exit`` (ADR-358; "Stay quiet" = False). ``on`` is the
    resolved day (the legs' expiry for "expiry"); an unknown day or clock is never met."""
    if today is None or now_hhmm is None or on is None:
        return False
    if today == on:
        return now_hhmm >= at
    return tell_missed and passed_day(today, on) is not None


def resolve_on(on: str, expiry: datetime.date | None) -> datetime.date | None:
    """The day a stored ``on`` means: "expiry" -> the legs' nearest expiry (None when not known)."""
    return expiry if on == ON_EXPIRY else day_of(on)
