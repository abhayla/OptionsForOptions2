# Diagnosis: run 46213797723, job "frontend" (141193200320), branch integration/weekend-r3-1129

## What failed
Only one step: `npx playwright test` (log line 29985, "Process completed with exit code 1", after 16.3 min).
Everything before it passed: lint (warnings only), Vitest (429 files passed), `npm run build`, the bundle-secret-scan test, the db_run test.
Playwright summary: 1945 passed, 6 skipped, 3 flaky (passed on retry), 2 failed.

The 2 failures are one test, run in two projects (mobile-390 and desktop-1280):
`e2e/my-strategies.spec.ts:31` "a saved draft is listed after a reload and its Builder and Execute links open for that id". Both runs failed the first try and the retry.

## Why
Line 59 of the spec (as of that CI commit) expected the row's leg text to match
`/^(NIFTY|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE|PE)$/` (year required).
The page showed `NIFTY 13 Oct 22750 CE` (no year), the same on both attempts, so it is deterministic, not flaky.
The app follows ADR-330 (19) (commit 0931266b6, 26 Nov, "Strategy lists show the trade's number and expiry beside the name"): the year is left out when the expiry is in the shown year. The spec still carried the older expectation (u510: "no shown date: the year prints"). So this is a stale test against intended behaviour, not a product bug.

## Already fixed in history
Commit e27d59c97 (29 Nov 02:33 UTC, about 6 min after the run ended) "Lane Z4: my-strategies.spec.ts row-legs pattern takes an optional year (ADR-330 (19))" changes that line to `( \d{4})?`. The checkout's current spec has the optional-year pattern. I did not run it.

## Noise, not causes
- Postgres log `FATAL: role "root" does not exist` every 10 s: a health check connecting as the wrong user; it repeats through the passing part of the job too. Not the failure.
- Vue warn "Invalid prop: type check failed for prop title", stderr lines from Vitest, lint `no-unused-vars` warning (FAIL_503): all in steps that passed.
- 3 flaky (passed on retry): leg-picker.spec.ts:66 (mobile and desktop), strategy-live.spec.ts:65 (desktop; a 5 s poll for a socket push timed out once). Not what turned the job red, but flake candidates.

## What to do first (before any change)
1. Confirm the branch tip contains e27d59c97 (read-only: `git merge-base --is-ancestor e27d59c97 <branch tip>`). If it does not, the branch needs that commit (cherry-pick or merge); no new fix is needed.
2. If it does, check the latest CI run on the branch is green for the frontend job; do not edit the spec again.
3. Only if leg-picker or strategy-live flake again, log them (second occurrence) instead of fixing now.
