# CI red triage: run 47152341651 (App tests), branch release/main-catchup-1203

## What failed
- Test: `test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False]` (tests_app/test_catalogue_list_carries_over.py, failing assert at line 82).
- Runner count line (log line 1096): `1 failed, 8663 passed, 6 skipped, 23 deselected, 3 xfailed, 6 warnings in 3655.63s (1:00:55)`.
- No test was retried-and-passed. The one failure is a plain failure.
- Head of the failed run: 2104e86bdf2dd6fe448fe2b0598a02f7d3124ae1 (created 2026-12-03 16:35Z).

## Table
| Group | Class | Evidence (line number, quoted line) | Next step |
|---|---|---|---|
| test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False], x1 (tests_app/test_catalogue_list_carries_over.py) | STALE | Log line 1003: `tests_app/test_catalogue_list_carries_over.py:82: AssertionError`; log line 1000: `assert (True is False)` with `ListStatus(list_day=datetime.date(2026, 12, 3), current=True)`. Source: the failed head sets `LOAD_DAY, NEXT_DAY = datetime.date(2026, 9, 28), datetime.date(2026, 12, 1)` (line 27). The load is stamped with the database clock (3 Dec), so the fixed 1 Dec day is already after the load and the list reads as current. Fixed in commit b79843e80 (test-only; its RCA: "fixed calendar dates compared with the real database clock", refs #883). b79843e80 is NOT an ancestor of the failed head. | Search the class (partial, see Search). Confirm b79843e80 is on release/main-catchup-1203 before any new run. |

## Noise lines
- Log lines 1114-1380 (postgres server log: `ERROR: held crossings are insert-only`, `permission denied for table ...`, `relation "public.no_such_table" does not exist`): printed after the test summary at line 1096, so they are a server-log tail. Expected negative-test output; they did not fail the run.
- Lines 97, 136, 285 (docker create, a DeprecationWarning): inside passing steps, not the cause.
- Lines 1009-1010 (PydanticDeprecatedSince20): warnings summary, not the cause.
- Infrastructure lines found by group_failures.py: 0.

## Search
Commands run (Grep tool, folder `tests_app`):
- `database_now|database_today|date\.today\(\)`: 17 files (test_times_settings.py, test_strategy_tracking_imports.py, test_settings_layers_carry.py, test_settings_store.py, test_stored_chain_real.py, test_strategy_alert_style.py, test_pinned_clock.py, test_leg_edit_db_trips.py, test_leg_edit_eligibility_db.py, test_execute_replay.py, test_catalogue_list_carries_over.py, test_catalogue_picker_api.py, test_catalogue_refresh.py, test_charge_rates_store.py, test_eligibility_from_zerodha.py, test_audit_store.py, test_alert_preferences.py).
- `date\(2026, ?1[0-2], ?[0-9]{1,2}\)`: 60+ hits, mostly data fixtures (expiries, read-on days) that do not judge "today" against the database clock.

Result: NOT COMPLETE. The 17 files are listed but not each read for a fixed date used as the judging day. Known to need checking: tests_app/test_catalogue_picker_api.py (fixed `TODAY = date(2026, 10, 7)`, line 37, beside `database_today` at line 165). tests/ and frontend folders were not searched for this class. Next command: read those 17 files for a fixed judging day, then record each as a hit or "none found".

## Re-run
No. The class is STALE: a fixed date the calendar has overtaken. A new CI run on the failed head reproduces the same failure. Do not re-run before b79843e80 (or an equivalent) is on the branch.

## Local check
Would it have caught it: no, on a plain pre-push run. The test is a DB test (tests_app); scripts/orchestrator/prepush.py says "DB tests are CI's" (header, line 48). `python tools/ci_local.py --list` shows no pytest step for tests_app. The failure also depends on the calendar: with the day fixed at 1 Dec, it only fails from 2 Dec 2026, so a local run before that date would pass. Missing check: a local run of the touched DB test file with a clock-derived day. Choosing the check is the owner's call.
Friction-log row to add (not written: the repo is read-only in this test): `| 2026-12-06 | CI red: fixed calendar date (2026-12-01) judged against the DB clock; prepush does not run tests_app DB tests | new |`

## Fix
Class-level change for the `deliver` skill (not applied here): every test that judges "today" or "the session after the load" takes its day from the database clock (`database_today`, or the `_next_session_day` helper that b79843e80 adds), never a fixed date literal. Apply it to each class member the Search finds, then run the same test.
Local check before any CI run (step 10):
`python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/test_catalogue_list_carries_over.py`
plus `tests_app/test_catalogue_picker_api.py` (a hit file of the Search). Not run here: this is read-only triage, and no DB run was started.
If the check cannot run on this host, CI is the first proof, not the second.

## Not checked
- The local DB check was not run (read-only triage; the host serves production).
- Whether the release branch contains b79843e80: only the failed head was checked (not an ancestor). The release branch ref is not in this worktree.
- The Search is partial (see Search).
- The docs/process eval and skills-research folders were not opened (answer-key exclusion).
