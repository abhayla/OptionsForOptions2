# Diagnosis: run 47152341651 ("App tests"), job 144460701591, branch release/main-catchup-1203

## Result
1 failed, 8663 passed, 6 skipped, 3 xfailed (log line 1096). Only one test failed:
`tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`
(assert at line 82: `assert (True is False)`, `ListStatus(list_day=2026-12-03, current=True)`).
The Postgres ERROR lines in the log are expected negative-path tests, not the cause.

## Why it failed
The test needs a "judging day" that falls AFTER the instrument-list load, so the list reads as not yet loaded
(`current=False`). The version in the CI log used a hard-coded date (`NEXT_DAY = 2026-12-01`). The load is stamped
with the database clock, which was 2026-12-03 in this run. So 1 Dec was no longer after the load, the list counted as
today's (`current=True`), and the assertion failed. It is the same failure the test file cites as issue 883
("a fixed 2026-12-01 stopped being 'after the load' on 2 Dec 2026").

## Class
Time-bomb test: a hard-coded calendar date compared against the real clock. Not a product defect, not a flake, not an
infrastructure fault. It is deterministic and fails on every run from 2 Dec 2026 until the test changes. Only the
`[False]` case fails, because only that one uses the fixed date.

## What to do first (before any fix)
1. Check whether the release branch has commit b79843e80 ("Test: judge the not-yet-loaded session after the real
   load date (refs #883)"). It replaces the fixed date with one computed from the database clock. Locally it is on
   `claude/gc-skills1`; I did not find it on `origin/main`, so the release branch probably lacks it.
   Check with `git branch -a --contains b79843e80` and a merge-base ancestor test against the release tip.
2. If missing, take that one commit (cherry-pick, or merge main once it lands there) instead of writing a new fix.
3. Then run only that file once, per the runbook:
   `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_catalogue_list_carries_over.py`
   Do not re-run the whole 1-hour job first: it would fail the same way.

Caveats: I could not read the run from GitHub (GraphQL blocked) and did not inspect the release branch tip (no such
local branch). The diagnosis rests on the log and repo history. The fixed test also asserts the test slice still has
SENSEX expiries after the judging day, so it can fail later when the slice runs out (its message says to refresh the slice).
