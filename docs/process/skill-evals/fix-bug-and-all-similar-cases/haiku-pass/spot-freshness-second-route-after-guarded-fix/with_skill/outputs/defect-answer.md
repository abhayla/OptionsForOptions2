# Defect answer: POST /api/strategies/82/adjustment-approaches answers no spot (3 Nov 2026, 10:57)

Desk task. No file under backend/ or frontend/ was changed. The checkout is at commit 73d79b90.

## 1. Root cause (one sentence)

`read_market` in `backend/ofo_app/adjustment_readers.py` takes its judging clock `now = ctx.clock()` at line 261, before `chain_quotes` (which may wait up to `LEG_WAIT_S` = 3 s) and before the callers fetch the REST index quote, and the callers then pass that early `market.now` to `resolve_spot` (for example `backend/ofo_app/routes/adjustment.py:399`), so every index tick and REST quote stamped after the request started is refused as `tick_in_future`. This is the same mechanism as the guarded finding `freshness-judged-on-request-start-clock`, on a route that PR #427 did not cover.

Honest caveat on the observed reasons: the notes show `absent / tick_in_future / absent` (feed / rest_quote / last_close). The `rest_quote: tick_in_future` is explained by the clock. The `feed: absent` is not explained by the clock alone: in the code the feed reading is `absent` only when `provider.underlying_quote` returns None (the index id is not held) or when `ctx is None` (`read_market` line 257). If the ctx were present and the feed ticking, the feed reading would also be `tick_in_future`. The `feed: absent` needs a check against the live process before the fix is called complete.

## 2. Class and size

Population: every route or reader that reads a request clock, then awaits slow reads (chain quotes, REST quote, margin), then judges a feed timestamp against that early clock.

Command 1 (before the fix), counting the callers that judge spot with the market clock:

    grep -rn "now=market.now" backend | wc -l
    -> 4

These are `routes/adjustment.py:399`, `routes/adjustment_check.py:201`, `routes/adjustment_plan.py:246` and `routes/playbooks.py:408`. Command 2 counts all `resolve_spot(` call sites, with the definition excluded:

    grep -rn "resolve_spot(" backend | grep -v "def "
    -> 5

The fifth is `ofo_app/background.py:328`, which passes its own cycle clock (`now=now`, set at line 802 per check) and is not in the class. `routes/alert_style.py:92` also calls `market_reader` but does not call `resolve_spot`; it is outside the class as far as this check shows, and I did not open it in full.

Sibling check in the same family: `routes/execute.py:591` (`checked_at = req.clock()`, read after the quotes) is the fixed member, PR #427. The `ctx.clock()` reads in `routes/paper.py:327,339`, `routes/tracking.py:175` and `routes/leg_picker.py:699` feed snapshot reads and were not opened for this answer.

Size before the fix: 4 judging call sites, 1 reader start-clock read (`adjustment_readers.py:261`). Size after the fix (target): 4 call sites, each reading the clock after the last await, and 0 start-clock judgements; the class-fix proof is to re-run command 1 and show each `now=` is the helper's post-read clock (see section 5).

## 3. Failing test first

File: `tests_app/test_adjustment_readers.py` (new test, next to `test_market_reader_gives_chain_deltas_pop_inputs_and_the_feed_spot`). It uses the scenario `ADJ-02` path that the file already uses.

What it asserts: with a clock that advances 6 s while `chain_quotes` runs (monkeypatch `readers.chain_quotes` to bump the fake clock and return the chain), and an index tick stamped at the advanced clock, the spot the route answers equals the tick, `available` is True and `source` is `feed`. A second parametrised case does the same for the REST quote read after the readers (a REST `at` after the start clock). The test calls the route function `adjustment_approaches` through the existing route test helpers, so it exercises the caller, not only `read_market`.

What it prints red on the current code: `AssertionError: assert None == Decimal('23658.75')` with `reasons == (('feed', 'tick_in_future'), ('rest_quote', 'absent'), ('last_close', 'absent'))`. I have not written this test into the repository (desk task). The red result is shown by a probe run instead, in section 5, which calls the real `resolve_spot` with the start clock and the after-wait clock.

## 4. Fix for the class

One code path, not a detector and not a wider tolerance. A single helper in `backend/ofo_app/adjustment_readers.py`, for example `async def read_spot(ctx, underlying, closed_fn)`, that:

1. fetches the feed quote (`provider.underlying_quote`), the REST quote (`read_rest_spot`) and the last close;
2. reads `ctx.clock()` once, after all three are fetched;
3. calls `resolve_spot(feed, rest, last_close, now=that_clock, windows=feed_windows_of(ctx))`.

