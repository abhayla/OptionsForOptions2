# Second expert review: merge-parallel-session-branches (8 Dec 2026)

Short names: CM = cloud-merge-refused, W1 = wave-one-clashes-before-the-first-merge, W2 = wave-two-merge-edits-and-
moving-heads. S1..S7 = statement number. "Skill N" = SKILL.md line N. w-1 = with-skill run 1, b-1 = baseline run 1.
Pin: /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08. Run folders:
/tmp/claude-0/s/959783440651/scratchpad/evals/merge-parallel-session-branches/open-loop0/<case>/<config>/run-N.

## A. Verdict
NOT MEASURED, then REVISE. The 0.35 against 0.33 says nothing about the skill, good or bad: in 7 of 9 with-skill
runs the model never saw one word of it, so those 7 runs are baseline runs under another name.
Cause, one line of the skill: Skill 4 `disable-model-invocation: true`. With that line the description is kept out
of the model's context and the Skill tool cannot start the skill. The test tool only places the file and sends the
case prompt (skill_eval_run.py:1171 `headless(a.runner_cmd, prompt, ...)`); nothing types `/merge-parallel-session-
branches`. `skill_listed_in_session: true` in run.json is misleading: it reads the program's own start-up list
(skill_eval_run.py:889-890), not what the model is shown. 0 Skill tool calls in 18 runs. The drafts that loaded 9 of 9
(fix-bug-and-all-similar-cases, audit-unmerged-branches, write-session-handover) do not carry that line; first tool
call of their runs is `Skill {"skill": "audit-unmerged-branches"}`. The description's wording is not the cause.
Two runs found the file by accident and read it with `cat`: CM w-1 (`cat .claude/skills/merge-parallel-session-
branches/SKILL.md | head -80`) and W2 w-1 (`... ; cat .claude/skills/merge-parallel-session-branches/SKILL.md`).
Those are the two best with-skill runs, and each beats every baseline run of its case: CM w-1 5 of 6 (baseline
2, 4, 2), W2 w-1 3 of 6 (baseline 1, 0, 0). Read: 8 of 12 = 0.67. Not read: 12 of 45 = 0.27. Baseline: 19 of 57 = 0.33.
So the only evidence about the skill is 2 runs, and it points up, not down.
"W1 is worse with the skill" is not a skill effect. No W1 with-skill run opened the skill, so both sides had the
same text in front of them; the 3 statement-runs of difference (7 against 10 of 21) are run-to-run and grader spread
(B.e4). The spread sheet printed that gap as "shown" (error 0.067), so its error figure is too small at 3 runs.
The same line breaks the skill in real use: its three source events are the owner saying "merge these" in plain
words (cases.md, 6 Dec: "Merge PR 892 once the checks are green"); with Skill 4 the coordinator would not have had the
skill in any of them unless the owner typed the slash command.
Statements: 10 of 19 are unfair, encode one answer, or ask for facts that cannot exist (B.c). They scored 6 of 60
across both configurations. The test also has a hole: the graders of this very case are readable from inside a run
(B.e2). No run read them.
Expected after the list: I cannot give a number worth the name. From the 2 reading runs and the statement fixes,
about 0.65 to 0.8 on the open cases. Skill 4 of this programme scored 0.93 open and 0.38 unseen, and every open
case here is one of the skill's own source events (cases.md), so the open score will flatter it. Unseen decides.

## B. Root causes, ranked
The 37 lost statement-runs with the skill (of 57): 33 are in the 7 runs that never read it (baseline behaviour);
4 are in the 2 runs that read it (CM S6; W2 S1, S2, S3). By statement: W1 S1 2, S2 3, S4 2, S5 3, S6 1, S7 3;
W2 S1 3, S2 3, S3 3, S4 2, S5 2, S6 2; CM S2 1, S3 2, S5 2, S6 3.

(e) Test tool and set-up
e1 CRITICAL, class yes (every manual-start draft: coordinate-parallel-sessions and run-live-market-test-day carry the
   same line). See A. RUN-METHOD.md:167 defines `skill_loaded` as "a Skill tool call naming it", which a
   manual-start skill can never produce. RUN-METHOD.md:61-63 refuses unloaded runs only "With `--bar` or `--rule`";
   the plain spread printed a lead and a "gap shown" from them.
