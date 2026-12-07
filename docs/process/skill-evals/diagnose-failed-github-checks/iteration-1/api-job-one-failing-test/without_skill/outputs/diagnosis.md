# Diagnosis: run 47152341651, "App tests", job 144460701591

## Why it failed
One test failed: `tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`
(log lines 999-1003). Result: `1 failed, 8663 passed, 6 skipped` (line 1096). The assertion
`status.current is today_loaded` got `True is False`: the picker said the list was current (list_day 2026-12-03) when the test expected "not loaded yet".

Cause: the test used a hard-coded date, `NEXT_DAY = 2026-12-01` (log line 988). The test's load is stamped with the
database clock (real "now"). The run happened on 2026-12-03, so the load day was after NEXT_DAY and the list read as current.
The Postgres ERROR lines in the log are expected negative-test output, not the cause.

## Class
Test defect, not a product defect: a fixed calendar date compared with a real clock (a time bomb). It started failing on 2 Dec 2026, and the branch's
changes did not cause it. It fails on any branch that lacks the fix.

## Evidence
- The CI checkout was `refs/remotes/pull/882/merge`, a merge made on 3 Dec, before the fix existed.
- Commit b79843e80 (4 Dec, "refs #883") replaces NEXT_DAY with the first weekday after the database's India date. Its message gives the same RCA. It is in origin/main.
- The local test file already has `_next_session_day(conn)`; the failing CI copy still had `NEXT_DAY`.

## What to do first
1. Do not fix code and do not re-run first: a re-run on the same commit fails again (the date does not move back).
2. Confirm release/main-catchup-1203 lacks b79843e80 (`git merge-base --is-ancestor b79843e80 <branch>`).
3. If it lacks it, merge current main into the branch (this brings b79843e80), run
   `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_catalogue_list_carries_over.py`, then push and let CI run.
4. The test needs the SENSEX slice to run past the judged day (it ends 2026-12-31); issue 883 covers refreshing it.

Caveat: I read only the log and local history, not the PR 882 head or the branch itself.
