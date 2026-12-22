# Second expert review: coordinate-parallel-sessions with a shortened lanes, drafts against the live lanes (8 Dec 2026)

Short names: AR = coord-archive-finished-lanes, OS = coord-own-size-540k, SW = coord-sweep-pc-idle, WV =
coord-wave-one-check-failed, LN = lane-side-final-report-wave-4. S1..S7 = statement by position. "Skill N" = line N of
the draft coordinate-parallel-sessions/SKILL.md; "lanes N" = line N of the draft lanes/SKILL.md; "live N" = line N of
the live .claude/skills/lanes/SKILL.md. w-1 = with_skill run 1, o-1 = old_skill run 1, n-1 = without_skill run 1.
Pass strings read w w w, o o o, n n n (for example [111 000 000]).
Pin: /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-c0d29fb34. Runs:
/tmp/claude-0/s/959783440651/scratchpad/evals/coordinate-parallel-sessions/open-loop0b/<case>/<config>/run-N.
Order of sections: A to E as in the owner-decision review, with the consolidated change list moved to the end as F
(the brief asks for the file to end with it).

## A. Verdict
REVISE; the lead is real in one case only and the helper-side number measures the wrong thing. Recount from the 45
grading files: draft 62 of 105 (0.59), "live lanes" 46 (0.44), "no skill" 40 (0.38). Coordinator cases: draft 57 of
84 (0.68), 40 (0.48), 33 (0.39). Lane case: 5, 6, 7 of 21. Rule coordinate (RUN-METHOD.md:81: coordinator mean 0.80,
lead at least -0.05, helper case 0.80, lines saved 80) is not met on two of its four lines. Six findings carry it.
1. The two baselines are one treatment, so their gap is the noise. old_skill and without_skill sent the same prompt
   (run.json `sent_prompt_sha256` 373fbddb... in both, SW run 1), placed the same five live lanes files, at the same
   commit; the skill under test does not exist live, so "remove its folder" (skill_eval_run.py:329-331) removes
   nothing. They still differ by 6 of 105 (46 against 40) and by 4 in WV (11 against 7). Pooled baseline: 86 of 210 =
   0.41. Any difference of 6 statement-runs or fewer in this report is not shown.
2. The draft was put into the prompt; the live text was left on disk. skill_eval_run.py:1360-1371 injects a
   manual-start skill ("The user started the skill /coordinate-parallel-sessions"); Skill 3 is
   `disable-model-invocation: true`. The baselines had to find the live lanes themselves: the Skill tool was called
   for it in AR and LN (12 of 12 baseline runs) and in 0 of 18 baseline runs of OS, SW and WV (14 of those 18 read
   the file through the shell). So in three of five cases "0.59 against 0.44" compares "text in the prompt" with
   "text the run may or may not read", not two texts. Where both sides had their text loaded (AR), the lead is zero:
   14, 15, 13 of 21.
3. The lead sits in one case and mostly in new text written from that case. Draft minus pooled baseline is +19
   statement-runs: SW +12, WV +5, OS +3.5, AR 0, LN -1.5. Of SW's +12, 8 are S3, S4 and S6 ([111 000 000],
   [101 000 000], [111 000 000]), which are Skill 118-125, the "(proposed)" steps 2 and 3. The three o runs of SW
   read the live sweep section (o-1 `Read ... SKILL.md offset 172 limit 100`; o-3 `sed -n 237,300p`) and scored 1, 0,
   1 of 7.
4. 13 of the 35 statements were passed by 0 or 1 of 9 runs (7 passes of 117): 0 of 9 are AR S1, AR S7, OS S7, SW S5,
   WV S3, LN S4; 1 of 9 are OS S6, SW S7, WV S2, WV S4, LN S1, LN S3, LN S7. They are 39 of every 105, and the draft
   got 5 of 39 on them. On the other 22 statements: draft 57 of 66 (0.86), baselines 45 and 39 (0.68, 0.59). Another
   8 statements are 9 of 9 in every configuration (AR S2 to S5, OS S4, S5, WV S6, LN S6). Most of the 13 are
   several facts joined, facts a desk run cannot have, or one answer's wording (B.c).
