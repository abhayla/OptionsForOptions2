# Diagnosis: run 47152341651 ("App tests"), job 144460701591, branch release/main-catchup-1203

## What failed
One test: `tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`
(log lines 978-1003, assert at test line 82). Runner's count line (log line 1096):
`1 failed, 8663 passed, 6 skipped, 23 deselected, 3 xfailed, 6 warnings in 3655.63s (1:00:55)`.
Assertion: `assert (True is False)`, where `ListStatus(list_day=datetime.date(2026, 12, 3), current=True, notice=None)` (line 1001).
The test expected "list not loaded yet" for its judging day `NEXT_DAY`, but the picker said "current". No Playwright, no retries.
Script output (group_failures.py): 1 failing test in 1 file, 1 distinct error (AssertionError), infrastructure lines: 0.

## Table
| Group | Class | Evidence (line number, quoted line) | Next step |
|---|---|---|---|
| test_catalogue_list_carries_over [False] | STALE | line 1001 `ListStatus(list_day=datetime.date(2026, 12, 3), current=True ...)`; line 988 `day = LOAD_DAY if today_loaded else NEXT_DAY`. The fixed NEXT_DAY (2026-12-01) was overtaken by the calendar: the load is stamped with the database clock (3 Dec), so 1 Dec is no longer "after the load". Source: `git log -S"NEXT_DAY"` -> commit b79843e80 (2026-12-04), message: "the test fixed NEXT_DAY = 2026-12-01 ... from 2 Dec the load was after NEXT_DAY and read as current". Product code unchanged and right. The log's test text still has NEXT_DAY, so the branch lacks b79843e80 (branch not in local or remote refs: `git branch -a --list '*catchup*'` empty). | search the class |

## Noise lines
- Lines 1253-1285, 1371-1377, 1426-1450 (and more): Postgres server-log `CONTEXT: PL/pgSQL function ofo_assert_app_role_allowlist ... RAISE` and `ofo_assert_within_clock_window`. Printed after the pytest summary (line 1096) as a server-log tail dump; they come from tests that deliberately provoke refusals. They did not fail a test.
- Line 509 `Successfully installed fakeredis-2.40.0 lupa-2.8 ...`: install step passed, not a fault.

## Search
Cause pattern: a fixed calendar date used as the judging day against a value stamped by the database clock.
Commands: grep `list_status|pickable_expiries|ListStatus` and `database_now|last_seen_at` over `tests`, `tests_app`, `frontend/tests`, `frontend/e2e`; then read the hit files that use fixed dates.
Hits: `tests_app/test_catalogue_list_carries_over.py` (the failing one); `tests_app/test_catalogue_picker_api.py` (`TODAY = date(2026, 10, 7)` line 37, asserts `list_current is True` line 217: a fixed day BEFORE any real load stays current whatever the date, so not at risk in this direction); `tests_app/test_catalogue_store.py` (8 database-clock hits, not read in full). No other test asserts `current is False` against a fixed day. frontend/tests and frontend/e2e: none found.
Gap: a broader grep for fixed 2026-11/12 dates gave 494 hits in 225 files; I did not read them. The class is only searched through the catalogue picker.

## Re-run
No. STALE: the result stays the same until the test changes; a re-run on the same head fails again after about an hour.

## Local check
Would not have caught it. The `prepush.py` header says "DB tests are CI's" (the child environment never carries TEST_DATABASE_URL), and `python tools/ci_local.py --list` plans only the kit's ci.yml steps (03-20); the app-tests.yml database suite runs in CI alone. The failure also depends on the date the run happens, not on the diff. Missing check: a database-backed run of changed tests (not possible on this host) or a lint for fixed dates compared with the database clock; the owner chooses.
Friction-log row to add (not written, read-only run):
`| 2026-12-03 | CI run 47152341651 red on fixed date NEXT_DAY 2026-12-01 vs the database clock; local check cannot run DB tests; class: calendar-overtaken test dates | new |`

## Fix
One class-level change for `deliver`: bring b79843e80 (test-only; computes the judging day from the database clock via `_next_session_day`) into release/main-catchup-1203 by merging main, not a new edit of the test. Then finish the class search (see Search gap).
Local check before any CI run: `git merge-base --is-ancestor b79843e80 HEAD` on the branch. The test itself is a DB test: `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_catalogue_list_carries_over.py` (one file only). If that cannot run, CI is the first proof.

## Not checked
- The branch release/main-catchup-1203 itself (not in local refs); that it lacks b79843e80 is inferred from the log's test text.
- No `gh api` run/job listing (the log was supplied).
- The other 225 files with fixed 2026-11/12 dates; test_catalogue_store.py in full.
- Whether the fix passes (no database test run here).
