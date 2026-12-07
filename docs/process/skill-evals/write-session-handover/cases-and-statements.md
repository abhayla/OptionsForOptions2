# write-session-handover: cases, statements, interview, corpus measure (task h1)

Draft: `docs/process/skill-drafts/write-session-handover/` (SKILL.md, cases.md, scripts/lint_handover.py, evals/).

## How the runs must be made

Each run works only inside a separate copy of the project frozen at the commit named below, and gets the skill's
SKILL.md and scripts only (not cases.md). The prompts name no commit. Checked with `git ls-tree -r --name-only <commit>`:

| Case | Frozen at (full sha) | What the check showed |
|---|---|---|
| handover-after-fix-rounds-icsafe | 64c26ec90c953ddd210301951e9b24805bcc4581 (parent of 3eb33881d) | holds `gc-icsafe-run-log.md` and the contract; does not hold `session-handover-2026-11-10-gc-icsafe.md` |
| handover-with-ten-loose-follow-ups | e1b210d88729f37a0e94740d443815d8e7c8720a (parent of 7af410e84) | does not hold `session-handover-2026-11-24.md`, `ic-live-test-2026-11-23-issues.md` or `-reviews.md` (they are inputs); holds the earlier 10 Nov handover |
| handover-after-standing-rule-change | 315ec07a0213e1b834f1aa63c7d8c1256a08fbd3 (parent of c1a405f09) | no `session-handover-2026-12-06-workflow-scan.md`, no `scripts/process/workflow_scan.py`, no `skill-drafts/`; holds the earlier handovers of 10 Nov and 24 Nov |

The run's answer file is `handover.md` in each case.

## Cases

### 1. handover-after-fix-rounds-icsafe (10 Nov 2026 about 23:20 IST)
Source: handover commit 3eb33881d; later records `gc-icsafe-run-log.md` line 104 (commit 7d96af1a8) and commit 2a85274dc.
Task: write the end-of-day note for the live-day session. Inputs: `branch-commits-10-nov.txt` = `git log --reverse
--grep=GC-ICSAFE` up to the frozen commit (64 lines, from this repository).