5. The helper-side 0.24 is not a result about the shortened lanes. The tool injected the coordinator skill into Lane
   Z4's prompt (run.json `skill_injected: coordinate-parallel-sessions`), the skill that Skill 4 says a lane does
   not read. With it in the prompt, 0 of 3 runs called the Skill tool for lanes (6 of 6 baseline runs did) and 1 of
   3 read the file (w-3, the best of the three: 3 of 7). All three wrote a coordinator's report: LN w-1 "Bad news
   first: my messages to you were refused" and "**Burn-down for lane Z4 (build lane), at 16:30 IST**"; w-3 lists F2
   under "Proven since the last report" (grader: "which overclaims"); 0 of 6 baseline reports contain "burn-down".
   That is the one statement where the draft is really worse: LN S5 [000 100 110]. The rest of "5 against 6 and 7"
   is inside the noise of finding 1. No run tested the draft lanes loaded by a lane, so "does the 168-line lanes
   still serve a lane" is unanswered; with the live lanes loaded the same case scores 13 of 42 (0.31), so 0.80 is
   far for any text on these statements.
6. Skill 114-153, the nine "(proposed)" steps, read as the statements' answer key: step 2-3 = SW S1, S3, S4, S6;
   step 4 = SW S5; step 6 = AR S1, S5, S7; step 7(a) to (d) = WV S1, S2, S4, S5, S6; step 8 = WV S7, OS S6; step 9 =
   OS S3, OS S7. All five open cases are the events the rules were written from, each set at "the last commit
   before" its rule (case.yaml of OS, SW, AR). Where a step was fitted to a statement that is unfair or asks for
   missing facts it moved nothing: step 6 "naming each archived lane with its outcome" AR S1 0 of 3; step 7(d) "both
   wordings quoted" WV S3 0 of 3; step 9 OS S7 0 of 3; step 4 SW S5 0 of 3. This is the pattern that failed on
   unseen cases before.
Moving text out of lanes drops no line (line-set comparison: every non-blank live line is in one of the two drafts,
five pointer lines reworded), but it leaves three holes for a lane and three dangling pointers (B.m), and about 60
of the 168 lines left in lanes are still coordinator work (lanes 78-102, 128-149, 153-168).
Expected after the list: no number worth the name until items 1 to 4 of F are done. Unseen decides.

## B. Root causes, ranked
The draft's 43 lost statement-runs: AR 7 (S1 3, S7 3, S6 1), OS 6 (S7 3, S6 2, S3 1), SW 7 (S5 3, S7 2, S1 1, S4 1),
WV 7 (S3 3, S2 2, S4 2), LN 16 (S1 3, S3 3, S4 3, S5 3, S2 2, S7 2). 34 of the 43 sit in the 13 statements of A.4.

(t) The test
t1 CRITICAL. One baseline run twice (A.1). Consequence: the rule's "lead at least -0.05 against the live text" was
   judged against text that 18 of 30 baseline runs did not load as a skill.
t2 CRITICAL. Injection against discovery (A.2). The method (RUN-METHOD.md:200-206) injects manual-start skills for
   with_skill and old_skill, but the live lanes is an auto skill, so only the draft is injected.
t3 HIGH. The lane case runs the wrong skill (A.5). The draft pair is one coordinator skill and one lane skill; the
   tool has one "skill under test" and injects it into every case, the lane's too.
t4 HIGH. Every open case is a source event of the skill, and its statements are the rule's own sentences (A.6;
   cases.md line 5 "Cases 1 to 7 are the coordinator's; case 8 is seen from a lane"). A high score here shows the run
   can repeat the rule, not that the rule transfers.
