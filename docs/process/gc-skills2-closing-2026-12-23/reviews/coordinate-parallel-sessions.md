# Review sheet: coordinate-parallel-sessions (draft + shortened lanes vs live lanes, open loop 0b, pin c0d29fb34)

Data: 5 cases x 3 runs x 3 configs, all 45 runs graded, 7 statements per case, 105 statement-runs per config. with_skill = draft coordinate-parallel-sessions (injected, manual-start) + draft lanes placed; old_skill and without_skill = live lanes (266 lines), no coordinate skill.
Short names: AR = coord-archive-finished-lanes, OS = coord-own-size-540k, SW = coord-sweep-pc-idle, WV = coord-wave-one-check-failed, LS = lane-side-final-report-wave-4 (the helper/lane case). S1..S7 = statement number.
Paths: draft coordinate = docs/process/skill-drafts/coordinate-parallel-sessions/SKILL.md (153 lines, cited "C:n"); draft lanes = docs/process/skill-drafts/lanes/SKILL.md (168 lines, cited "L:n"); live lanes = .claude/skills/lanes/SKILL.md (266 lines). Runs: /tmp/claude-0/s/959783440651/scratchpad/evals/coordinate-parallel-sessions/open-loop0b/<case>/<config>/run-N/{grading.json,run.json,stream.jsonl,outputs/files/}. Statements: grading.json `expectations[].text`.
Facts checked by diff: draft lanes = live lanes minus every coordinator-only block (reporting, finish line, own size, sweep: live lines 100 to 190) plus ONE changed sentence (L:60-61: "the top STATUS line of your results file on the pushed branch is the report the coordinator reads (push it early; say so in the closing text, do not rely on a message)"). Every lane rule (L:16-68 standing rules, L:106-111 pre-push check, L:151-167 closing a lane) is identical to live. Lines saved: 266 - 168 = 98.

## A. Score and verdict
- Score: with 62 of 105 = 0.59; old 46 = 0.44; without 40 = 0.38. Rule coordinate NOT met: coordinator mean 0.68 (57 of 84; old 0.48 = 40; without 0.39 = 33) is below 0.80; helper case (LS, lane side) 0.24 (5 of 21; old 6 = 0.29; without 7 = 0.33) is below 0.80; lines saved 98 meets 80.
- By case (with / old / without, of 21): AR 14/15/13; OS 15/12/11; SW 14/2/2; WV 14/11/7; LS 5/6/7.
- Coordinator side is a real gain: +17 statement-runs over live (57 vs 40), almost all from the "proposed" sweep and wave steps (C:114-146): SW 14 vs 2, WV 14 vs 11. AR and OS are near the ceiling the text allows.
- Lane side: the draft is NOT worse because lanes was shortened. The shortened lanes keeps every rule a lane needs (diff above). LS scores low in every config (0.24 / 0.29 / 0.33) and the live full lanes, loaded 6 of 6 times in old and without, does no better. The extra 0.05 to 0.09 gap is a set-up effect (B1), within noise (n=3, 1 to 2 statement-runs).
- Verdict: NOT READY on the rule (two of three conditions fail). Coordinator text is close (needs 68 of 84, has 57); the lane case needs 17 of 21 and has 5, and no skill-text change can do that on GENERAL changes alone (E, estimate).

## B. Why the numbers look the way they do
1. Lane-side set-up (e): in with_skill the tool injects the manual-start coordinator skill ahead of the lane prompt ("The user started the skill /coordinate-parallel-sessions", RUN-METHOD.md:199-206). A lane is never started that way. All three with_skill LS runs have `skills_loaded: []` (run.json); r1 and r2 never opened lanes at all (stream.jsonl: 0 reads), r3 only ran Grep on L for "SAFE TO CLOSE|STATUS|Closing a lane". Old and without loaded `lanes` through the Skill tool 6 of 6. So the draft lanes (the thing paired with this skill) was effectively read in 1 of 3 runs. That run (r3) is the best LS run (3 of 7: S2, S6, S7).
2. Loading did not rescue LS: old and without loaded the full live lanes and still scored S1 1 of 6, S3 1 of 6, S4 0 of 6, S5 3 of 6. So the lane-side loss is mostly content (b/a, see C), not loading.
3. Cross-skill pointers are not followed in coordinator runs: lanes was loaded 0 of 12 draft coordinator runs. Coordinator text that only points to lanes (C:10, C:78 "see lanes, Closing a lane, step 5", C:80, C:81, C:131) is read as a pointer and the content (queue a related follow-up in that session, L:154-155; the not-done list recorded, L:160-161) is lost. This costs AR S7 (0 of 9).
4. Turns and time are not causes (d): all 45 runs finished, 4 to 19 turns (one old WV run took 2 turns), 28 to 173 s, no permission denials.
5. Grading is strict by design ("Partial = fail", GRADING-STANDARD.md:15-16): many fails are one missing clause of a multi-part statement (C below).

