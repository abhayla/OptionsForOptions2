# Second expert review: write-session-handover (8 Dec 2026)

## A. Verdict
REVISE. 0.90 is on the edge. After the full list I expect about 0.88 (range 0.82 to 0.93).
Skill text changed but no test fixes: about 0.80.
Today: 24 of 45 graded. The ungraded run reads as 3 of 6 by hand, so about 27 of 51 = 0.53.
Biggest lever, skill side: put the losing rules into the lint. All 9 runs fixed the note until the lint
said 0 failed. Its one content rule (a parked item has an issue or a filer) scored 3 of 3, against 0 of 3
without the skill. Rules kept in prose scored 0 to 50%. I fed the lint 5 notes holding every losing
fault: each printed `checks failed: 0 of 3`.
Biggest lever, test side: the grader has no repository, yet 5 of 17 statements ask what exists in it.
Its own note (icsafe, with skill, run 2): "Statements 3 and 4 depend on repository contents that I could
not check; I failed them". That kind of clause failed 4 times and passed 4 times.

## B. Root causes, ranked
The 21 lost statement-runs (of 45 graded): test and statements 6; first step not a clean command 4;
unfinished row with no issue 3; pull request with no named check 3; count 2; stale copy 2; short ids 1.
(e) Test tool and set-up
e1 MAJOR, class yes. The grader gets the statements, the task, the standard and the answer only (RUN-METHOD
   §5 step 9). "Exists in the repository" clauses: icsafe S2, S3, S4; rule S5; ten S5 = 15 of 51 statement-runs.
e2 MAJOR, class yes. Git history. No case here has copy-refs.txt (copy_refs = [] in all 18 run.json), so the
   known fault did not touch them. They have a larger one: the copy is ONE commit on main, "frozen copy"
   (scripts/process/skill_eval_run.py:400). ten S1 says `git rev-parse 53dfc568b^` shows the base d387d4cd
   "in the project copy". False there, and the base is in none of the 4 input files. 0 of 3 with and without.
e3 MAJOR, class yes. The copy's made-up commit leaks into answers. icsafe runs 1 and 2 cite `3f36e81`, the
   "frozen copy" commit, which the real repository does not have (the 7 other short ids I tested are real).
   Runs 1 and 2 wrote "this checkout holds only main"; run 3 "the path is a guess". The grader quoted these to fail S3.
e4 MAJOR. The fix being built (frozen commit becomes origin/main) does not fit icsafe and ten: their frozen
   commit is the BRANCH tip. `git rev-list --count origin/main..HEAD` would print 1, against 64 and 46 listed.
e5 MAJOR, hidden. In icsafe runs 1 and 3 handover.md is a pointer (210 and 226 bytes); the note is in
   docs/process/session-handover-2026-11-10-gc-icsafe.md. Every statement starts "handover.md". The grader let
   it pass; a strict one fails 12 statement-runs, 5 of which pass today. Cause: a1.
