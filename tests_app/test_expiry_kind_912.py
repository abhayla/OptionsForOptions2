"""#912: a month whose own future is missing never reads as weekly; only currently listed futures count. No database."""
from __future__ import annotations

import datetime
from types import SimpleNamespace

from ofo_app.adjustment_readers import expiry_kind_of, stored_kind

D = datetime.date
NOV, DEC, JAN = D(2026, 11, 24), D(2026, 12, 29), D(2027, 1, 26)


def test_a_month_whose_own_future_is_missing_is_not_known_never_weekly():
    futures = frozenset({NOV, JAN})  # December's own future is missing, a later one is listed
    assert expiry_kind_of(DEC, [], futures, None) == ""
    assert expiry_kind_of(D(2026, 12, 8), [], futures, None) == ""  # nothing says which December date is the monthly


def test_with_the_month_future_listed_the_kinds_are_unchanged():
    futures = frozenset({NOV, DEC, JAN})
    assert expiry_kind_of(DEC, [], futures, None) == "monthly"
    assert expiry_kind_of(D(2026, 12, 8), [], futures, None) == "weekly"
    assert expiry_kind_of(D(2027, 3, 30), [], futures, None) == ""


def _entry(expiry, listed):
    return SimpleNamespace(currently_listed=listed,
                           contract=SimpleNamespace(name="NIFTY", expiry=expiry, is_future=lambda: True))


async def test_a_future_no_longer_listed_does_not_count():
    async def load(_db):
        return SimpleNamespace(all_entries=lambda: [_entry(D(2026, 12, 8), False), _entry(DEC, True)])

    assert await stored_kind(None, "NIFTY", D(2026, 12, 8), load=load, scn=SimpleNamespace(data={})) == "weekly"
