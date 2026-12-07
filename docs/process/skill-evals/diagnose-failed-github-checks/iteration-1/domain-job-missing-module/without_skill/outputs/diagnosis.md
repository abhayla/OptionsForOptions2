# Diagnosis: Domain tests, run 46155059785 (28 Nov, job 141009780376)

## Why it failed
One test failed out of 10,736: `tests/test_alert_kinds.py::test_the_migration_copies_the_table`.
Final line: `1 failed, 10724 passed, 11 skipped, 47 xfailed`.
Error: `ModuleNotFoundError: No module named 'alembic'`, raised at
`backend/ofo_app/alembic/versions/0054_actionable_alert_answers.py:42` (`from alembic import op`).

Cause: the test imports the migration file, and that file imports alembic. The Domain tests workflow
installs only `pip install pyyaml jsonschema pytest mypy` (`.github/workflows/domain-tests.yml`, line 27).
alembic is pinned in `requirements-app.txt` (alembic==1.17.2), which this workflow does not install.
So this is a test-environment mismatch, not a product defect. The other 10,724 tests passed, and the
log shows no sign of flaky tests, network trouble or runner trouble.

## What to do first
Do not re-run. The same commit will fail the same way.

1. Check whether the fix is already in the branch. Commit `c4a1f0ead` (28 Nov 14:43 UTC, about 3 min after
   this job ended) is "Lane T: test_alert_kinds reads the 0054 literals by ast, no alembic import
   (CI domain-tests, pull 881)". It changes only `tests/test_alert_kinds.py`, so the test no longer
   imports alembic. Run `git branch -r --contains c4a1f0ead` to see whether
   `integration/weekend-r3-1129` has it. I could only check local branches.
2. If it has it, the next push or run on a newer head should pass. If not, merge or cherry-pick that
   commit into the integration branch, then let CI run once.
3. Do not "fix" it by adding alembic to the domain workflow. The domain suite is meant to run with
   light dependencies, and the commit above takes the test's route.

Caveat: the job ran commit `819c9fe6f1749c4ffef74962c2b227bd77c0ee64` (checkout log), which is not in my
local clone. I could not confirm that it is the integration branch head, or that nothing else differs.