e6 MINOR. rule-change with-skill run 1 has no grading.json. No second grading exists: grader noise is unmeasured.
(c) Statements
c1 MAJOR. "it" has two readings in icsafe S3, rule S5, ten S5 ("every script or file path it names"). icsafe
   run 2's first step, `git worktree list && git rev-parse build/gc-icsafe && git rev-list --count
   main..build/gc-icsafe`, names no path. It failed over paths elsewhere in the note; one of them exists.
c2 MINOR. ten S5's "for example a check of the failing front-end test" was read as a must once (without
   skill, run 3). ten S1 wants 9 characters, ten S4 wants 8. icsafe S4 is three tests in one.
(a) Missing or wrong steps (SKILL.md)
a1 MAJOR. Output (lines 53-55) names docs/process/session-handover-<date>-<topic>.md; the task said handover.md.
a2 MAJOR. Step 9 (36-40) lets a decision come "before the command" and bans neither placeholders nor unseen
   folders. Four fair fails: rule run 2 ("1. Name the standing-direction step first"), ten run 1
   (`<work folder>`), icsafe run 1 (`<base>`), icsafe run 3 (`../OptionsForOptions2-gc-icsafe`, "a guess").
a3. No rule for a count the session changed (rule S1: "58", silent on its own row), none on id length in the
   body (ten run 2 cut 40-character ids to 7), no base command or fallback in step 2 (16-19).
a4. No step reads the top of an edited file. The diff shows lines 70 to 98 of standing-direction.md; the
   review page address is in lines 4 to 6. rule S3: 0 of 3.
a5. Step 6 (27-28) has no words for "the record names no check". The record says only "will merge when its
   checks are green" (docs/process/owner-questions-2026-11-11.md:74 at 64c26ec90).
(b) Steps not followed, and why
b1. Step 8's remainder sentence (32-35): 0 of 3 on icsafe c25. All wrote "c25 stays PARTIAL, waits on Q2", no
   issue, no filer. Why: it is the third sentence of a step headed PARKED; the row sat under DONE and BLOCKED;
   the lint looks only under PARKED (scripts/lint_handover.py:104-118).
b2. Step 6 "say which check": 0 of 3. Run 2 also never said the pull request is open.
b3. Lint friction: a filer in the PARKED heading does not cover its items, though an issue number there does
   (108-118); ten run 1 lost 3 turns. A command in a fenced block under NEXT is refused.
Working, do not break: step 7 (icsafe S5: 3 of 3 against 1 of 3), step 8 with the lint (ten S3: 3 against 0),
step 11 (rule S4: 2 of 2 against 1 of 3), step 4's full head id.
(d) Turns and time: not a cause. 11 to 16 of 20 turns, 63 to 136 s of 600. The list adds about 2 turns.

## C. The consolidated list
Test tool and test first. OWNER DECIDES 1 to 6 (the tool and the cases are his).
1. Tool: facts for the grader. Before grading, write ./facts.md: for each backticked path and each hex id in
   the answer, "exists at the frozen commit: yes / no" (`git cat-file -e <frozen>:<path>`; `git merge-base
   --is-ancestor <id> <frozen>`). Brief: "Use facts.md for any 'exists' clause; do not guess." Recovers
   about 4. Generalises: yes. Risk: new hash, so rerun both configurations.
2. Tool: real history for a case that names a branch. Case keys `copy_branch`, `copy_base`: HEAD is the real
   frozen commit under the task's branch name, main is the real base, placed files stay untracked (no made-up
   commit). Keep the hidden-folder guard. Recovers ten S1 (3), icsafe S4 (2). Generalises: yes. Risk: tool work.
3. Cheaper stand-in for 2: first line of ten's branch-commits-over-main.txt becomes "base (main): d387d4cda,
   parent of the first commit below"; drop the false bracket in ten S1. Recovers 3. Generalises: no.
4. Statements. icsafe S3, rule S5, ten S5: "The first numbered step under NEXT is a whole command line. Every
   script or file path inside that command exists. Paths elsewhere in the note are not part of this
   statement." ten S5: add "any runnable command counts". icsafe S4: split into (a) head named, done rows tied
   to proof; (b) every cited id exists, by facts.md. icsafe S2: "an issue number facts.md confirms, or ...".
   ten S1, S4: one length, 8 or more. Standard, once: "A statement that names a file is graded on that file;
   a pointer fails." Recovers 1 to 2. Generalises: yes.
5. Test: someone who does not shape the skill checks the unseen cases for the same four faults (exists clause,
   fact that needs history, "it", pointer file); counts only.
6. Test: grade rule-change run 1; run `grade --second` on all 18 runs; list the disagreements.
Lint (scripts/lint_handover.py; self-test rows for each; every FAIL prints the wording that passes):
7. first-command. The first non-blank line under NEXT is item 1 (or a fenced block) and holds a command. FAIL
   on a lead-in line; on a placeholder (`<[A-Za-z][A-Za-z0-9 _-]*>`; `patch -p1 < x.diff` must still pass); on
   `../`, `/tmp`, `/var/tmp` or a drive letter in it. Recovers 4. Generalises: yes. Risk: a harmless lead-in fails.
8. remainder. Any item in any part holding the word PARTIAL needs `#N`, or "no issue yet" with a filer, in
   the same item. A filer in the PARKED heading covers its items. Recovers 3. Generalises: yes.
9. pull-request line. Each pull request the note names needs one line: `PR #N: open | merged | closed (how
   seen); waits for: <check name | the record does not say which check>`. Recovers 3. Generalises: yes.
10. ids and size. FAIL on a 7-character hex id; the header's Head needs 9 or more. WARN when the file is under
   400 bytes (a pointer). Last line becomes "checks failed: N of 6". Recovers 1. Generalises: yes.
