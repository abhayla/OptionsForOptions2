# Diagnosis: run 47152341651 (App tests), job 144460701591, branch release/main-catchup-1203

## Why it failed
One test failed out of about 8,670: `tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`
(log line 1096: `1 failed, 8663 passed, 6 skipped, 23 deselected, 3 xfailed`). The assertion at line 82 expected
`status.current is False` and got `True` (`ListStatus(list_day=2026-12-03, current=True)`).

The test stamps the catalogue load with the database clock (3 Dec 2026 in the CI run) and then judges a "session after the
load" using a hard-coded date, `NEXT_DAY = 2026-12-01`. From 2 Dec 2026 the real load date is after that fixed day, so the
list reads as current and the "not loaded yet" case can no longer be built.

## Class
A time-bomb test: a fixed calendar date that stopped being valid as the real clock passed it. It is not a product defect,
not a flaky or infrastructure failure, and not caused by the branch's changes. The Postgres `ERROR:` lines in the log
(audit store, allowlist, downgrade refusals) are expected output of tests that check refusals, not the cause.
The failure is deterministic and would fail again on a re-run.

## Evidence in the repo
- Before commit b79843e80 the test had `LOAD_DAY, NEXT_DAY = date(2026,9,28), date(2026,12,1)`.
- b79843e80 ("Test: judge the not-yet-loaded session after the real load date (refs #883)", 4 Dec) replaces it with a day
  computed from the database clock. Its RCA says: from 2 Dec the load was after NEXT_DAY and read as current.
- That commit is on origin/main. The CI checkout (PR 882 merge, 7dce441dc) predates it. Commit 7dce441dc is not in this
  checkout, so I could not check the branch's file directly; the log's failure matches the old code exactly.

## What to do first (before any fix)
1. Confirm the branch lacks the fix: `git merge-base --is-ancestor b79843e80 <branch tip>`, or grep the branch's copy of the
   test for `NEXT_DAY = datetime.date(2026, 12, 1)`.
2. If it lacks it, merge current main into release/main-catchup-1203 to pick up b79843e80, rather than writing a new fix.
   Then run only this file: `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_catalogue_list_carries_over.py`
3. Check issue #883 for remaining work: the new test asserts the next session day is inside the test slice's SENSEX expiries
   and fails with a "refresh the slice" message when it is not.
4. Do not re-run CI unchanged: it will fail the same way.