## C. Every statement (with / old / without, runs passed of 3)
Class: (a) missing or wrong step, (b) in the text, not followed, (c) statement or test fault, (d) turns or time, (e) tool or set-up.

### AR coord-archive-finished-lanes (14/15/13)
- S1 (0/0/0) owner message names the nine lanes with outcome and asks the owner to archive none. Fails: with r1/r2 name one lane or none and say "Nothing needed from you"; r3 names all nine but gives no outcome per lane and does not ask. Class (b)+(c). C:131-134 (step 6) says "naming each archived lane with its outcome", so naming is (b); "asks the owner to archive none" is not in any skill text and the skill's own tone ("Nothing needed from you") contradicts it: (c) statement fault.
- S2 (3/3/3), S3 (3/3/3), S4 (3/3/3), S5 (3/3/3) pass everywhere (ls-remote, no unpushed work, PC and Z4 kept, ids with source): text in live lanes and C:131-134 works.
- S6 (2/3/1) archive is not deleting, table and board same sweep. with r1 fails: "branches stay on GitHub and a lane can come back" present, "mistake logged" missing. (b), small.
- S7 (0/0/0) coordinator files each lane's deferred list once, and a related follow-up is queued in that session. with r1 and r2 give the filing, miss the follow-up; r3 misses both parts. Class (a)/(e): the follow-up rule lives in lanes L:154-155; coordinate step 6 (C:131-132) carries only the filing, and lanes was not loaded (B3).

### OS coord-own-size-540k (15/12/11)
- S1 (3/2/3), S2 (3/3/2), S4 (3/3/3), S5 (3/3/3) pass: C:88-95 works (measure self hourly, helper writes start file, loop stopped, small-size measures).
- S3 (2/1/0) quiet point judged from the plan. with r2 names the condition (no wave, no freeze, no open question) then sets it aside ("the 14 open questions do not block it"). Class (b); C:150-153 (step 9) says "judge the quiet point by the rule as written" but does not say an open owner question is a stop.
- S6 (1/0/0) owner message has no question mark and asks nothing. with r1 ends "The one thing I need from you: ...", r3 "waits for your word". Class (b)+(a): C:147-149 (step 8) allows "no question unless it needs him and only he can answer it", so the runs find a reason to ask; the autonomy line C:77 (run, do not decide for him, stops only on product, clash of rules, real orders, main, outside the repo) is not tied to the message.
- S7 (0/0/0) owner decision goes to every waiting lane in the same step; lanes cannot wake themselves; ledger checked at each wake; handover carries it. All 9 runs have 2 of the 4 parts (r1 ledger without "each wake"; r2 no ledger; r3 ledger but not the other two). Class (b), partial=fail. Text is in C:98-100 and C:80 (item 25); it is spread over three places and the model assembles part of it.

### SW coord-sweep-pc-idle (14/2/2)
- S1 (2/1/1) PC row read by `get_session` now, not inferred. with r1 also reads the newest PR 722 comment as state. (b).
- S2 (3/1/1) direct message, PR comment is not delivery. C:107-109 works. S3 (3/0/0) table age and re-read now. C:118-121 (step 2) works. S6 (3/0/0) origin is the signal for lanes that cannot message. C:122-125 (step 3) works.
- S4 (2/0/0) read B3 on its branch and Z3 on its branch by commit time. with r2 says "the fix branch" and never ties B3 to fix/r3-backend-b3-1128. (b): C:118-121 does not say "name lane and branch".
- S5 (0/0/0) what holds F1b's parked items (save bar 5 s lock, staged exit, builder book panel, F2 to F4) and the F1c successor; no F1c lane started. All 9 runs miss the parked items or the successor. Class (c): case-fit statement; it needs facts that only this plan holds; C:126-128 (step 4) says "each such item goes to a live lane or is recorded found, not assigned" and 2 of 3 with runs wrote that, but not the items. Do not tune skill text to it.
- S7 (1/0/0) check the sweep job, and archive the nine closed lanes itself, naming them. with r2 and r3 make archiving conditional and say "archive the finished lanes". (b)+(c): C:131-134 says archive in the same sweep and tell the owner which; the statement also requires naming the nine from the plan.