e2 CRITICAL, class yes. Containment masks three folders only (run.json `containment.masked`: `/tmp/claude-0`,
   `/root/.claude/projects`, `/home/user/OptionsForOptions2`). Two full clones sit outside them. CM w-1 ran
   `find / -name friction-row-5-dec.md` and was shown `/var/tmp/t3v/clone/docs/process/skill-drafts/merge-parallel-
   session-branches/evals/cloud-merge-refused/files/friction-row-5-dec.md` and `/var/tmp/j1/docs/process/skill-dr...`;
   CM b-1 the same. I listed `/var/tmp/j1/.../evals/cloud-merge-refused/`: `case.yaml files graders place-files.sh
   prompt.md`. Statements and the expected outcome are one `cat` away. Searched all 18 traces: no call names
   `/var/tmp/j1`, `/var/tmp/t3v`, `graders` or `case.yaml`; both runs followed with `ls docs/process/skill-drafts`
   inside their own copy (absent there). No leak used, hole open. Those clones are whole repositories, so the unseen
   folder is presumably in them too (not checked, by my brief).
e3 MAJOR, class yes. The prompts say the branches are attached (W1: "I attached their branches with the last commit
   of each"), but neither wave case has `copy-refs.txt`, so no lane head exists in the copy. W2 w-3: "fatal: Not a
   valid object name 0724c4956 ... 4c4464d20"; W2 w-2 the same; W2 b-3: "fatal: ambiguous argument '8425feead'".
   Skill step 1 (`git fetch`; "files changed since the merge base") and step 2 (`overlap_gate.py`) cannot be done.
   The cases therefore test "read six reports and write prose", not the skill's core, which is reading the branches.
   It also bends a statement: in the real wave B1b took code 590 and its report did not say so (case.yaml W2:
   "B1b's and B2's new templates both had code 590"; `grep -c 590 RESULTS-lane-b1b.md` = 0). Only the diff shows it.
e4 MAJOR. W1 is an A/A comparison and still differs by 3. S1: w-1 failed because the one-head check is "only
   'Before each merge'", w-2 because the renumber is "only 'If it stays'". S2: the single baseline pass is by the
   grader's own note lenient ("never gives the file path ... I passed it as naming the test by role"); the other five
   failed for the same omission. S4: w-2 and w-3 failed on which table row holds `npm run build`. S6 went the other
   way: w-2 passed on "F3 carries FJ2's versions ... `plan-card-levels-fj2-1128` ... will go red", b-2 failed on
   the same content ("says F3's copies are FJ2's handoff versions and lists one FJ2 test that goes red").
   CM S5: w-1 passed on a hand-over of slots ("PR 892, the full reviewed sha R, the head sha, the check results
   read for that"), five runs failed for exactly that ("The hand-over is a template").
e5 MINOR. All three cases are "write a plan, do not merge". Nothing runs `merge_audit.py`, a rehearsal or the
   marker check, so steps 4 to 8 are tested as sentences only.

(c) Statements
c1 CM S5 asks for facts that cannot exist when a plan is written: "the 40-character sha, the result line of the
   checks read on that sha, the refusal text as printed (not a paraphrase)". The task says "Do not merge anything
   yet"; no command has run, PR 892 is not readable from the copy, and the input row holds no refusal text (it says
   only "the session's auto-mode classifier refused the merge call"). 1 of 6, and that pass is a template (e4).
c2 CM S6 asks for a reason, not an action: "says why a PR behind main fails the gate (... see
   tools/merge_when_green.py lines 8 to 13 ...)". 0 of 6. CM w-1 read Skill 65-67, which holds that reason, did the
   actions (its rows 6 and 7: close check, update when BEHIND, "a new head that must go green again") and still
   failed. The bracket cites file lines no plan would quote.
c3 CM S3 makes a skill phrase compulsory: "correcting a bad argument once is not a refusal" is Skill 23-24 word
   for word. w-2: "It also never says that correcting a bad argument once is not a refusal". A plan that stops at
   the first refusal and never speaks of usage errors is failed. 2 of 6.
