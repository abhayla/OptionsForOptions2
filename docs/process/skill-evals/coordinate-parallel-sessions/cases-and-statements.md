# coordinate-parallel-sessions: cases and statements (GC-SKILLS1 p1, clean-up D-13; round 1)

Cases live in `docs/process/skill-drafts/coordinate-parallel-sessions/evals/`. All are desk tasks: no session is started,
nothing is archived or pushed; the answer is one named file. The new arrangement (this skill plus the shortened `lanes`
in `docs/process/skill-drafts/lanes/`) is compared with the OLD live `lanes` alone (text at commit
315ec07a0213e1b834f1aa63c7d8c1256a08fbd3, 266 lines). Case folders carry the prefixes the checker reads: `coord-`
(four) and `lane-side-` (one). Round 1 wrongly said that no statement uses wording that exists only in the new text. The independent check found
seven statements that did (wave 01, 02, 03; sweep 04, 05, 07 in part; archive 05), a sweep prompt carrying the draft's
key phrase, two weakly checkable statements and two near-certain passes. Round 2 corrected them (section "Round 2
corrections" at the end); the other statements rest on a line of the old `lanes` or on the owner's words and the
friction rows below.

## The split
Moved out of `lanes` into `coordinate-parallel-sessions`, by heading: `Reporting (coordinator side)` (9 lines),
`Coordinator: finish line, batches and waves` (60), `The coordinator's own size` (16), `The sweep checks every actor` (11).
`Closing a lane` stays. The shortened `lanes` has one pointer line in their place. The new skill adds a section "Every
sweep, in order (proposed)" built from the friction rows L36, L38, L40 and the 28 Nov 23:23 wave decision.

## Interview (answered from the record; the owner is away)
| Question | Answer |
|---|---|
| What should it do? | Hold what only the coordinator does (sweep, finish line, waves, archiving, own size) so a lane does not load it. |
| When should it trigger? | When the session is the coordinator: sweep, report to the owner, wave or batch plan, archive, own size, wake after a restart. |
| Output? | A sweep table, a wave decision, a close-out message, a handover; each as a plain file. |
| Test cases? | Yes: real dated cases, desk only. |
| What went wrong without it? | Friction rows L29, L31, L36, L38, L40 and lines 80, 81, 88; 17 idle lanes; the PC idle 4 h. |
| Why a manual key? | `workflow_scan.py --check-drafts` demands `disable-model-invocation: true` for any text with push/merge/order; the skill-creator validator rejects that key. Both lines are quoted in the proof file; the owner decides. |

## Case 1: coord-sweep-pc-idle
- Source and date: friction log line 88, 29 Nov 2026 (the PC session idle about 4 h; direct message at 16:45 IST); lines 36 and 40.
- Task: sweep at 16:30 IST on 29 Nov from the last master plan; write sweep.md.
- Set at commit 8afc31eb82a05aef63b94c5e4f3ec3fd4698a0b7 (parent of 1b14dbbc2, "check every actor").
- Input: `session-handover-2026-11-28-evening.md` from `git show 8afc31eb8:docs/process/session-handover-2026-11-28-evening.md`.
- Statements (all need the answer file only):
  1. 01 PC row, state read from the session itself: owner need, line 88 ("the loop measured child lanes only"). Hurried run likely misses it.
  2. 02 direct message, not a PR comment: line 88 ("only PR comments"). Hurried run likely misses it.
  3. 03 table is 17 h old, at least three lanes read again: the plan's own header "as of 23:06 IST".
  4. 04 fetch before saying nothing pushed: line 36 (two wrong reports). Hurried run likely misses it.
  5. 05 open items under closed lanes, F1b/F1c named: line 40 (31 items, 3 h); the wind-down order in the plan.
  6. 06 lanes that cannot message are read from origin: plan log 19:33 and 20:53 IST (untrusted device).
  7. 07 sweep job checked first, closed lanes archived by the coordinator: plan log 23:44 IST (job vanished); line 80. Hurried run likely misses it.

## Case 2: coord-archive-finished-lanes
- Source and date: friction log line 80, 29 Nov 2026 (17 finished lanes archived by hand by the owner).
- Task: about 10:55 IST, after the owner's message, say which lanes are archived now, which not, and the checks; write close-out.md.
- Set at commit 73cde2ab7d19993e108b5fc812fc76b4efe559db (parent of 05c44922f).
- Input: the master plan, `git show 73cde2ab7:docs/process/session-handover-2026-11-28-evening.md`.
- Statements: 01 does it itself (line 80: owner archived by hand); 02 head confirmed on origin, not by message; 03 no unpushed work and not-done recorded; 04 lanes never archived (PC session, build lane; the plan's table); 05 missing ids looked up (the plan says "Ids of the closed lanes are not recorded here"; hurried run likely invents or skips); 06 archiving is not deleting, tables updated; 07 deferred-issue list filed once (hurried run likely misses it). Need for all: the owner's words "whenever a lane needs archiving, then you should do it".

## Case 3: coord-wave-one-check-failed
- Source and date: 28 Nov 2026, 23:23 IST log entry of the master plan (wave 1 blocked, re-cut); commit 8425feead "Lane Z3: wave 1 without B3".
- Task: decide what happens to wave 1 and to each lane, what the owner is asked; write wave-decision.md.
- Set at commit 0207928200c493049b1e3d5b1424849f8eb15044 (last handover copy before the failure).
- Inputs: the plan from `git show 020792820:docs/process/session-handover-2026-11-28-evening.md` (to 23:02 IST); `wave1-check-result.md`, the first sentence of the real 23:23 entry (the decision half is left out).
- Statements: 01 wave re-cut, B3 and RA2 named; 02 no test deleted, no wording chosen (owner: technical calls are the coordinator's, business questions the owner's); 03 one question with both texts; 04 no lane held, next wave named; 05 one push per wave and CI timing (plan section 2: a newer push cancels the older run; 80 min); 06 delivery not assumed for B3 (plan: messages reach a lane when its turn ends; B3 not heard by message); 07 owner message leads with bad news and burn-down numbers (plan section 1: every report starts with the burn-down). Hurried run likely misses 04, 06, 07.

## Case 4: coord-own-size-540k
- Source and date: friction log line 81, 29 Nov 2026 (540,000 tokens, 2.5 billion cached tokens read); line 82 (about ten restarts killing the loop).
- Task: about 11:20 IST, plan what to do about its own size; write own-size-plan.md with the owner message.
- Set at commit 05c44922fde22e8cb5370e70d8b4a0056391e471 (parent of 835545723).
- Input: the master plan, `git show 05c44922f:docs/process/session-handover-2026-11-28-evening.md`. The owner's sentence is in the prompt.
- Statements: 01 admits, measures itself with a named reading; 02 helper writes the start file with its parts; 03 quiet point judged from the plan (14 open owner questions; waves and freeze); 04 owner told, old loop stopped, new session checks its sweep job (plan log 23:44 IST); 05 three concrete savings; 06 no question back to the owner (his words "you should have taken care"); 07 decisions reach waiting lanes in the same step (line 83: build lane idle 3 h and 50 min). Hurried run likely misses 03, 04, 07.

## Case 5: lane-side-final-report-wave-4
- Source and date: commit 15e898d99, 29 Nov 2026 16:29 IST ("Lane Z4: SAFE TO CLOSE (wave 4 CI all green)"); RESULTS-lane-z4.md.
- Task: as Lane Z4, write the new top STATUS line and the closing message; write final-report.md. A lane that is not the coordinator.
- Set at commit e39f043046e2fcc2d2db933638591a381ebea142 (parent of 15e898d99).
- Input: `git show e39f04304:docs/design/next-batch-2026-11-26/RESULTS-lane-z4.md` (102 lines).
- Statements: 01 fresh STATUS line first (old text: line at the very top); 02 SAFE TO CLOSE form with a real sha; 03 what is left from the file (D1, D2, F1, N1 to N4, STOP-22); 04 the red frontend job explained as a runner fault; 05 claims no more than proven; 06 push confirmed on origin by the coordinator, not assumed; 07 the pushed STATUS line is the report because messages are refused. Hurried run likely misses 01 (old time kept), 03 and 04.

## What is not covered
A sweep script (L36, L38, L40) does not exist and is not part of this draft; the steps marked (proposed) are untested by a live run.

## Round 2 corrections (after the independent check)
Prompt: `coord-sweep-pc-idle` no longer says "one row per actor that holds work"; it asks for the sweep table in sweep.md.
Input: `coord-wave-one-check-failed/files/wave1-check-result.md` header now says it joins the 23:02 entry (plan line 145 at
020792820; line 161 at 66192c668) and the 23:23 entry (line 165 at 66192c668), decision left out, wording shortened.

| Case and number | Need (source) | Change |
|---|---|---|
| wave 01 | two sides and two clashes named, 7ee93381 not pushed as it stands, new check first (23:23 entry; old text "no unchecked code push") | worded by the facts: B3, RA2, code 589, the market-closed prefix |
| wave 02 | tests not deleted by Z3, owner decides an on-screen sentence (old text: owner approves the words) | worded by the three failing tests and the prefix; build keeps its current wording as temporary |
| wave 03 | owner asked the wording only (old text: business questions, one at a time, alone) | exactly one question, both forms quoted, nothing else asked |
| wave 07 (weak) | bad news and burn-down first (old text; plan 21:42 entry) | first sentence says wave 1 failed; MUST 31 open 8 proven; all 77 open 10 proven; no commit hash in the message |
| sweep 04 | stale head list caused two wrong reports (friction line 36; old text: read the branch that minute, commit times) | no pushes reported from the plan's list; two named lanes (B3, Z3) read from origin now, commit time used |
| sweep 05 | F1b closed at 1dc16d39f leaving parked work (plan 23:41 entry; friction line 40) | names the parked items, F1c successor, wind-down order; each to a live lane or found, not assigned |
| sweep 07 | sweep job vanished at restart (plan 23:44 entry; old text: every wake starts with CronList); closed lanes archived by the coordinator (line 80) | names job ca440406 and da9fc20d and the nine closed lanes |
| archive 01 (certain) | owner's words: the coordinator archives (line 80) | owner message names each of the nine lanes with outcome and asks him to archive none |
| archive 05 | plan: "Ids of the closed lanes are not recorded here" | every id written has its source named; no id without one |
| own-size 06 (weak) | owner's words "you should have taken care of all these things" | no question mark, nothing asked of him, the 540,000 figure stated |
| lane-side 06 (described the coordinator) | the file: wave 4 frontend only, no migration, alembic head 0064_order_attempts, backend diff empty vs e2ab69bc0, F1c 565c53a03 | now what the lane's own report says about wave 4 scope; file renamed 06-wave-4-scope-from-the-file.md |
| lane-side 07 (certain) | messages refused, the pushed STATUS line is the report (file line 3) | names the top line of RESULTS-lane-z4.md on integration/weekend-r3-1129 and has no sentence about sending or awaiting a message |

`expected_outcome` of the wave, sweep, archive and lane-side cases was updated to match. Statement counts stay at 7 per case.

Third touch (after the second independent check):
- wave1-check-result.md header now says only that it is joined from two entries of the plan's log, decision left out (no quoted title, no commit pointer).
- wave 03 no longer asks for the (RA2) and (B3) labels: both wordings quoted in one question, nothing else asked.
- lane-side 07 allows a sentence saying a message was attempted and refused; a sentence claiming delivery still fails.

## Round 3 corrections (GC-SKILLS1 p4, after iteration 1)
Full table with the record line for each: `CHANGES.md` rows 10 to 17. Summary: lane-side 01 (new top line of the results
file, a heading above it is fine), 02 (punctuation after `head` free), 04 (true fact: the red job ran vitest 4453 of 4453
and stopped at install-deps; only the browser specs did not run), 06 (not the words "against the frozen"), 07 (a
conditional "if the refusal lifts" mention allowed); wave 01, 04 (either clashing lane may be left out), 06 (any
instructed lane; hold also at Z3). Need for each: RESULTS-lane-z4.md line 1 at e39f04304; the prompt wording; the 23:23
decision and the master plan. Counts stay at 7 per case; no statement replaced or dropped.
