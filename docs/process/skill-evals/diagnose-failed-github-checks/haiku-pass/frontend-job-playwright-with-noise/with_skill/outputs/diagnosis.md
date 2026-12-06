# CI run 46213797723 (App tests, branch integration/weekend-r3-1129): frontend job

Log: job-141193200320.log (frontend job, run started 2026-11-29 02:01 UTC, checkout HEAD 18728dd).
Checked against this checkout (worktree HEAD 1b0d4a567, branch claude/gc-skills1-plan). The log's commit 18728dd is not in this checkout, so branch containment could not be verified here.

## What failed

- Playwright (`npx playwright test`, step at log line 27710) ended with the runner's count line at log line 29984: `2 failed`, `3 flaky`, `6 skipped`, `1945 passed (16.3m)`. Step exit: `##[error]Process completed with exit code 1` (line 29985).
- Failed after retry (count as failures):
  - `[mobile-390] e2e/my-strategies.spec.ts:31` ("a saved draft is listed after a reload and its Builder and Execute links open for that id")
  - `[desktop-1280] e2e/my-strategies.spec.ts:31` (same test)
- Passed on retry (count as FLAKY, not failures):
  - `[mobile-390] e2e/leg-picker.spec.ts:66` and `[desktop-1280] e2e/leg-picker.spec.ts:66` ("four picked legs are priced by the real outcome route on the recorded frames")
  - `[desktop-1280] e2e/strategy-live.spec.ts:65` ("AC-4: LTP and Unrealised P&L change with the pushes; ...")
- Vitest unit step (`npm run lint` step, which ran the unit suite): `Test Files 429 passed (429)` at line 27058. No unit failure.

## Table

| Group | Class | Evidence (line number, quoted line) | Next step |
|---|---|---|---|
| e2e/my-strategies.spec.ts:31, mobile-390 and desktop-1280 (x2) | STALE | Line 29705: `Error: expect(locator).toHaveText(expected) failed`; expected `/^(NIFTY\|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE\|PE)$/` (test line 59), received `"NIFTY 13 Oct 22750 CE"`. Failed after retry on both projects. Source: spec/decisions/ADR-330.md item (19) (b): the year is left out when the expiry is in the current year; the product prints the right text. Fixed in commit e27d59c97 (Sun 29 Nov 02:33 UTC, after this run started at 02:01 UTC). | Confirm the branch head contains e27d59c97; then one CI run on the new head (see Fix). |
| e2e/leg-picker.spec.ts:66, mobile-390 and desktop-1280 (x2) | FLAKY | Line 29861: `Error: expect(locator).toHaveAttribute(expected) failed`; `Expected: "computed"`, `Received: "loading"` (then `"unpriced"`) on `strategy-builder`. PASSED ON RETRY. Not yet shown alone x3. | Read the log; run this spec alone three times before any change. No retry loop. |
| e2e/strategy-live.spec.ts:65, desktop-1280 (x1) | FLAKY | Line 29943: `Error: expect(received).toBeGreaterThan(expected)`; `Expected: > 4`, `Received: 4` after a 5 s poll on the push count. PASSED ON RETRY. Not yet shown alone x3. | Read the log; run this spec alone three times before any change. No retry loop. |

## Noise lines

- Line 26776 (`code: 'ECONNRESET'`, happy-dom `Fetch.onError` `socket hang up`): inside the `npm run lint` step, which passed (the unit suite line 27058 says `429 passed`, and the next step `Run npm run build` started at line 27063). Stderr from unit tests that passed. Not a cause. The script placed it under the step named `Run npm run lint`, which is the step its line range falls in.
- Line 30164 (`Error: read ECONNRESET`, vite `ws proxy error` in `preview-pinned.log`): printed by the step `Run tail -n 50 ...uvicorn.log ... || true` (line 30034), after the Playwright summary and after the failing step. Not a cause of the test results. Caveat: the vite proxy resets at 02:26:35 and 02:26:38 (UTC) fall inside the strategy-live test window. The log does not show that they caused its timeout; this is a lead for the FLAKY read, not a finding.

