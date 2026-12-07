# Diagnosis: frontend job 141193200320 (run 46213797723, "App tests", integration/weekend-r3-1129)

Short answer: the job went red at one step, `npx playwright test` (step starts log line 27710, error line 29985).
The runner says `2 failed, 3 flaky, 6 skipped, 1945 passed (16.3m)` (lines 29976-29984). The two failures are one
stale test expectation, run on two viewports. Vitest passed (429 files, 4404 tests, lines 27058-27059), and so did lint and build.
The ECONNRESET lines are not the cause.

| Group | Class | Evidence | First action |
|---|---|---|---|
| e2e/my-strategies.spec.ts:31 "a saved draft is listed after a reload..." on [mobile-390] and [desktop-1280]; failed on the first run and again on retry #1 (lines 29744, 29822) | STALE | Lines 29735-29739: expected `/^(NIFTY\|SENSEX) \d{1,2} [A-Z][a-z]{2} \d{4} \d+ (CE\|PE)$/`, received `"NIFTY 13 Oct 22750 CE"` (no year). Source: ADR-330 (19), the year is left out when the expiry is in the shown year. Commit e27d59c97 (2026-11-29 02:33 UTC, after the run ended at 02:27) already changes line 59 to `( \d{4})?`, "by the owner's word of 29 Nov 08:02". Earlier row-legs changes: 0931266b6 (lists show number and expiry), c82131e6e (u510, which added the year-required pattern). | Check that the failing run's head lacks e27d59c97, then bring it in (merge or cherry-pick). Do not touch product code. |
| e2e/leg-picker.spec.ts:66 on both viewports | FLAKY candidate (passed on retry, so FLAKY at most) | Failed first try (lines 27775, 28755), passed on retry #1 (27778, 28758). Error from line 29861: `strategy-builder` expected "computed", received "loading". Not proven flaky: no three alone-runs. | Not a failure of the run (it is under "3 flaky"). Do not edit. If it recurs, run it alone 3 times and record. |
| e2e/strategy-live.spec.ts:65 on [desktop-1280] only | FLAKY candidate | Failed (line 29651, 15.2s), passed on retry #1 (line 29684). Error from line 29943: `expect.poll(pushes.length).toBeGreaterThan(4)` stayed at 4 for 5000ms. The mobile-390 run of the same test passed (line 28703). A live-socket test, so a timing cause is plausible; not shown. | As above. |
| ECONNRESET noise (8 hits) | not a cause | Placed: lines 26776-26800 are happy-dom "socket hang up" stderr inside the Vitest step, which then passed (27058-27059). Lines 30164-30173 are in the `tail -n 50` log-dump step (starts 30034), printed after the Playwright summary and after the error at 29985; they are the vite preview ws-proxy log at 02:26:35 and 02:26:38, inside the strategy-live socket-kill test window (02:26:02-02:26:40). | Ignore. Do not re-run for them. |

## Search for other members of the class (step 7)
Cause: an e2e expectation that requires a four-digit year in a list-row contract name, now printed only when the
expiry is outside the shown year (ADR-330 (19)).
Command: `grep -rnE "\[A-Z\]\[a-z\]\{2\} \\d\{4\}|row-legs|NIFTY [0-9]{1,2} [A-Z][a-z]{2} 20[0-9]{2}" tests tests_app frontend/tests frontend/e2e`
Hits that matter: `frontend/e2e/screen-my-strategies.spec.ts:174,179,182,678` expect no year ("SENSEX 3 Dec 82000 CE"), so they agree
with the new rule. `frontend/tests/my-strategies.test.js:164,260` expect "NIFTY 13 Oct 22800 CE and 3 more", same rule.
`strategy-display-format.spec.ts:24` and `pr2a-left-fixes.test.js:71` match captured-time stamps, not leg names. Tests that
print a year (`display-format.test.js:103-109`, `chain-selection.test.js:211`) cover other components with explicit year cases.
Result: `my-strategies.spec.ts:59` was the only stale year-required row-legs expectation; it is already fixed in e27d59c97. I did not run the specs.

## Would a re-run help?
No for the STALE group (the same expectation fails again). The two flaky candidates already passed on retry and did not
decide the result. No infrastructure line sits in the failing step, so no re-run is justified.

## Would the local check have caught it?
No. `scripts/orchestrator/prepush.py` line 58: "Known gaps (not chased): Playwright e2e is CI's only". It runs lint, build and
Vitest; the Vitest list-row tests passed. I did not read ci_local.py in full, so I cannot say whether it runs the e2e step.
Missing check: a Playwright run of the specs touched by a display-format decision (here `my-strategies.spec.ts`). Row for
`docs/process/friction-log.md` (not written, repo is read-only):
`| 2026-12-06 | CI frontend job 141193200320 red: e2e/my-strategies.spec.ts:59 still wanted a year after ADR-330 (19); local check skips Playwright | prepush.py known gap "Playwright e2e is CI's only" | new: owner to choose a cheap local e2e check for specs touched by a wording or format decision |`

## One class-level fix for `deliver`
Update the expectation from the decision (already done by e27d59c97), make sure the PR head contains it, and push for one
new run. Nothing is fixed until a run on the new head is green.

## Not checked
Whether the failing run's head predates e27d59c97 (I did not query the run's head_sha); the cause of the two flaky tests (no
alone-runs); whether ci_local.py covers Playwright; the screenshots and traces, which are not in the log.
