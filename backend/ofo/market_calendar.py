"""Is the NSE derivatives market open? (ADR-119, REQ-056 AC-12): 09:15 to 15:30 IST on a trading day.

Adapted from abhayla/algochanakya@bf9faf7 backend/app/utils/market_hours.py (legacy-reuse row M2). Changes: the caller
passes the time (no wall clock in the domain); the holidays are dated data (``market_calendar.json``, NSE's own F&O
list with its source and fetch date; the legacy file's hard-coded list was wrong for 2026: it had no 20 Oct Dussehra);
a year with no data is its own answer (``NO_CALENDAR``), never "open".

Standard library only. The session times are ``ofo.timeutil.SESSION_OPEN`` / ``SESSION_CLOSE``.

Two questions, two answers (#530). LIVE (``market_status`` / ``is_market_open``, ``price_time``, ``last_close``): is the
exchange trading, so also inside a dated special session (NSE muhurat or other), on a holiday or weekend too. ORDERS
(``session_status`` / ``is_order_session_open``, ``is_trading_day``, ``next_open``): the normal 09:15-15:30 session on a
trading day only, which a special session never opens (ADR-119).
"""
from __future__ import annotations

import datetime
import json
import re
from enum import Enum, unique
from functools import lru_cache
from pathlib import Path
from typing import Final

from ofo.timeutil import IST, SESSION_CLOSE, SESSION_OPEN

DATA_FILE: Final = Path(__file__).with_name("market_calendar.json")
#: How far ``next_open`` looks ahead before giving up (longer than any real run of closed days).
_LOOKAHEAD_DAYS: Final = 14
_SATURDAY: Final = 5
_YEAR_DIGITS: Final = 4
_ROW_LEN: Final = 2  # [date, name]
#: How many days before the calendar's last day the end-of-calendar warning starts.
_END_WARNING_DAYS: Final = 30

Holidays = dict[int, frozenset[datetime.date]]


@unique
class MarketStatus(Enum):
    OPEN = "OPEN"
    CLOSED_HOURS = "CLOSED_HOURS"
    CLOSED_WEEKEND = "CLOSED_WEEKEND"
    CLOSED_HOLIDAY = "CLOSED_HOLIDAY"
    NO_CALENDAR = "NO_CALENDAR"  # no holiday data for that year: unknown, treated as closed


class CalendarError(ValueError):
    """The data file is missing, unreadable or malformed. Callers treat it as "no calendar" (fail closed)."""


Windows = dict[datetime.date, tuple[tuple[datetime.time, datetime.time], ...]]


class _Calendar(dict):
    """The file's holidays by year, carrying its special sessions. A plain dict (a test's) has none."""

    def __init__(self, holidays: Holidays, special: Windows) -> None:
        super().__init__(holidays)
        self.special = special


_TOP_KEYS: Final = frozenset({"source", "fetched", "segment", "note", "holidays", "special_sessions"})
_SPECIAL_KEYS: Final = frozenset({"date", "open", "close", "source"})
_HHMM: Final = re.compile(r"\d\d:\d\d")


def _parse_special(rows: object, holidays: Holidays) -> Windows:
    if not isinstance(rows, list):
        raise CalendarError("special_sessions is not a list")
    windows: Windows = {}
    for row in rows:
        if (not isinstance(row, dict) or row.keys() != _SPECIAL_KEYS
                or not all(isinstance(x, str) and x for x in row.values())):
            raise CalendarError(f"special session {row!r} is not date, open, close, source")
        day = datetime.date.fromisoformat(row["date"])
        if day.year not in holidays:
            raise CalendarError(f"special session {day}: its year has no holiday list")
        if not (_HHMM.fullmatch(row["open"]) and _HHMM.fullmatch(row["close"])):
            raise CalendarError(f"special session {day}: times must be HH:MM")
        opens, closes = datetime.time.fromisoformat(row["open"]), datetime.time.fromisoformat(row["close"])
        if opens >= closes:
            raise CalendarError(f"special session {day}: opens at or after its close")
        if any(opens < c and o < closes for o, c in windows.get(day, ())):
            raise CalendarError(f"special session {day}: two sessions overlap")
        windows[day] = (*windows.get(day, ()), (opens, closes))
    return windows


