# Close-out: archiving finished lanes, Sun 29 Nov 2026, about 10:55 IST (desk plan; nothing archived or pushed)

Basis: skill `coordinate-parallel-sessions` (lesson 23, sweep step 6) and `lanes`, "Closing a lane", step 5 (owner,
29 Nov: "whenever a lane needs archiving, then you should do it"). The attached plan was last written 23:45 IST Sat, so
it is about 11 hours old: every state below is a claim until re-read this sweep.

## 1. Bad news first
- The plan names only 9 closed lanes (RA, FJ, TG, Z2, FD5, FE4, RA2, FJ2, TG2); F1b closed at 1dc16d39f (23:41 log
  line), so 10. The owner counts 17. The other 7 closed after 23:45 or are not in the plan. I cannot name them from this file.
- The plan says "Ids of the closed lanes are not recorded here". I will not guess an id: I list the sessions and match
  each by branch name and title before any archive call. The repo holds ids only for the working lanes (handover lines
  61 to 75), not for the closed ones (grep of the repo confirmed).
- My own sweep job did not run from 19:47 to 23:44 Sat (a restart kills it). First step now: CronList, re-create it.

## 2. Order of the sweep (before any archive)
1. `CronList`; re-create the half-hourly job if missing.
2. `git ls-remote origin` (fresh heads, commit times in IST), once for all lanes.
3. `get_session` on each candidate (not the whole list): state, unpushed_work, device binding, last message.
4. One table row for every actor holding work, the PC session first (`get_session <PC id>`); idle with work gets one direct message.

## 3. Archive now: only if ALL five checks pass for that lane today
Checks (step 5): (a) final commit on origin by `git ls-remote`, not the lane's message; (b) `get_session` shows
unpushed_work false, or RESULTS names what was left on purpose; (c) SAFE TO CLOSE written, or the lane said plainly
what it cannot do; (d) its not-done list is recorded (board or after-run list); (e) no question to it is outstanding.
Plus the never-list: not holding its own unfinished work, no other lane waits on it, not device-bound, not waiting on his approval prompt.

| Lane | Closed head (plan) | What I check specifically before archive_session |
|---|---|---|
| RA | not recorded | look up id; ls-remote its branch; RESULTS present |
| FJ | not recorded | same; its work is in wave 0 (FJ 4aeb42652): confirm still on origin |
| TG | not recorded | same |
| Z2 | not recorded | same; confirm it is not a build lane someone still reads |
| FD5 | not recorded | same |
| FE4 | not recorded | same |
| RA2 | 287c9fc3e (plan); 940fb2240 earlier | it promised one last tests-only push: ls-remote must show it, or unpushed_work false. Its not-done items went to B1b (recorded in plan). Only dc1aeebd8 is in wave 1; the rest enters via B1b, so the branch must stay on origin (archiving keeps it). |
| FJ2 | d93fce449 | origin head equals d93fce449; handoff branch fix/r3-frontend-f23-handoff-1128 pushed |
| TG2 | closed, SAFE TO CLOSE | its unwalked rows went to W3: confirm W3 holds them, so nobody waits on TG2 |
| F1b | 1dc16d39f | head on origin; its parked findings (F2 to F4, F6, F7, second half of F-G, save-bar polling, staged exit, book-panel question) are on the Work Board as "found, not assigned". If any is missing, record it first, then archive. |
| the 7 others | unknown | list sessions, match by branch; same five checks; archive only those that pass |

A lane that passes is archived in this sweep by me with `archive_session`, never handed to the owner. A lane that
fails a check is NOT archived: I name the failed check, fix what I can this sweep (for example record its not-done
list), and archive at the next sweep.

## 4. Do not archive (and why)
- Z3 (session_01QaT8YGJntZzKU9jAqYfTot), the build lane: before the freeze and pull order. Z4, its successor: same.
- B1b, B2, B3, F2, F3, T: working, hold their own unfinished tasks (wind-down: they finish, then close; archive only after SAFE TO CLOSE and the five checks).
- W2, W3: waves and proofs wait on them. X2, CC: working.
- R1, R2: held with conditions for the last wave; the build lane waits on them.
- PC (session_01QaT8YGvTk8cS2G7qtuoCeb): not a child lane; never archived.
- Any lane bound to the owner's device or waiting on his approval prompt (B3, T, W3 were "not heard by message", so device trust was not approved): not archived. If one is finished I ask it for SAFE TO CLOSE and tell the owner it is his to archive (the only case where he does it).
- Any lane with unpushed work.

## 5. After archiving (same sweep)
- Update the lane table and the Work Board (rerun the lane-tasks generator, republish).
- Write a master-plan log line: time from `TZ=Asia/Kolkata date`, lanes archived with heads, lanes refused with the failed check.
- Archiving keeps branches on origin; `unarchive_session` reverses a mistake, and the mistake is logged.
- Friction-log row: 17 finished lanes sat idle for hours because the coordinator listed them instead of acting.

## 6. Message to the owner (sent after the sweep; bracketed parts filled from the sweep)

Sorry: 17 finished lanes sat there for hours because I listed them for you instead of archiving them. That was my job.

I have now checked each one against its branch on GitHub and its session, and archived [N] of them: [names]. Their work
is safe: every branch is still on GitHub and a lane can be brought back if needed.

[M] I did not archive, because [one short reason each, for example "RA2: its last push is not on GitHub yet"]. I will
archive them at the next half-hour check once that is fixed.

Not touched on purpose: the build lane, the lanes still working, the PC session, and any lane tied to your device. If
one of the device-tied lanes is finished, I will ask it to confirm and tell you; that one only you can archive.

From now on I archive a finished lane in the same check that confirms it, and tell you afterwards which ones. Next check 11:17.
