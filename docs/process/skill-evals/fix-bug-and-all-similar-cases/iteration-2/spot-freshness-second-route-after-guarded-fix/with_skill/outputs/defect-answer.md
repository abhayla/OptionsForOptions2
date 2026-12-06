# Defect: POST /api/strategies/82/adjustment-approaches answers "spot None" (3 Nov 2026, 10:57)

## Step 1 and 2 (finding search, existing tests)
- `find_similar_findings.py freshness request clock stale tick` (run in the checkout): top hit
  `freshness-judged-on-request-start-clock` [guarded], check `tests_app/test_execute_health_clock.py`; also
  `check-clock-read-once-per-batch` [guarded] (same "tick_in_future" symptom in the background loop).
- The mechanism is the same, so this is a RECURRENCE of a guarded finding: the check missed. Its own note says why:
  "Not covered: other routes that read a request clock before slow calls".
- `python -m pytest -c pytest-app.ini tests_app/test_execute_health_clock.py -q` -> `8 passed`. It drives
  `execute._data_health` only; it never reaches `adjustment_readers.read_market` or `resolve_spot`.
- `python -m pytest -c pytest-app.ini tests_app/test_adjustment_readers.py tests_app/test_adjustment_approaches_route.py -q`
  -> `93 passed`. Green because the scenario clock is pinned: `test_adjustment_readers.py:37` asserts
  `m.now == scn.clock()` and no test moves the clock during the read.

## 1. Root cause (one sentence)
`read_market` (`backend/ofo_app/adjustment_readers.py:261`) reads `now = ctx.clock()` BEFORE it awaits `chain_quotes`
(up to `LEG_WAIT_S = 3.0` s of polling, line 215) and then takes `provider.underlying_quote` (line 267), so the live
NIFTY tick is newer than `MarketInputs.now`; the route then judges it with `resolve_spot(..., now=market.now)`
(`routes/adjustment.py:399`), where `_time_problem` in `ofo/marketdata/spot_source.py` (`if at > now: return REASON_FUTURE`)
refuses it as `tick_in_future`. The right behaviour already exists in `routes/execute.py` (`_data_health`:
`checked_at = req.clock()` read after the quotes, skew window 2 s) and this route goes around it. The REST source
(`absent`: `index_spot` returns ABSENT when there is no owner Kite session) and the last close (`absent`) had nothing
to fall back to, hence "absent / tick_in_future / absent". NIFTY ticks every second, so each call's latest tick is
after that call's own start clock: three in a row.

## 2. Class and size
Class: code that judges a feed or REST timestamp with a `now` captured before the slow awaits that fetch it (the feed
keeps ticking; `spot_source` refuses every reading dated after `now`, with no skew tolerance, unlike
`ofo.marketdata.health` whose `clock_skew_tolerance` is 2 s).
Command (counts lines, repo-wide, before the fix):
`grep -rn "now=market.now" backend --include=*.py | wc -l` -> `4`
= `routes/adjustment.py:399`, `routes/adjustment_check.py:201`, `routes/adjustment_plan.py:246`,
`routes/playbooks.py:409`. All four call `resolve_spot` with the request-start clock from `read_market`.
Siblings: `grep -rn "await .*market_reader(" backend --include=*.py | wc -l` -> `5` (the 4 plus
`routes/alert_style.py:92`, which uses `market.now` only for the date: not affected).
Opened and not members: `background.py:328` (cycle `now`, covered by `check-clock-read-once-per-batch`);
`routes/execute.py` (fixed, PR #427). To confirm during the fix, not yet opened line by line: `paper_monitor.py:68`,
`routes/tracking.py:175`, `routes/paper.py:327/339` (`read_snapshot(..., ctx.clock(), ...)`, clock read at the call: likely fine).
The REST reading is also stamped after `market.now`, so a REST fallback would be refused as future too.

## 3. Failing test first
File `tests_app/test_adjustment_spot_clock.py`, on the real `adjustment_readers.read_market` plus the route's spot
step. Clock: a `ctx.clock` that advances 1 s per call; provider whose `underlying_quote` stamps the tick with the clock
at the time it is read; `chain_quotes` patched to advance the clock while it waits. Parametrised over the 4 members
(approaches, check, plan `_type_of`, playbooks `_read_one`). Asserts, with literals: `spot.available is True`,
`spot.source == "feed"`, `spot.value == Decimal("23658.75")` (NIFTY value from the live note), `spot.reasons == ()`.
Further cases: a tick 5 s ahead of the checking clock stays refused `("feed", "tick_in_future")`; a tick 1.5 s ahead
(inside the 2 s skew) is accepted.
Red today: `AssertionError: assert False is True`, `reasons == (('feed','tick_in_future'),('rest_quote','absent'),('last_close','absent'))`.
Mutation check (tests.md): moving the clock read back before the awaits must turn it red. No wall-clock asserts.

## 4. The fix (the class)
One shared helper `spot_of(market, rest_reader, ctx)` used by all four routes: await the REST reader first, then read
`checked_at = ctx.clock()` (server_now when ctx is None) AFTER every feed and REST read, then
`resolve_spot(..., now=checked_at)`. In `spot_source._time_problem` accept a reading up to
`HealthThresholds().clock_skew_tolerance` (2 s) ahead and refuse beyond (fail closed), the Execute gate's window.
Each member follows from the helper with only its `resolve_spot(...)` line swapped; `alert_style` and `background`
need no edit. `market.now` stays for the market day and year fraction.

## 5. One real-data proof
Fixtures: `tests/fixtures/kite_ws/frames-2026-10-08-092000-10s.bin.gz` and `tests/fixtures/kite_quotes/iron-condor-2026-10-16.json`.
Replay the recorded 10 s NIFTY frames into the provider with the clock advancing as frames arrive, run the helper;
expect `available`, `source == "feed"`, value equal to the last frame's NIFTY price. Fallback, since no fixture holds
the 3 s wait: repeat the live `POST /api/strategies/82/adjustment-approaches` and expect `spot.source == "feed"` near
the `GET /api/market/indices` NIFTY value of the same minute. Neither was run in this desk task.

## 6. Detection change
- Extend `knowledge/findings/freshness-judged-on-request-start-clock.json` (no second file): `occurrences` += 2026-11-03,
  GC-IC1 live, strategy 82, reasons absent / tick_in_future / absent, 3 calls; `detection.checks` +=
  `tests_app/test_adjustment_spot_clock.py`; correct the "Not covered" note.
- Structural guard: a test that scans `backend/ofo_app/routes/` for `resolve_spot(` outside the shared helper
  (4 now, expected 0), so a fifth route cannot go around it; and a rule that freshness tests advance their clock during
  the slow step (a pinned clock cannot see this class).
- Then regen the findings index (`regen.py . --only build_findings_index.py`, `build_findings_index.py --check`); hand to `deliver`.
- Friction-log row: second occurrence of the class in 15 days (19 Oct, 3 Nov).

## E4 table
| Claim | Evidence |
|---|---|
| Matching guarded finding exists | `find_similar_findings.py freshness request clock stale tick` -> score 20 `freshness-judged-on-request-start-clock [guarded]` |
| Existing guard green, does not reach this route | `pytest tests_app/test_execute_health_clock.py` -> `8 passed`; readers + approaches route tests -> `93 passed` |
| Class size before | `grep -rn "now=market.now" backend --include=*.py \| wc -l` -> `4` |
| Red/green test, real-data proof, class size after | NOT run (desk task); described above |
