# Diagnosis: run 46213797723, job "frontend" (job 141193200320), branch integration/weekend-r3-1129

## What failed
The Playwright step (`npx playwright test`, exit code 1) ended with: 2 failed, 3 flaky, 6 skipped, 1945 passed (16.3 min).
Only ONE test is really red. Lint, build and the unit tests (429 files / 4404 tests) passed.

| Group | Class | Evidence | Fix |
|---|---|---|---|
| e2e/my-strategies.spec.ts:31 (mobile-390 and desktop-1280, failed on retry too) | STALE | Line 59 expects `/^(NIFTY\|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE\|PE)$/` (year required); page shows `NIFTY 13 Oct 22750 CE` (no year). Source: ADR-330 (19), commit 0931266b6 "Strategy lists show the trade's number and expiry beside the name"; the year is left out when the expiry is inside the shown year. The same rule is already pinned in e2e/screen-my-strategies.spec.ts (U-Q8 (a), REQ-148 AC-2). | Make the year optional in the pattern, from the decision row, not from running the code. |
| e2e/leg-picker.spec.ts:66 (both projects), e2e/strategy-live.spec.ts:65 (desktop) | FLAKY candidate | Each failed once and passed on Playwright's retry #1 (report: "3 flaky"). Errors: builder stayed `data-state="loading"` instead of `computed`; live push count stuck at 4 for 5 s. Not yet proven: the skill needs three alone-runs and the log has none. | No loop retries. Run each alone 3 times, then a friction-log row and a load-sensitivity recommendation to the owner. |
| ECONNRESET / "socket hang up" x4 (happy-dom Fetch.onError, log lines 26776-26800) | Noise, not the cause | Printed inside the unit-test step, which passed (4404 passed). The red step is Playwright. The script's INFRA label and "may need one re-run" hint do not apply. | None. No re-run. |

## What to do first (before any change)
1. Do not re-run the job: my-strategies failed on both retries on both projects, so a re-run fails the same way.
2. Search every test holding the old year-required wording (`frontend/e2e`, `frontend/tests`, `tests_app`: `row-legs`, `\d{4} \d+`) and run each hit file once on both browser projects.
3. Check whether the branch already has the fix: commit e27d59c97 ("Lane Z4: my-strategies.spec.ts row-legs pattern takes an optional year", 29 Nov 02:33 UTC) is dated after this run (started 02:01 UTC). If integration/weekend-r3-1129 lacks it, bring it in; it is a one-line change.
4. Hand that one change to `deliver`. Log the three flaky tests (with three alone-runs each) in `docs/process/friction-log.md`.
5. Add a friction-log row: the browser suite is not in the local pre-push check (owner picks the check).

Limits: I ran no tests and no CI calls; this rests on the supplied log and git history only.
