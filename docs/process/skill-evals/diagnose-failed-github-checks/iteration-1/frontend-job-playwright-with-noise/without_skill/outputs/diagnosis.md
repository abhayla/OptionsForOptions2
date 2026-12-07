# Diagnosis: run 46213797723, job 141193200320 (frontend, Playwright), branch integration/weekend-r3-1129

## What failed
One test (in two projects) failed even after retry, in the Playwright step (exit code 1, log line 29985).
Summary: 2 failed, 3 flaky, 6 skipped, 1945 passed.

- FAILED (mobile-390 and desktop-1280, failed again on retry #1, so deterministic):
  `e2e/my-strategies.spec.ts:31` "a saved draft is listed after a reload and its Builder and Execute links open for that id".
  Assertion at line 59: `row-legs` expected /^(NIFTY|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE|PE)$/ but received "NIFTY 13 Oct 22750 CE" (no year).
- FLAKY (failed first try, passed on retry, do not fail the job): `leg-picker.spec.ts:66` (both projects; builder data-state "loading"/"unpriced" instead of "computed" within 5 s) and `strategy-live.spec.ts:65` desktop (pushes stuck at 4 within 5 s). Timing; note separately, not the cause of red.

## Why
The test regex demands a four-digit year in the leg line. The app now leaves the year out when the expiry is in the shown year (ADR-330 (19)), so the page prints "13 Oct 22750 CE". The test expectation is stale against the intended UI; the app is not broken.

## Noise to ignore (not the cause)
- Many failure marks in screen-alerts, screen-builder-drafts, screen-home (ACT-17, LV-14, MN-7, MN-8, STATE-3): these are `test.fail()` expected failures (e.g. screen-alerts.spec.ts:343) and count as passed.
- vitest `ECONNREFUSED ::1:3000` AggregateErrors and stderr from strategy-live.test.js: logged by unit tests that passed.
- eslint unused-var warnings, npm audit notice, Node 20 deprecation, Postgres `FATAL: role "root" does not exist` (health-check pings every 10 s), orphan-process cleanup.

## Do first, before any change
1. Check whether the fix already exists: commit e27d59c97 ("Lane Z4: my-strategies.spec.ts row-legs pattern takes an optional year (ADR-330 (19))", 29 Nov 02:33 UTC, after this run's 02:01-02:27) widens the regex to `[A-Z][a-z]{2}( \d{4})? \d+`. Confirm it is on integration/weekend-r3-1129 (that branch is not in this local clone) and look at the newest CI run on its head. If green, nothing to do.
2. If it is not on the branch, bring over that one-line spec change; no app change needed.
3. Confirm with only that spec: `cd frontend && npx playwright test e2e/my-strategies.spec.ts`.
Separately, log the two flaky tests as a deferred issue; do not mix into this fix.

Not verified by me: I did not run the tests or read a newer CI run; this is from the log plus reading the repo.
