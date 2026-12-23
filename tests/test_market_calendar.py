"""REQ-056 AC-12 / ADR-119: the market is open only 09:15 to 15:30 IST on an NSE trading day.

Expected values come from NSE's published F&O holiday list (2026 fetched 2026-10-19, 2027 on 2026-12-22, in
ofo/market_calendar.json) and the
ADR: Tue 2026-10-20 is Dussehra (closed), Wed 2026-10-21 is a trading day, Sat/Sun are weekends."""
from __future__ import annotations

import datetime
import json

import pytest
from ofo import market_calendar
from ofo.market_calendar import (
    DATA_FILE,
    MarketStatus,
    calendar_end_warning,
    is_market_open,
    is_order_session_open,
    last_close,
    last_covered_date,
    market_status,
    next_open,
    price_time,
)
from ofo.timeutil import IST


def at(day: int, hour: int, minute: int = 0, second: int = 0, month: int = 10) -> datetime.datetime:
    return datetime.datetime(2026, month, day, hour, minute, second, tzinfo=IST)


def test_ac12_dussehra_tuesday_is_closed_at_ten() -> None:
    """AC-12: Tue 2026-10-20 10:00 IST (Dussehra) is closed, status says holiday."""
    assert market_status(at(20, 10)) is MarketStatus.CLOSED_HOLIDAY
    assert is_market_open(at(20, 10)) is False


def test_ac12_wednesday_ten_is_open() -> None:
    """AC-12: Wed 2026-10-21 10:00 IST is a trading day inside the session."""
    assert is_market_open(at(21, 10)) is True


@pytest.mark.parametrize("when,expected", [
    (at(21, 9, 15, 0), True), (at(21, 9, 14, 59), False), (at(21, 15, 29, 59), True), (at(21, 15, 30, 0), False)])
def test_ac12_session_edges(when: datetime.datetime, expected: bool) -> None:
    """AC-12: 09:15:00 opens, 09:14:59 does not; 15:29:59 is open, 15:30:00 is closed."""
    assert is_market_open(when) is expected


def test_ac12_weekend_is_closed() -> None:
    """AC-12: Sat 2026-10-24 11:00 and Sun 2026-10-25 11:00 are weekend closures."""
    assert market_status(at(24, 11)) is MarketStatus.CLOSED_WEEKEND
    assert market_status(at(25, 11)) is MarketStatus.CLOSED_WEEKEND


def test_ac12_a_utc_instant_is_judged_in_ist() -> None:
    """AC-12: 04:45 UTC on Wed 21 Oct is 10:15 IST (open); 03:30 UTC is 09:00 IST (closed)."""
    utc = datetime.UTC
    assert is_market_open(datetime.datetime(2026, 10, 21, 4, 45, tzinfo=utc)) is True
    assert is_market_open(datetime.datetime(2026, 10, 21, 3, 30, tzinfo=utc)) is False


def test_ac12_year_without_data_is_closed_with_its_own_reason() -> None:
    """AC-12: 2028 has no holiday data -> NO_CALENDAR, not open (fail closed), and no next-open guess."""
    when = datetime.datetime(2028, 1, 5, 10, 0, tzinfo=IST)
    assert market_status(when) is MarketStatus.NO_CALENDAR
    assert is_market_open(when) is False
    assert next_open(when) is None


def test_ac12_next_open_after_the_holiday_and_over_the_weekend() -> None:
    """AC-12: Dussehra Tue 20 Oct -> Wed 21 Oct 09:15; Fri 23 Oct 16:00 -> Mon 26 Oct; Wed 09:00 -> same day 09:15;
    Wed 10:00 (open) -> Thu 09:15; Mon 9 Nov -> Tue 10 Nov is Balipratipada -> Wed 11 Nov."""
    assert next_open(at(20, 10)) == at(21, 9, 15)
    assert next_open(at(23, 16)) == at(26, 9, 15)
    assert next_open(at(21, 9)) == at(21, 9, 15)
    assert next_open(at(21, 10)) == at(22, 9, 15)
    assert next_open(at(9, 10, month=11)) == at(11, 9, 15, month=11)


def test_ac12_next_open_into_a_missing_year_is_unknown() -> None:
    """AC-12: Fri 31 Dec 2027 16:00 -> the next trading day is in 2028, which has no data -> None."""
    assert next_open(datetime.datetime(2027, 12, 31, 16, 0, tzinfo=IST)) is None