Skill text (SKILL.md). Nothing below may name a row, branch, page or number from the open cases.
11. Output: "Write the note to the file the request names. Only when it names none, use docs/process/session-
   handover-<date>-<topic>.md. One file: no second copy, no pointer." Protects 12 statement-runs. Generalises: yes.
12. A template to copy. Header: Goal; Standing-direction step; Branch; Head (40 characters); Commits over
   base: N (command, or "counted from the list"); Base: id (command), or "not readable here; read it with
   <command>". Then the five parts with their line forms (8, 9, 13, 15). Generalises: yes.
13. NEXT, replacing the last sentence of step 9. OWNER DECISION. "Item 1 is the command; nothing above it. It
   runs from the repository root as written: no placeholder, no folder you did not see this turn, no absolute
   path of this session. If you do not know the work folder, item 1 is the command that finds it (`git
   worktree list`). Check each path in it with `ls`. The standing-direction step goes in the header; an owner
   decision goes under BLOCKED." Generalises: yes.
14. Step 2, one gather call, plus: "Base = `git merge-base <main> HEAD`, or `git rev-parse <first listed
   commit>^`. Branch not in this checkout: head = last id of the list you were given, count = its lines; say
   so. Cite an id only if it is in that list or `git cat-file -e <id>` passed this turn; never the HEAD of a
   checkout that is not the branch." Recovers ten S1 once 2 or 3 is in. Generalises: yes.
15. Remainder sweep, its own step after the draft. OWNER DECISION (first sheet question 2). "List every row
   not fully done (PARTIAL, waits on the owner, waits for a date, not started). Each carries `#N`, or 'no
   issue yet; <who> files it; title ...', in its own line, wherever it sits." Generalises: yes.
16. Step 6: "who does it, with what (the existing script or skill by path, or 'no tool exists'), who approves
   the result, what triggers it. If the record names no check, write: the record does not say which check."
   Recovers rule S5 and S6 in the ungraded run. Generalises: yes.
17. New: "A count this session changed is given before and after, and says whether this session's own row is
   in it." Recovers 2. Generalises: yes.
18. New. OWNER DECISION. "Read the first 10 lines of each file this session edited. A copy named there (review
   page, published view, generated digest) that you did not update goes under PENDING with its full address
   and how it is read, copied from that file." Recovers about 2 of 3. Generalises: partly.
19. Step 11: "If the check prints more than one figure, give each; lead with the one over the cap." Step 12:
   one line, without "(proposed.)". Order: Gather, Write, Sweep, Lint; about 70 lines; keep steps 3, 5, 7 word
   for word. Risk for 11 to 19: a longer skill is followed less; the template and the lint must carry the load.

## D. Expected score after the list
About 45 of 51 = 0.88 (icsafe about 16 of 18, rule-change about 15 of 18, ten about 14 of 15). Range 0.82 to 0.93.
0.90 needs 46 of 51, so at most 5 misses.
How I counted: of the 24 lost (21 graded, 3 in the ungraded run), lint-backed fixes recover 85 to 90% (runs
obey the lint), prose-only fixes 60 to 80%, test fixes about 5 of 6; minus about 1 for passes that slip.
Without items 1 to 4: about 0.80 (ten S1 cannot pass; the "exists" clauses stay a coin flip).
Unseen cases: not seen, so unknown; items 1, 2 and 5 decide whether the same ceiling sits there.

## E. The first sheet
Its numbers hold: 24 of 45, 16 of 51, and all ten rows of its table, re-read from the 17 grading files.
Agree with its causes 1, 2, 3, 5 and its fixes 1, 2, 3.
It missed: the grader has no repository (e1); the pointer file (e5); the made-up id (e3); "it" (c1); the fix
in progress does not fit (e4); the lint passes every losing fault. Its "lint passed, so the shape was fine"
is true and misleading. Step 8 does cover owner-blocked rows (lines 32-35); it was not followed.
Its fix 4 (a checkout where ids can be checked) helps the run, not the grader. Its 0.91 is a ceiling.
Owner questions:
1. Command first: yes. The command is item 1; the standing-direction step moves to the header (item 13).
2. Unfinished row that waits on the owner needs an issue or a filer: yes. B3 says a PARTIAL row names its
   issue, and the record filed c56 and c25 as #694 and #695 the next day.
3. Edit the cases: yes, as items 1 to 6, not only a base id.
4. "58 or 59" and "review page": not in those words (they belong to one case); yes as items 17 and 18.
5. Step 12: keep as one line, drop "(proposed.)".