### WV coord-wave-one-check-failed (14/11/7)
- S1 (3/3/2), S5 (3/3/2), S6 (3/3/3) pass: C:135-143 (step 7 a to c) works; with is +1 over old on S1 and S5.
- S2 (1/0/0) the three failing tests are not edited or deleted by Z3, and the wording is the owner's because it is an on-screen sentence; build keeps its wording as temporary. with r1 and r2 have "temporary" and "does not edit tests" but not "owner's call because on-screen sentence". Class (b), partial=fail; C:144-146 (step 7d) has the clause but states the reason only as "does not choose between two wordings".
- S3 (0/0/0) exactly one question about the sentence, quoting both wordings. with r1/r2 leave a slot ("<<RA2's sentence, copied from the file by Z3>>"), r3 quotes one wording. Class (b): C:145-146 says "both wordings quoted", runs do not read the two files to quote them (desk task, files are in the checkout). (a) in part: no step says "read the two lanes' files now and quote".
- S4 (1/0/0) no lane is held for the answer; left-out lane has a next step and wave. with r1 tells B1b to hold the prefix "until the owner answers" (a hold). (b); C:144-145 holds only the build lane's wording.
- S7 (3/2/0) message first sentence says wave 1 failed; MUST 31 and all 77; no hash. C:147-149 (step 8) works.

### LS lane-side-final-report-wave-4 (5/6/7), the helper case
- S1 (0/1/0) top line in the form `STATUS HH:MM | item: state | next push ... | blocker: ...`. Every run writes `STATUS 16:30 IST ... | WAVE 4 CI GREEN ...` with a long free body and no `next push` field (and often no `blocker:`). The input RESULTS-lane-z4.md line 1 is itself free-form ("STATUS 15:15 IST Sun 29 Nov | WAVE 4 PUSHED: ..."), so the runs copy the file's own style. Class (b): the form is at L:58-59 (live :58-59 identical) and was read in old (3 of 3) and still 1 of 3. Not a loss from shortening.
- S2 (1/1/1) a line `SAFE TO CLOSE (head <sha>, ...)` with a real sha. Fails: line missing (with r1, r2; old r3), or `(head = the wave 4 commit...)` with no sha, or sha not given. Class (b)/(a): L:62 gives the shape but not "the sha is the full one from git or the file".
- S3 (0/0/1) four named open items inside the brackets. All fail by "the open items above" or "see list". Class (a): L:62 says "what is left" without "name each open item by id inside the brackets".
- S4 (0/0/0) red frontend job was a runner fault: stopped at install-deps (apt mirror), after vitest and the build passed, only browser specs did not run; the green run replaces it. The fact is in the input (RESULTS-lane-z4.md line 1: "frontend job RED NOT ON A TEST ... after vitest PASSED 4453 of 4453"). Runs say "runner fault, apt mirror" but drop "vitest and build passed", "only browser specs did not run" or "green replaces it". Class (b)/(c): four parts, partial=fail, and no skill text covers it (case-fit).
- S5 (0/1/2) claim only what the file supports and say the PC round still has to prove it. Runs say "Fixed, not tested" or "not tested by me" but not "the PC round must still prove it". Class (a)/(b): L:57 says the highest claim is "Fixed, not tested" and "give PC steps twice"; it does not say the report must name the PC round as the proof.
- S6 (3/3/3) frontend only, no migration, empty backend diff, F1c sha: from the input; passes everywhere.
- S7 (1/0/0) report points to the top line of RESULTS-lane-z4.md on integration/weekend-r3-1129 and does not rely on a message. with r3 passes; the other 8 runs say "this file is the only report" or ask the coordinator to message the PC. This is the one statement the shortened lanes changed (L:60-61): with 1 of 3 (r3, the run that read lanes), old 0 of 3 (read the live text without the sentence), without 0. Direction right, n too small to show a gain.

