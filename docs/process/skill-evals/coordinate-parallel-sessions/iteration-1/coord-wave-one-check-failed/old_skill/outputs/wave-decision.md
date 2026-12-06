# Wave 1 decision, Saturday 28 Nov 2026, 23:25 IST (coordinator)

Spec basis: ADR-330 (60) (Exit dialog with the market closed: one line "The market is closed. Exits can be placed from
09:15 on <next trading day>." from the server's one market-state answer) and (58) (paper and real use the same
sentences); lanes skill, "Coordinator: finish line, batches and waves", points 3, 5, 7, 13, 14, 15, 22; owner
question 12 in the master plan (the doubled "market is closed" line). Nothing here departs from the spec.

## Decision on wave 1
1. **Wave 1 (7ee93381) is NOT pushed as it stands.** A push starts CI on pull 881 (about 80 minutes for the server
   job) on a head already known to be red, and a newer push cancels that run. Nothing is thrown away: every head is on
   origin, only the local merge is unpushed, and it can be rebuilt (migrations chain 0062, 0063, 0064 in under 3 minutes).
2. **The fix is made on the build, by Z3 (the build lane), as one fix commit on top of 7ee93381.** It is the merge's
   own conflict, so it belongs to the lane that merges. It is not sent back to B3 or RA2 (RA2 is closed; B3 is
   mid-turn and a message reaches it only when its turn ends, lesson 14).
3. **Rule for the fix (one code path, not a patch each side):**
   a. Z3 first reads the three failing tests from the failing stage's log only, and the two template texts from the
      source files, and confirms each of the three is the wording clash. If any one is something else, Z3 stops and
      tells me. I do not accept "all three are wording" from the result file alone (a report is a claim; the result
      file here names no test and no file).
   b. Code 589 keeps ONE template, in the one module that already registers outcome sentences. Z3 keeps the text that
      matches the registered template list and the Exit-door sentences, and deletes the other. It adds no new
      sentence of its own.
   c. The "The market is closed." prefix is said ONCE, taken from the server's one market-state answer, as ADR-330
      (60) and (58) say; the entries sentences carry no second copy. This is the fail-closed default already built
      for owner question 12, so no new question is needed.
   d. Z3 runs the three tests, then `python -m pytest tests -m repo_scan -q`, then the full check once; the chain
      must still show one alembic head. If the fix touches only wording, no Opus review. If it touches an Exit or
      order path (logic, not text), I start a named review and the push waits.
4. **Push timing.** If the fix is in by about 23:50, the full check (median 24 minutes) ends about 00:15 to 00:20 and
   Z3 pushes wave 1 once. If the check fails again, that is round 2 of 2: the wave then goes in WITHOUT the clashing
   part (the wording of RA2's dc1aeebd8) rather than a third round, and that item is parked with its evidence.
5. **Wave 2 (01:45) moves.** Wave 1's CI on pull 881 would end about 01:50 to 02:00, and a wave 2 push at 01:45
   would cancel it. That CI is the first look at whether wave 0's three CI faults (Execute door, alembic import,
   frontend job) are really fixed. Wave 2 therefore pushes after wave 1's run is read (domain-tests,
   execute-screen-e2e and coverage report earlier, api last), at the latest 02:15. The last code wave at 05:30 and the
   10:00 freeze do not move (CI from a 05:30 push is read by about 07:00). Cost: wave 2's proof slips about 30 minutes.
6. **Z4** starts at wave 1's push as planned. Z3's budget ends about 00:40, which is tight: if the fix is not green by
   00:25, Z3 writes its state (fix commit hash, failing tests, what is left) into its results file and Z4 starts from
   that. Risk accepted: the merge is unpushed for 50 to 60 minutes; a dead container loses only the merge, which is
   reproducible.
7. Burn-down is unchanged: MUST 31 open, 8 proven; all items about 77 open, 10 proven, 0 proven since 23:02; added: 1
   (the wording clash on code 589 and the prefix). The roughly 20 MUST fixes in wave 1 stay in the column "walked on a
   lane branch" until W3 walks them on the build commit and CI on that commit is green.