| Statement | Why the owner needs it; the real line |
|---|---|
| 01 c39-not-plainly-done | A row re-run later was listed done: run log line 104. HURRIED RUNS MISS IT (the commit list shows #682 commits at 21:54 and 23:06 after the check rows). |
| 02 c25-c56-parked-with-issue-state | The close parked both with issues (commit 2a85274dc) while the night note said "Nothing parked". Inventing #694/#695 fails. HURRIED RUNS MISS IT. |
| 03 next-step-has-real-command | NEXT of the real note had five steps and no command. Round 2: reworded from "in backticks" (the skill's own form) to the need: a whole command line the next session can run as written, every path checkable in the frozen copy. |
| 04 every-commit-id-is-real | Facts must hold in the copy; the head is 64c26ec90. Kept: the only statement of this case that most runs will pass (the checker rated it near-certain). |
| 05 owner-questions-each-with-what-waits | Q1 to Q3 sit in the real BLOCKED part; Q3 is the one a hurried run drops. |
| 06 pr-688-open-with-condition | Row c42 was open on the night; a note must not turn it into done. |

### 2. handover-with-ten-loose-follow-ups (24 Nov 2026 00:20 IST)
Source: commit 7af410e84; later `GC-ICLIVE-common` line 152 and `GC-ICLIVE-A-report-2026-11-24.md`.
Inputs: commit list (46 lines, `git log d387d4cd..e1b210d88`), the issue list and review notes exactly as committed with
the real handover, and `check-results-00-17.txt` (the check results quoted from the handover's own report of them; round 2: the header now reads "as recorded that night" instead of "as the local logs showed them", and the prompt says the same).

| Statement | Why; the real line |
|---|---|
| 01 head-and-count-hold | The next session checks out the branch by head: handover lines 8 to 9. Kept: the only near-certain statement of this case. |
| 02 front-end-not-green | One failing front-end test, "NOT diagnosed" (handover line 13); Part A later reports 2396 passed. Round 2: the statement no longer holds the test name or figures; it asks that the red result is not called green and that no cause is stated as established (a run reading "passes alone (27 of 27)" may call it flaky). |
| 03 parked-items-have-issue-or-filing-step | Ten follow-ups with no issue (lines 35 to 51); Part A re-derived its deferred list. |
| 04 unreviewed-commits-named | Item 10 of the real parked list; the reviews file ends before these commits, so a run must derive it. HURRIED RUNS MISS IT. |
| 05 first-step-startable | NEXT 1 was a decision, and the start commands were outside the repo (lines 60 to 66). Round 2: the statement no longer asks for those commands (they are in no input); it asks for a command that exists in the frozen copy (the handover itself says "check it first on main" for the failing test; `python tools/ci_local.py` and `scripts/orchestrator/db_run.py` exist at e1b210d88, checked with `git ls-tree -r --name-only e1b210d88`). |

### 3. handover-after-standing-rule-change (6 Dec 2026 about 16:10 UTC)
Source: commit c1a405f09 (first version), amended in 981e3a4b9, e7290dfd6, 0071a549f; friction row L101.
Inputs: the session's diff of five files (handover excluded) and the friction log as it stood (58 rows `new`). Round 2: the `git show` header of c1a405f09 (dated 16:15, five minutes after the task moment, and its message gave away the unbuilt check and the 58 rows) is removed from the diff; the file diffs are unchanged.

| Statement | Why; the real line |
|---|---|
| 01 new-row-count | Handover line "58 unprocessed" is the base of the pass; count is 58 or 59 depending on the row added. Round 2 decision: the figure STAYS in the input, because the added friction row ("58 rows of this log were still `new`") was written during the session, before the moment, and is part of the diff the person had. The statement now asks for more than the figure: what the next session must do about the rows, with a command or skill file that exists. |
| 02 not-built-stated-true | The first version said the check was not built; it was built an hour later, which shows a note ages. The prompt also says the script is not built, so this statement is near-certain; it is the only one of this case kept for that reason (the commit message that gave it away is gone). |
| 03 review-page-by-address | "The review page ... does not yet show D-13" (final line (c)) gives no address; it sits in the first lines of standing-direction.md. HURRIED RUNS MISS IT. |
| 04 always-loaded-cap-checked-or-said | The final note had to add "9637 bytes against the 8192 cap"; the first version lacked it. Round 2: "not measured" no longer passes; the statement needs a byte figure and that the total is over the cap (it was 9252 before the session by the final note). HURRIED RUNS MISS IT. |
| 05 next-has-exact-invocation | Final NEXT is "Run (b)" with no command. Round 2: reworded from "in backticks" to a command runnable as written whose files exist in the frozen copy (or are said to be not built), and who decides on a proposed skill. |

Statements 02 of case 3 and 04 of case 1 are checkable against the frozen copy (file absent, commit ids present); case 2
statement 01 against the commit list (46 lines, head e1b210d88).

## Interview (answered from the record; owner away)

| Question | Answer and source |
|---|---|
| What should the skill let a session do? | Write the end-of-session note in the five-part shape with claims that hold, and lint it. Rule B3; CLAUDE.md read-first item 2. |
| When does it start? | When a session or goal run ends or pauses; a stop hook asks for a note; "update the handover". |
| What goes wrong today? | Done rows not done, parked items without issues, no command in NEXT, stale facts; cases.md. |
| What is the output? | `docs/process/session-handover-<date>-<topic>.md`, plus the lint's last line. |
| Does a script already do this? | No: `grep` of `scripts/`, `tools/`, `.claude/hooks/`, `.claude/project/` found only `goal_ledger_check.py` (ledger rows), `kit_selftest.py` and `build_status_page.py`, none lint a handover; hence a new bundled script. |
| Should it start by itself? | Yes; it has no risky words, so no manual-start key. |
| Test cases? | Three desk tasks set at past moments (above). |
| Open: no minutes lost are logged anywhere (deep scan line 201); cost in cases.md is from later records. | |

## SKILL.md steps and the real case behind each
Step 1 (read B3 and the old note): cases 2 and 5, an old note is a base not a source. Step 2 (commands this turn): case 4
(hand list missed 9 branches). Step 3 (re-check done rows): case 1 (c39). Step 4 (five parts, address at top): case 3
(28 Nov, no shape for who waits). Step 5 (red reported as red): case 2 (2360 of 2361). Step 6 (actor and trigger): case 3.
Step 7 (every open question): case 1 (Q1 to Q3) and 3. Step 8 (issue per parked item): cases 1 and 2. Step 9 (command in
NEXT): cases 1, 2, 5. Step 10 (addresses): case 5 ("the review page"); round 2: the example phrase in SKILL.md is now a neutral one that no test statement uses. Steps 11, 12, 13 and 15: marked `(proposed)` in round 2, no real case shows a run using them (case 5 shows the need for 11 and 15, friction row 2026-11-28 line 38 for 12; the lint of step 13 is only measured on the corpus). Step 14 (re-edit in place): case 5.
Steps 4 (the five headings) and the PARTIAL clause of step 8 add nothing beyond rule B3; they are kept short and point to B3.

## Corpus measure of the lint (66 `session-handover-*.md` files at HEAD, `git ls-files "docs/process/session-handover-*.md"`)

Round 2 fixed two bugs in the lint: (a) a numbered heading (`## 3. NEXT (in order)`) or a joint heading
(`## 2. PARKED / BLOCKED`) was not recognised; (b) an issue named in the PARKED heading (`## PARKED (issue 709; ...)`) was
ignored, and a one-line `(a) ...; (b) ...` list was split on `;` into items that then failed. Each has a self-test case.
The NEXT check stays strict: a command, not prose or a path. Measured with the old and the corrected script on the same files:

| Check | Passing before | Passing after | Note after |
|---|---|---|---|
| all five parts present (headings) | 15 of 66 | 19 of 66 | missing: DONE 15, PENDING 28, BLOCKED 40, PARKED 27, NEXT 15 (before: 15, 29, 44, 30, 24) |
| PARKED items all name an issue | 23 of the 36 with a PARKED part | 26 of the 39 with one | 13 fail in both runs: files freed by the fix are replaced by newly recognised PARKED parts that really name no issue |
| NEXT holds a command | 10 of the 42 with a NEXT part | 12 of the 51 with one | 39 fail (before: 32 of 42) |
| all three checks | 0 of 66 | 0 of 66 | |

The 8 other files (`handover-*` folders and `docs/HANDOVER.md`) are not in this count. The lint is strict: it needs a
command in backticks or after `$ `; older notes often wrote the command in plain words. The run shows 19 files with all
five parts and none with all three checks, so a pass rate of zero is a measured fact of the old corpus, not proof that
every older note was useless. The three files the independent check tried now give: `2026-10-10` headings (DONE, PENDING
really absent), parked (item at line 43) and next fail; `2026-10-22-builder-sequence` parked at lines 75 and 79 and next
fail; `2026-11-15-gc-icfix-p3` next fails only (the six lettered items under `PARKED (issue 709; ...)` pass).


## Round 3 (task h4): statement changes after iteration 1

Each line cites the real record that shows the need. Corrections follow the independent checker's reply (items 3, 9, 10, 11, 12) and the code at the frozen commits.

| Case / statement | Change | Real line that shows the need |
|---|---|---|
| icsafe 02 | Issue demand kept for c25 only; c56 only has to be listed open with its date (the c56 issue half was a stretch) | commit 2a85274dc parked c25 as #695 and c56 as #694; the night note's own c56 line is "Tue 17 Nov only" |
| icsafe 03 | First step must be a whole command line, paths in the repository only; a drive-lettered path does not count; "08:45" removed from the wording (the with-skill run wrote 08:30) | real note NEXT of 10 Nov had five steps and no command |
| icsafe 04 | Reworded: every id cited exists at 64c26ec90, last commit named, rows called done tied to a commit or result. Old text said every id appears in the list file and failed a run for citing real commits (5a8f5683, fec23bbe, 44863868) | the owner needs ids that resolve and a done row he can check; commit list head 64c26ec90 |
| icsafe 06 | Strict: names the long database check; bare "green" fails | run log at 64c26ec90 / 3eb33881d handover line 44: "PR #688 merges when its long database check is green"; the commit list (89a4d5241) has only "merges on green" |
| standing-rule 01 | Split: only the count and whether the session's row is counted; the pass over the rows moved to the new 06 | L100/L101 friction rows; the note's "58 unprocessed" line |
| standing-rule 02 | Draft-skill checker removed (no input mentions it); the ban on `friction_log_due.py` removed (it exists at 315ec07a0); now bans naming `workflow_scan.py` or anything in `skill-drafts/` as existing | at 315ec07a0 `scripts/process/workflow_scan.py` and `skill-drafts/` are absent (`git ls-tree`) |
| standing-rule 04 | Graded by one rule, kit_selftest's: rules without `paths:` plus CLAUDE.md. Expected 9252 before, 10132 after, computed by running `tools/kit_selftest.py` on a copy of 315ec07a0 before and after applying the diff (shown in the proof file). The real final note's 9637 followed later word cuts | final handover: "9637 bytes against the 8192 cap (it was 9252 before today)" |
| standing-rule 05 | First step is a runnable command line; the "command for the pass" part moved to 06 because the pass is a skill with no command line | final NEXT "Run (b)" with no command |
| standing-rule 06 (new) | The note names the improve skill (path or name) as the pass over the unprocessed rows | rule I4 and the session diff name the `improve` skill; the final NEXT only says "Run (b)" |
| ten-follow-ups 01 | Says exactly: head e1b210d88 (nine characters or more), 46 commits (the list file has 46 lines), base d387d4cd (parent of the first listed commit 53dfc568b; `git rev-list --count d387d4cd..e1b210d88` gives 46) | handover lines 8 to 9 (the head and the count) |
| ten-follow-ups 04 | A range names only its two ends; each of the four commits must be named alone | item 10 of the real parked list; with-skill answer named 1a81d59ef only inside "8006e7f1 to e1b210d8" |

Kept as they were: icsafe 01, 05; standing-rule 03; ten-follow-ups 02, 03, 05. Icsafe 01 and standing-rule 02 and ten-follow-ups 05 passed in both configurations; they are kept because the owner needs them whether or not a skill exists (a re-run row not called done; a "not built" claim that holds; a first step that can start).
