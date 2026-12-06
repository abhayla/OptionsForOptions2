# Diagnosis: run 47152341651 (App tests), branch release/main-catchup-1203

## Why it failed
One test failed out of 8,670 (1 failed, 8663 passed, 6 skipped, 3 xfailed, 1:00:55; log line 1096):
`tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`
(line 82 on the branch), `assert status.current is today_loaded` -> `assert (True is False)`, with
`ListStatus(list_day=2026-12-03, current=True)`.

The test judges a "session whose list is not loaded yet" on a hardcoded day, NEXT_DAY = 2026-12-01. The catalogue load is
stamped with the database clock, which in CI was 2026-12-03. So the load is after the judging day and reads as current.
The test passed until 2 Dec, then went red. The product code did what it should.

## Class
Time-bomb test: a fixed calendar date compared with the real database clock.
- Not INFRA: all tests ran, and the grouping script found 0 infrastructure lines. The Postgres "FATAL: role root does not
  exist / password authentication failed for user example" lines in the service log are connection probes, not the cause.
- Not FLAKY: it fails every time from 2 Dec on (I did not run three alone-runs).
- Of the skill's four words it is closest to STALE (the test pins an outdated value), but no recorded decision changed it,
  so by the skill's own rule (no source found) it would be labelled REAL. Honest reading: the test is wrong, the product is right.

## Evidence
- Script output: `1 tests_app/test_catalogue_list_carries_over.py | AssertionError`; infrastructure lines: 0.
- Commit b79843e80 (4 Dec 2026, refs #883) says: "the test fixed NEXT_DAY = 2026-12-01 while the load is stamped with the
  database clock, so from 2 Dec the load was after NEXT_DAY". Its fix is test-only: NEXT_DAY is computed at run time as the
  first weekday after the database date, with a clear message when the slice's SENSEX expiries (end 2026-12-31) run out.
- The CI log shows the old test (fixed NEXT_DAY); the main checkout has the new one.

## What to do first (before any fix)
1. Do not re-run CI (not INFRA; it would fail again). Do not skip or loosen the test.
2. Check whether release/main-catchup-1203 contains b79843e80 (`git merge-base --is-ancestor b79843e80 <branch head>`).
   If not, merge main into the branch: the fix is already written. I did not check the branch itself.
3. Class search before pushing: grep `tests_app` for other hardcoded 2026 dates compared with the database clock; fix them in one change.
4. Note: the slice's last SENSEX expiry is 2026-12-31, so this test turns red again after about 31 Dec unless the slice
   is refreshed (issue 883). Hand the fix to the `deliver` skill; call it fixed only after a green run on the new head.
