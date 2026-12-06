# Diagnosis: run 47152341651 (App tests), branch release/main-catchup-1203 (PR #882)

## Why it failed
One test failed out of 8,670: `tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`
(log line ~1000: `assert status.current is today_loaded` -> `assert (True is False)`, `ListStatus(list_day=2026-12-03, current=True)`).
Summary line: `1 failed, 8663 passed, 6 skipped ...`. The Postgres `ERROR:` lines later in the log are the DB server log of tests that
expect errors (guards, allowlist); they are not the failure.

Cause: on the PR's merge commit the test hard-codes `NEXT_DAY = date(2026, 12, 1)` as "a session after the load". The load is
stamped with the database clock (the test cannot backdate it), which on 3 Dec 2026 is 2026-12-03. So 1 Dec is not after the load,
the list reads as current, and the "not loaded yet" case fails. It would have started failing on 2 Dec 2026.

## Class
Time-bomb test: a fixed calendar date compared with the real clock. Not a product defect, not flaky, not infrastructure
(deterministic from 2 Dec on; the other parametrisation `[True]` passed).

## Evidence
- Log: merge ref `refs/remotes/pull/882/merge`; PR head 2104e86bdf still has `NEXT_DAY = datetime.date(2026, 12, 1)` (line 27).
- Main already has the fix: commit b79843e80 "Test: judge the not-yet-loaded session after the real load date (refs #883)",
  authored 2026-12-04 02:06 UTC, after this run (3 Dec). Its RCA says the same thing. It is NOT an ancestor of the PR head
  2104e86bdf or its base d387d4cda7 (17 Nov), so the release branch lacks it. It is an ancestor of the current checkout HEAD.

## What to do first (before any fix)
1. Do not re-run the job: it will fail identically, and the one-hour run is wasted.
2. Confirm the fix is not on the branch (`git merge-base --is-ancestor b79843e80 origin/release/main-catchup-1203`, expected: no).
3. Then bring the branch up to date by merging main into it (not editing the date by hand), run only
   `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_catalogue_list_carries_over.py`, then push.
   The fix has its own guard: the test slice's last SENSEX expiry is 2026-12-31, after which the new assert asks for a slice refresh (issue 883).
4. Note on issue #883 that PR #882 hit it; add no "Fixes #883" unless the whole issue is done.