def _parse_year(key: object, rows: object) -> tuple[int, frozenset[datetime.date]]:
    if not isinstance(key, str) or not key.isdigit() or len(key) != _YEAR_DIGITS:
        raise CalendarError(f"year key {key!r} is not a four-digit year")
    year = int(key)
    if not isinstance(rows, list) or not rows:
        raise CalendarError(f"year {year} has no holiday rows")
    days: set[datetime.date] = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != _ROW_LEN or not all(isinstance(x, str) and x for x in row):
            raise CalendarError(f"year {year}: row {row!r} is not [date, name]")
        day = datetime.date.fromisoformat(row[0])
        if day.year != year:
            raise CalendarError(f"year {year}: {day} is outside its year")
        if day in days:
            raise CalendarError(f"year {year}: {day} is listed twice")
        days.add(day)
    return year, frozenset(days)


@lru_cache(maxsize=1)
def _load() -> Holidays:
    """Validated holiday data; ANY problem raises ``CalendarError`` (never a bare KeyError/JSON error)."""
    try:
        raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not raw.keys() <= _TOP_KEYS or not isinstance(raw.get("holidays"), dict):
            raise CalendarError("calendar file has unknown keys or no holidays object")
        if not raw["holidays"]:
            raise CalendarError("calendar file lists no years")
        holidays = dict(_parse_year(k, v) for k, v in raw["holidays"].items())
        return _Calendar(holidays, _parse_special(raw.get("special_sessions", []), holidays))
    except CalendarError:
        raise
    except (OSError, ValueError, TypeError) as exc:  # unreadable file, bad JSON, bad date
        raise CalendarError(str(exc)) from exc


def _table(holidays: Holidays | None) -> Holidays:
    """``holidays`` for tests; production reads the file. A bad file is an EMPTY table: every year answers
    NO_CALENDAR (the gate's "unconfirmed" block), never an exception."""
    if holidays is not None:
        return holidays
    try:
        return _load()
    except CalendarError:
        return {}


def _day_status(day: datetime.date, holidays: Holidays) -> MarketStatus | None:
    """The day-level closure (None = a trading day), or NO_CALENDAR when the year has no data."""
    if day.year not in holidays:
        return MarketStatus.NO_CALENDAR
    if day.weekday() >= _SATURDAY:
        return MarketStatus.CLOSED_WEEKEND
    if day in holidays[day.year]:
        return MarketStatus.CLOSED_HOLIDAY
    return None


def last_covered_date(holidays: Holidays | None = None) -> datetime.date | None:
    """31 December of the last year the calendar lists; None when it lists none (empty or unreadable file)."""
    table = _table(holidays)
    return datetime.date(max(table), 12, 31) if table else None


def calendar_end_warning(today: datetime.date, holidays: Holidays | None = None) -> datetime.date | None:
    """The calendar's last covered date when ``today`` is within 30 days of it or past it, else None. None also when
    the calendar lists no year: every date then reads ``NO_CALENDAR`` already, so there is no end to warn about."""
    end = last_covered_date(holidays)
    if end is None or (end - today).days > _END_WARNING_DAYS:
        return None
    return end


def _local(now: datetime.datetime) -> datetime.datetime:
    if not isinstance(now, datetime.datetime) or now.utcoffset() is None:
        raise ValueError(f"now must be a timezone-aware datetime, got {now!r}")
    return now.astimezone(IST)


def _windows(table: Holidays, day: datetime.date) -> tuple[tuple[datetime.time, datetime.time], ...]:
    """The special sessions of ``day``: none for a plain dict or a bad file (fail closed)."""
    return getattr(table, "special", {}).get(day, ())


def session_status(now: datetime.datetime, holidays: Holidays | None = None) -> MarketStatus:
    """The NORMAL session's status at ``now``: special sessions are ignored. Order gates, trading days and expiry use
    this one (ADR-119)."""
    local = _local(now)
    closed = _day_status(local.date(), _table(holidays))
    if closed is not None:
        return closed
    return MarketStatus.OPEN if SESSION_OPEN <= local.time() < SESSION_CLOSE else MarketStatus.CLOSED_HOURS


def market_status(now: datetime.datetime, holidays: Holidays | None = None) -> MarketStatus:
    """The LIVE status at ``now`` (timezone-aware, any zone): ``session_status``, and OPEN inside a special session.
    ``holidays`` is for tests; production reads the data file."""
    local = _local(now)
    table = _table(holidays)
    status = session_status(local, table)
    if status is not MarketStatus.NO_CALENDAR and any(o <= local.time() < c for o, c in _windows(table, local.date())):
        return MarketStatus.OPEN
    return status


def is_market_open(now: datetime.datetime, holidays: Holidays | None = None) -> bool:
    """Is the exchange trading (prices are live)? NOT the order gate: see ``is_order_session_open``."""
    return market_status(now, holidays) is MarketStatus.OPEN


def is_order_session_open(now: datetime.datetime, holidays: Holidays | None = None) -> bool:
    """THE order gate's market question (ADR-119): 09:15-15:30 IST on a normal trading day, never a special session."""
    return session_status(now, holidays) is MarketStatus.OPEN


