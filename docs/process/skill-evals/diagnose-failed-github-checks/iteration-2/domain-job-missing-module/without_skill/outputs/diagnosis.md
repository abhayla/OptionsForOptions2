# Diagnosis: "Domain tests" run 46155059785 (job 141009780376), 28 Nov 2026

## Why it failed
One test failed out of about 10,700: `tests/test_alert_kinds.py::test_the_migration_copies_the_table`.
Log line: `ModuleNotFoundError: No module named 'alembic'` at
`backend/ofo_app/alembic/versions/0054_actionable_alert_answers.py:42` (`from alembic import op`).
Summary line: `1 failed, 10724 passed, 11 skipped, 47 xfailed in 549.27s`. Exit code 1 at 14:40:24 UTC.

Cause: the test loaded the migration file with `importlib` (executing it), and the file imports `alembic`.
The domain-tests job installs only `pyyaml jsonschema pytest mypy` (`.github/workflows/domain-tests.yml`, line 27).
`alembic` is pinned only in `requirements-app.txt` (alembic==1.17.2), which the domain job does not install.
So this is a test/environment mismatch, not a product bug and not a flaky run. It would fail on every re-run.
The log shows the checkout was `refs/remotes/pull/881/merge` (PR 881, merge commit 819c9fe), so the failing check is PR 881's merge ref.

## What to do first
1. Do not re-run. The result will be identical, because the job does not change.
2. Check that the fix already exists. In local history, commit `c4a1f0ead` ("Lane T: test_alert_kinds reads the 0054
   literals by ast, no alembic import (CI domain-tests, pull 881)") is dated 28 Nov 14:43 UTC, three minutes after
   the failure. It replaces the importlib load with `ast` parsing of the `KINDS` and `ANSWERS` literals, so the
   test checks the same thing without importing alembic. I only read the diff; I did not run the test.
3. Confirm that commit is on PR 881's head (the `integration/weekend-r3-1129` branch). No local branch by that name
   exists in this checkout, so I could not check. If the commit is there, the next push or run should be green.
   If not, bring it in (cherry-pick or merge) before starting a new run.
4. Do not "fix" it by adding alembic to the domain job. It would slow the job and hide the mismatch. The ast approach keeps the test running, and the new comment says a skip would hide the guard.

## Not a cause
The other log noise (Node 20 deprecation warning, `errors/classes.py` lines, hints from the repository setup) is unrelated.
