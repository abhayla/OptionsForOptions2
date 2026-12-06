# Lane Z4 final report (wave 4, F1c), desk task, 29 Nov 2026

Scope of this file: the text I would put at the top of the lane's results file, then the closing message to the coordinator. Nothing was written into REPO, committed, pushed or sent.

Where each piece goes:
- Part A (the new top line) goes as line 1 of `docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md` on the lane's own branch, replacing the old top STATUS line. The old line is kept as the line below it.
- Part B (the closing message) is the text for the send to "@parent". Messages to the coordinator are refused for this lane, so the top STATUS line of the pushed results file is the report the coordinator reads.

## Part A: new top line of RESULTS-lane-z4.md

STATUS 16:30 IST Sun 29 Nov | WAVE 4 = F1c (frontend only, NO migration, backend diff empty per the attached results; head 565c53a03 on integration/weekend-r3-1129, fast-forward onto frozen e2ab69bc0; cures review F2: Positions Paper list marked stale after another tab decides and after its own 201, until a read lands; ADR-330 (75) and (76)): Fixed, not tested | CI on 565c53a03 all green (api, frontend, domain-tests, execute-screen-e2e, coverage, close-keywords) | next push: none (desk task, nothing pushed) | blocker: none

Time note: 16:30 IST is the time given in the task. The sandbox clock read `Mon Dec 7 04:55 IST 2026` when I ran `TZ=Asia/Kolkata date`, so the stamp is the task's time, not a clock reading of mine.

## Part B: closing message to the coordinator

