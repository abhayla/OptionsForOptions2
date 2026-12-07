# Diagnosis: Domain tests run 46155059785 (28 Nov 2026, job 141009780376)

## Why it failed
One test failed, the other 10724 passed: `tests/test_alert_kinds.py::test_the_migration_copies_the_table`
(`1 failed, 10724 passed, 11 skipped, 47 xfailed in 549.27s`).

Cause: `ModuleNotFoundError: No module named 'alembic'`, raised at
`backend/ofo_app/alembic/versions/0054_actionable_alert_answers.py:42` (`from alembic import op`).
The test loaded the migration file with `importlib.util.spec_from_file_location` and executed it, so the file's own
`alembic` import ran. The Domain tests workflow installs only `pip install pyyaml jsonschema pytest mypy`
(`.github/workflows/domain-tests.yml`). Alembic is pinned only in `requirements-app.txt` (`alembic==1.17.2`),
which the app-tests workflow uses. So the failure is the test and the workflow disagreeing, not a logic bug in the
migration or in `ofo.alerts`.

Note: the log shows the job tested `refs/remotes/pull/881/merge` (pull request 881, merge commit 819c9fe), a PR merge
ref, not a plain branch tip.

## What to do first
1. Change nothing yet and start no re-run. A re-run would fail the same way, because the missing package is
   deterministic.
2. Check whether this is already fixed. It looks so: commit `c4a1f0ead` ("Lane T: test_alert_kinds reads the 0054
   literals by ast, no alembic import (CI domain-tests, pull 881)") was made at 14:43 UTC on 28 Nov, 3 minutes after
   this failure. The test now reads the `KINDS` and `ANSWERS` literals from the migration with `ast` instead of
   importing it. I did not confirm that this commit is on the head of pull 881 or of integration/weekend-r3-1129
   (no such branch in this checkout). First check the PR's head SHA on GitHub contains `c4a1f0ead`.
3. If it does, the next run on that head is the proof: look at its result for `test_the_migration_copies_the_table`.
   If it does not, bring that commit in.
4. Do not "fix" it by adding alembic to the Domain tests install line. The domain suite is meant to run with the four
   light packages, and the ast approach keeps it so.

Not checked: the GitHub run itself (only the log was read); no command was run against CI.
