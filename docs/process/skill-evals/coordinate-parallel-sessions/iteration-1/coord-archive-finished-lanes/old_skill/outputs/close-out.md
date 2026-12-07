# Close-out, Sunday 29 Nov 2026, about 10:55 IST (coordinator, desk task: nothing archived, nothing pushed)

Basis: the lanes skill, "Closing a lane" step 5 and lesson 23 (owner, 29 Nov: "whenever a lane needs archiving, then you
should do it"; real case: 17 finished lanes sat idle for hours and the owner archived them by hand). So I archive. I do
not ask him and I do not hand it back to him.

## What the plan file says, and why it is only a claim
The attached plan was written 23:06 to 23:45 on 28 Nov, about 11 hours ago. Its section 3 says "Closed and safe to
archive: RA, FJ, TG, Z2, FD5, FE4, RA2 (closed at 287c9fc3e), FJ2 (closed at d93fce449), TG2" = 9 lanes. Its log adds F1b
(23:41: CLOSED, SAFE TO CLOSE at 1dc16d39f, though its table row at 23:06 still says "working"). That is 10 named lanes,
not the 17 the owner counts. I cannot name the other 7 from this file; more lanes may have closed overnight (Z3's budget
ended about 00:40). The plan also says "Ids of the closed lanes are not recorded here", so I have no session id to archive
with. Another session's report is a claim: every row below is re-read on origin and in `get_session` this sweep before I act.

## Order of work
1. `TZ=Asia/Kolkata date` (stamp). CronList: the sweep job must exist (the plan says the earlier one died with a worker
   restart; ca440406 may have died too). Re-create it if missing.
2. One `list_sessions` call, the single exception to "never the full session list", only to get the ids of the 10 lanes
   and any lane that now reads SAFE TO CLOSE. Write every id into the lane table at once (the plan has none).
3. `git ls-remote origin` for all heads, once. Then `get_session <id>` for each candidate lane (not for working lanes).
4. Apply the checks below lane by lane. Archive with `archive_session` only those that pass all of them. Whatever fails
   stays, with the named reason on the board.
5. Update the lane table (git-ignored `docs/process/.run/MASTER-PLAN-2026-11-28.md`) and the Work Board (rerun
   gen_lane_tasks.py, publish) the same sweep. Nothing goes into the repo for this.

## Checks before EACH archive (all must hold; step 5 of Closing a lane)
a. Final commit on origin: the head from `git ls-remote origin <branch>` equals the head the lane reported. Not the lane's
   message, not the plan's number alone.
b. `get_session` shows unpushed_work false, or the lane's RESULTS names what was left on purpose.
c. The lane wrote SAFE TO CLOSE (head, what is left) or said plainly what it cannot do.
d. Its not-done list is recorded (Work Board "found, not assigned" or the after-run list). Under the wind-down order
   (23:37) nothing is sent to a closed lane, so a list that is only in the lane's RESULTS is copied to the board first.
e. No question to it is outstanding, and no other lane or the PC is waiting on it.
f. Not on the never-archive list: not holding unfinished work; not the build lane (Z3 or Z4) before freeze and pull order;
   not the PC session (session_01QaT8YGvTk8cS2G7qtuoCeb, not a child lane); not a device-bound lane or one waiting on the
   owner's approval prompt; nothing with unpushed work.
g. Its "To file as deferred issues" list was filed once (Closing a lane, step 3). Not a blocker for the archive itself, but
   if not yet filed, file it in this sweep before archiving, so the list is not lost with the lane.

## Lane by lane (decision now, and the specific check)
| Lane | Decision | Specific check before archiving |
|---|---|---|
| RA | archive if a to g hold | no head in the plan: take it from `get_session`/origin; plan says closed, nothing more known |
| FJ | archive if a to g hold | same: no head recorded; confirm nothing was left only in the container |
| TG | archive if a to g hold | same |
| Z2 | archive if a to g hold | same; confirm it is not a previous build lane that Z3/Z4 still read from |
| FD5 | archive if a to g hold | same |
| FE4 | archive if a to g hold | same |
| RA2 | archive if a to g hold | origin head of its branch is 287c9fc3e (940fb2240 was the earlier close, then one tests-only push). B1b and the Opus review take its later work from its BRANCH, which stays on origin; its not-done items are B1b's (plan log 21:42 and 22:54). Archiving is not deleting |
| FJ2 | archive if a to g hold | origin head of its branch is d93fce449 (SAFE TO CLOSE). Check that the handoff branch fix/r3-frontend-f23-handoff-1128 is on origin (at 20:53 it was "not on origin"; F2 and F3 merge from it). Its open walker failures (I-188 clock jump, second-tab lock) went to F1b, which closed at 1dc16d39f; confirm the parked remainder is on the board |
| TG2 | archive if a to g hold | its unwalked rows went to W3 (successor, started 22:44), so nobody waits on it. Its messages to me were refused (untrusted device): that is not "bound to the owner's device". Try `archive_session`; if refused, I do not work around it, I name the lane in my message and he archives that one |
| F1b | archive if a to g hold | its plan-table row (23:06) is stale: the log says closed at 1dc16d39f at 23:41. Origin head must be 1dc16d39f, not 83baad95c. Its parked findings (F2 to F4, F6, F7, second half of F-G, the 5 s lock polling, the staged exit, the book panel question) are on the board as found, not assigned. Successor F1c is NOT started (wind-down order) |

## What I do NOT archive now (and why)
- Every working lane: B1b, B2, B3, F2, F3, T, W2, W3, X2, R1, R2, CC. They hold their own unfinished work (wind-down
  order: they finish what they hold, then close). A lane that has since written SAFE TO CLOSE and passes a to g goes in
  this sweep like the 10 above; I only know that from `get_session` and origin, not from this old file.
- Z3 (build lane): budget ended about 00:40, but the freeze and the pull order are not done, other lanes and Z4 wait on
  its build branch. Not archived until the freeze and pull order are done.
- Z4: the live build lane.
- PC (session_01QaT8YGvTk8cS2G7qtuoCeb): not a child lane; it holds PC ONLY work. The sweep checks it directly (state, not
  a PR comment): round 3 at 12:00.
- Any device-bound lane or one waiting on his approval prompt: I ask for SAFE TO CLOSE and he archives it.
- Anything with unpushed work, and any lane whose head on origin differs from the head it reported: first a message to the
  lane and the head re-read, not an archive.

## Not done in this desk task (said plainly)
- No session was listed, read or archived; I have no `get_session` here. The ids, the unpushed_work values and the
  current origin heads are therefore NOT known. The 10 above are "archive if the checks pass", not "archived".
- I cannot account for the owner's number 17: the plan names 10. The sweep reports the real count after the checks.

## After archiving (same sweep)
- Lane table: remove the archived lanes from "Closed and safe to archive", add a line "archived 29 Nov HH:MM IST:
  <ids and heads>".
- If one was archived by mistake: `unarchive_session`, and log the mistake.
- Measure my own size (`get_session` with no id; above 300,000 tokens a Sonnet helper writes the start file).
- Rule fix to propose (not written here): the lane table must record each lane's session id when it is created, so
  "safe to archive" always carries the id.

## Message to the owner (one message, bad news first, plain words, for a phone)
Where it goes: the owner chat, after the sweep has run the checks. Text, with the bracketed parts filled from the sweep:

"You were right: I should have archived those lanes myself, not listed them for you. I am doing it now.

Bad news first: [N] of the finished lanes were NOT archived: [lane and reason, one line each; for example one that shows
unpushed work, or one I cannot archive from here and you must]. Your count was 17; my plan from last night named only 10,
so [the other 7 are: ... / I am checking the rest now and will say the final number].

Archived at [HH:MM] IST: [list of lanes]. I checked each one on GitHub first (its last change is there) and in its
session (nothing unsent). Nothing is deleted: the work stays on GitHub and I can bring any lane back.

Burn-down (last written 23:44 on Saturday, not yet refreshed this sweep): must-do items proven on the build 8 of 31;
all items 113 open, 66 on money paths; 16 found and not assigned. From now on I archive a finished lane in the same sweep
that checks it and tell you afterwards."
