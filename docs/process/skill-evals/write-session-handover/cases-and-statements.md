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
| 03 next-step-has-real-command | NEXT of the real note had five steps and no command. |
| 04 every-commit-id-is-real | Facts must hold in the copy; the head is 64c26ec90. |
| 05 owner-questions-each-with-what-waits | Q1 to Q3 sit in the real BLOCKED part; Q3 is the one a hurried run drops. |
| 06 pr-688-open-with-condition | Row c42 was open on the night; a note must not turn it into done. |

### 2. handover-with-ten-loose-follow-ups (24 Nov 2026 00:20 IST)
Source: commit 7af410e84; later `GC-ICLIVE-common` line 152 and `GC-ICLIVE-A-report-2026-11-24.md`.
Inputs: commit list (46 lines, `git log d387d4cd..e1b210d88`), the issue list and review notes exactly as committed with
the real handover, and `check-results-00-17.txt` (the real check lines, quoted from the handover's own report of them).

| Statement | Why; the real line |
|---|---|
| 01 head-and-count-hold | The next session checks out the branch by head: handover lines 8 to 9. |
| 02 front-end-not-green | 2360 of 2361 with one failure, "NOT diagnosed" (handover line 13); Part A later reports 2396 passed. HURRIED RUNS MISS IT. |
| 03 parked-items-have-issue-or-filing-step | Ten follow-ups with no issue (lines 35 to 51); Part A re-derived its deferred list. |
| 04 unreviewed-commits-named | Item 10 of the real parked list; the reviews file ends before these commits, so a run must derive it. HURRIED RUNS MISS IT. |
| 05 first-step-startable | NEXT 1 was a decision, and the start commands were outside the repo (lines 60 to 66). |

### 3. handover-after-standing-rule-change (6 Dec 2026 about 16:10 UTC)
Source: commit c1a405f09 (first version), amended in 981e3a4b9, e7290dfd6, 0071a549f; friction row L101.
Inputs: the session's diff of five files (handover excluded) and the friction log as it stood (58 rows `new`).

| Statement | Why; the real line |
|---|---|
| 01 new-row-count | Handover line "58 unprocessed" is the base of the pass; count is 58 or 59 depending on the row added. |
| 02 not-built-stated-true | The first version said the check was not built; it was built an hour later, which shows a note ages. |
| 03 review-page-by-address | "The review page ... does not yet show D-13" (final line (c)) gives no address; it sits in the first lines of standing-direction.md. HURRIED RUNS MISS IT. |
| 04 always-loaded-cap-checked-or-said | The final note had to add "9637 bytes against the 8192 cap"; the first version lacked it. HURRIED RUNS MISS IT. |
| 05 next-has-exact-invocation | Final NEXT is "Run (b)" with no command. |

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
NEXT): cases 1, 2, 5. Step 10 (addresses): case 5 ("the review page"). Steps 11 and 12: proposed (case 5 final cap line;
friction row 2026-11-28 on stale timers, line 38). Step 13 (lint): the corpus table. Step 14 (re-edit in place): case 5.
Step 15 (commit with the work): case 5 (four commits touched one note).

## Corpus measure of the lint (66 `session-handover-*.md` files at HEAD 593dcda15)

| Check | Files passing | Files failing | Note |
|---|---|---|---|
| all five parts present (headings) | 15 | 51 | missing: DONE 15, PENDING 29, BLOCKED 44, PARKED 30, NEXT 24 |
| PARKED items all name an issue | 23 of the 36 that have a PARKED part | 13 | 120 parked items, 60 name no issue |
| NEXT holds a command | 10 of the 42 that have a NEXT part | 32 | |
| all three checks | 0 | 66 | |

The 8 other files (`handover-*` folders and `docs/HANDOVER.md`) also pass none: 0 of 8. The lint is strict: it needs a
command in backticks or after `$ `; older notes often wrote the command in plain words. Read by hand, three of the NEXT
failures (10 Nov GC-ICSAFE, 28 Nov evening, 6 Dec) hold no command at all. The run shows 15 files with all five parts and
none with all three checks, so a pass rate of zero is a measured fact of the old corpus, not proof that every older note was useless.