def test_ac12_naive_time_is_refused() -> None:
    """AC-12: a naive datetime is refused (no guessing the zone)."""
    with pytest.raises(ValueError):
        market_status(datetime.datetime(2026, 10, 21, 10, 0))  # noqa: DTZ001 - the naive value is the case under test


def test_ac12_data_file_names_source_date_and_the_two_named_holidays() -> None:
    """AC-12 / step 1: the data file carries its source URL, fetch date and each holiday's name."""
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    assert raw["source"].startswith("https://www.nseindia.com/") and raw["fetched"] == "2026-12-22"
    named = dict(raw["holidays"]["2026"])
    assert named["2026-10-20"] == "Dussehra" and named["2026-11-10"] == "Diwali-Balipratipada"


@pytest.mark.parametrize("when,expected", [
    (at(28, 7, 46, 28), at(27, 15, 30)),  # before the open: yesterday's close
    (at(27, 15, 30), at(27, 15, 30)),  # exactly the close: that close
    (at(27, 15, 29, 59), at(26, 15, 30)),  # in hours: the latest close at or before (Mon 26th)
    (at(27, 17, 35, 6), at(27, 15, 30)),  # Kite's post-close stamp
    (at(21, 7, 46), at(19, 15, 30)),  # the day after the Tue 20 Oct Dussehra holiday
    (at(31, 11), at(30, 15, 30)),  # Saturday
    (at(1, 8, month=11), at(30, 15, 30)),  # Sunday
])
def test_last_close_is_the_mirror_of_next_open(when, expected) -> None:
    """GC-BM F-19 (ADR-200 (2)): 15:30 IST of the latest trading day whose close is at or before ``when``."""
    assert last_close(when) == expected


def test_last_close_and_price_time_without_calendar_data_are_none() -> None:
    jan = datetime.datetime(2028, 1, 3, 7, 46, tzinfo=IST)
    assert last_close(jan) is None and price_time(jan) is None
    assert price_time(at(28, 10)) == at(28, 10)  # in hours: the time itself


# ---- GC-ICSAFE c28 / c29 (issue #686): the calendar warns before it runs out, and names a year it lacks ------------
END_2027 = datetime.date(2027, 12, 31)


def test_c28_the_real_calendar_ends_on_the_last_day_of_its_last_year() -> None:
    assert last_covered_date() == END_2027


@pytest.mark.parametrize(("today", "warns"), [
    (datetime.date(2026, 12, 31), False),  # 2027 is loaded: the 2026 year end no longer warns
    (datetime.date(2027, 11, 30), False),  # 31 days before the end
    (datetime.date(2027, 12, 1), True),  # exactly 30 days before the end
    (datetime.date(2027, 12, 2), True),
    (END_2027, True),
    (datetime.date(2028, 1, 1), True),  # past the end: still answers
    (datetime.date(2028, 1, 3), True),
])
def test_c28_warning_window_boundaries(today: datetime.date, warns: bool) -> None:
    assert calendar_end_warning(today) == (END_2027 if warns else None)


def test_c28_an_empty_calendar_has_no_end_and_does_not_raise() -> None:
    """No years listed: no end to warn about (every date already reads NO_CALENDAR)."""
    assert last_covered_date({}) is None
    assert calendar_end_warning(datetime.date(2027, 12, 2), {}) is None


