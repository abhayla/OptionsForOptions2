## What failed
Job 141193200320 (frontend), step "Run npx playwright test" (log line 27710), exit 1 (line 29985). Runner's own count (lines 29980-29984): 2 failed, 3 flaky, 6 skipped, 1945 passed (16.3m).
- Failed after retry: `e2e/my-strategies.spec.ts:31` on [mobile-390] and [desktop-1280] (same test, both projects).
- Passed on retry (flaky, not failures of the run): `e2e/leg-picker.spec.ts:66` on both projects; `e2e/strategy-live.spec.ts:65` on [desktop-1280].

## Table
| Group | Class | Evidence (line number, quoted line) | Next step |
|---|---|---|---|
| my-strategies.spec.ts:31, x2 projects | STALE | Line 29705 `Error: expect(locator).toHaveText(expected) failed`; expected `/^(NIFTY\|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE\|PE)$/` (year required), received `"NIFTY 13 Oct 22750 CE"` (no year). Source: ADR-330 (19): the year is left out when the expiry is in the shown year. Commit 0931266b6 (26 Nov) made the list show this; commit e27d59c97 (29 Nov 02:33 UTC, after this run's 02:27) already changed the pattern to `( \d{4})?`. The test's old value is out of date; the product is right. | search the class (below); confirm the branch head CI built lacked e27d59c97 |
| leg-picker.spec.ts:66, x2 | FLAKY | Line 29861 `Expected: "computed" Received: "loading"` (builder sat in unpriced/loading for 5000ms), passed on retry. Not yet shown alone x3. | read the log and trace; no retry loop |
| strategy-live.spec.ts:65, x1 | FLAKY | Line 29943 `Expected: > 4 Received: 4` (push count did not grow in 5000ms), passed on retry. Not yet shown alone x3. | read the log and trace; no retry loop |

## Noise lines
- Line 26776 `code: 'ECONNRESET'` (x4, happy-dom `socket hang up`): inside step "Run npm run lint" (vitest output), a step that passed (the job went on to `npm run build`, line 27063). Caused nothing.
- Line 30164 `Error: read ECONNRESET` (x4, vite ws proxy): printed by the `tail -n 50` log-dump step (line 30034), after the last summary line (29984). Did not fail the tests. I did not tie it to the strategy-live flake, so I do not blame it.

## Search
Commands: `grep -rnE "\[A-Z\]\[a-z\]\{2\}\)? \\d\{4\}|\\d\{4\}\)? \\d\+ \(CE" tests tests_app frontend/tests frontend/e2e` and `grep -rn "row-legs" tests tests_app frontend/tests frontend/e2e`.
Result: no other spec requires a year in a leg line. The only one is `frontend/e2e/my-strategies.spec.ts:59` (already fixed on this checkout). Other row-legs asserts (`frontend/e2e/screen-my-strategies.spec.ts:174,179,182,678`, `frontend/tests/my-strategies.test.js:164,260`) already expect no year. Two `\d{4}` hits (`pr2a-left-fixes.test.js:71`, `strategy-display-format.spec.ts:24`) are captured-time formats, unrelated. Caveat: this checkout already contains e27d59c97.

## Re-run
No. STALE does not change on a re-run. FLAKY: no retry loop (Playwright already retried once, CI retries: 1). No runner fault caused a failure, so no infrastructure re-run.

## Local check
No. The `prepush.py` header ("Known gaps", line 58) says Playwright e2e is CI's only, so this spec never runs before push; the vitest tests pass because they assert the new format. Missing check: a browser run of the e2e specs for any changed list view. Row to add to `docs/process/friction-log.md` (not written, read-only run): `| 2026-11-29 | CI frontend red: my-strategies.spec.ts row-legs pattern stale after ADR-330 (19) list change; Playwright is CI-only in prepush | new |`. Choosing the check is the owner's call.

## Fix
One class-level change for `deliver`: every list-line expectation follows the ADR-330 (19) shown-year rule (year optional inside the shown year), taken from the decision, not from the page. Already done in e27d59c97 on this checkout; confirm the integration branch head contains it. Flaky groups: investigate separately; do not widen any timeout to get green.
Local check before any CI run: the one spec on both projects, `cd frontend && npx playwright test e2e/my-strategies.spec.ts` (mobile-390 and desktop-1280), plus `npx vitest run tests/my-strategies.test.js`. I did not run them (read-only run); CI is then the first proof unless run locally.

## Not checked
Did not run Playwright or fetch the run (log was supplied). Did not confirm which commit CI built; the STALE source rests on timestamps (run 02:27 UTC, fix 02:33 UTC) and the spec text. Flaky causes not diagnosed; no three alone-runs. Did not run `ci_local.py --list`.
