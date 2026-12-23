"""Issue #530: the close writer at a special session's close. The table's CHECK (migration 0059) stops feed rows at
15:30, so at 15:40 on 8 Nov 2026 the writer writes nothing (as before #530), never a partial set of the rows that
happen to be older than 15:30."""
from __future__ import annotations

import asyncio
import datetime

from ofo.timeutil import IST
from ofo_app.last_close_store import CloseWriter


class _Store:
    def write_closes(self, rows):
        raise AssertionError(f"nothing may be written: {rows}")


class _Book:
    def quotes(self, now):
        raise AssertionError("the book is not read for a special close")


def test_530_no_row_is_written_at_the_muhurat_close() -> None:
    book = _Book()
    writer = CloseWriter(_Store(), lambda: book)

    async def run() -> list:
        return [await writer.step(datetime.datetime(2026, 11, 8, h, m, tzinfo=IST)) for h, m in ((14, 0), (15, 41))]

    assert asyncio.run(run()) == [None, None]
    assert writer.counters == {"written": 0, "skipped_rows": 0, "errors": 0}