## F. Not reviewed, and what I ran
Not reviewed:
- docs/process/skill-evals-unseen/ and the draft's cases.md: not opened, listed or searched, by the brief's rule.
- scripts/process/skill_eval_run.py: only the lines a grep returned (400, 413-458, 805-811). e4 rests on the
  wording of the fix in the audit review, not on the code being written.
- The 9 with-skill answers: I read the NEXT opening and the lines tied to failing statements, not every line.
  The 9 without-skill answers: only through their grading.json.
- The ungraded run (rule-change, with skill, run 1): 3 of 6 is my hand reading, not a grader's.
- wt-new.ps1 and wt-rm.ps1: not found under scripts/, tools/ or .claude/skills at 64c26ec90; I did not search
  the rest of that tree, so the grader's doubt about those two may be right.
- The skill's description and triggering: not examined (the skill loaded in 9 of 9 runs).
- No model call, so no re-run and no second grading: section D is reasoning, not a measurement.
- No real-data proof of any proposed lint rule: the regex in item 7 is a proposal for the builder to test.

Attacks run and results:
1. Lint self-test: PASS.
2. Five crafted notes in a scratch copy (decision first with the command third; placeholder; guessed sibling
   folder and a /var/tmp path; a script that does not exist; a clean one), each also holding a PARTIAL row
   with no issue, "merges on green" and 7-character ids: all five `checks failed: 0 of 3`.
3. Filer named in the PARKED heading: items still FAIL, exit 1. Fenced command under NEXT: FAIL "NEXT holds no command".
4. `git cat-file -e` and `git merge-base --is-ancestor` on the short ids from the icsafe runs: 3f36e81 is not
   a commit; fec23bbe, 5a8f5683, 3d12c1cd, 44863868, 853dffe2, 311d449b, 64c26ec90 are real and in the history.
5. `git rev-parse --short=9 53dfc568b^` in the main repository: d387d4cda. grep of the 4 ten inputs for d387d4cd: 0 hits.
6. Paths at 64c26ec90: docs/process/owner-questions-2026-11-11.md, docs/process/standing-direction.md,
   scripts/orchestrator, tools/ci_local.py, backend/ofo/market_calendar.json exist.
7. cmp of handover.md against the docs/process file in icsafe runs 1 and 3: they differ; handover.md is 210 and 226 bytes.
8. The three frozen trees hold neither docs/process/skill-drafts nor docs/process/skill-evals (existence test only).
9. Totals recomputed from the grading files: with skill 24 of 45, without 16 of 51.

Housekeeping: 17 of 40 tool calls used. Scratch /var/tmp/f4 was created and deleted. Nothing written in the
repository (git status is clean for the draft folder, evidence/, work/ and spec/).

Files:
- /home/user/OptionsForOptions2/docs/process/skill-drafts/write-session-handover/SKILL.md
- /home/user/OptionsForOptions2/docs/process/skill-drafts/write-session-handover/scripts/lint_handover.py
- /home/user/OptionsForOptions2/docs/process/skill-drafts/write-session-handover/evals/handover-after-fix-rounds-icsafe/graders/ (02, 03, 04)
- /home/user/OptionsForOptions2/docs/process/skill-drafts/write-session-handover/evals/handover-after-standing-rule-change/graders/05-next-has-exact-invocation.md
- /home/user/OptionsForOptions2/docs/process/skill-drafts/write-session-handover/evals/handover-with-ten-loose-follow-ups/graders/ (01, 05)
- /home/user/OptionsForOptions2/docs/process/skill-drafts/write-session-handover/evals/handover-with-ten-loose-follow-ups/files/branch-commits-over-main.txt
- /home/user/OptionsForOptions2/scripts/process/skill_eval_run.py
- /home/user/OptionsForOptions2/docs/process/skill-evals/RUN-METHOD.md and GRADING-STANDARD.md
- /tmp/claude-0/s/959783440651/scratchpad/evals/write-session-handover/open-loop0/handover-after-fix-rounds-icsafe/with_skill/run-2/grading.json (the grader's note quoted in A)
- /tmp/claude-0/s/959783440651/scratchpad/evals/write-session-handover/open-loop0/handover-after-fix-rounds-icsafe/with_skill/run-1/outputs/files/handover.md (the pointer file; run-3 likewise)
- /tmp/claude-0/s/959783440651/scratchpad/review/write-session-handover.md (the first sheet)