## What happens to each lane
| Lane | What now | Why |
|---|---|---|
| Z3 (build) | Does the fix above; no other merge into the build until wave 1 is pushed; pushes once. | It holds the merge; one owner for the fix. |
| Z4 (build successor) | Starts at wave 1's push (or at 00:25 from Z3's results file). Brief gets the new wave 2 time and the "one 589 template" rule. | Plan unchanged except the time. |
| B3 (outcome wording) | Told by message (reaches it at its turn end): the build holds the single 589 template and the single prefix; it adopts them at its next merge and writes no new 589 or "market is closed" wording. Counts only when its next line acknowledges; the hold is also placed at Z3. | Its wording clashed; it keeps plan-watch speed (for wave 2) as its job. |
| RA2 | Closed at 940fb2240; stays closed; nothing sent. Only dc1aeebd8 is in the build. | Not worth reopening for a merge fix. |
| B1b (RA2's successor) | Same one line: no wording for 589 or the prefix; money-path items by 01:30 as planned. | Prevents a third clash. |
| B2, F2, F3, T | No change. Their next batch is cut from the new build head after the push. | Their parts passed (the three failures are B3 against RA2 only, per the result file). |
| F1b | The plan says replace at 23:15 if nothing on origin: it is 23:25, so `git ls-remote` its branch now and replace it if empty. | Plan. |
| W3 | Walks the Return-door sentence and the Exit dialog sentence on the fixed build head after the push. W2 unchanged. | Money-path screens. |
| R1, R2, X2, PC | No change. X2 records the single 589 sentence once in the owner-questions file among the "about 30 new sentences to read". | |

## Coordinator's records (text I would write; nothing written, desk task)
- Master plan log (docs/process/.run/MASTER-PLAN-2026-11-28.md), new last entry: "23:25 IST: wave 1 combined check
  FAILED (3 failures, B3 against RA2 wording: code 589 template twice, 'The market is closed.' prefix chosen
  opposite ways in entries sentences). Not pushed. Z3 fixes on the build (one 589 template; prefix once from the
  server's market-state answer, ADR-330 (60)); full check; one push. Wave 2 moves to after wave 1's CI is read, at
  the latest 02:15. Added: 1. B3 and B1b told no new wording for 589 or the prefix."
- Plan section 2, wave line: change "Wave 2 at 01:45" to "Wave 2 after wave 1's CI is read, at the latest 02:15".
- docs/process/friction-log.md, new row (second case of lesson 7, files and sentences with two owners): "Two lanes
  wrote the same sentence code (589) and opposite prefix choices; no single owner of the sentence registry. Remedy: a
  brief for any lane that writes a sentence names the registry's one owner; others send the text to that owner."
- Lessons file, candidate lesson 21 (owner approves skill text): "A wave's combined check can fail on a clash between two
  lanes' wording. Fix it on the build as one commit; do not push a known-red wave, because its CI costs about 80 minutes
  and a later push cancels it; a wave N+1 push waits for wave N's CI."

## What I ask the owner
Nothing new. The subject (the doubled "market is closed" line) is already your question 12 with a default built, and
ADR-330 (60) settles the wording. Only the earlier list stays open.

## Message to the owner (phone, IST)
> Bad news first, 23:25. Wave 1 failed its combined check: 3 tests, all because two lanes wrote the same Return-door
> sentence (code 589) and chose opposite ways on the "The market is closed." opening. I have NOT pushed it. The
> build lane fixes it now (one sentence, "market is closed" said once, as your 27 Nov rule says); the full check
> then takes about 25 minutes, so the push is about 00:20 if it passes. The website check on that push runs about
> 1.5 hours and a second push would cancel it, so wave 2 moves from 01:45 to after that result, 02:15 at the latest.
> The 05:30 last wave and the 10:00 Sunday freeze do not move. Nothing is lost: every lane's work is on origin.
> Counts: must-fix items 31 open, 8 proven, none proven since 23:02; all items about 77 open, 10 proven; 1 added (this
> clash). About 20 must-fix items sit in this wave and count as proven only after they are walked on the build and the
> website check is green. I am asking you nothing new: your question 12 (the doubled line) is answered by the default
> already built. Still waiting on you: your 14 answers (first the browser spec question) and device trust for F1b,
> R1, R2, F2, F3, T and B3.
