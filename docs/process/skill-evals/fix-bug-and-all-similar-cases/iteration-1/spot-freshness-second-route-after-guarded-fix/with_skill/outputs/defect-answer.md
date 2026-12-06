# Defect answer: POST /api/strategies/82/adjustment-approaches, spot None at 10:57 (3 Nov 2026)

Skill step 1 (`find_similar_findings.py freshness request clock tick future`): top hits are
`freshness-judged-on-request-start-clock` [guarded; check `tests_app/test_execute_health_clock.py` covers only the
Execute route; its own note says "Not covered: other routes that read a request clock before slow calls"] and
`check-clock-read-once-per-batch` [guarded; background loop only]. Same mechanism, so skill step 3 applies: the guard
MISSED this route. Record it as a new `occurrences` entry on `freshness-judged-on-request-start-clock`, not a second file.

Reading the observation: the reasons come in source order (feed, rest_quote, last_close) = `absent / tick_in_future /
absent`. So the REST index quote is the one refused as "from the future"; the feed reading was absent.

## 1. Root cause (one sentence)
`read_market` reads `now = ctx.clock()` first (adjustment_readers.py:261), the route then awaits slower reads (the leg
wait of up to 3 s, then the Kite REST quote at routes/adjustment.py:399) and hands that stale `market.now` to
`resolve_spot`, which refuses any reading stamped after `now` (spot_source.py:102-103, `tick_in_future`), so the
freshest reading, taken after the clock was read, is refused.

Side fact the records do not explain: the feed reading was ABSENT although /api/market/indices served NIFTY (see "Not
finished").

## 2. Class and size
Class: every route that resolves the spot with `now=market.now`, a clock read before the awaited REST/spot read, so a
reading that arrives during the request is always later than `now`.
Command, run this turn, before the fix:
`grep -rn "now=market\.now" backend/ofo_app/routes | wc -l` -> 4 (adjustment.py:399, adjustment_check.py:201,
adjustment_plan.py:246, playbooks.py:409; each awaits `rest_reader` between the clock read and the call).
Not in the class: background.py:328 reads its own clock per check (finding check-clock-read-once-per-batch).
Why no test saw it: `tests_app/test_adjustment_approaches_route.py` `market_of` sets the reading's time equal to the
pinned `now`, so a reading later than `now` cannot occur (same blind spot as the 19 Oct finding).

## 3. Failing test first
File `tests_app/test_adjustment_spot_clock.py`; draft at
`/tmp/claude-0/s/959783440651/scratchpad/fix-bug-and-all-similar-cases-workspace/iteration-1/spot-freshness-second-route-after-guarded-fix/with_skill/outputs/test_spot_clock_after_slow_reads.py`
(it must sit in `tests_app/` to run: the conftest there supplies the broker env).
It drives the real route function on scenario ADJ-24a (feed missing, REST answers): the REST reader returns the quote
stamped `now + 1.2 s`, and the clock the route reads after the REST call is `now + 2 s`. Asserts
`reply["spot"]["source"] == "rest_quote"` and a non-None `value`. Parametrise it over the 4 routes (approaches, check,
plan, playbooks). Keep the converse green: a reading later than the clock read AFTER the call is still `tick_in_future`.
Red today (run this turn in a temp copy in tests_app, removed after, `git status` clean):
`AssertionError: assert None == 'rest_quote'` ... `1 failed`.

## 4. Fix for the class
One shared helper in `adjustment_readers.py`, `resolve_route_spot(market, rest_reader, underlying, ctx)`: await the
REST read first, THEN read `checked_at = ctx.clock()` (`server_now()` when `ctx` is None), and call
`resolve_spot(market.feed, rest, market.last_close, now=max(market.now, checked_at), windows=...)`. All 4 routes call
the helper; none calls `resolve_spot` itself. The `resolve_spot` rule is untouched (future still refused, 3 s feed
window), same shape as the Execute fix (PR #427: judge on a clock read after the data arrives). No money figure changes.

## 5. One real-data proof
After the fix, repeat the live call during market hours: POST /api/strategies/82/adjustment-approaches 3 times and quote
`spot.source`, `spot.value`, `spot.at` against the NIFTY value GET /api/market/indices serves in the same minute
(23,658.75 at 10:57:56 on 3 Nov): 3 of 3 must carry a spot. This needs the owner's Kite session and live feed (a PC
check, T3). Cloud stand-in: replay a recorded frame from `tests/fixtures/kite_ws/` with a clock that advances 2 s across
the REST call. Count after the fix: the grep in part 2 must give 0.

## 6. What changes so the next one is caught
1. The parametrised advancing-clock test above, plus a source-scan test: no `now=market.now` in a `resolve_spot(` call
   under `backend/ofo_app/routes/` (4 today, must be 0). This is the structural guard (kit C3): the single helper is the
   only path.
2. Update `knowledge/findings/freshness-judged-on-request-start-clock.json`: add occurrence {date 2026-11-03, where
   "GC-IC1 live day, POST /api/strategies/82/adjustment-approaches", evidence "3 calls at 10:57, spot None, reasons
   absent/tick_in_future/absent while /api/market/indices served NIFTY 23,658.75 at 10:57:56"}; add the new test and scan
   to `detection.checks`; replace the note "Not covered: other routes..." with what is covered now; widen `class` to "any
   freshness check whose `now` is read before the awaited read of its data". Then
   `python scripts/orchestrator/regen.py . --only build_findings_index.py` and
   `python tools/build_findings_index.py --check`.
3. Third occurrence of this class in 16 days (Execute 19 Oct, background 2 Nov, this route 3 Nov), each fixed in its own
   place: a per-route guard is the wrong shape, hence the shared helper.
4. Log the per-source reasons whenever spot is None, and count `tick_in_future` in the minute line.

## Not finished
- Why the FEED reading was ABSENT for NIFTY (`provider.underlying_quote` returning None) cannot be told from the
  records; it needs the live log. It would also be hidden behind the REST fix: file it as a `deferred` issue.
- No code was changed in REPO.
