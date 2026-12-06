# Diagnosis: Domain tests, run 46155059785, job 141009780376 (28 Nov, integration/weekend-r3-1129)

Result: 1 failed, 10724 passed, 11 skipped, 47 xfailed in 549 s. Exactly one failing test, so one group.

| Group | Class | Evidence | Fix |
|---|---|---|---|
| tests/test_alert_kinds.py::test_the_migration_copies_the_table, ModuleNotFoundError: No module named 'alembic' (count 1) | REAL (the test needs a package the job never installs; not a runner fault) | Log lines 607-611: the test loads backend/ofo_app/alembic/versions/0054_actionable_alert_answers.py, whose line 42 runs `from alembic import op`. The Domain tests job pip-installs only pyyaml, jsonschema, pytest, mypy (log ~line 204); alembic is in requirements-app.txt, installed only by app-tests.yml. The group script finds 0 infrastructure lines (no apt, network or timeout failure), so not INFRA. No decision changed any text, so not STALE. Import error, not load, so not FLAKY. | Make the test read the migration's KINDS and ANSWERS literals by ast, with no import of alembic. Do NOT install alembic in the domain job and do NOT skip the test. |

## What to do first
1. Do not re-run the job: a re-run fails the same way (missing package, not a runner fault). Do not edit or skip the test yet.
2. A fix already exists in the repo: commit c4a1f0ead "Lane T: test_alert_kinds reads the 0054 literals by ast, no alembic import (CI domain-tests, pull 881)", dated 28 Nov 14:43 UTC, three minutes after this run failed (14:40:24). Check whether integration/weekend-r3-1129 contains it. If not, bring it in through the deliver skill.
3. Only then start a new run on the new head; call it fixed only when that run is green.
4. Class search before closing: other tests under tests/ that import files from backend/ofo_app/alembic/versions/ would fail the same way. Only this one failed in this run.
5. Friction-log row: the local pre-check has the app requirements installed, the CI domain job does not, so this class is invisible locally.