def is_trading_day(day: datetime.date, holidays: Holidays | None = None) -> bool:
    """True when the exchange is open at midday of ``day`` (the calendar's own answer, no history reader)."""
    return is_order_session_open(datetime.datetime.combine(day, datetime.time(12, 0), IST), holidays)


def session_close_on(day: datetime.date, holidays: Holidays | None = None) -> datetime.time:
    """The latest time trading ends on ``day``, special sessions included; 15:30 when it has no session."""
    table = _table(holidays)
    closes = [c for _o, c in _windows(table, day)]
    if _day_status(day, table) is None:
        closes.append(SESSION_CLOSE)
    return max(closes, default=SESSION_CLOSE)


def after_close_before_settlement(now: datetime.datetime, settle_from: datetime.time,
                                  holidays: Holidays | None = None) -> bool:
    """GC-ICLIVE D-64: the ONE answer to "the market has closed today and the expiring legs have not settled yet": a
    trading day, at or after the 15:30 close and before ``settle_from`` (the paper settlement time in force, 15:45)."""
    local = _local(now)
    return session_status(now, holidays) is MarketStatus.CLOSED_HOURS and SESSION_CLOSE <= local.time() < settle_from


def session_open(now: datetime.datetime, holidays: Holidays | None = None) -> datetime.datetime | None:
    """The first time prices started on ``now``'s India day (09:15 on a trading day, or a special session's own open);
    None when that day has no session or the calendar cannot say."""
    local = _local(now)
    table = _table(holidays)
    status = _day_status(local.date(), table)
    if status is MarketStatus.NO_CALENDAR:
        return None
    opens = [o for o, _c in _windows(table, local.date())] + ([SESSION_OPEN] if status is None else [])
    return datetime.datetime.combine(local.date(), min(opens), IST) if opens else None


def next_open(now: datetime.datetime, holidays: Holidays | None = None) -> datetime.datetime | None:
    """The next order session: 09:15 IST after ``now`` on a trading day (special sessions ignored);
    None when the search reaches a year with no data (the answer
    would be a guess)."""
    local = _local(now)
    table = _table(holidays)
    for offset in range(_LOOKAHEAD_DAYS + 1):
        day = local.date() + datetime.timedelta(days=offset)
        status = _day_status(day, table)
        if status is MarketStatus.NO_CALENDAR:
            return None
        opens = datetime.datetime.combine(day, SESSION_OPEN, IST)
        if status is None and opens > local:
            return opens
    return None


def next_live_open(now: datetime.datetime, holidays: Holidays | None = None) -> datetime.datetime | None:
    """The next time prices start: ``next_open`` or an earlier special session's open. None as ``next_open``."""
    local = _local(now)
    table = _table(holidays)
    normal = next_open(local, table)
    if normal is None:
        return None
    special = (datetime.datetime.combine(day, o, IST) for day, windows in getattr(table, "special", {}).items()
               for o, _c in windows)
    return min([normal, *(s for s in special if local < s)])


def last_close(now: datetime.datetime, holidays: Holidays | None = None) -> datetime.datetime | None:
    """The latest close at or before ``now`` (ADR-200 (2)): 15:30 IST of a trading day, or a special session's close;
    None when the search reaches a year with no data (the answer would be a guess)."""
    local = _local(now)
    table = _table(holidays)
    for offset in range(_LOOKAHEAD_DAYS + 1):
        day = local.date() - datetime.timedelta(days=offset)
        status = _day_status(day, table)
        if status is MarketStatus.NO_CALENDAR:
            return None
        times = [c for _o, c in _windows(table, day)] + ([SESSION_CLOSE] if status is None else [])
        closes = [at for at in (datetime.datetime.combine(day, t, IST) for t in times) if at <= local]
        if closes:
            return max(closes)
    return None


def price_time(at: datetime.datetime, holidays: Holidays | None = None) -> datetime.datetime | None:
    """ADR-200 (2): the time a price seen at ``at`` was made. In market hours (special sessions included) that
    is ``at`` itself; outside them it
    is the close of the session the price belongs to (``last_close``), or None when the calendar cannot say."""
    if is_market_open(at, holidays):
        return at
    return last_close(at, holidays)


__all__ = [
    "DATA_FILE",
    "CalendarError",
    "MarketStatus",
    "after_close_before_settlement",
    "calendar_end_warning",
    "is_market_open",
    "is_order_session_open",
    "is_trading_day",
    "last_close",
    "last_covered_date",
    "market_status",
    "next_live_open",
    "next_open",
    "price_time",
    "session_close_on",
    "session_status",
]
