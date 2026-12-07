# Defect answer: adjustment-approaches answers "no spot" on a healthy feed (3 Nov 2026, 10:57)

## 1. Root cause (one sentence)
`read_market` (backend/ofo_app/adjustment_readers.py:261) reads `now = ctx.clock()` at its start, then awaits the slow chain read (`chain_quotes`, polling at 0.05 s) and the route then awaits the REST index quote, and only afterwards `resolve_spot(..., now=market.now)` judges each reading with `at > now` -> `tick_in_future` (spot_source.py `_time_problem`, no skew allowance), so any tick or REST quote stamped after that early clock is refused: the same class as the 19 Oct finding `freshness-judged-on-request-start-clock`, on a second route that PR #427 did not cover.

Reading of the three reasons (order feed, rest_quote, last_close): feed `absent`, REST `tick_in_future`, last close `absent`. The REST one is this defect. The feed `absent` is a separate open point, see section 6.

## 2. Class and size
Class: a freshness or "not in the future" judgement made against a clock read before the slow reads whose data it judges. The finding says "not covered: other routes that read a request clock before slow calls"; this is that case.

Counted (run in the checkout):
- `grep -rn "now=market.now" backend/ | wc -l` -> 4: routes/adjustment.py:399, adjustment_check.py:201, adjustment_plan.py:246, playbooks.py:409. All four pass `market.now` (read at the start of `read_market`) to `resolve_spot` after `await rest_reader(...)`. So 4 routes are affected, not 1.
- `grep -rn "resolve_spot(" backend --include=*.py | grep -v "def \|spot_source.py" | wc -l` -> 5: the fifth is background.py:328, which takes `now` from the caller of a fresh price read and has no REST read; not in the class on this reading, but it needs a test (section 3).
- `grep -rnE "\b(ctx|req)\.clock\(\)" backend --include=*.py | wc -l` -> 22 clock reads in total; each must be checked for a slow await between the read and the comparison. Execute (routes/execute.py:591) is already fixed. I did not audit the rest one by one; the audit is part of the fix (section 4).
Also the shared core: `spot_source._time_problem` has `at > now` with zero tolerance, whereas the Execute gate uses a 2 s skew (`HealthThresholds.clock_skew_tolerance`). Every caller inherits that.

## 3. Failing test first
File: `tests_app/test_adjustment_spot_clock.py` (no database; stub readers like tests_app/test_adjustment_approaches_route.py).
Asserts: call the real `adjustment_approaches` route with a market reader that returns `MarketInputs.now = T` and a REST reader that, when awaited, returns `SourceReading(STATED, 23658.75, at=T + 1.5 s)` (a clock that advances while the slow reads run). Expect the spot block available, source `rest_quote`, and no reasons.
Red today: spot unavailable with reasons `[("feed","absent"),("rest_quote","tick_in_future"),("last_close","absent")]`, `before` None and `approaches` `[]` (exactly the 10:57 output). Parametrise over the four routes (adjustment, adjustment_check, adjustment_plan, playbooks), plus unit tests on `resolve_spot`: a tick 1 s ahead is usable; a tick 10 s ahead is still `tick_in_future` (a real clock fault stays caught). Add a background.py case with an advancing clock too.

## 4. Fix for the class
1. Judge on a clock read after the readings arrive: in each of the four routes take `checked_at = ctx.clock()` (or `server_now()` when ctx is None) after `await rest_reader(...)` and pass it as `now` to `resolve_spot`. Keep `market.now` only for day, year-fraction and pricing inputs, which stay one consistent moment.
2. Put the skew allowance in the one shared place: `resolve_spot`/`_time_problem` accept a tick up to `clock_skew_tolerance` (2 s, as the Execute gate) ahead of `now`; beyond that stays `tick_in_future`. Every caller then follows the same rule.
3. Structurally: one helper for the four routes (read REST, then the clock, then resolve) so the order exists once. Four near-identical lines are how the bug spread.
4. Audit the other 21 clock reads for a slow await between read and judgement; fix any found in the same change.

## 5. One real-data proof
On the live (or last recorded) session: POST /api/strategies/82/adjustment-approaches three times in a row while `GET /api/market/indices` shows NIFTY ticking; expect `spot.available = true` (source feed or rest_quote), empty `reasons` and a non-empty `approaches` list each time, spot within a tick of the indices answer (23,658.75 at 10:57:56). Run before the fix to show the `tick_in_future` answers and after to show them gone; record the response bodies.

## 6. Making the next one caught
- Update the finding `freshness-judged-on-request-start-clock`: add this occurrence (2026-11-03, strategy 82, 3 calls), widen scope from the Execute gate to any route, add the new test to `detection.checks`, and replace the "Not covered: other routes" note. Do not keep it `guarded` until all four routes have the advancing-clock test.
- Add a structural check (tools/ci_local.py or a test): fail when `resolve_spot` is called with a clock read before an await (simple rule: `now=market.now` next to `resolve_spot` is forbidden). Count today 4, target 0.
- Test harness: replay and route tests pin the clock at or after the recorded frame; add a shared advancing-clock fixture (each read adds a second) and use it by default in route tests that judge freshness.
- Open point, not proven here: why the feed reading was `absent` at 10:57 while the indices route showed a live price. `read_market` sets feed absent when `provider.underlying_quote(underlying)` returns None. Check against that minute's log (is the feed cache keyed differently from the indices route?). If separate, file its own issue; it hides this defect on a good day because the feed would win before REST.