Lane Z4 (build lane, round 3, wave 4). Head 565c53a03 (F1c). Status of this wave: Fixed, not tested. Browser walk not done; no third Opus review (owner's rule: two rounds).

SAFE TO CLOSE (head 565c53a03, what is left: listed below)

### PC steps (round 3 pull order, step 5), given twice

Wave 4 changes the frontend only. Nothing to migrate. API, worker and feed need no restart.

Market closed (no order is placed):
1. Move the checkout from e2ab69bc0 to 565c53a03. Check `git rev-parse HEAD` prints 565c53a03.
2. `alembic -c backend/ofo_app/alembic.ini heads` must print one line, `0064_order_attempts`.
3. In frontend/: `npm ci` then `npm run build`. Restart the frontend's own server only.
4. Open Positions, Paper list. The page must load with no error banner. Stale-gate proof (F2 fix) is CLOUD ONLY: two tabs, one tab forces an unknown outcome on Exit, the other tab decides it while the list GET is held. Expected: the row is marked stale, Exit is disabled until the next read lands, and exactly one POST is sent.
5. Rollback: move the checkout back to e2ab69bc0, rebuild, restart the frontend server.

Live (market open, PC):
1. Same steps 1 to 3. Owner decides whether to run the live walk at all: Exit is a paper order, and this walk needs a real unknown outcome, which cannot be forced safely on the live market.
2. Observe only: Positions, Paper list loads with the expected lots; Exit and Stops appear only on paper rows.
3. Do not press Confirm on any order until the PC round's plan starts.
4. Keep the one-tab caution until the market-closed stale-gate proof (step 4 above) has passed on the PC. The results file lifts the caution once wave 4 runs; that lift is my recommendation, the owner decides.

### What is left (for the owner lanes; the coordinator files the deferred ones)

| Id | Sev | What | Owner lane | Status |
|---|---|---|---|---|
| F2 | MAJOR (money) | Positions Paper list stale after another tab decides | F1b, cured here by F1c | Fixed, not tested |
| D2 | defect | tests_app/test_exit_door_real_fd3.py:292, `calls["n"] >= 2` gets 1 (N7 second kind read) | RA | open; the one failure of the last DB run |
| F1 | MAJOR latent | open Execute attempt never closes after a non-clean end (order_outcome.py:110, :178-180) | B2 and Return-door owner | open; latent while ADR-281 keeps the order path off |
| F9 | minor | 0064 downgrade drops the table with open attempts; no check | B2 | open; the pull order documents it |
| F3 | minor | 590 read as a plain refusal in frontend/src/lib/tracking.js:87-97 | F3 | open |
| F4 | minor | double press same key and body: R2 adopts R1's attempt | B2 | open; chain suspected |
| F5 | minor | stop saved, list read fails twice: attempt recorded not_stored | B2, RA2 | open |
| F6 | minor | keyed add crashes leaving Redis 'pending'; 581 up to 600 s | B2, FJ2 | open; bounded |
| F7 (review round 1; not the same as F1b's hand-over F7) | minor | a REAL held-at-broker row keeps Exit and Stops on the Positions Paper list | FJ2, RA2 | suspected |
| F8 | minor | connected, market closed: a stored close after restart reads LIVE with as_of None | RA2, F3 | suspected; needs a browser walk |
| N1 | minor | Exit 503, SPA unmount, site data cleared, remount: two POSTs | F1b | open |
| N2 | minor | unmounted page's old lock written back after a newer lock on the same strategy | F1b | open; write-back confirmed |
| N3 | minor | lock write refused (quota): held key deleted, next Confirm sends a new key | F1b | open |
| N4 | minor | drops passing `{key, at}` stub write `nonce: null` | F1b | open; no break found |

Resolved in the attached results (not open here): D1 (FJ test pins vs F1b), fixed by the corrected pins in the round 3 pull order. Also resolved: the 590 code clash (B1b took 591).

Not in this round and not claimed: real = paper, B1b beyond 0724c4956, RA2 beyond dc1aeebd8, migration 0065_position_tags.

Environment notes (not code):
- STOP-22 (S-26, screen-positions.spec.ts:1587, layout 351 vs 319): red on this cloud box for both frozen e2ab69bc0 and 565c53a03; CI's browser job on e2ab69bc0 was green. Treat as a box difference, not an F1c regression. Check the frontend job log on 565c53a03 to see whether the Playwright specs ran there (the attached results say they did not run on ebfb207b8).
- ebfb207b8 frontend job failed at `npx playwright install-deps chromium` (apt mirror), a runner fault. The brief says CI is now green on 565c53a03.
- `pip install lupa==2.8` is needed on the cloud box for six RA2 tests.
- A test database that ran an earlier 0064 must `downgrade 0062_order_request_keys_expiry` then `upgrade head`; rebuild it after any browser run.

### Task / model / minutes

| Task | Model | Minutes |
|---|---|---|
| Final report for wave 4 (this file) | Haiku (mechanical) | not recorded in the attached results |

### Evidence for the claims in this report

| Claim | Evidence (command run this turn + result line) |
|---|---|
| The clock here is not the task's time | `TZ=Asia/Kolkata date` printed `Mon Dec  7 04:55:21 IST 2026` |
| REPO HEAD is e39f04304 (2026-11-29 09:38 UTC), before wave 4 | `git -C <REPO> log -3`: `e39f04304 ... STATUS, CI on wave 4 so far` |
| Wave 4 commit 565c53a03 is NOT in REPO, so its diff cannot be checked here | `git -C <REPO> cat-file -t 565c53a03` printed `fatal: Not a valid object name 565c53a03` |
| The frozen commit e2ab69bc0 and CI commit ebfb207b8 are not in REPO either | `cat-file -t e2ab69bc0` and `cat-file -t ebfb207b8`: both `Not a valid object name` |
| Backend-empty and CI-green claims rest on the attached results and the brief, not on a command here | Read of the attached RESULTS-lane-z4.md (top STATUS line and wave 4 section) |
| The skill's rules used here (SAFE TO CLOSE form, Fixed-not-tested ceiling, PC steps twice, RESULTS top line) | Read of the lanes SKILL.md in the given skill folder |
| The lanes skill in REPO is deleted on purpose and was not restored | `git -C <REPO> status --short`: ` D .claude/skills/lanes/SKILL.md` and the rest |