def test_c28_an_unreadable_calendar_file_has_no_end_and_does_not_raise(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(market_calendar, "DATA_FILE", tmp_path / "absent.json")
    market_calendar._load.cache_clear()
    try:
        assert last_covered_date() is None
        assert calendar_end_warning(datetime.date(2027, 12, 2)) is None
    finally:
        market_calendar._load.cache_clear()


def test_c29_a_date_after_the_listed_year_reads_no_calendar_not_closed() -> None:
    when = datetime.datetime(2028, 1, 3, 11, 30, tzinfo=IST)
    assert market_status(when) is MarketStatus.NO_CALENDAR
    assert market_status(when) is not MarketStatus.CLOSED_HOLIDAY


# ---- issue #686: the 2027 list (NSE circular of 22 Dec 2026, FAOP78112) ----------------------------------------------
SATURDAY = 5  # date.weekday()
HOLIDAYS_2027_WEEKDAYS = ("01-26", "03-10", "03-22", "03-26", "04-14", "04-15", "04-19", "05-17", "06-16", "10-29")


def test_686_monday_4_january_2027_is_open() -> None:
    when = datetime.datetime(2027, 1, 4, 11, 30, tzinfo=IST)
    assert market_status(when) is MarketStatus.OPEN


@pytest.mark.parametrize("day", HOLIDAYS_2027_WEEKDAYS)
def test_686_each_weekday_holiday_of_2027_is_closed(day: str) -> None:
    when = datetime.datetime.combine(datetime.date.fromisoformat(f"2027-{day}"), datetime.time(11, 30), IST)
    assert when.weekday() < SATURDAY
    assert market_status(when) is MarketStatus.CLOSED_HOLIDAY


def test_686_2027_has_exactly_these_weekday_holidays() -> None:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    weekdays = [d[5:] for d, _ in raw["holidays"]["2027"] if datetime.date.fromisoformat(d).weekday() < SATURDAY]
    assert tuple(weekdays) == HOLIDAYS_2027_WEEKDAYS


def test_686_next_open_crosses_the_year_end() -> None:
    """Thu 31 Dec 2026 16:00 -> Fri 1 Jan 2027 09:15 (NSE lists no 1 January holiday)."""
    assert next_open(at(31, 16, month=12)) == datetime.datetime(2027, 1, 1, 9, 15, tzinfo=IST)


# ---- issue #530: special sessions (NSE/FAOP/76940: Muhurat, Sun 2026-11-08, 14:20 to 15:40 IST) ----------
def muhurat(hour: int, minute: int = 0, second: int = 0) -> datetime.datetime:
    return datetime.datetime(2026, 11, 8, hour, minute, second, tzinfo=IST)


@pytest.mark.parametrize(("when", "expected"), [
    (muhurat(14, 19, 59), False), (muhurat(14, 20), True), (muhurat(14, 30), True),
    (muhurat(15, 39, 59), True), (muhurat(15, 40), False),
])
def test_530_the_muhurat_session_reads_open_from_1420_to_1540(when: datetime.datetime, expected: bool) -> None:
    assert is_market_open(when) is expected
    assert (market_status(when) is MarketStatus.OPEN) is expected


@pytest.mark.parametrize("when", [muhurat(14, 30), muhurat(15, 35), muhurat(11, 0)])
def test_530_a_special_session_never_opens_the_order_gates(when: datetime.datetime) -> None:
    """ADR-119: Execute and every order gate stay 09:15-15:30 on normal trading days."""
    assert is_order_session_open(when) is False


def test_530_the_order_session_is_the_normal_one() -> None:
    assert is_order_session_open(at(21, 10)) is True
    assert is_order_session_open(at(21, 15, 30)) is False


def test_530_a_special_session_is_not_a_trading_day() -> None:
    day = datetime.date(2026, 11, 8)
    assert market_calendar.is_trading_day(day) is False
    assert market_calendar.session_close_on(day) == datetime.time(15, 40)
    assert market_calendar.session_close_on(datetime.date(2026, 11, 9)) == datetime.time(15, 30)


def test_530_a_price_after_the_session_belongs_to_its_close() -> None:
    close = muhurat(15, 40)
    assert market_calendar.last_close(muhurat(15, 40)) == close
    assert market_calendar.price_time(muhurat(20, 0)) == close
    assert market_calendar.price_time(datetime.datetime(2026, 11, 9, 9, 0, tzinfo=IST)) == close
    assert market_calendar.price_time(muhurat(15, 35)) == muhurat(15, 35)  # inside: the price's own time
    assert market_calendar.last_close(muhurat(14, 30)) == datetime.datetime(2026, 11, 6, 15, 30, tzinfo=IST)


def test_530_next_open_stays_the_next_order_session_and_next_live_open_names_the_special_one() -> None:
    monday = datetime.datetime(2026, 11, 9, 9, 15, tzinfo=IST)
    assert next_open(muhurat(10, 0)) == monday
    assert next_open(muhurat(16, 0)) == monday
    assert market_calendar.next_live_open(muhurat(10, 0)) == muhurat(14, 20)
    assert market_calendar.next_live_open(muhurat(14, 30)) == monday


def test_530_no_timing_is_invented_for_the_2027_muhurat() -> None:
    assert is_market_open(datetime.datetime(2027, 10, 29, 18, 30, tzinfo=IST)) is False
