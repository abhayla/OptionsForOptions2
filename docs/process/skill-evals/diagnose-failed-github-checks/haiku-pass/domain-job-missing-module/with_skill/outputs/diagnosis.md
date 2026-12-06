# CI red triage: Domain tests, run 46155059785, job 141009780376 (branch integration/weekend-r3-1129, pull 881)

## What failed

- Test id: `tests/test_alert_kinds.py::test_the_migration_copies_the_table`
- Runner's own count line (log line 612): `1 failed, 10724 passed, 11 skipped, 47 xfailed in 549.27s (0:09:09)`
- Error (log line 607): `E   ModuleNotFoundError: No module named 'alembic'`, raised at
  `backend/ofo_app/alembic/versions/0054_actionable_alert_answers.py:42` (`from alembic import op`), reached because the
  test loads that migration file by path (log line 552-555, `found.loader.exec_module(module)`).
- Retried-and-passed results: none. The log shows no retry.
- Install line (log line 137-138, workflow `.github/workflows/domain-tests.yml`): `pip install pyyaml jsonschema pytest mypy`.
  `alembic` is not in it.

## Table

| Group | Class | Evidence (line number, quoted line) | Next step |
|---|---|---|---|
| tests/test_alert_kinds.py::test_the_migration_copies_the_table, x1 | INFRA | Line 607: `E   ModuleNotFoundError: No module named 'alembic'`. Line 137-138: the job's install line is `pip install pyyaml jsonschema pytest mypy`, with no alembic. The set-up lacks a package the test needs (set-up gap, not a runner fault: it fails the same way every run until the set-up or the test changes). | Read the log (done). Search the class (below). Fix the test or the install line (see Fix). No CI re-run to test the fix. |

## Noise lines

- Line 629 (`##[warning]Node.js 20 is deprecated ...`): placed after the test summary, post-job. Did not fail the tests.
- Lines 133-134 (`DeprecationWarning: punycode`): placed in the "Installed versions" step, which passed. Not a cause.
- Lines 265-427 (`user-facing text producers outside the catalogue: 161` and the list of `audit/catalogue.py:...` and similar): printed inside the passing test step, during the run, as a report block. They did not fail any test. Not a cause.
- Line 498 (`engine cross-check: 62 exact Before positions + 1 multi-expiry (MultiExpiryError) = 63 of 63 scenarios`): inside a passing step; not a cause.
- Lines 508-522 (`echo`, `forward`, `client`, `live` lines naming `frontend/e2e/*.spec.ts`): these are not infrastructure lines and not failures; they are e2e names listed in the passing run. Not a cause.

## Search

Pattern: any test that loads a migration file by path or imports alembic, in every folder with tests.

Commands (run from the worktree, read-only):

- `grep -rn "import alembic\|from alembic\|alembic/versions\|versions/0" tests tests_app frontend/tests frontend/e2e`
- `grep -rn "exec_module\|spec_from_file_location\|runpy" tests tests_app frontend/tests frontend/e2e | grep -v fixtures/`

Result:

- `tests/` (the domain folder, which runs in this job): no test imports alembic and no test loads a file under
  `backend/ofo_app/alembic/versions/` at run time. The only `alembic` hits in `tests/` are text fixtures
  (`tests/orchestrator/fixtures/...`), string paths in checks (`tests/test_one_broker_only.py`,
  `tests/test_door_names_private.py`, `tests/test_one_home_constants.py`, `tests/orchestrator/test_select_app_tests.py`),
  and the docstring of `tests/test_alert_kinds.py:60`. Those read files as text or use a path string; they do not execute a migration. Other `spec_from_file_location` loads in `tests/` target `scripts/` or `tools/`.
- `tests_app/` (the app job installs `requirements-app.txt`, which pins `alembic==1.17.2`, so these are not failures in
  the app job): about 25 files load migrations by path. Not in the domain job.
- `frontend/tests`, `frontend/e2e`: none.

Hits in the domain folder that would fail the same way: **none found** (other than the one already fixed, below).

## Re-run

No. The result is the same on every run until the set-up or the test changes (a set-up gap, step 8). A re-run would cost 9 min of CI and show the same error.

## Local check

Would `ci_local` / `prepush` have caught it: **no**.

- `scripts/orchestrator/prepush.py` header: the `domain_tests` stage runs the kit-selected `tests/` files in the local
  Python, and the local Python has `alembic` installed (`requirements-app.txt`). The test passes locally.
- `python tools/ci_local.py --list` mirrors only the kit's `ci.yml`. `domain-tests.yml` runs in CI alone (the list
  says so for every other workflow).
- Missing check: a run in an environment with only the domain job's install line (`pyyaml jsonschema pytest mypy`).
  No stage compares the install line to what the domain tests import. Choosing that check is the owner's call.
- Proof of the gap (this turn): with `alembic` blocked, the test file passes on the current worktree HEAD:
  `python -c "import sys; sys.modules['alembic']=None; import pytest; sys.exit(pytest.main(['-q','-p','no:cacheprovider','tests/test_alert_kinds.py']))"`
  -> `13 passed in 0.13s`, rc=0.

Friction-log row (not written to the repo; the owner decides):
`| <date> | domain-tests job: ModuleNotFoundError alembic (install line lacks it); local ci_local cannot see it | new | no stage compares a CI job's install line with the test imports; add a clean-env check of domain-tests.yml's install line |`

## Fix

The class fix is already in the history of this branch's file, as one test-side change, not an install change:

- `c4a1f0ead` (2026-11-28 14:43:45 +0000, "Lane T: test_alert_kinds reads the 0054 literals by ast, no alembic import
  (CI domain-tests, pull 881)"). It is dated after this run started (14:31 UTC). The current `tests/test_alert_kinds.py`
  reads the migration literals by `ast.parse` (lines 58-62 of the worktree file) and has no `from alembic` import.
- Whether pull 881's head contains `c4a1f0ead` was not checked: commit `819c9fe` (the job's head) is not present in this
  worktree's object database, so the ancestry check could not run.

Proposed class-level change for the `deliver` skill: keep the test-side fix (no test imports alembic in the domain folder),
and add a guard test that fails if any `tests/` file imports alembic or runs a file under `backend/ofo_app/alembic/versions/`.
That guard is the class fix; a sibling file would otherwise repeat the failure. Alternative: add `alembic==1.17.2` to the install line. That gives the domain job a package that is not otherwise needed and makes the job slower, so the test-side fix is the one to take.

Local check for this fix (step 10): `python -m pytest tests/test_alert_kinds.py -q -p no:cacheprovider`, plus the same run
with alembic blocked (command above). This alone proves the file passes without alembic. The local run with alembic
present does not prove the CI set-up. CI is then the first proof of the set-up change, not the second.

Do not start a CI run before the fix is on the branch and the local check passes.

## Not checked

- Pull 881's head (`819c9fe`) and whether it contains `c4a1f0ead`: not in this worktree's object database.
- No `gh api` calls: the log was supplied as input, so steps 1-3 were not run.
- The full domain suite was not run locally (it takes about 9 min and is not needed to prove the one failing test).
- Whether `tests/test_alert_kinds.py` at HEAD still passes in CI: not run in CI (not allowed here).