## Search

Command run (from this checkout):
`rg -n -F '\d{4}' tests tests_app frontend/tests frontend/e2e`
and `rg -n -F 'row-legs' frontend/e2e frontend/tests`

Folders: `tests`, `tests_app`, `frontend/tests`, `frontend/e2e`.

Hits for the class (a row-legs text expectation that requires a four-digit year):
- `frontend/e2e/my-strategies.spec.ts:59`: the failing line, already changed in e27d59c97 to `( \d{4})?`.
- `frontend/e2e/screen-my-strategies.spec.ts:174, 179, 182, 678`: expect year-free text (`'NIFTY 1 Dec 25600 PE'`), consistent with ADR-330 (19). Not the class.
- `frontend/tests/my-strategies.test.js:164, 260`: unit expectations without a year, consistent. Not the class.
- Other `\d{4}` hits (`strategy-display-format.spec.ts:24`, ISO-date and IST-time regexes) are other displays, not the row-legs text. Not the class.

Result: one member of the class (my-strategies.spec.ts:59), already fixed in e27d59c97. No other member found.

## Re-run

No. The failing group is STALE (step 8: no re-run can change a STALE result). The two FLAKY rows get no retry loop. No placed infrastructure line caused a failure, so no infrastructure re-run applies.

## Local check

Would it have caught it: no.
- `scripts/orchestrator/prepush.py` header: "Known gaps (not chased): Playwright e2e is CI's only". The unit suite (vitest) runs only `related` files; it does not run e2e specs.
- `python tools/ci_local.py --list`: the plan mirrors the kit's `ci.yml` only (lint, spec and kit checks, `kit_selftest`, and so on). No Playwright step appears in it, and `.github/workflows` app-tests.yml runs in CI alone.
- Missing check: a local Playwright run of `frontend/e2e/*.spec.ts` against a seeded backend, or a check that e2e expectations match the current ADR text. Choosing that check is the owner's call. Friction-log row (not written; text for the owner): `| <date> | CI frontend job red: my-strategies.spec.ts row-legs year expectation (ADR-330 (19)) missed locally; Playwright e2e is CI-only per prepush.py known gaps | new |`.
- Python packages: no import error in the log; not a cause.

## Fix

One class-level change for the `deliver` skill: the STALE class has one member, and its expectation is already corrected in commit e27d59c97 (`frontend/e2e/my-strategies.spec.ts` line 59: the year becomes optional, `( \d{4})?`, per ADR-330 (19)). So:
1. Confirm the branch head of integration/weekend-r3-1129 contains e27d59c97. Command to run, using the branch head sha: `git merge-base --is-ancestor e27d59c97 <branch head sha>` (exit 0 = contained). If it is not contained, merge or cherry-pick it through `deliver`, not by hand.
2. Local check of the fix (narrowest command, one spec on both projects): `cd frontend && npx playwright test e2e/my-strategies.spec.ts --project=mobile-390 --project=desktop-1280` (the backend and seeded catalogue must be running; not run here, see Not checked).
3. CI is the first proof on the new head, not the second. Do not report the run fixed before a green run on the new head.

The FLAKY rows are not fixed by this change. Their next step is a read of the log, then three alone-runs of each spec.

## Not checked

- Branch containment of e27d59c97 on integration/weekend-r3-1129: the log's commit 18728dd is not in this checkout (`git cat-file -t 18728dd` failed), so I did not verify it.
- The Playwright command in Fix step 2 was not run here (it needs the backend and seeded data, and the ground rules forbid CI starts).
- The three alone-runs for leg-picker and strategy-live were not run.
- `gh api` was not called: the log was given as input.
- The vite ws proxy ECONNRESET lead for strategy-live is not proven.
