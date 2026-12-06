# final-report.md (Lane Z4, Sun 29 Nov 2026, 16:30 IST)

## Part 1: the new top line of RESULTS-lane-z4.md (replaces the 15:15 line)

STATUS 16:30 IST Sun 29 Nov | wave 4 (F1c, frontend only, no migration, backend diff empty): Fixed, not tested (the highest status I may claim; CI green is the server's word, nobody has walked it on the PC) | CI on the wave 4 commit ebfb207b8 (code = F1c 565c53a03 on the frozen e2ab69bc0), read 16:30: ALL green: api, frontend, domain-tests, execute-screen-e2e, coverage, close-keywords. The 15:10 red frontend job (apt mirror down at 'npx playwright install-deps chromium', exit 100, no test failed) and the then-running api job are superseded by this | not shown: STOP-22 (screen-positions.spec.ts:1587, 351 vs 319) is red on my cloud box on both e2ab69bc0 and 565c53a03; CI is green, which fits a box difference and not an F1c regression; I have not seen the CI spec list, so I claim no more | READY FOR THE PC: wave 4 is takeable (its own condition, CI green on the wave 4 commit, is met): move the checkout from e2ab69bc0 to the wave 4 commit, `npm ci` and `npm run build` in frontend/, restart the frontend server ONLY; nothing to migrate (`alembic heads` = 0064_order_attempts); rollback = checkout e2ab69bc0, rebuild, restart the frontend server; once it runs, the one-tab caution (review F2) is lifted | SAFE TO CLOSE (head ebfb207b8 plus the docs-only commit that carries this line; left: see closing message) | next push: none, queue empty | blocker: none (messages to "@parent" are refused, device trust, so this line is the report)

## Part 2: closing message for the coordinator (send_message is refused; it stays here and in RESULTS)

Lane Z4 to coordinator, 16:30 IST Sun 29 Nov. Bad news first.

1. I could not message you, so you have had no word from me since the 15:15 line. Everything below is also the top line of RESULTS-lane-z4.md.
2. Not proven: wave 4 has never been walked in a browser on the PC. Browser spec STOP-22 (screen-positions.spec.ts:1587, a height 351 vs 319) still fails on my cloud box, on the frozen e2ab69bc0 as well as on wave 4. CI is green on both, so I read it as my box, but that is my reading. Do not count wave 4 as "proven on the build" until the PC has walked Positions, Paper list ("walked on a lane branch" is not "proven on the build").
3. Good news, from the CI page read at 16:30: wave 4 commit ebfb207b8 is green in api, frontend, domain-tests, execute-screen-e2e, coverage and close-keywords. The earlier frontend red (apt mirror, exit 100, no test failed) is gone, so the Playwright specs have now run on CI for this commit. I did not see whether that was a rerun. Head to quote: ebfb207b8 (code F1c 565c53a03). That sha is from my 15:10 read; I have not re-read origin, so confirm it with `git ls-remote` before archiving.
4. What wave 4 does: cures review F2 (money path). On Positions, Paper list, after another tab decides an unknown-outcome exit, or after this tab's own 201, the list is marked stale and Exit is held until the next read lands (ADR-330 (75), (76)). Files: PaperStrategies.vue, one constant in frontend/src/lib/tracking.js, new test frontend/tests/exit-stale-list-f1c-1129.test.js. Vitest 4453 passed locally and on CI; PostgreSQL 16, 8 files, 174 passed.
5. Your next step (pull order step 5; its condition is now met): the PC takes wave 4 as the optional follow-up to the frozen build. Frontend only: move the checkout, `npm ci` and `npm run build` in frontend/, restart the frontend server only (API, worker, feed untouched: backend diff empty, no migration). Rollback: checkout e2ab69bc0, rebuild, restart the frontend server. Send this to the PC session by direct message in the same step, not only as a PR comment (29 Nov lesson: the PC sat idle about 4 h).
   - PC checks, market closed (enough, none places an order): open Positions, Paper list; after an unknown-outcome Exit in tab A, decide it in tab B; tab A must show the list stale with Exit held until a read lands; then the row shows its new lots and Exit works again.
   - PC checks, live: the same sequence with a real paper exit in market hours, one tab then two; confirm no second exit goes out under a new key.
6. Still open, owners are not me (I fixed none of these; two review rounds are used, no third):
   - F1 (MAJOR, latent, backend order_outcome.py: an Execute attempt never closes after a non-clean end) and F4: lane B2. Matters only when the order path is switched on (ADR-281).
   - F3 (590 reads as a plain refusal, tracking.js): lane F3. F5 to F9 and N1 to N4 are minor, as in the two review tables in the file.
   - D2: tests_app/test_exit_door_real_fd3.py:292 (`calls["n"] >= 2` gets 1), lane RA, the only failure of my wave 2 DB run (1 of 418). Not re-run since.
   - Left out of the build on purpose: real = paper (review failed: stops left armed after a real exit), RA2 beyond dc1aeebd8, B1b beyond 0724c4956, migration 0065_position_tags.
7. Gaps in my own file: it has no `task / model / minutes` table and no "To file as deferred issues" list, and wave 4's new on-screen sentences, if any, are not listed as "pending owner read". I cannot tell from the file whether the stale-list hold shows a new sentence; the owner should read it on the PC. File the deferred items from point 6 yourself.
8. Time note: my box clock reads 7 Dec; I stamped 16:30 from the task, not from `TZ=Asia/Kolkata date`. Read commit times, not my stamp.

SAFE TO CLOSE (head ebfb207b8 plus the docs-only results commit; left: points 2, 6 and 7). Hold the archive until the ls-remote check shows that docs commit on integration/weekend-r3-1129, since I could not push or message from here.

## Where each piece would go (nothing was written to the repo, pushed or sent)
- Part 1: first line of docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md on the build branch, docs-only push.
- Part 2: the same file under that line (and to "@parent" if the refusal lifts); the direct message to the PC is the coordinator's.