All four callers (`adjustment.py`, `adjustment_check.py`, `adjustment_plan.py`, `playbooks.py`) use the helper, and `read_market` stops returning a judging `now` for spot. The chain model keeps its own start clock, since it prices, not judges freshness. Each member follows from the helper with no code of its own, which is the reason to make the path shared. The same pattern as `execute.py:591` (read after the quotes) is the model; the helper is the structural form of it.

## 5. One real-data proof

Recorded fixtures found: `tests/fixtures/kite_quotes/iron-condor-2026-10-16.json` holds option-leg quotes with timestamps (`2026-10-16 12:08:52`), with no NIFTY index tick, so it cannot show the index case. No recorded index tick for 3 Nov exists in `tests/fixtures/`. The fallback is the owner's live notes (`inputs/live-observation-2026-11-03-1057.md`: NIFTY 23,658.75 at 10:57:56 in the same minute).

Probe run in this turn (the real `resolve_spot` and `FeedWindows`; tick stamped 6 s after the request start):

    PYTHONPATH=backend python -c "...resolve_spot(feed,None,None,now=t0,windows=w)..."
    start clock  now=t0   -> None None (('feed', 'tick_in_future'), ('rest_quote', 'absent'), ('last_close', 'absent'))
    after waits  now=t0+7 -> feed 23658.75 ()

This shows the mechanism with the function's real arguments. It is not a replay of the route; the real-data proof after the fix is the route itself on the owner's account in a non-execute read, or a scenario replay with the clock advancing, with the expected value `23658.75` and `source: feed`.

## 6. What to change so the next one is caught

- Reopen `knowledge/findings/freshness-judged-on-request-start-clock.json`: the check `tests_app/test_execute_health_clock.py` guards only the execute route. Its status should not stay `guarded` while the adjustment route fails the same way. Add an `occurrences` entry for 3 Nov 2026 (strategy 82) and a `detection.note` that names the gap. This was not written in this turn (desk task; the finding file is not under backend/ or frontend/, but the write belongs to the fix PR).
- Add the section-3 test to `tests_app/test_adjustment_readers.py` and a structural test: every `resolve_spot(` call under `backend/ofo_app/routes/` must receive `now` from the helper (a grep or AST test that fails when a route reads `ctx.clock()` before an `await`).
- Note that the pinned-clock replay seam (`get_execute_clock` -> `lambda: AT`) cannot see this class; the detection must use an advancing clock in the slow step.
- Commands used for the check: `python /tmp/claude-0/s/959783440651/scratchpad/fix-bug-and-all-similar-cases-skill/scripts/find_similar_findings.py freshness clock request start` (the freshness finding matched at score 23, guarded), and `python -m pytest -c pytest-app.ini tests_app/test_adjustment_readers.py tests_app/test_execute_health_clock.py -q` -> `24 passed, 1 warning in 2.26s`.

## E4 evidence table

| Claim | Evidence (command run this turn + result line) |
|---|---|
| Market clock read at request start, before slow reads | `backend/ofo_app/adjustment_readers.py:261` read via file read: `now = ctx.clock()`, then `await chain_quotes(...)` at line 268 |
| Route judges spot with that clock | `grep -rn "now=market.now" backend \| wc -l` -> `4` |
| Other resolve_spot caller is outside the class | `grep -rn "resolve_spot(" backend \| grep -v "def " \| wc -l` -> `5`; background.py:328 passes its own `now` |
| Mechanism reproduces with real resolver | probe: `start clock now=t0 -> None None (('feed','tick_in_future'),('rest_quote','absent'),('last_close','absent'))`; `after waits now=t0+7 -> feed 23658.75 ()` |
| Guarding test covers execute only | `tests_app/test_execute_health_clock.py` in finding `freshness-judged-on-request-start-clock` check list; no `adjust` test with an advancing clock (grep returned nothing) |
| Existing tests green (they do not reach the gap) | `python -m pytest -c pytest-app.ini tests_app/test_adjustment_readers.py tests_app/test_execute_health_clock.py -q` -> `24 passed, 1 warning in 2.26s` |
| Finding match | `find_similar_findings.py freshness clock request start` -> `freshness-judged-on-request-start-clock [guarded]` score 23 |
| Red test on current code | NOT RUN: the test is written in section 3 but not placed in the repo (desk task); the probe above stands in for it |
| Real-data proof | NOT RUN: no recorded index tick for 3 Nov in fixtures; the live notes are the only evidence |
| `feed: absent` cause | NOT PROVEN: needs the live process state (ctx present? index id held?) |