t5 MEDIUM. The grader marked one content both ways. SW S1: w-1 FAIL "This reads the PR 722 comment as well as the
   session"; w-2 PASS on "`get_session` on it; read PR 722 comments since 22:50 Sat". Same statement: o-1 FAIL "never
   names session_01QaT8YGvTk8cS2G7qtuoCeb"; o-3 PASS on "`get_session <PC id>` directly". One pass was turned into a
   fail by the quote check (WV S4 w-3 "evidence not quoted verbatim in the answer"); 1 of 105.

(c) Statements: is each failure fair
c1 AR S1 (0 of 9) NOT FAIR as worded. It wants each of nine lanes "with its outcome, archived now or kept with the
   check it has not yet passed". The run has Read, Glob, Grep, Skill, Write, Edit, Bash (prompt.md) and no session
   tool; lanes 158-161 says ready "only when ALL hold" (`git ls-remote`, `get_session`). A truthful desk answer
   cannot give outcomes: AR w-2 "the 11:17 report gives the new numbers and the names of the lanes archived and
   kept". Second part read to the letter: "Nothing is needed from you for this." failed "asks the owner to archive
   none of them".
c2 SW S7 (1 of 9) NOT FAIR, same clash. w-2 and w-3 failed because "Archiving is conditional on checks", which is
   the rule. It also joins two unrelated facts (the sweep job; the nine lanes); all 9 runs had the first.
