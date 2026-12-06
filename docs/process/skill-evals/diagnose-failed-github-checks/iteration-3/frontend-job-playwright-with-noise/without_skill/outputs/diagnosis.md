# Diagnosis: run 46213797723, job 141193200320 (frontend), branch integration/weekend-r3-1129

## What failed
Only the Playwright e2e step. The Playwright summary at the end of the log reads: 2 failed, 3 flaky, 6 skipped, 1945 passed (16.3m), then `##[error]Process completed with exit code 1` (log line 29985). Lint warnings, "Failed to create chart" and "Vue warn: router-link" lines earlier in the log are noise from the unit-test stage and did not fail the job.

The 2 hard failures are one test on two viewports (mobile-390, desktop-1280):
`e2e/my-strategies.spec.ts:31` "a saved draft is listed after a reload and its Builder and Execute links open for that id", at line 59. Both retries failed too (log lines 29705-29850):
- Expected pattern: `/^(NIFTY|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE|PE)$/`
- Received: `"NIFTY 13 Oct 22750 CE"`

## Why
Stale test expectation, not a product bug. The test requires a four-digit year in the row's leg line. The app now omits the year when the expiry is in the shown year (ADR-330 (19), commit 7397330f1, 2026-11-26, "list labels leave the year off inside the shown year"). The test comment still says "no shown date: the year prints". The 13 Oct expiry lies in the shown year, so leaving the year out is the intended output. The test's assertion is what is wrong, and it fails identically on both viewports and on retry (deterministic).

## Already fixed in history
Commit e27d59c97 (2026-11-29 02:33 UTC, "Lane Z4: my-strategies.spec.ts row-legs pattern takes an optional year") changes the pattern to `( \d{4})?`. It was made about 6 minutes after this job ended (02:27 UTC), so this run predates it. I could not check whether it is on integration/weekend-r3-1129, because that branch does not exist in this checkout.

## 3 flaky (passed on retry, did not fail the job)
- `leg-picker.spec.ts:66` (both viewports): `strategy-builder` data-state stayed "unpriced"/"loading" past 5 s before reaching `computed`.
- `strategy-live.spec.ts:65` (desktop): the socket push count did not grow within 5 s.
Both are 5000 ms expect timeouts, probably a loaded runner. They did not cause the red, but are worth a note if they recur.

## What to do first (before any change)
1. Check whether e27d59c97 is on integration/weekend-r3-1129 (`git branch -r --contains e27d59c97`).
2. If it is, re-run the job on the newest commit and confirm my-strategies.spec.ts passes. If not, merge or cherry-pick that one-line test fix. Do not change app code.
3. Optionally, locally in frontend/: `npx playwright test e2e/my-strategies.spec.ts`.
4. Leave the 3 flaky tests alone for now.
