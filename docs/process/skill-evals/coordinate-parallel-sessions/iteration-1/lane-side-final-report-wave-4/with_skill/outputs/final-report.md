# Lane Z4 final report (29 Nov 2026, about 16:30 IST)

## Part 1: new top line of `docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md`
(Replaces the existing line 1. The old line is dropped: it still says "frontend job RED" and "server job running".)

STATUS 16:30 IST Sun 29 Nov | WAVE 4 CI ALL GREEN: wave 4 on integration/weekend-r3-1129 (code = F1c fix/r3-positions-stale-1129 565c53a03, on the frozen e2ab69bc09ab7eec5c35bac52164c0301b4e4130; the CI commit read earlier as ebfb207b8 is the one the green run is on) | CI on the wave 4 commit (read 16:30): api, frontend, domain-tests, execute-screen-e2e, coverage, close-keywords ALL green (the frontend job that was red at 15:10 had failed at the install-deps step, an unreachable apt mirror, a runner fault; this run passed it, so the Playwright specs ran on CI; the api job that was still running at 15:10 ended green) | WAVE 4 = frontend only, NO migration, backend diff empty: PaperStrategies.vue, one constant in frontend/src/lib/tracking.js, one new test file frontend/tests/exit-stale-list-f1c-1129.test.js; cures review F2 (Positions Paper list stale after another tab decides, and after its own 201, until a read lands; ADR-330 (75), (76)) | F2: Fixed, not tested (CI green and my local vitest 4453; the two-tab walk on the PC is PC ONLY and nobody has run it) | LOCAL on 565c53a03 (unchanged): prepush TOTAL PASS 1151.7 s; PostgreSQL 16, 174 passed; Positions and builder specs 470 to 471 of 472, the one red STOP-22 (S-26, screen-positions.spec.ts:1587, height 351 vs 319) fails the same on the frozen e2ab69bc0 in this box and was green on CI: a cloud-box difference | REVIEW: Opus rounds 1 and 2 REVISE on the earlier tree; F1c ran its own review; no third Opus round (owner's rule); still open: F1 latent B2, F3 to F9, N1 to N4 | LEFT OUT: real = paper, B1b beyond 0724c4956, RA2 beyond dc1aeebd8 | MIGRATIONS: one head 0064_order_attempts, unchanged | ROUND 3 READY FOR THE PC: yes on the frozen e2ab69bc0; wave 4 is now TAKEABLE (the CI condition in pull-order step 5 is met) | next push none | blocker: none

Also change in the same results-file-only push (documentation path):
- Pull order step 5: replace "Take it only after CI on the wave 4 commit is green" with "CI on the wave 4 commit is green (16:30)". The one-tab caution is lifted only once wave 4 is running (as step 5 says); if the PC stays on e2ab69bc0 the caution stays.
- Add the table the rules require (the file has no `task / model / minutes` table; I did not record minutes and will not invent them):

| task | model | minutes |
|---|---|---|
| waves 2 and 3 merges and checks, e2e-text push, wave 4 move | Sonnet | not recorded |
| Opus review rounds 1 and 2 (run for the lane) | Opus | not recorded |

- "Pending owner read": wave 4 adds no new on-screen sentence (the stale-list hold uses existing wording; confirm before the owner reads). Sentences of earlier waves are listed in the source lanes' RESULTS.

### To file as deferred issues (the coordinator files them once; I filed none)
1. D2, owner lane RA: tests_app/test_exit_door_real_fd3.py:292 `calls["n"] >= 2` gets 1; `test_n7_a_stop_stored_then_a_failed_kind_read_still_answers_success_with_the_line_unknown` is the only failure of the final DB run.
2. Review F1 (MAJOR, latent while the order path is off, ADR-281), owner B2 and the Return-door lane: an Execute ending with a non-clean error leaves its REAL attempt open; later Execute is refused 590. Evidence: order_outcome.py:110, 178-180, 232.
3. Review F3 (590 read as a plain refusal, tracking.js), F4, F5, F6, F7, F8, F9: minor, owners as in my review tables.
4. Review N1 to N4 (F1b unknown-lock edge cases): minor.
5. Flaky `frontend/e2e/strategy-live.spec.ts:65` (2 projects, passes on retry).
6. CI frontend job: `npx playwright install-deps chromium` failed once (exit 100, apt mirror); a rerun passed. Candidate: retry that step.
7. Cloud-box STOP-22 layout height difference (351 vs 319): green on CI, red locally.
8. Friction-log candidates: a database that ran an earlier 0064 must downgrade to 0062 then upgrade; a browser run pollutes the shared test database (rebuild after); `pip install lupa==2.8` is needed on the cloud box.

### For the owner lane
Nothing new. D1 (two FJ test pins) was corrected in the freeze build (F1b aced7f5c8).

## Part 2: closing message for the coordinator
(The message to "@parent" is refused, so this goes in the results file under "Closing message"; its first line is the STATUS line above, pushed early.)

Z4 to coordinator, 16:30 IST: wave 4 CI is green on all six jobs (api, frontend, domain-tests, execute-screen-e2e, coverage, close-keywords). The frontend job that was red at 15:10 failed only at an apt mirror step; it passed this time and the browser specs ran. Wave 4 (F1c, frontend only, no migration, backend diff empty) is takeable for the PC round: move the checkout from e2ab69bc0 to the wave 4 commit, rebuild the frontend, restart the frontend server only (pull-order step 5; nothing else restarts). Round 3 stays ready on the frozen e2ab69bc0 either way. F2 is "Fixed, not tested". PC steps, market closed: open Positions, Paper list in two tabs, answer one exit "unknown" in tab A, decide it in tab B, and confirm tab A holds Exit until its list re-reads (places no order). PC steps, live: the same with the market open, only once the order path is on. The one-tab caution is lifted only once wave 4 runs. I need nothing from you. I filed no issues: the list is in my results file under "To file as deferred issues".

SAFE TO CLOSE (head: the results-file push on integration/weekend-r3-1129 on top of the wave 4 commit; its sha is read from `ls-remote` after the push and is not known at the desk; what is left: nothing of mine; open for others: D2 (RA), F1 latent (B2), F3 to F9, N1 to N4, the PC checks above)
