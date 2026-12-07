# Diagnosis: "Domain tests" run 46155059785 (job 141009780376), branch integration/weekend-r3-1129

Short answer: one test failed out of 10,736 run. The job installs only `pyyaml jsonschema pytest mypy`
(log line 138). The test `tests/test_alert_kinds.py::test_the_migration_copies_the_table` loaded migration
`0054_actionable_alert_answers.py`, which does `from alembic import op`. alembic is not installed in this job.
Another run cannot change that. Do not re-run. Fix the test (not the job), which has already been done once on main.

Runner's own summary (log line 612): `1 failed, 10724 passed, 11 skipped, 47 xfailed in 549.27s (0:09:09)`.
The script `group_failures.py` agrees: 1 failing test, 1 file, 1 distinct error, 0 infrastructure-looking lines.

| group | class | evidence | first action |
|---|---|---|---|
| tests/test_alert_kinds.py::test_the_migration_copies_the_table, ModuleNotFoundError: alembic | INFRA (set-up gap: the test imports a package the install line never installs) | line 138 `Run pip install pyyaml jsonschema pytest mypy`; line 552/555 test does `spec_from_file_location(...)` then `exec_module`; line 606-607 `from alembic import op` / `E ModuleNotFoundError: No module named 'alembic'`; line 611 FAILED | Do not re-run. Change the test to read the migration's literals as source text (`ast`), not import it. Do not add alembic to the job: sibling tests deliberately avoid it (see "Notes") |

Placement of lines (step 5): the error is in the failing step (`python -m pytest`, line 207 on), printed in the
test failure section (line 549 on) before the summary line 612. No infrastructure noise was dismissed: the
script found none. The long `errors/classes.py:NN <module>` lines (307-315) are output of passing tests, not failures.

## Source of the class label
The test is right to check the migration copy against `ofo.alerts`; the job lacks what the test's method needs.
Not STALE (no changed decision) and not REAL (no product behaviour differs). It is INFRA in the skill's sense
(set-up lacks something a test needs); it never passes on a re-run. The fix belongs in the test, because other
domain tests read migrations as text on purpose (tests/strategy/test_bounds.py:7, tests/strategy/test_settings_value.py:9:
"the migration needs alembic").

## Git history
`git log --oneline -- tests/test_alert_kinds.py` shows `c4a1f0ead` (Sat 28 Nov 14:43:45 +0000, 3 minutes after the job
log ended): "Lane T: test_alert_kinds reads the 0054 literals by ast, no alembic import (CI domain-tests, pull 881)".
Current `tests/test_alert_kinds.py` has `_literals()` that parses with `ast` and its docstring says domain-tests has no
alembic. That commit is on `origin/main`. I did NOT check whether branch `integration/weekend-r3-1129` contains it
(I did not look at that branch). First action for the owner: check `git branch -a --contains c4a1f0ead` for that
branch; if it is absent, merge main into the branch (or cherry-pick c4a1f0ead), then run one new CI run on the new head.

## Search for other members of the class (step 7)
Cause pattern: a test in the domain job (`tests/`) that imports or executes a file whose imports need a package the
domain install line (`pyyaml jsonschema pytest mypy`) lacks.
- Command 1: grep `spec_from_file_location|exec_module|import_module\(` over `tests`, `tests_app`, `frontend/tests`,
  `frontend/e2e` (glob `*.py` in the first two; frontend folders have no Python tests, so no hits there).
  Hits on files that load a migration: only `tests/test_alert_kinds.py` (already fixed by c4a1f0ead). The other hits
  load `scripts/seed_scenario.py`, `scripts/orchestrator/*.py`, hook scripts, or are string fixtures in scanner tests.
- Command 2: grep `alembic` across tests, workflows, requirements: other tests mention alembic only as a path
  (`.../alembic/versions`) and read it as text (test_bounds, test_settings_value, test_stored_form_entries, charges
  test_rate_caps). No other test execs a migration.
- Open point, not proven: `scripts/seed_scenario.py` does `from sqlalchemy ... import` inside functions (lines 46,
  123), loaded by tests/engine/test_adjust_history.py and test_adjust_history_library.py. Those passed in this run
  (only 1 failure), so the imports are not reached in the domain job. Not a current member; I did not read all the
  other loaded scripts for imports.
- Not done: a full import scan of every script that tests load. A new test that loads a migration would repeat the fault.

## Can a re-run change the result? (step 8)
No. It is a set-up gap, not a runner fault: line 607 is deterministic. Zero infrastructure lines in the log.

## Would the local check have caught it? (step 9)
No, probably. I read the head of `tools/ci_local.py`: it reads `.github/workflows/ci.yml` (not `domain-tests.yml`),
runs the steps in the local Python, where alembic is installed from `requirements-app.txt`, and by default runs only
the test files the change touches. `scripts/orchestrator/prepush.py` runs ruff ratchet, alembic guard and coverage
(lines 545 on); it does not run the domain job in a bare environment. I did not read the whole of either file, so treat
"would not have caught" as the reading of their headers, not full proof. Missing check: run the domain test files in a
venv with only `pyyaml jsonschema pytest mypy` (or a test that fails when a domain test imports a non-listed package).
Choosing the check is the owner's call.

Row I would add to `docs/process/friction-log.md` (not written, repo read-only for this run):
`| 2026-11-28 | Domain tests run 46155059785: tests/test_alert_kinds.py exec'd migration 0054 (imports alembic); domain job installs only pyyaml jsonschema pytest mypy; local check runs in a full environment so it passed locally | gap: no local run of the domain suite in the domain job's bare install | new |`
(match the file's actual column layout before writing.)

## The one class-level fix handed to `deliver`
Class: a domain-suite test that imports/execs a migration (or other app file) needing a package the domain job lacks.
Fix: read such files as source text with `ast` (already done in c4a1f0ead on main). Make sure the integration branch has
it, then one run on the new head. Nothing skipped, loosened or removed; the test still asserts
`tuple(alerts.KINDS) == copy["KINDS"]` and `copy["ANSWERS"] == alerts.ANSWERS`.

## Not checked
- Whether `integration/weekend-r3-1129` already contains c4a1f0ead, and the state of pull 881 on GitHub (no gh calls made).
- Pass/fail of the fixed test on the new head (no run started, none allowed).
- The rest of ci_local.py / prepush.py beyond headers and grep hits.
- Other jobs of run 46155059785 (only this log was given).