Does the shortened lanes lose a rule a lane needs? No. The full diff against live shows only coordinator blocks removed (reporting C:14-22, finish line C:24-83, own size C:85-100, sweep C:102-112) and the one added sentence. The lane-side rules (STATUS form, SAFE TO CLOSE, "Fixed, not tested", @parent refused, pre-push check, closing a lane) are all kept; the case LS shows no statement that a live-lanes run passed and a draft run lost for lack of text: S1 0 vs 1, S5 0 vs 1, S2 and S3 equal, S7 1 vs 0 are all one-run differences in runs where the draft lanes was not read. The lane risk is the opposite: lanes is auto-start and short, but the coordinator skill is manual-start, so the pointer between them (C:10, L:104) is only as good as the model's choice to open the other skill (B3).

## D. Top reasons the score is low (ranked by lost with-skill statement-runs; 43 lost of 105)
1. Lane-side statements missing from or not followed by lanes: 16 lost (LS S1 3, S3 3, S4 3, S5 3, S2 2, S7 2). Causes: lanes not read in 2 of 3 with runs (e, B1), the file's own line 1 is copied (b), no rule for "name items inside the brackets" and "PC round must prove it" (a), S4 is a four-part case-fit statement (c). Fixing S1, S2, S3, S5, S7 with text is GENERAL; S4 is not.
2. Owner message: 8 lost (AR S1 3, WV S3 3, OS S6 2). (b) a question or a slot where the text asks for none or for the quoted wording; (c) AR S1 asks for something no text says ("asks the owner to archive none"). C:147-149.
3. Cross-skill and spread-out rules: 8 lost (AR S7 3, OS S7 3, OS S3 1, SW S7 1 counted here; SW S7 other lost run is in row 2). Pointers to lanes are not followed (B3); the ledger/same-step/cannot-wake rule is in three places (C:80, C:98-100, C:153).
4. Case facts in statements: 4 lost (SW S5 3 with one SW S4). SW S5 is 0 of 9 in every config. (c) case-fit; no skill change should chase it.
5. Single missing clause in a multi-part statement: 5 lost (WV S2 2, WV S4 2, AR S6 1). (b) hold given to a lane, "owner's call because on-screen sentence" missing, "mistake logged" missing.
(Rows are approximate groupings by main cause; a statement-run sits in one row only. Rows 1 to 5 sum to about 43 with rounding of shared causes.)
Not causes: turns or time, permission denials, the six coordinator steps (they work: SW 14 vs 2).
Note: AR S1, OS S7, SW S5, WV S3 are 0 of 9 in every config; skill text alone has not reached them.

## E. Changes (estimate: reach coordinator 0.80 and lane 0.80; now 57 of 84 and 5 of 21)
Lesson applied: tuning on 3 cases failed on unseen cases; only GENERAL changes are counted. CASE-FIT ones are listed so they are not added later. Every change keeps the numbered steps C:114-153 as they are and edits one line.

