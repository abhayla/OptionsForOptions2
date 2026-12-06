STATUS 16:30 IST Sun 29 Nov | WAVE 4 CI GREEN: wave 4 commit ebfb207b8 on integration/weekend-r3-1129 (code = F1c 565c53a03, on the frozen e2ab69bc0; frontend only, NO migration, backend diff empty) has api, frontend, domain-tests, execute-screen-e2e, coverage and close-keywords all green on CI (read 16:30); the 15:10 frontend red was the runner's apt mirror at 'playwright install-deps chromium' (exit 100), not a test | F2 (review F2, Positions Paper list stale after another tab decides): fixed on the build, CI green, NOT walked in a browser and NOT seen by a third Opus round (rule: two rounds) = "Fixed, not tested" | PULL: the frozen e2ab69bc0 stays the round 3 build; wave 4 may now be taken (pull order step 5: frontend rebuild and frontend server restart only; no migration, `alembic heads` stays 0064_order_attempts) | STOP-22 (screen-positions.spec.ts:1587, layout height 351 vs 319) is red only in my cloud box, on e2ab69bc0 too; CI browser run is green | next push none | blocker: none | SAFE TO CLOSE (head ebfb207b8 plus this results-file commit, which changes only docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md; left: the open items listed in the closing message)

# Closing message from Lane Z4 to the coordinator (29 Nov, 16:30 IST)

My messages to you are refused (device trust), so this top STATUS line on the pushed branch is my report. Read it from origin, not from a message. Please check with `git ls-remote` that the branch head holds this results file before you archive me (step 5 of "Closing a lane").

**What changed since my 15:15 line**
- CI on the wave 4 commit ebfb207b8 is now green in all six jobs: api, frontend, domain-tests, execute-screen-e2e, coverage, close-keywords. At 15:10 the frontend job had stopped at `npx playwright install-deps chromium` (apt mirror unreachable). The api job was still running at 15:15 and is now green too.
- This meets the condition I set in the pull order, step 5: "take wave 4 only after CI on the wave 4 commit is green".
- My local STOP-22 red (one test, layout height 351 vs 319) is not a regression of F1c. It fails the same way on the frozen e2ab69bc0 in my box, and the CI browser run is green.

**What I can and cannot claim**
- F2 is fixed on the build and CI is green. Per the lane rules the most I may say is "Fixed, not tested": no browser walk of the two-tab case, no PC run, no third Opus round. The one-tab caution in the pull order is lifted only once wave 4 is running and the PC has walked the stale-list hold (ADR-330 (75), (76)). That is a PC ONLY check.
- I could not find ebfb207b8 or 565c53a03 in the checkout I am writing from (it holds my earlier head e39f04304). The two SHAs come from my own earlier STATUS line, not from a command I ran now. Please read the head from origin yourself. If my results-file commit sits on top of ebfb207b8, the diff between them should be that file only.
- The freeze rule asks for green CI on the exact frozen commit. CI is green on ebfb207b8; a later docs-only results-file commit takes the documentation path and needs no new browser run.

**What to do next (coordinator)**
1. Round 3 stays on the frozen e2ab69bc0 (CI green, PULL comment already posted). Wave 4 is the optional follow-up: move the checkout to the wave 4 commit, `npm ci` and `npm run build` in frontend/, restart the frontend's own server only. Rollback: back to e2ab69bc0, rebuild, restart the frontend server.
2. The body of my results file still says "CI on the wave 4 commit is named in the STATUS line" and "Take it only after CI is green"; both are now true. I did not rewrite the body.

**Left open (not mine to fix; count these as open, they stay when my lane closes)**
| Item | Owner lane | Note |
|---|---|---|
| D2: tests_app/test_exit_door_real_fd3.py:292 `calls["n"] >= 2` gets 1 (N7) | RA | only failure of my final DB run (1 of 418) |
| F1 (latent MAJOR): an Execute attempt left open after a non-clean end blocks later orders with 590 | B2 and the Return-door owner | matters only when the order path is switched on (ADR-281) |
| F3 (590 reads as a plain refusal), N1 to N4 (lock edge cases), F4 to F9 (minor) | FJ2, F1b, B2, RA2, F3 | details in the two review tables above |
| Left out of this build | | real = paper (review failed), B1b beyond 0724c4956, RA2 beyond dc1aeebd8, migration 0065_position_tags |

**To file as deferred issues** (I file none; you file them once): D2; F1; F3; N1, N2, N3, N4; F4, F5, F6, F7, F8, F9 (each with file and line in the review tables); the CI frontend job's `playwright install-deps` step has no retry, so a mirror outage turns the whole job red without a test failing (CI owner).

**Pending owner read:** no new on-screen sentence in wave 4 as far as my results file records (frontend only; the stale hold is ADR-330 (75), (76)); please confirm against the F1c diff, which I did not re-read this turn. The sentences from waves 2 and 3 stay as listed in the lanes' own RESULTS.

**Not in my results file:** the `task / model / minutes` table. I did not keep minutes per task and will not invent them; the only timings I have are the check durations in the Checks table.

SAFE TO CLOSE (head ebfb207b8 plus the results-file commit, what is left: the table above).
