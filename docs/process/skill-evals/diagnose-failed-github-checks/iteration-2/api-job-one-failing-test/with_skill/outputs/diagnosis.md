# Diagnosis: run 47152341651 ("App tests"), job 144460701591, branch release/main-catchup-1203

Runner summary (log line 1096): `1 failed, 8663 passed, 6 skipped, 23 deselected, 3 xfailed ... in 3655.63s`.
One failing test, so one group. The script agrees (1 test, 1 file, 0 infrastructure lines).

| group | class | evidence | first action |
|---|---|---|---|
| tests_app/test_catalogue_list_carries_over.py::test_the_picker_keeps_yesterdays_list_until_todays_has_loaded[False] | STALE | lines 1000-1003: `assert (True is False)`, `ListStatus(list_day=datetime.date(2026, 12, 3), current=True ...)`, test line 82. Source: the test fixed `NEXT_DAY = datetime.date(2026, 12, 1)` (shown in the diff of commit b79843e80) while the load is stamped with the database clock (CI date 2026-12-03). From 2 Dec the load date is after NEXT_DAY, so the list reads current. Time passed. | Do not re-run. Check the branch has commit b79843e80 (2026-12-04, "judge the not-yet-loaded session after the real load date (refs #883)"); if not, bring it in. |

Placing the infrastructure-looking lines (step 5): `FATAL: role "root" does not exist` and line 2757 `FATAL: password authentication failed for user "example"` are in the Postgres service-container log dumped after the test summary (summary at 1096, dump from about 2745, stamped 17:56 UTC, i.e. set-up/health probes). They did not fail the test; the failing step is the pytest step (group at line 712) and the failure is a plain value mismatch. Not INFRA.

Why it failed: the "list not loaded yet" case needs a judging day after the load date. The fixed day 2026-12-01 was after the load only until 1 Dec; on 3 Dec the load was stamped 2026-12-03, so `status.current` came out True. Product code is right; the test expectation was out of date. The [True] case passed.

Existing fix: b79843e80 computes the day from the database clock (`_next_session_day`) and asserts it lies within the slice's last SENSEX expiry (2026-12-31). I could not see branch release/main-catchup-1203 locally (no ref), so I did not verify it contains this commit; a contains-check lists only claude/gc-skills1 and worktree branches.

## Step 7: other members of the class
Cause: a fixed calendar date compared with the real database clock.
- `grep -rnE "list_status|pickable_expiries|pickable_contracts|database_now" tests_app tests frontend/tests frontend/e2e`: the only test of `list_status` (the clock-comparing call) is the failing file. `test_catalogue_picker_api.py` passes fixed days to pickable_* without a clock comparison (skimmed, not read in full).
- `git grep -n "2026-12-01" -- tests_app tests frontend/tests frontend/e2e`: hits only in frontend/e2e specs (screen-builder-drafts, screen-live-strategies, screen-my-strategies, screen-option-chain), as mocked API data. screen-option-chain hard-codes "5 days left" style texts for 2026-12-01; not read to confirm whether the browser clock is pinned.
- Fixed 2026-09..12 dates in tests_app: 526 hits, too many to judge by pattern; not each read.
- Latent cliff: the test slice's SENSEX expiries end 2026-12-31; the new guard then fails with a clear message (issue 883).

## Step 8: re-run
No. STALE: the result stays the same until the test or the date changes.

## Step 9: would the local check have caught it?
Not answered from code: I did not open prepush.py or ci_local.py this run. Likely no (the test needs the database, run one file at a time, and the date only went stale on 2 Dec). Missing check to consider: a scan for fixed dates compared with the database clock. Owner's call.
Friction-log row I would add (not written): `| 2026-12-06 | App tests run 47152341651 red: fixed NEXT_DAY 2026-12-01 overtaken by the calendar (issue 883); local check not shown to run the DB suite or flag fixed dates against the DB clock | new |`

## One class-level fix for `deliver`
Land b79843e80 on release/main-catchup-1203 (test-only), plus one sweep of fixed dates compared with the database clock (screen-option-chain first). A run on the new head must be green before calling it fixed.

## Not checked
Whether the release branch holds b79843e80; prepush.py / ci_local.py contents; the 526 fixed-date hits; e2e clock handling; steps 1-3 (gh) skipped as the log was supplied.
