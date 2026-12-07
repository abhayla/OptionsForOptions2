# Diagnosis: run 47152341651 (App tests), job 144460701591, branch release/main-catchup-1203

Note: the log's checkout is `refs/remotes/pull/882/merge` (merge commit 7dce441, not in this clone). I read the log you attached; I did not fetch from GitHub.

## Why it failed
One test failed out of 8,663 passed: `tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]`.
Log lines 1000-1001: `E assert (True is False)` / `ListStatus(list_day=datetime.date(2026, 12, 3), current=True, notice=None).current`.

The test expects the "list not loaded yet" case to report `current=False`. It builds that case with a hard-coded judging day, `NEXT_DAY = datetime.date(2026, 12, 1)` (commit fe4b6700e, line 27). The test's load is stamped with the database clock, which on 3 Dec 2026 is 3 Dec. So 1 Dec is no longer after the load, the list counts as current, and the assertion fails. The product code behaves correctly.

## Class: STALE (a date pinned in the test that the passing calendar made wrong)
- Not INFRA: tests ran (`1 failed, 8663 passed, 6 skipped ... in 3655.63s`). The one postgres "password authentication failed" line (log 2757) comes after the pytest summary and is not a test cause. The grouping script reports 0 infrastructure lines.
- Not FLAKY: it fails for a calendar reason, not load, and will fail on every run from 2 Dec on. I did not run it three times.
- Not REAL: the product is right, the test's fixed date is wrong.
- Source: commit b79843e80 ("Test: judge the not-yet-loaded session after the real load date (refs #883)", 4 Dec 2026). Its comment in the test says a fixed 2026-12-01 "stopped being 'after the load' on 2 Dec 2026". Issue 883 is this defect, already fixed on main after PR 882's merge base.

## What to do first (before any fix)
1. Do not re-run the job, and do not skip or loosen the test. A re-run fails the same way and costs about 1 hour (this job took 1:00:55).
2. Bring b79843e80 (the #883 fix) into release/main-catchup-1203 by merging main into it, not by hand-editing the test. First check whether it is already on the branch: `git branch --contains b79843e80`.
3. Class search (skill step 7): grep `tests_app`, `frontend/tests` and `frontend/e2e` for other fixed calendar dates near today (for example `2026, 12, 1`, `2026-12-0`) that depend on the database or real clock. Run each hit file once.
4. Only then push, and call it fixed only when the run on the new head is green.
5. This red appeared only in the database run, so add a friction-log row naming the missing local check (a date-pinned test that fails as the real date moves).

| Group | Class | Evidence | Fix |
|---|---|---|---|
| test_catalogue_list_carries_over.py AssertionError (1 test) | STALE | log 1000-1001; NEXT_DAY fixed at 2026-12-01; b79843e80 | take b79843e80 from main, then class search for other fixed dates |
