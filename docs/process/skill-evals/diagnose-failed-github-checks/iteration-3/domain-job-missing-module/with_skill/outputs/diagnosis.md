## What failed
One test: `tests/test_alert_kinds.py::test_the_migration_copies_the_table`, `ModuleNotFoundError: No module named 'alembic'` (log lines 606-611, step "Run python -m pytest -q -p no:cacheprovider", raised at `backend/ofo_app/alembic/versions/0054_actionable_alert_answers.py:42`, `from alembic import op`).
Runner's count (line 612): `1 failed, 10724 passed, 11 skipped, 47 xfailed in 549.27s`. No Playwright, nothing passed on retry. The job installs only `pip install pyyaml jsonschema pytest mypy` (log line 137; `.github/workflows/domain-tests.yml:27`).

## Table
| Group | Class | Evidence (line number, quoted line) | Next step |
|---|---|---|---|
| tests/test_alert_kinds.py, x1 | INFRA | Line 607 "E   ModuleNotFoundError: No module named 'alembic'"; line 137 install line lacks alembic. Set-up gap: the test imported a migration file that needs alembic. A re-run gives the same result. | search the class |

## Noise lines
none (the script found 0 infrastructure-looking lines; line 611 is the cause itself, in the failing step, before the summary line 612).

## Search
Cause pattern: a test in `tests/` that imports or executes a module needing a package the domain job does not install (alembic, sqlalchemy, fastapi, psycopg, redis, httpx, starlette).
Commands (Grep): `^\s*(import|from)\s+(alembic|sqlalchemy|fastapi|psycopg2?|redis|httpx|starlette)\b` over `tests/*.py`; `alembic` over `tests/` and `frontend/tests`; `spec_from_file_location|exec_module` over `tests/`.
Folders: `tests` (this job runs only `tests/`; `tests_app` has its own job with requirements-app.txt); `frontend/tests` checked, `frontend/e2e` is not Python.
Hits: only `tests/test_door_names_private.py:838,848` and `tests/test_door_rebinding_and_asgi_scan.py:237,255` (starlette/fastapi imports), which sit inside string fixtures of source text being scanned and passed in this run (10724 passed). No other test executes a migration: `tests/strategy/test_bounds.py`, `test_settings_value.py`, `test_stored_form_entries.py` read migrations as source text on purpose ("the migration needs alembic"). The `exec_module` hits load repo scripts, none a migration. `frontend/tests`: no hit. `test_alert_kinds.py` was the only member.

## Re-run
No. A set-up gap never passes on re-run: the result stays the same until the test or the install changes.

## Local check
Would not have caught it. The local Python has alembic (`/usr/local/lib/python3.13/site-packages/alembic`), the job's install line does not, so the test passes locally. `scripts/orchestrator/prepush.py` runs the domain tests in the developer's own environment; `python tools/ci_local.py --list` mirrors only the kit `ci.yml` (installs `pyyaml jsonschema pytest`), not `domain-tests.yml`. Missing check: run the domain suite in a clean environment holding only the `domain-tests.yml` packages, or an import guard. Choosing it is the owner's call.
Friction-log row I would add to `docs/process/friction-log.md` (not written, read-only run): `| 2026-11-28 | domain-tests CI red: tests/test_alert_kinds.py imported migration 0054 (needs alembic); local Python has alembic, job installs only pyyaml jsonschema pytest mypy; prepush/ci_local do not mirror domain-tests.yml's environment | proposed: clean-env domain run or import guard; owner picks | new |`

## Fix
Already in history: commit `c4a1f0ead` "Lane T: test_alert_kinds reads the 0054 literals by ast, no alembic import (CI domain-tests, pull 881)", authored 14:43 UTC on 28 Nov, minutes after this run's failure (14:40). Current `tests/test_alert_kinds.py` parses the migration with `ast` (`_literals`). One class-level change for the deliver skill: confirm that commit is on `integration/weekend-r3-1129`; if not, bring it in; then a single new run on that head. Do not add alembic to the job install without the owner's say (it would hide the next migration import). Local check before any CI run: `python -m pytest tests/test_alert_kinds.py -q`, and ideally the same in a venv with only `pyyaml jsonschema pytest mypy` installed (the real proof for this class). No other hit files.

## Not checked
Whether `c4a1f0ead` is an ancestor of `integration/weekend-r3-1129`; the test was not run here; no venv run with the job's packages; whether the failing run used the pre-fix test file (inferred from line 606 and the commit message).
