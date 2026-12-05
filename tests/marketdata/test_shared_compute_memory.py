"""Issue #888: the shared cache is bounded by TIME and SIZE, not only by entry count.

Each key carries the whole option chain plus the snapshot instant, which moves every tick, so nearly every call is a new
entry; a count-only cap let chain-sized keys pile up (+40 MB in 13 min measured on 5 Dec). Eviction only ever costs a
recompute: the answers are unchanged."""
import datetime
import gc
import time
import tracemalloc
from decimal import Decimal

import pytest
from ofo.marketdata import shared_compute
from ofo.marketdata.shared_compute import FeedScope, SharedCompute

HELD_LIMIT, CAP_LIMIT, DEFAULT_WINDOW = 5_000_000, 2_000, 60.0
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
T0 = datetime.datetime(2026, 12, 5, 9, 20, tzinfo=IST)
STRIKES, CALLS, TICK, WINDOW = 300, 4_000, 0.05, 10.0  # 4,000 distinct ticks, 0.05 s apart (200 s), 10 s window


def chain(n: int) -> tuple:
    """A realistic chain argument: 300 strikes x (strike, ce, pe, iv) Decimals; prices move with n."""
    return tuple((Decimal(20000 + 50 * i), Decimal(100 + n % 97 + i) / 8, Decimal(90 + n % 89 + i) / 8,
                  Decimal(n % 13 + i) / 100) for i in range(STRIKES))


def fn_chain(rows: tuple) -> int:
    return len(rows)


class _Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch):
    c = _Clock()
    monkeypatch.setattr(time, "monotonic", c)
    return c


def test_entries_older_than_the_window_are_gone_and_memory_stays_bounded(clock):
    cache = SharedCompute(max_age=WINDOW)
    scope = FeedScope(cache, "user-1")
    window = WINDOW
    tracemalloc.start()
    try:
        peak_len = 0
        for n in range(CALLS):
            clock.now += TICK
            instant = T0 + datetime.timedelta(milliseconds=10 * n)
            assert scope.call(("NIFTY", None, instant, None), fn_chain, chain(n)) == STRIKES
            peak_len = max(peak_len, len(cache))
        # (a) the count is tied to age: no more than one window of ticks (+1), never the 4,000 inserted
        assert peak_len <= window / TICK + 1
        clock.now += window + 1
        scope.call(("NIFTY", None, T0, None), fn_chain, chain(0))
        assert len(cache) == 1  # everything older than the window went on the next call
        gc.collect()
        # (b) after the loop only the one fresh entry is held (~0.37 MB measured), not 4,000 (~1.4 GB)
        used = tracemalloc.get_traced_memory()[0]
    finally:
        tracemalloc.stop()
    assert used < HELD_LIMIT, f"{used} bytes still held"


def test_repeated_identical_key_within_the_window_is_still_a_hit(clock):
    cache = SharedCompute(max_age=WINDOW)
    scope = FeedScope(cache, "user-1")
    for _ in range(3):
        clock.now += 1
        scope.call(("NIFTY", None, T0, None), fn_chain, chain(1))
    assert cache.computations == 1


def test_default_bounds_follow_the_measured_entry_size():
    # a chain-sized entry measured ~365 KB (300 strikes x 4 Decimals): 2,000 of them is ~0.7 GB worst case, not 7 GB
    assert shared_compute.DEFAULT_MAX_ENTRIES <= CAP_LIMIT
    assert shared_compute.DEFAULT_MAX_AGE_SECONDS == DEFAULT_WINDOW
    assert SharedCompute()._max_age == DEFAULT_WINDOW