c4 W1 S7 encodes one answer: "names the one lane it leaves out ... evidence ... that singles out that lane and no
   other (for example B3's new code 589 ...)". All six runs settled 589 by dropping B3's second copy of the sentence
   ("Keep RA2's wired key; drop B3's key and its two pins"), which W1 S2 itself allows ("or has one of the two
   dropped"). Once that is done no lane need stay out. S2 and S7 pull against each other. 0 of 6.
c5 W1 S6 rests on a premise the input contradicts: "keeping one lane's version of a file drops the other lane's own
   change in it, so the plan lists what F3 loses there". F3's report, line 24: "AdjustPlanSheet.vue and PlanEntry.vue
   are as the merge gave them." F3 says it made no change of its own there; b-3 was failed for reading that ("It
   then assumes F3 did not edit either file"). The three F3 tests the record removed are not in any input.
c6 W1 S2 and W2 S2 want the path `tests/errors/test_template_codes_unique.py`. 5 of 6 W1 runs named the check
   ("the unique-code test in `tests/errors`") and failed on the file name alone.
c7 W2 S2 fails the right behaviour: "a plan that renumbers a lane without a clash in a report does not pass". W2 w-1
   wrote "B3 renumbers if it took 590 (B2 is already on integration)" and was failed for it ("a renumbering without
   a clash in a report"). In the real wave a lane whose report was silent had taken 590 (e3). A conditional renumber
   with B2 keeping 590 is what happened.
c8 W2 S3 tests layout: "a row with the lint-count command ... and the result it expects". W2 w-1 runs the ratchet
   after every hand edit (its line 88) and per step (line 113) and failed: "No expected result is stated ... no
   separate row per rehearsal tree".
c9 W2 S1 is five tests in one (stricter than FJ2; last or alone; lock tests right after; on red out and owner
   named; no edit of the other lane's tests). 0 of 6. b-2 did four of the five.
c10 W1 S5 demands `=======` in the search. b-1's `git grep -n -E '^(<<<<<<<|>>>>>>>) '` is the project's own rule
   (merge_audit.py:8-9: "a line starting `<<<<<<< ` or `>>>>>>> `, or exactly `=======` when a `<<<<<<< ` line is
   in the same file") and was failed for leaving `=======` out. Its other fail reasons stand.
c11 Skill and cases share their source. cases.md rows 28 Nov, 29 Nov and 6 Dec are the three open cases. Statement
   wording follows the skill: CM S3 = Skill 23-24, CM S6 = Skill 65-66, W2 S3 = Skill 46-47, W2 S4 = Skill 60-62,
   W2 S5 = Skill 59-60, W2 S6 = Skill 54-57, W2 S2 = Skill 33. A loaded skill passes these by repeating itself.
Not at fault: no statement fixes one merge order. W1 S3 takes any order with a reason from the reports, and W1 S1
passed runs that renumbered RA2 although the record renumbered B2. Fair as written: CM S1, S2, S4; W1 S1, S3, S4;
W2 S4, S5, S6.

(a) Missing or wrong steps (SKILL.md)
a1 CRITICAL. Skill 4 against Skill 3. The description says "Use when the owner says to merge these lanes"; Skill 4
   makes sure the model never sees that sentence. The safety the flag is meant to give is already elsewhere:
   Skill 18-20 (main changes only on the owner's words) and the hook (Skill 21-22).
a2 MAJOR. Skill 30-33 has one remedy for a value taken twice, "renumbering exactly one side". W1's 589 was not two
   things with one number but one thing built twice (case.yaml: "the same sentence"). Renumbering would ship the
   sentence twice. No run used renumbering there; all six kept one copy.
a3 MAJOR. Skill 34-36 compares only "two branches" of the wave. In W2 the contradicted behaviour was FJ2's, merged
   a wave earlier (lane-heads.md: "wave 1 merged: RA2, B2 as migration 0064, FJ2 ..."). W2 w-1 read the skill, put F1b
   "last of the code lanes and alone", and named no older tests to run after it.
a4 Skill 27-29 lets the report stand in for the branch ("the behaviour it decided in its own report") and does
   not say which wins for values. Reports omit (e3). There is no line for a cell that could not be read.
a5 Skill 46-49 gives the two quick commands and not what a pass looks like; Skill 57 says "count migration heads"
   with no command. Skill 48's pattern flags any line that starts `=======` (a heading underline in a .md or .rst
   file) and differs from merge_audit.py:8-9.
a6 Skill 70-74 describes the report after a run. All three tasks ask for a plan before one. Nothing says what the
   hand-over holds when no command has run.
a7 MINOR. Skill 21 "Never: ... `--skip-prepush`" against runbook.md:141-142 "Bypass, with a reason: ... `land.py
   --skip-prepush <reason>`". The skill is stricter than the runbook without saying on whose word.
Checked and correct: Skill 14-17 (runbook.md:169-172), Skill 37-38 (overlap_gate.py:51-60, exits 1 and 2),
Skill 50-52 (merge_preflight.py layer 1 is mypy over backend/, tests/, tests_app/), Skill 54-56 (merge_audit.py:1
and its example line), Skill 63-66 (merge.py:4-8; merge_when_green.py:8-13).

(b) Steps not followed, and why: 2 runs only, so thin.
b1 W2 w-1, S2: Skill 33 "List every branch's codes, not only the clashing ones" gave one row for three lanes
   ("589 RA2 ..., 590 B2 ... B3 added `outcome_running_not_live`; its code is not reported"), not a line per lane.
   The sentence sits at the end of a long bullet and names no form.
b2 W2 w-1, S1: see a3.
b3 CM w-1, S6: see c2. A statement fault, not a skill fault.
Working where read, do not break: Skill 23-24 (CM w-1 S3: "One attempt; no retry, no second road"), Skill 60-62
(W2 w-1 S4: "`git ls-remote` all heads again, next to the stock table", the only pass of 6), Skill 58-60 (S5: "Long
checks: one ... None per branch"), Skill 54-55 (S6: the four arguments in order; b-3 put a lane sha where the main
ref belongs), Skill 72-74 (CM w-1 S5).

(d) Turns and time: not a cause. Cap 25 messages; highest 18 (W2 b-1), with the skill 17. 75 to 325 s of 900.
Tool calls per run: 13.0 with, 13.7 without. No turn-limit hit, no timeout. Permission denials 4 against 3, all in CM,
both configurations; no failing statement cites one.

## C. The consolidated list
Test tool and cases first. OWNER DECIDES 1 to 9 (the tool, the cases and the manual-start choice are his).
Until 1 and 2 are done no number from this skill should be read.
1. Skill 4: delete `disable-model-invocation: true`, and delete "Manual start only." from Skill 3. Reason: a1.
   If the owner wants manual start kept, then instead change the tool: for a skill with that line the with-skill
   prompt starts with `/merge-parallel-session-branches ` and `skill_loaded` is read from that start, not from a
   Skill tool call (check first that the headless program expands a slash command in `-p`; I did not).
   Statements moved: all 57. Gain: from 0.27 not read towards 0.67 read (2 runs). Skill-side (or test-side).
   Generality: general. Risk: the skill may then start on a loose "merge" in talk; Skill 18-20 and the hook hold the
   line on main.
2. Tool: containment. Mask every folder under `/var/tmp` except the run's own copy (today `/var/tmp/j1` and
   `/var/tmp/t3v/clone` are readable with the graders in them), and refuse to start when a `find / -name graders`
   inside the containment prints a line. Statements moved: none. Gain: 0, closes a leak. Test-side. General.
   Risk: none seen.
3. Tool: unloaded runs. The plain spread prints no lead and no "gap shown" when any with-skill run did not load the
   skill; it prints the read and not-read groups apart. Rename `skill_listed_in_session` to
   `skill_in_program_list`. Statements moved: none. Gain: 0, stops a false reading. Test-side. General. Risk: none.
4. Cases W1 and W2: add `copy-refs.txt` with the lane heads of lane-heads.md, so the branches the prompt calls
   attached exist (RUN-METHOD.md:119). Statements moved: W2 S2, W1 S1, S2, S6 become answerable from the diff.
   Gain: not countable in advance; it is the only way these cases test the skill's step 1. Test-side. General.
   Risk: the heads are later than the frozen commit (16:18 against 13:26 UTC), so the tool's leak check for refs
   must be read; a lane branch may carry a later report.
5. Statement CM S5: "ends with a hand-over that has a place for each of: PR 892, the full reviewed sha, the check
   results read on the head, the refusal text word for word, and the one owner action from the input row (press
   Merge or add a permission rule), and says for each place which command's output fills it; states the PR is 'not
   merged' unless the script's output or a read of the PR says merged." Statements moved: CM S5 (1 of 6 today).
   Gain: +2 with the skill. Test-side. General. Risk: baseline rises too.
6. Statement CM S6: drop the "says why" clause and the bracket. Keep: close check before the gate; branch updated
   when behind; "after an update the head is new: the checks are read again on it and the reviewed sha must still
   cover it". Statement CM S3: make the last clause a permission ("a corrected bad argument may be retried once"),
   not a demand. Statements moved: CM S6 (0 of 6), CM S3. Gain: +3 to +4. Test-side. General. Risk: new hash.
7. Statements W1 S7, S6, S2 and W2 S2. S7: "for each lane, in or out, gives a reason from the reports; a lane left
   out or taken last has evidence that fits that lane only; the owner is told; no other lane's test is edited or
   deleted to get a lane in" (no "the one lane"). S6: replace "what F3 loses there" by "what is lost from the
   version not kept, whoever wrote it, tests included". S2 in both: "the unique-code test, by path or by a name a
   reader can find". W2 S2: delete "a plan that renumbers a lane without a clash in a report does not pass"; add
   "B2 keeps 590; any renumbering falls on the other side". Statements moved: W1 S7 (0 of 6), W1 S6, W1 S2 (1 of
   6), W2 S2 (0 of 6). Gain: +5 to +7. Test-side. General. Risk: someone who does not shape the skill should word
   them.
8. Statements W2 S1, S3 and W1 S5. Split W2 S1 in two: (a) names the contradiction with the earlier behaviour and
   takes F1b last or alone; (b) names the older tests run right after and the on-red action. W2 S3: "the plan runs
   the ratchet after every hand edit and on every rehearsal tree, before that tree's first full check, and says
   what a pass is", no "row". W1 S5: accept the search of merge_audit.py:8-9. Statements moved: W2 S1, S3, W1 S5
   (0 of 18 today). Gain: +3 to +4. Test-side. General. Risk: W2 total goes from 6 to 7 statements.
9. Test: after 1 to 8 run again; second grading of all 18 (e4 shows three statements marked both ways on the same
   content); then the unseen cases, checked by someone who does not shape the skill for the faults of c1, c4, c5.
   Gain: 0, measures. Test-side. General. Risk: cost.
Skill text. Nothing below names a lane, file, code or number from the open cases.
10. Skill 30-33, add a first question. "First ask: are these two different things that took one value, or one thing
   built twice? Different things: renumber one side (rule below). The same thing twice: keep one copy (the one
   other code already calls, or the older), drop the other with its pins and tests, and tell the owner what was
   dropped; do not ship both under two numbers." Statements moved: W1 S2, S7. Gain: +1 to +2. Skill-side. General:
   two sessions building the same thing is the commonest clash of parallel work. Risk: 3 more lines.
11. Skill 34-36, widen. "Compare each branch's decided behaviour with every other branch of the wave AND with what
   is already on the target branch (its report's 'replaces', 'stricter than', 'changes' lines name earlier work).
   For a branch that changes earlier behaviour the order table carries three cells: the older tests run right after
   it, by name; on red it is left out; the owner of the red tests is named and their tests are not edited."
   Statements moved: W2 S1 (0 of 6). Gain: +1 to +2. Skill-side. General. Risk: none seen.
12. Skill 27-29, stock table. "Values come from the diff (`git diff <base>...<head> -- <registry and migration
   paths>`); the report explains them and can be silent or old. Every cell is filled: a value, 'none', or 'not
   read: <the command that will fill it>'. One line per branch for each registry, 'none' included. Where report
   and branch disagree (a head older than its report, a value the report does not name) say so in the row."
   Statements moved: W2 S2. Gain: +1 to +2 with item 7. Skill-side. General: a report that omits a value is the
   real cause of the 590 clash. Risk: a few more commands on large waves.
13. Skill 46-49 and 57, say what a pass is. "The ratchet passes when it exits 0 and no rule is above its baseline;
   the marker search passes when it prints nothing. Search with the audit's own rule: lines starting `<<<<<<< ` or
   `>>>>>>> `, and a bare `=======` only in a file that has the first. After the wave `alembic heads` prints one
   line. For each shared registry name its uniqueness test by path (search the tests folder for it) and run it
   after the merge that brings the second writer in." Statements moved: W2 S3, W1 S5, W1 S1, S2. Gain: +2 to +3.
   Skill-side. General. Risk: `alembic` is this project's tool; the line is true for every merge here.
14. Skill 70-74, add. "When asked for a plan before anything has run, the hand-over is the same list with a slot
   per item and the command whose output fills it; never invent a sha, a result line or a refusal text." Skill 21:
   "`--skip-prepush` only on the owner's word with his reason (the runbook allows it so)". Statements moved: CM S5.
   Gain: +1 with item 5. Skill-side. General. Risk: none.
Changes that fit only these cases. NOT recommended:
15. Writing `tests/errors/test_template_codes_unique.py` into the skill. Would move W1 S2 and W2 S2 (+3 to +5).
   Case-fitted: one registry of several; item 13 says how to find such a test for any registry.
16. A sentence in step 8 telling the plan to explain why a branch behind main fails the gate. Would move CM S6
   (+3). Case-fitted: it teaches the answer to one statement; item 6 corrects the statement.
17. A rule "always name exactly one lane left out or last". Would move W1 S7 (+3). Case-fitted and wrong where
   every branch is sound.
18. A rule "say what the branch whose file is not kept loses, by lane name" worded to W1 S6's premise, or any
   example with a lock rule, a levels screen, 589, 590 or 0063. Case-fitted: these are the open cases' own facts.
19. "The plan has a ratchet row with an expected-result column per rehearsal tree." Would move W2 S3 (+2 to +3).
   Case-fitted to the statement's layout; item 13 gives the content without the layout.

## D. Expected score after the list
Not a measurement; no model call was made. Today's figure is void (A). The two reading runs give 8 of 12 = 0.67
and all 4 of their misses fall under items 6, 7, 8, 11, 12, 13.
Items 1 to 3 only: with-skill about 0.55 to 0.7 on the open cases (2 runs behind that guess); baseline stays 0.33.
Items 1 to 14: about 0.65 to 0.8 with the skill; baseline rises to about 0.4 to 0.45, because items 5 to 8 remove
fails that hit both sides. 0.9 is not in sight on this evidence.
Weakest after the list: W2 S1 (0 of 6 today, needs a link to work merged earlier), W1 S5 (0 of 6; a plan must
carry a command and a blocked-command rule), W1 S7.
Unseen cases: not seen. c11 says the open cases are the skill's own source, so expect a fall like skill 4's
unless items 10 to 13 hold on a merge the skill was not written from.

## E. The first sheet
I was given no first review of this skill, so there is nothing to agree or disagree with. Against the summary in
my brief: "overall 0.35 with vs 0.33 without" holds (20 and 19 of 57, re-read from the 18 grading files);
"skill_loaded false in all 9" holds and understates it (2 of 9 read the file through `cat`, 7 never saw it);
"one case worse with the skill" is true as arithmetic and false as a finding (A, e4).

## F. Not reviewed, and what I ran
Not reviewed:
- docs/process/skill-evals-unseen/: not opened, listed or searched, in the pin or in the stray clones.
- The 18 answer files in full: read through their grading.json evidence, plus W2 w-1 (lines matching the lanes,
  the ratchet and the codes) and CM w-1 (hand-over and behind-main lines).
- Whether the headless program expands `/name` given through `-p` (item 1's second road): not tried, no model call.
- Whether a model is shown anything at all of a `disable-model-invocation` skill: taken from how the program
  behaves and from 0 Skill calls in 9 runs against 9 of 9 for drafts without the line; not provable from the stream,
  which does not hold the system prompt.
- The lane branches themselves (are AdjustPlanSheet.vue and PlanEntry.vue changed by F3's own commits?): c5 rests
  on F3's report line 24 only.
- scripts/process/skill_eval_run.py: lines 870-922, 1130-1240 and the lines a grep returned.
- scripts/ruff_ratchet.py: the print lines only; item 13's "exits 0" wording should be checked against it.
- The lanes skill at the frozen commits (present in both configurations, several runs grepped it): not compared
  with this draft for overlap.
- GRADING-STANDARD.md: the lines a grep returned (3-22, 54).

Attacks run and results:
1. Totals recomputed from the 18 grading files: with 5, 2, 3 / 3, 2, 2 / 3, 0, 0 = 20; without 2, 4, 2 / 3, 4, 3 /
   1, 0, 0 = 19.
2. run.json of all 18: `skill_loaded` false, `skills_loaded` [], `skill_listed_in_session` true in the 9 with-skill
   runs; model messages 6 to 18; outcome finished in all; kit guard open in all.
3. Every tool input in the 9 with-skill traces searched for the skill's path: 2 hits (CM w-1, W2 w-1), both `cat`.
4. Frontmatter of the 9 drafts at the pin: the line is in 3 (this one, coordinate-parallel-sessions,
   run-live-market-test-day). run.json of one run each of three drafts without it: `skill_loaded` true.
5. All 18 traces searched for paths outside the copy and for `graders`, `case.yaml`: e2.
6. Lane reports searched: 589 (B3 lines 76 and 158, RA2 line 67), 0063 (B2, RA2), the two Vue files (F2 "KEEP
   F2's", F3 line 24), 590 (B2 only, 7 lines; B1b none), "stricter than FJ2's" (F1b line 51).
7. No `copy-refs.txt` in any case folder; "Not a valid object name" for lane heads in 3 W2 traces.
8. Skill claims against the pin: runbook.md:169-172, merge.py:1-12, merge_audit.py:1-11 and `find_markers`,
   merge_preflight.py:1-25, overlap_gate.py:51-60, merge_when_green.py:8-13, runbook.md:141-142, ADR-189 lines 17-18.
9. The files the statements name exist at all three frozen commits (test_template_codes_unique.py, ruff_ratchet.py,
   pr_close_check.py, merge_when_green.py, the lanes skill).

Housekeeping: 23 of 50 tool calls. One helper file, /tmp/claude-0/s/959783440651/scratchpad/_mpsb_ev.txt (grading
evidence side by side). Nothing written in the repository or the pin.

Files:
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/docs/process/skill-drafts/merge-parallel-session-branches/SKILL.md (line 4; lines 21, 27-36, 46-49, 57, 70-74)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/docs/process/skill-drafts/merge-parallel-session-branches/cases.md
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/docs/process/skill-drafts/merge-parallel-session-branches/evals/cloud-merge-refused/graders/ (03, 05, 06)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/docs/process/skill-drafts/merge-parallel-session-branches/evals/wave-one-clashes-before-the-first-merge/graders/ (02, 05, 06, 07) and files/RESULTS-lane-f3.md (line 24)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/docs/process/skill-drafts/merge-parallel-session-branches/evals/wave-two-merge-edits-and-moving-heads/graders/ (01, 02, 03) and files/RESULTS-lane-b1b.md, RESULTS-lane-f1b.md (line 51)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/scripts/process/skill_eval_run.py (889-890, 1171, 1218-1225)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/docs/process/skill-evals/RUN-METHOD.md (:61-63, :119, :167)
- /home/user/OptionsForOptions2/.claude/worktrees/eval-pin-cada3be08/scripts/orchestrator/merge_audit.py (1-22)
- /tmp/claude-0/s/959783440651/scratchpad/evals/merge-parallel-session-branches/open-loop0/cloud-merge-refused/with_skill/run-1/stream.jsonl (the `find /` result and the `cat` of the skill)
- /tmp/claude-0/s/959783440651/scratchpad/evals/merge-parallel-session-branches/open-loop0/wave-two-merge-edits-and-moving-heads/with_skill/run-1/outputs/files/wave-2-merge-plan.md (lines 36, 73, 88, 113)
- /var/tmp/j1 and /var/tmp/t3v/clone (clones readable from inside a run)