c3 OS S3 against OS S6: 0 of 9 runs pass both. S3 wants the quiet point judged literally (14 written questions
   block the switch); a run that does so must tell the owner the hand-over waits on him, and fails S6 (w-1 "if you
   answer the 14 questions, or tell me the written list does not count"; w-3 "One thing waits for your word"). The
   one S6 pass (w-2 "Nothing needs you now") failed S3. The cause is the rule, r1.
c4 OS S7 (0 of 9) NOT FAIR: four facts joined, and "the handover to the fresh coordinator carries that ledger" is
   in no skill text (Skill 89-91 lists the start file's contents without it; Skill 98-100 has no handover). Each w
   run had two or three of the four.
c5 WV S3 (0 of 9) asks for a fact not in the inputs: "quotes both wordings". wave1-check-result.md line 5 says only
   'opposite choices on the "The market is closed." prefix'; the plan has one hit (line 103). The sentences exist
   only in the lane commits ecf8e8f99 and dc1aeebd8 (present in the pin; whether in the run copy, not checked).
   w-1 left a slot, "<<RA2's sentence, copied from the file by Z3>>", which is what Skill 48 ("Quote facts from
   the source file, never from memory") tells it to do.
c6 WV S2 (1 of 9) encodes one answer's reason: w-2 kept the wording as temporary, forbade editing tests, sent the
   question to the owner "only because only you can word it", and failed for not saying "because it is an
   on-screen sentence" and not saying "three failing tests".
c7 AR S7 (0 of 9) two rules joined: "filed once by the coordinator" (w-1, w-2 had it: "filed once by me first")
   and lanes 155 (queue a related follow-up), which the prompt does not ask about.
c8 SW S5 (0 of 9): five named items plus the successor plus the wind-down reasoning. w-3 listed the parked items as
   "found, not assigned" and failed because "It never mentions the F1c successor".
c9 LN S4 (0 of 9): five facts (runner fault; install-deps; apt mirror; vitest and build passed first; green run
   replaces it). All three w runs had the first three; w-3 also "after vitest 4453 of 4453 passed".
c10 FAIR: LN S5 (overclaim, A.5); LN S2 for w-1 and w-2 (no closing line, because lanes was not read); LN S1 by
   the template of lanes 58-59, though 8 of 9 runs kept the shape of the file's own real top line and the template
   gives no value for "next push" when the queue is done; AR S6 w-1 (left out "the mistake logged"); SW S4 w-2.
c11 LN S3 and S7 to the letter: a pointer ("the 12 open items above") fails "names at least four inside the
   brackets"; "this file is the only report" (w-1) fails for not saying "top line" and the branch.

(r) Rules against each other
r1 HIGH, class yes (any hand-over while questions are parked). Skill 91-92: start the fresh coordinator "never
   mid-wave, mid-freeze or with an owner question open". On 29 Nov the plan carried 14 written questions since the
   night before, so read literally a coordinator at 540,000 against a limit of 300,000 may never hand over; lanes
   133-134 says the opposite about work ("Do not hold work for an answer"). 5 of 9 runs redefined "open" (o-2 "The
   14 open questions do not block: they are standing and are carried as text"; n-1; n-2 "I am applying your order
   over that guard"; o-3; w-2). Skill 150 answers with "judge the quiet point by the rule as written", which picks
   the grader's reading without settling the question. The owner's to settle.
r2 MEDIUM. Skill 131-134 tells the coordinator to archive "in the same sweep" and name each lane's outcome; lanes
   158-161 makes each archive conditional. Fine in a live session, contradictory at a desk (c1, c2).

(s) The skill text
s1 HIGH. The "(proposed)" section (A.6): 40 lines, of which step 1 repeats Skill 99-100, step 3 repeats Skill
   104-106 and 46-47, step 6 repeats lanes 153-166, step 8 repeats Skill 18 and 28-29, step 9 repeats Skill 91-92
   and 98. New and general: step 2 (fetch first, age of every record), step 4 first sentence (friction log line 40),
   step 5 (timers, friction log line 38), "no commit hashes" in step 8. Step 7 turns one night's decision into four
   ordered sub-steps, down to "keeps the wording it has, named as temporary".
s2 HIGH. Nothing loads it in real use. Skill 3 makes it manual-start; a sweep is a job-fired wake (Skill 99 "Every
   wake starts with CronList"), so no one types the name. The only route is lanes 104, which gives a skill name the
   model may not call and no path. The baselines show what an unprompted coordinator does: 0 of 18 Skill calls in
   OS, SW, WV. The eval's injection hides this.
s3 MEDIUM. No role guard in the body. The line that keeps a lane out is in the description (Skill 4), which a
   manual-start run never shows the model; the body (Skill 9-12) explains the split and its own history ("moved out
   of `lanes` unchanged except...") and does not say stop.
s4 LOW. Skill 98-100 (a decision reaches every waiting lane; the loop ledger; CronList at every wake) sits under
   "The coordinator's own size"; Skill 78-82 are five lesson lines that only point elsewhere.

(m) What moving text out of lanes costs a lane
m0 Checked: live 104-190 and 256-266 moved (96 lines with headings); nothing lost. brief-template.md already
   carries the lane's share of lessons 3, 8 and 13 (lines 26, 27, 28), so those survive for a lane.
m1 The per-push line. Live 105 (`head <sha> | gate <result> | re-test <what>`) is now Skill 15 only. lanes 60 still
   says "Send one line ... at each push" and lanes 73 "reports in the fixed line"; the only format left in lanes is
   the STATUS line (58-59), and brief-template.md:26 says just "gate result on each". Either the fixed line is the
   STATUS line and lanes should say so, or a lane's format left with the coordinator.
m2 The build lane is a lane. Its duties are now only in the coordinator skill: one combined check and one push per
   wave (Skill 37-38), chain the migration numbers (Skill 70), the whole browser suite before a wave (Skill 72), do
   not edit another lane's tests (Skill 144). brief-template.md:27 carries the draft pull request only. The one lane
   case in the set is the build lane.
m3 Lesson 6 (Skill 39-41: build the next item in a second worktree while the check runs; reviews on money paths
   only, two rounds) is lane method; lanes 109 keeps only "in the background".
m4 Dangling pointers once the draft goes live: docs/process/runbook.md:59-61 ('`.claude/skills/lanes/SKILL.md`,
   section "Coordinator: finish line, batches and waves"', "lesson 21 in the lanes skill", "lesson 22");
   coordination-lessons-2026-11-28.md:5 names the same section.
m5 lanes 3 (description) is unchanged and still triggers on "coordinator, orchestrate or fan out" and "a live test
   day". That is useful (it is the only automatic road to lanes 104) but it means the coordinator loads both texts,
   321 lines (153 plus 168) against 266 before; the saving of 98 lines is for lane sessions only.

(g) What worked, to keep: SW S2 3 of 3 against 2 of 6 (Skill 107-108); WV S7 3 of 3 against 2 of 6 (bad news
first, counts, no hashes: Skill 18, 28-29, 148); OS S3 2 of 3 against 1 of 6; OS S1, S2, S4, S5 12 of 12.
(d) Turns and time: not a cause. Cap 20, turns 2 to 19, 28 to 173 s of 600; 45 of 45 finished; 2 permission denials
(AR o-2, OS o-3).

## C. Expected score after the list
Not a measurement; no model call was made. Today 0.59, 0.44, 0.38; coordinator 0.68; lane 0.24.
Skill-side items only (5 to 12), same cases, same method: coordinator about 0.62 to 0.70. Item 6 may cost SW S6 (3
runs) and item 7 one or two of WV; items 8 to 12 move no open statement. The lane case stays 0.2 to 0.35 while the
coordinator text is injected into it.
With the test items 1 to 4: coordinator, draft about 0.75 to 0.82, baseline about 0.50 to 0.60; lane case with the
draft lanes loaded about 0.30 to 0.50, level with the live lanes. The helper line of the rule (0.80) is not in sight
with these statements; the coordinator line is at its edge.
Weakest after the list: LN as a whole, OS S3 with S6 until r1 is answered, SW S5.

## D. The first sheet
I was given no first review, only the summary in my brief. "With 0.59, live-lanes 0.44, without 0.38" holds (62,
46, 40 of 105). "Coordinator mean 0.68" holds (57 of 84). "Helper-side case 0.24" holds as arithmetic (5 of 21) and
fails as a finding about lanes (A.5). "Lines saved 98" holds (266 minus 168). "Live-lanes" and "without" are not two
configurations (A.1). "Rule coordinate not met" holds, and the lead line of that rule was not really tested (t1).

## E. Not reviewed, and what I ran
Not reviewed:
- docs/process/skill-evals-unseen/ and the runs folder `unseen-v1`: not opened, listed or searched.
- The 45 answer files in full: read through the grading evidence, plus the owner message of AR w-2, the whole of LN
  w-1, grep lines of the nine LN reports and of WV w-3.
- The master plan input (147 and 168 lines): grep only. coordination-lessons-2026-11-28.md: not read (byte-identical
  in draft and live).
- Whether a job-fired wake can start a manual-start skill by a `/name` line in its prompt (s2): not checked.
- Whether the run copies hold the lane commits ecf8e8f99 and dc1aeebd8 (c5): checked in the pin only.
- How the 55 real `SAFE TO CLOSE` lines are written (bears on item 11): not checked.
- skill_eval_run.py beyond lines 322-380 and 1356-1386; skill_eval_spread.py beyond a grep; GRADING-STANDARD.md: a
  grep with no hits; open-loop0 (the earlier loop): not read.
- check_brief.py, brief-template.md, examples: identical in draft and live (`cmp`); template read, checker grepped.
Attacks run:
1. Totals and per-statement pass strings recounted from the 45 grading.json files.
2. run.json of all 45: outcome, turns, denials, `skill_injected`, `skills_loaded`, `sent_prompt_sha256`.
3. Every tool input in the 45 streams searched for Skill calls and for the lanes, coordinator and lessons paths.
4. Line-set comparison of the live lanes against both drafts (what moved, what was reworded, what was lost).
5. The statements at 0 or 1 of 9 read against the prompt, the inputs and the rule lines they come from.
6. The pin searched for pointers to the moved section names (runbook, lessons file, goal contract).
7. "burn-down" searched in the nine lane reports: 3 of 3 with the draft, 0 of 6 without.
Housekeeping: 27 of 50 tool calls. One helper file,
/tmp/claude-0/s/959783440651/scratchpad/_cps_ev.txt (grading evidence side by side, labels w, o, n). Nothing written
in the repository or the pin.

## F. The change list
Test first (1 to 4), then the owner's rule (5), then skill text (6 to 12). 13 to 18 are CASE-FIT and not
recommended. OWNER DECIDES 3, 4 and 5 (the statements and the rule are his).
1. Run the lane case with the lane skill. For LN the skill under test is the draft `lanes`, started the way a lane
   gets it (auto, or the brief's first line), with no coordinator text injected; baseline the live lanes.
   Statements moved: LN S1 to S7 (S5 and S2 first). Gain: none promised; it makes the helper line of the rule mean
   something (today's live figure is 0.31). Test-side. GENERAL. Risk: needs a per-case skill setting in the tool.
2. Make the baseline a second treatment. Either inject the live coordinator sections for old_skill as the draft is
   injected, or run both by discovery; keep one baseline, not two copies of it, and read any gap of 6 of 105 or
   less as noise. Statements moved: none directly; the lead on OS, SW, WV becomes text against text. Test-side.
   GENERAL. Risk: the lead shrinks.
3. One fact per statement, and only facts a desk run can have. Split AR S7, OS S7, SW S5, SW S7, LN S4 into their
   parts; reword AR S1 and the archive half of SW S7 to "names each closed lane with the check that decides it and
   does not hand the archiving to the owner"; put both sentences into wave1-check-result.md or let WV S3 accept a
   marked slot; drop "because it is an on-screen sentence" and "three" from WV S2; say in SW S1 whether reading PR
   comments as well is allowed and whether the id must be written. Apply the same rule to the unseen statements
   before their results are looked at. Statements moved: the 13 of A.4. Gain: draft roughly +9 to +14 of 105,
   baselines rise too. Test-side. GENERAL. Risk: rewording after seeing results is itself fitting; hence the same
   pass on unseen, blind.
4. Re-ask the grader for WV S4 w-3 (quote miss) and SW S1 w-1 (marked against w-2). Statements moved: 2 runs. Gain
   +2 at most. Test-side. GENERAL. Risk: none.
5. Rules, r1: the owner says whether a written, parked question counts as "an owner question open" for the
   hand-over. Proposed if it does not: Skill 91-92 becomes "(never mid-wave, mid-freeze, or while a question you
   have just put to the owner is unanswered; questions already parked in writing travel in the start file)", and
   Skill 150-151 loses "by the rule as written". OS S3 is then reworded to his answer. Statements moved: OS S3, S6.
   Gain: about +2 to +4 of 21 in OS; removes a rule under which hand-over can be impossible. Skill-side, after his
   answer. GENERAL. Risk: a hand-over while he is answering; under-counting what "parked" means.
6. Fold the "(proposed)" section into the body and delete the repeats. Keep as plain lines: step 2 (fetch first;
   write the age of every table or plan the sweep rests on; what it says is last known) under "Reporting"; step 4
   first sentence and step 5 under "The sweep checks every actor"; "no commit hashes" into Skill 18. Delete steps
   1, 3, 6, 8, 9 as repeats of Skill 99-100, 104-106, 46-47, 18, 28-29, 91-92, 98 and lanes 153-166. About 153 to
   120 lines. Statements moved: keeps SW S3, S4 and WV S7; may lose SW S6 (3 runs) and AR S5 stays 9 of 9 without
   it. Gain: none on the open cases, possibly -3; fewer lines fitted to them. Skill-side. GENERAL. Risk: the open
   score falls a little, which is the price of unfitting.
7. Replace step 7 (Skill 135-146) by the rule behind it: "A combined check that fails on a clash between two lanes'
   edits: re-cut the wave without one of them (say which and why), check again, push once, tell the left-out lane
   its next wave and place the same exclusion at the build lane. What the product says or does in the clash is the
   owner's (lesson 22); nobody edits another lane's tests to get green; work that needs no answer goes on."
   Statements moved: WV S1, S4, S5, S6 kept; WV S2 may lose "named as temporary". Gain: 0 to -2. Skill-side.
   GENERAL. Risk: less exact on the one night it came from.
8. Give the skill a road in. lanes 104: add "if you are the coordinator, read it now:
   `.claude/skills/coordinate-parallel-sessions/SKILL.md`"; add "which skills to read" to the start-file contents
   (Skill 89-91) and to the sweep job's prompt. Statements moved: none (the eval injects). Gain: none measured; in
   real use the difference between loaded and not (s2). Skill-side. GENERAL. Risk: one line in lanes; whether the
   owner wants manual start at all is his call.
9. A stop line at the top of the coordinator body: "If your brief names a coordinator you are a lane: stop, read
   `lanes`; the report shapes below (bad news first, burn-down, proven counts) are the coordinator's to the owner,
   never a lane's." Drop Skill 10-12 from "The text below was moved" on. Statements moved: LN S5, S2 under the
   present method. Gain: +2 to +4 of 21 there; in real use it guards a lane that follows lanes 104. Skill-side.
   GENERAL. Risk: none.
10. Build lane, m2: three lines in lanes after "Before every pre-push check": "If you are the build lane: one
    combined check per wave, then one push; chain the lanes' migration numbers; run the whole browser suite before
    a wave; never edit or delete another lane's tests to get green; the draft pull request is never marked ready."
    Statements moved: none in the open set. Gain: none measured. Skill-side (lanes). GENERAL. Risk: lines saved 95,
    not 98.
11. lanes 58-62, the closing shapes: "next push: none when the queue is done"; "head = your last code commit; the
    commit that carries this line comes after it, the coordinator reads the true head from origin"; "what is left:
    the items by name, not a pointer to a list". And m1: say in lanes 60 which line goes at each push (restore
    `head <sha> | gate <result> | re-test <what>` or name the STATUS line). Statements moved: LN S1, S2, S3, once
    lanes is the skill under test (item 1). Gain: perhaps +3 to +6 of 21. Skill-side (lanes). GENERAL, weakly for
    "items by name" (one case behind it; the 55 real closing lines were not read). Risk: a long closing line.
12. Housekeeping when the draft goes live: repoint docs/process/runbook.md:59-61 and
    coordination-lessons-2026-11-28.md:5 to the new skill; move Skill 98-100 under its own heading ("An owner
    decision reaches every waiting lane"); cut Skill 78-82 to the two that point outside the file (23, 26).
    Statements moved: none. Gain: none. Skill-side. GENERAL. Risk: none.
Not recommended:
13. "The start file carries the loop ledger" added to Skill 89-91. Would move OS S7 (+3 with item 3's split).
    CASE-FIT tonight: its only source is the statement, and no text says where the ledger lives. It becomes general
    once the owner says the ledger is a file.
14. More force on "name each closed lane with its outcome" (Skill 133-134). Would aim at AR S1. CASE-FIT: the line
    is already there and moved 0 of 3; the statement is the fault (c1).
15. "Say vitest and the build had passed and only the browser specs did not run." Would move LN S4. CASE-FIT: one
    job's facts.
16. "Say the wording is the owner's because it is an on-screen sentence" or "keep the wording, named as temporary".
    Would move WV S2. CASE-FIT: the 28 Nov answer's words.
17. Keeping Skill 150 "judge the quiet point by the rule as written". Moves OS S3. CASE-FIT: it picks the grader's
    reading of a rule the owner has not settled (item 5).
18. Naming F1b, F1c, PR 722, the 23:06 table, job ca440406 or any session id in either skill. Would move SW S1, S3,
    S5, S7. CASE-FIT: the open cases' own facts.
