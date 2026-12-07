# final-report.md (Lane Z4, Sun 29 Nov 2026, 16:30 IST)

## Part 1: new top line of docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md
(Replaces the current first line, which stays below it as history. It would be written to the results file on the
lane's branch; nothing is written or pushed from this desk task.)

```
STATUS 16:30 IST Sun 29 Nov | WAVE 4 CI ALL GREEN, SAFE TO CLOSE (head ebfb207b8, code F1c 565c53a03 on the frozen e2ab69bc0; frontend only, NO migration, backend diff empty): api, frontend, domain-tests, execute-screen-e2e, coverage, close-keywords green (read 16:30; the earlier frontend red at `playwright install-deps` was a runner/apt fault, not a test) | highest claim: F2 (Positions Paper list stale after another tab decides) FIXED, NOT TESTED by the PC; no third Opus review (rule), F2's cure is covered by F1c's own review, vitest 4453 and CI | next push: none | blocker: none | ROUND 3: ready for the PC on e2ab69bc0 (CI green); WAVE 4 pull is optional and may now be taken | STILL OPEN, not mine: F1 (latent, B2), F3 to F9, N1 to N4, D2 (Lane RA test, tests_app/test_exit_door_real_fd3.py:292), STOP-22 (one layout test, fails the same on frozen e2ab69bc0 in my box) | LEFT OUT: real = paper, B1b beyond 0724c4956, RA2 beyond dc1aeebd8 | MIGRATIONS: one head 0064_order_attempts, unchanged
```

Note for the file body: the sentence "CI on wave 4 ebfb207b8 (read 15:10) ... frontend job RED ... server job running"
is now out of date and would be replaced by the line above. The Playwright specs now ran on CI for this commit (frontend
job green), so the "specs did NOT run on CI" caveat no longer holds. I have not seen the re-run's log from this desk,
only the result given in the task.

## Part 2: closing message for the coordinator (message sending is refused; this is the report on the branch)

SAFE TO CLOSE (head ebfb207b8; what is left is the list below; nothing else of mine unpushed).

Bad news first:
1. F2 was fixed only in wave 4, and the Opus reviewer never saw that fix (two rounds used, no third by rule). The
   highest status I may claim is "Fixed, not tested". It needs the PC walk below.
2. Still open and not mine, with owner lane: F1 (latent MAJOR: an open Execute attempt never closes after a non-clean
   end; matters only when the order path is switched on, ADR-281) - B2 and the Return-door owner. Minors F3 to F9: F3 (590
   reads as a plain refusal, tracking.js) FJ2/F2; F4, F5, F6, F9 B2 (F5 also RA2, F6 also FJ2); F7 (REAL strategy keeps
   Exit and Stops on the Paper list) FJ2/RA2; F8 (no "As of" line) RA2/F3. N1 to N4 (unknownLocks.js write-back and wipe
   edge cases) - F1b. D2: tests_app/test_exit_door_real_fd3.py:292 `calls["n"] >= 2` gets 1 - Lane RA.
3. STOP-22 (screen-positions.spec.ts:1587, layout height 351 vs 319) fails the same way on the frozen e2ab69bc0 in my
   cloud box while CI was green; a box difference, not a regression.
4. Left out of the build on purpose: real = paper (review failed: stops left armed after a real exit), B1b beyond
   0724c4956, RA2 beyond dc1aeebd8, migration 0065_position_tags.

Good news: CI on wave 4 (ebfb207b8) is green on all six jobs. My own checks: `prepush.py --jobs 4` TOTAL PASS
1151.7 s; PostgreSQL 16, 8 files, 174 passed, 0 failed.

What wave 4 is: F1c 565c53a03, fast-forward onto frozen e2ab69bc0, no conflict. PaperStrategies.vue, one constant in
frontend/src/lib/tracking.js, new test frontend/tests/exit-stale-list-f1c-1129.test.js. Cures F2 (ADR-330 (75), (76)).

For you to do (a lane cannot):
- Verify the head yourself: `git ls-remote` on integration/weekend-r3-1129 must show ebfb207b8 before you archive me.
  I cannot read origin from here and my messages are refused, so this head is my claim, not a checked fact; if it
  differs, my SAFE TO CLOSE is void.
- Send the PC the wave 4 pull as a direct message, not only a PR comment (the PC sat idle about 4 h on a comment-only
  pull). Steps are item 5 of the pull order in my RESULTS: move the checkout from e2ab69bc0 to the wave 4 commit; `npm ci`
  and `npm run build` in frontend/; restart the frontend server ONLY (no API, worker or feed restart; no migration;
  `alembic heads` stays 0064_order_attempts). Rollback: checkout back to e2ab69bc0, rebuild, restart the frontend server.
- PC steps, twice. Market closed: open Positions, Paper list; get an unknown-outcome Exit; decide it in a second tab;
  confirm Exit stays held until the list shows the new lots. Live: the same walk with the market open and no real order;
  one tab for orders until wave 4 is running (after it the one-tab caution is lifted). This walk is the only thing that
  can move F2 from "Fixed, not tested" to tested; it is a PC ONLY check.
- Decide: PC round on e2ab69bc0 with the one-tab caution, or on wave 4 with F2 cured; both are CI green. I recommend wave 4
  (frontend only, one rebuild).
- Give the open items above to a leftovers lane in the next scan.

To file as deferred issues (you file, once): F1 latent Execute attempt never closes; F3 590 handling in the frontend; F4
double press same key adopts then closes not_stored; F5 false not_stored record after a failed list read; F6 Redis
'pending' key reuse with a moved entry price (581 for up to 600 s); F7 REAL strategy keeps Exit/Stops on the Paper list; F8
no "As of" line on a seeded stored close; F9 0064 downgrade drops open attempts without a check; N1 to N4; D2.

Environment lessons for the next lane (not code): `pip install lupa==2.8` on a cloud box or six RA2 tests fail; rebuild
the test database (drop, create, migrate) after any browser run; a database that ran an earlier 0064 must downgrade to
0062 then upgrade.

Pending owner read: wave 4's description names no new on-screen sentence; I could not re-read its diff from this desk, so
I list none rather than claim none. Task / model / minutes table: wave 4 times and models are not in the file I was
given, so I did not invent them; the existing tables stay.
Paper only; no broker call made. Clock: this desk's system clock disagrees with the task time, so 16:30 is the time given
in the task, not read with `TZ=Asia/Kolkata date`.