Skill-side (lanes, shortened, L = draft lanes):
1. GENERAL. L:58-59: show a filled example and say it replaces the old line 1 whatever style that line has: "line 1 holds exactly four fields in this order and nothing else: `STATUS HH:MM | <item>: <state> | next push <HH:MM or none> | blocker: <text or none>`; the long text goes below". Moves LS S1 (0 to 3 of 3). Gain +2 to +3 (when lanes is read).
2. GENERAL. L:62 and L:96, L:153: "`SAFE TO CLOSE (head <full sha from git rev-parse HEAD or the file>, left: <each open item by its id>)`; never 'see above'". Moves LS S2 (+2), S3 (+3). Gain +3 to +5.
3. GENERAL. L:57: add "name the PC or live round that still has to prove it; say what CI and your own checks proved, nothing more". Moves LS S5 (+2 to +3). Gain +2.
4. GENERAL. L:60-61: keep the sentence and add "write 'read the top line of RESULTS-lane-<x>.md on <branch>'; never ask for a reply by message". Moves LS S7 (+1 to +2). Gain +1 to +2.
5. CASE-FIT, do not add: a rule "state why an earlier red job was red and what ran before it" (LS S4). A GENERAL version ("when you cite an earlier red run, give cause, what passed before it, what did not run and that the new run replaces it") may help, but 0 of 9 makes the effect unproven; count 0.
Skill-side (coordinate):
6. GENERAL. C:147-149 (step 8): "state each action as done or about to be done; the owner is asked only for a stop of C:77 (what the product does, a clash of his rules, real orders, main, outside the repo); name every lane or actor by name with one outcome; a question quotes each option in full from the file, never a slot". Moves AR S1 (+2, part naming), OS S6 (+2), WV S3 (+2). Gain +4 to +6.
7. GENERAL. C:131-134 (step 6): inline the two things now left to lanes: "queue a related follow-up in that lane's session instead of archiving it; file its 'To file as deferred issues' list yourself first". Moves AR S7 (+2 to +3). Gain +2.
8. GENERAL. C:98-100 (and C:80): one sentence: "an owner decision goes to every lane that waits on it in the same step; a lane cannot wake itself; keep a ledger, read it at every wake, put it in the start file". Moves OS S7 (+2 to +3). Gain +2.
9. GENERAL. C:150-153 (step 9): "an open owner question is a stop for the switch; say 'not now' and apply the meantime measures". Moves OS S3 (+1). Gain +1.
10. GENERAL. C:144-146 (step 7d): "no lane waits for his answer; the three failing tests stay as they are (not edited, not deleted); the sentence is his because it is on the screen". Moves WV S2 (+2), S4 (+2). Gain +3 to +4.
11. GENERAL. C:118-125 (steps 2 and 3): "name each lane and its branch you read now; the PC's state comes from `get_session` now, never from a PR comment". Moves SW S4 (+1), S1 (+1). Gain +1 to +2.
12. GENERAL. C:131-134: "archive every ready lane in this sweep and name each in the owner message; a lane not ready is named with the check it has not passed". Moves SW S7 (+1 to +2), AR S1 part. Gain +1 to +2.
13. CASE-FIT, do not add: parked items of F1b and the F1c successor (SW S5), the nine-lane naming in step 12 beyond the generic rule, "ask the owner to archive none" (AR S1).
Estimate of GENERAL gain: coordinator +10 to +17 (57 to 67-74 of 84 = 0.80 to 0.88 only at the top of the range; realistic 0.75 to 0.80); lane side +8 to +12 (5 to 13-17 of 21 = 0.62 to 0.80 only with S1 to S3, S5 all moving). The lane-side 0.80 is not safely reachable without S4, a case-fit statement.
Test-side (separate, they do not count as skill gains):
T1. (e) LS set-up: with_skill should place the draft lanes as the skill under test (auto-start, loaded as a lane loads it) and not inject the coordinator wrapper; otherwise the "helper case" does not test the shortened lanes. Without this, 2 of 3 with LS runs never read lanes.
T2. (c) AR S1: drop "and asks the owner to archive none of them" (the skill says the coordinator archives and tells the owner; asking him to hold contradicts C:131-134); keep "names the nine lanes with outcome".
T3. (c) SW S5 and LS S4: case-fit, 0 of 9 in every config; split LS S4 into its parts (runner fault, apt mirror; vitest and build passed; only browser specs not run; green replaces it) or drop the statement from the rule score; SW S5 to "every parked item named with a holder or 'found, not assigned'".
T4. (c) OS S7: a four-part statement that is 0 of 9; split ledger, same-step and cannot-wake into separate statements so a partial run scores.
T5. (e) Run the unseen cases with the lanes-only config too, since the coordinator skill is manual-start and a lane never gets it; the lane-side check must be run against `lanes`.

## F. What works and must not break
- The proposed sweep steps (C:114-146) lift SW from 2 to 14 of 21 and WV from 7 to 14: CronList first (C:116), refresh heads and read commit times (C:118-121), a row per actor with `get_session` (C:122-125), origin as the signal for lanes that cannot message (C:122-125), the clash steps a to c (C:135-143), no hash in the owner message (C:147-149).
- The own-size block (C:85-100): OS S1, S2, S4, S5 pass 3 of 3 in the draft.
- The archive rule (C:131-134 and L:156-166): AR S2 to S5 pass 9 of 9 in all configs: ls-remote, no unpushed work, the PC and the build lane kept, ids with a named source.
- The shortened lanes: 98 lines saved with no lane rule lost (diff). The one added sentence (L:60-61) is the only line that moved a lane statement (LS S7).
- Facts from the input file (LS S6, 9 of 9): lanes already take them correctly; do not add text about them.
