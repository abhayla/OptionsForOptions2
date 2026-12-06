# Defect answer: adjustment-approaches answers "spot None" while the feed is healthy (3 Nov 2026, 10:57 IST)

Spec basis: ADR-212 / REQ-155 AC-5 (one spot resolver, fail closed on a future-dated reading); finding
`freshness-judged-on-request-start-clock` (19 Oct, REQ-049). Whether the spec wants a skew tolerance on the spot
resolver: silent; I reuse the Execute gate's rule (-2 s skew, 60 s stale) from PR #427.

## 1. Root cause (one sentence)
`read_market` (backend/ofo_app/adjustment_readers.py:261) reads `now = ctx.clock()` first, then waits on slow reads
(`chain_quotes`, up to LEG_WAIT_S = 3 s) and reads the feed spot after that, and the route then awaits the REST quote
and calls `resolve_spot(..., now=market.now)` (routes/adjustment.py:399); the strict `at > now` rule in
`spot_source._time_problem` (no skew) refuses every reading stamped after that early `now` as `tick_in_future`:
the same defect class as the 19 Oct finding, in a second route.
Evidence: `tick_in_future` in the notes while GET /api/market/indices served NIFTY at 10:57:56 the same minute.

## 2. Class and size
Class: a "not in the future / fresh" judgement of a live reading against a `now` captured BEFORE the slow reads that
produce (or follow) the reading. The 19 Oct fix guarded only the Execute gate; its note says "Not covered: other routes
that read a request clock before slow calls".
Size, counted:
```
grep -rn "resolve_spot(" backend/ofo_app --include=*.py | wc -l      -> 5 call sites
grep -rn "now=market.now" backend/ofo_app --include=*.py | wc -l      -> 4 (all routes)
```
- routes/adjustment.py:399, routes/adjustment_check.py:201, routes/adjustment_plan.py:246, routes/playbooks.py:408:
  `now=market.now` (clock read at the start of `read_market`), and the REST reading is fetched after it, so its stamp
  is later than `now` by construction.
- background.py:328: `now=now` from the cycle, same pattern if `now` is read before the price read (not verified).
- alert_style.py also calls `market_reader`; any later use of `market.now` as a judge is exposed.
- Wider audit: 64 `clock()` reads in ofo_app (clock, then await, then compare).
All four routes share the one resolver, so one fix covers them; the Execute gate was fixed separately.

## 3. Failing test first
File: `tests_app/test_spot_clock_after_reads.py` (no database; `python -m pytest -c pytest-app.ini <file> -q`).
Asserts:
 a. `resolve_spot` with a feed tick 1 s after `now` returns the value, source `feed`.
 b. same for a REST reading 2 s after `now`.
 c. a reading 3 s after `now` is still refused (`tick_in_future`); a feed older than the stale window is still refused.
 d. Route level: call `adjustment_approaches` with a `MarketContext` whose `clock` advances 1 s per call, a feed stamped
    at the later reading and a REST reader stamped later; assert `body["spot"]["value"]` is not None. This is the real
    regression guard (replay seams pin the clock after the frame, so they never showed it). Parametrise over the four
    routes.
Red now: I ran a. and b. against the current code (file in my outputs folder, test_spot_after_slow_reads.py, not in REPO):
```
E   assert None == Decimal('23658.75')      (twice)
2 failed in 0.06s
```
Test d prints red the same way: `spot.value None, reasons feed: tick_in_future`.

## 4. Fix for the class
- Judge on a clock read AFTER all readings arrive: in each of the 4 routes take `checked_at = ctx.clock()` after
  `await rest_reader(...)` and pass it to `resolve_spot`; keep `market.now` only for start-time uses (year fraction).
- Put the skew in the one resolver: `_time_problem` accepts `at <= now + clock_skew_tolerance` (2 s,
  `HealthThresholds`) and refuses beyond it; same window as PR #427. One code path, so a fifth caller cannot miss it.
- Better: one helper that reads the clock itself after the readers, so routes cannot pass an early `now`.
- Background (background.py:328): confirm `now` is taken after the price read; if not, same change.
- Keep the 19 Oct test; do not loosen the future rule beyond the skew.

## 5. One real-data proof
During market hours, with the owner's Kite session on ofo_dev, strategy 82: POST
`/api/strategies/82/adjustment-approaches` 10 times in a row beside `GET /api/market/indices`; assert every reply has
`spot.value` not None, `spot.source` feed, `spot.at` within 2 s of the indices tick, and no `tick_in_future` in the log.
Before the fix the same loop gave the 3-of-3 `spot None` of 3 Nov 10:57.

## 6. So the next one is caught
- Update the finding: list the 4 routes (and background) in `detection.checks` once their tests exist; record this
  occurrence (3 Nov 2026, GC-IC1, strategy 82) in `occurrences`.
- Add a static guard test: every freshness call site must take `now` from a clock called after the last `await` in its
  function; fail on `now=market.now`.
- Make the shared route/replay fixture clock advance (+1 s per call) by default, since a pinned clock hides this class.
- Show `at` and `now` in the "spot not available" reason so a reading 1 s ahead reads as clock order, not a dead feed.
