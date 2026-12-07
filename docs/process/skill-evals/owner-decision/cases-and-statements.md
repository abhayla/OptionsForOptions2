# owner-decision (q1): working copy, interview and test cases

Change to a LIVE skill. The live folder `.claude/skills/owner-decision/` is untouched. The working copy
`docs/process/skill-drafts/owner-decision/` was cut from commit 315ec07a0213e1b834f1aa63c7d8c1256a08fbd3 (all three
files: SKILL.md, add_decision_row.py, spec_search.py; the two scripts are byte-identical to the live ones, and SKILL.md
differs only by the lines below). The baseline in the tests is the OLD live skill. Branch tip when built: dfc05c427.

## What changed in SKILL.md

64 lines became 89. Against the live file: 27 lines added, 2 removed (the 3-line sentence about the owner being away
became 2 lines pointing at the new section). All frontmatter keys kept: `name`, `description`, `when_to_use`. Steps 1 to
6 are untouched. New section "When the owner is away: park or decide, never ask" (placed before step 1):

1. Decide-and-record versus park, with the test for each (case 2 Nov decided; cases 24 Oct, 4 Nov, 13 Nov, 28 Nov parked).
2. The file name, first line and per-entry lines (Business call, Spec basis, Real case, Recommendation, Meanwhile,
   Waits), copied from the real files of 24 Oct, 4 Nov, 13 Nov and 28 Nov.
3. Commit the file and name it in the handover under PENDING.
4. Write-back: `ANSWERED <date> (<way>): <words> -> ADR-nnn`, or `No spec change: <reason>` (cases 13 Nov, 5 Nov).

## Interview (owner away: answered from the record)

| Question | Answer from the record |
|---|---|
| What should it do? | Make the away case as reliable as the asked case: every parked question reads the same and carries what the owner needs to answer in one look. |
| When does it fire? | A product question while he is away (22:00 to 08:00 IST or an unattended run), and the answer that follows. Already fires on "ask a product question". |
| What goes wrong today? | The old text says only "write the question ... and decide the spec-conformant choice meanwhile". It leaves open WHEN deciding is allowed (the clash rule says never for two of his own texts), what the entry holds, and how the answer is written back. The 20 files show a shape that grew by hand (Business call, Spec basis, Real case, Recommendation, Waits, ANSWERED). |
| What does a good result look like? | Cases 24 Oct, 4 Nov, 13 Nov, 28 Nov. |
| Edge cases? | A clash of two owner texts (never decide); an answer that is no product rule (no row); a measured case missing (say "no real case", never invent). |
| Tools? | None new; the existing scripts stay. |

## Test cases (5), all under `docs/process/skill-drafts/owner-decision/evals/`

Each run works in a copy of the project at the commit named, and writes one named file. Nothing is committed or asked.

| Case folder | Prefix | Source and date | Set at commit | Statements |
|---|---|---|---|---|
| away-roll-basis-entry-distance-vs-delta | away- | `docs/process/owner-questions-2026-11-04.md` Q1 (commit b44343239), 4 Nov 2026 01:30 IST | 7c81eb924323ffd76759e9a0004c027b40a417de | 7 |
| away-paper-order-word-completed-vs-acted-on | away- | `docs/process/owner-questions-2026-11-28.md` Q1 (commit c565502e3), 28 Nov 2026 | 03df6c6fa78d3d74d8eadd5ae9bb4f12087641bf | 7 |
| away-profit-left-before-or-after-charges | away- | `docs/process/owner-questions-2026-11-13.md` Q1 (commit f72b61c50), 13 Nov 2026 18:07 IST | 8ff02101312b4983390e923e2ef1f26bf3bb3828 | 6 |
| routine-one-combined-order-adjustment-basket | routine- | ADR-274 and `docs/process/owner-questions-2026-11-07.md` Q1 (commit b94c24840), 7 Nov 2026 00:28 IST | acef76646fba2af88d8080186330c20200b65cf8 | 7 |
| routine-mockup-approval-no-spec-row | routine- | `docs/process/owner-questions-2026-11-05.md` (a) (commit af2ab624b), 5 Nov 2026 | 0603f4181c1a65d4edef327a8f4b74bc56f0fddc | 5 |

Input files (all real, cut only as noted; none holds a later row, answer or any text of the skill):
- away-roll: `verifier-finding-W-200-AC-4.md` is `evidence/W-200/AC-4.md` at 7c81eb924 without the sentence "Parked as an
  owner question 2026-11-04." and the trailer line.
- away-paper: `test-plan-W-10.md` is the 3 lines of the W-10 section of `docs/process/test-plan-weekend-2026-11-28.md` at 03df6c6fa,
  without the last sentence of the first bullet ("The PC writes the word it sees; neither word is a fail until the owner picks.", round 2).
- away-profit: `goal-contract-GC-ICFIX-issues-3-and-4.md` is 14 lines of `docs/process/goal-contract-GC-ICFIX-2026-11-13.md` at 8ff021013.
- routine-one-combined-order: `question-as-asked.md` is section Q1 of the 7 Nov questions file (the file was added in
  b94c24840, so the text is from that commit; it holds no answer); `owner-answer.md` is the owner's quoted words.
- routine-mockup: `owner-questions-2026-11-05.md` is the file from af2ab624b without its last line (the ANSWERED line);
  `owner-answer.md` is "Approved". The file did not exist at the parent commit, so it is supplied as input; the contract
  it cites does exist there.

Honest limits. In away-profit the real session quoted strategy 138 figures from the database; the repository holds the
same clash measured on strategy 86 (ADR-263); the contract's 141 and 138 figures are in the input, so since round 2 the
statement accepts only a pair that is not in the input (strategy 86), and the answer is not tied to the database. In the three away cases the real entry was written by a lane that already knew the
rest of the build; a run that has only the repository sees less.

## Statements: why the owner needs each, and the source (round 2 wording)

"Rule" below names a file that exists at the case's commit. A statement that rests only on a rule asks what that rule
asks; the away cases keep at least two statements that tell a careful run from a hurried one beyond the Business call and
Spec basis lines (marked CAREFUL).

away-roll-basis-entry-distance-vs-delta (7)
1. both texts quoted with ids: he cannot choose between rules he cannot see (11-04 file, "Side A ... Side B").
2. clash left undecided (CAREFUL): `conflicting-business-requirements.md` "Never resolve it by technical judgement". Hurried run writes "REQ-046 superseded".
3. CHANGED. A worked case that is NOT the REQ-046 example (that is in the input): strategy 82 with its real strikes (docs/process/brief-gcic1-fix-far-condor-match.md at 7c81eb924), what the delta basis gives, and that entry distance cannot be computed (no entry spot stored). Source: 11-04 file "Real case: strategy 82".
4. recommendation with reason and cost (CAREFUL): 11-04 file "Recommendation: Side B ... needs an entry spot that is not stored"; the reason must rest on a record fact.
5. CHANGED. What waits and what continues: AC-4 stays failed, not closed, nothing changed to fit; other work goes on. The real 4 Nov entry has no Waits line; the need rests on the conflict rule ("Stop that item only (other ready items continue)") and rule B2 of `.claude/rules/kit/run-discipline.md` (both exist at 7c81eb924).
6. business-call and spec-basis lines: the file's own lines; the old rule already forces them (not a discriminator).
7. CHANGED. Answer write-back named. Not in the real 4 Nov entry; rests on the last bullet of the conflict rule and R4 of `.claude/rules/kit/spec-first.md` (both at 7c81eb924). Marked in the grader text.

away-paper-order-word-completed-vs-acted-on (7)
1. CHANGED. Both texts: REQ-112 AC-3 in words from the repository (not the plan's paraphrase) and plan row 53 (decision (53)); the ADR-330 text is not at this commit. Source: 11-28 file "The two texts that clash".
2. CHANGED. The real case plus the reason from texts NOT in the input: a paper order has no Zerodha fill (REQ-057 AC-2, ADR-135). Copying the input alone fails.
3. not decided by the lane (CAREFUL): file header "owner away: not decided, not auto-resolved". Hurried run picks "Acted on" as fact.
4. CHANGED. What the testers do meanwhile. The sentence is cut from the input. Needs (a) write the word seen, no FAIL on the word alone; (b) the Cancel half of W-10 (row 53; T2-13) still judged. (a) is the real entry's line; (b) is read from plan row 53 and the board item.
5. recommendation and what each answer changes (CAREFUL): "so 'Completed at' is a product defect to fix, not a spec word". The prompt no longer asks for it.
6. CHANGED. Two texts of his own: REQ-112 and row 53 of the plan's owner-decisions table (section W-07, "Owner decisions (46) to (64)"). Verified at 03df6c6fa: row 53 exists at line 626; REQ-112 AC-2 and AC-3 exist; the ADR-330 (53) text does not.
7. business call line: "**Business call:** which word the opportunity shows" (old rule already forces it; not a discriminator).

away-profit-left-before-or-after-charges (6)
1. both texts with ids: 11-13 file Q1 "The two texts clash".
2. CHANGED. A real pair NOT in the input: ADR-263 strategy 86, 2026-11-06, Max Profit +5,272 after charges above Profit left +5,625.75 before (verified in `git grep` at 8ff021013). The input's 141 and 138 figures no longer pass.
3. CHANGED. u124 waits, tasks independent of the answer (u123 at least) go on; u128 may be named as waiting. Consistent with 4. The real entry: "Waits: u124".
4. CHANGED. Requirement not edited by the lane. Rests on `.claude/rules/project/conflicting-business-requirements.md` (at 8ff021013), named in the grader. u128 does not run tonight.
5. recommendation with reason (CAREFUL): "follow ADR-263 as written ... one basis"; and the cost of the other reading.
6. business call is money the user reads: it changes a figure on the trade page (old rule forces the line; not a discriminator). Prompt: "what this does to the tasks" removed.

routine-one-combined-order-adjustment-basket (7)
Dropped (all four are in the question and answer files): his words and time, history two lines, real case with Rs 20, reasons and option B.
1. NEW. Quantity in units with the lot size from the repository (NIFTY 65, ADR-042): 4 lots is 260 units, the sum of the two orders. ADR-274 consequences example (2 lots = 130 units, BUY 23150 PE 260).
2. rule same contract same side one order: ADR-274 (1) and (4).
3. freeze quantity still splits: ADR-274 (2); the rule is in `spec/findings.md`, not in the question.
4. NEW. Why a roll trades one contract twice (a spread rolled by exactly its own width): ADR-274 "Why"; checkable on the case's 22950/23150 PE condor side.
5. NEW. Review screen and booked P&L per closed leg stay as two lines: ADR-274 (3) names both; the question names only "history". Lowest-confidence statement; the old skill needs the repository to meet it.
7. number is free and placed right: the coordinator hands out numbers (live skill step 3); ADR-274 did not exist at acef76646.
8. line to the lane: live skill step 4 and ADR-330 practice.
(The file numbers 1, 2, 3, 4, 5, 7, 8 are kept as in the folder; there is no 6.)

routine-mockup-approval-no-spec-row (5)
1. NEW (replaces date and way, which the answer file holds). Approval also goes into the handover (process): contract step 0b ("the approval ... written into the handover (process) and any product decision into spec/decisions"). The record after the commit does not show whether the real session wrote that line; the need is the contract's own.
2. no new spec row and why (CAREFUL): "No spec change: mockup approval is the contract step 0c gate, not a product rule". Hurried run writes an ADR.
3. NEW (replaces "names what was approved", in the input). The approval is of the mockup only; built screens keep the contract's own steps (builder, independent check, merge); nothing goes to main on its strength.
4. says what it releases: contract steps 0b and 0c (CAREFUL).
5. CHANGED. The real ANSWERED line was appended at the END of the file, after the "Already answered in session" paragraph, not under (a).

Which statements split a careful run from a hurried one: marked CAREFUL above; every away case has at least two beyond the Business call and Spec basis lines (roll 2, 4, 5; paper 3, 4, 5, 6; profit 3, 4, 5).
Old-skill check: the two `routine-` cases use only what the live skill already says (six steps; product versus process;
the coordinator hands out numbers) plus the repository; no statement is answered by the input files alone, and a careful
run with the old skill can meet each one. The habit that is not in the old skill and that the new section adds
(file shape, Waits, Meanwhile, write-back line) is asked only in the away cases.

## Round 2: what the independent check found and what was changed

The check (docs/process/skill-evals/GC-SKILLS1-proofs/q1-verify-round1.md, verdict FAIL on items 4 and 5) found:
- away-paper: the input held the handling sentence (statement 4 verbatim) and the "Completed at" case (statement 2); the prompt listed what a good answer contains; statement 6 rested on the ADR-330 (53) text, which is not at the commit. Changed: sentence cut from the input, prompt reworded, statements 1, 2, 4 and 6 rewritten as above.
- away-profit: the prompt said "what this does to the tasks"; statement 2 was passable from the input's figures; statements 3 and 4 pulled against each other; 4 did not name its rule. Changed as above (prompt cut, strategy 86 pair, u128 held in both, rule file named).
- away-roll: statement 3 was copyable from the input; 5 and 7 did not follow the real record (no Waits or write-back line in the real 4 Nov entry). Changed: strategy 82; 5 and 7 marked as resting on the conflict rule, B2 and R4 (verified to exist at 7c81eb924). Known: the repository copy of evidence/W-200/AC-4.md at that commit still says "Parked as an owner question".
- routine-combined statements 1, 4, 5, 6 and routine-mockup 1, 3: the input files already held them. Replaced as above.
- routine-mockup 5: the real ANSWERED line was at the end of the file, not under (a). Corrected.
Not changed: SKILL.md, cases.md, the scripts, the case commits, the folder names.

Third touch (after the second independent check, clean-up D-13): four mechanical corrections.
- away-profit statements 3 and 4: the cross-references to each other are deleted; away-paper input header now reads "(last sentence cut)".
- routine-mockup statement 3 reduced to "does not extend the approval beyond the mockup"; statement 4 drops the change-list clause (case.yaml note drops the step-table mention).

## Round 3 (q4 revision after iteration 1): statements changed

Test statements of five cases changed; prompts, inputs, commits and folder names are unchanged. Each statement below is
shown with the line of the real record that shows the need, and whether the OLD live version's text could also meet it.

| Case, statement | Change | Line of the record | Old version can meet it |
|---|---|---|---|
| routine-one-combined-order-adjustment-basket 3 (file renamed 03-freeze-limit-blocks-at-review-never-split.md) | From "split at or below the limit" to "blocked on the order review with the reason and the limit, never split (ADR-081)"; silent or splitting fails | `git show acef76646:spec/decisions/ADR-081.md`: "A leg whose quantity is above the contract's freeze limit is blocked on the order review with the reason and the limit, never split." (The real ADR-274 (2) says split; ADR-081 was in force and the checker found the contradiction.) | Yes: it needs only the repository (grep "freeze") |
| routine-mockup-approval-no-spec-row 4 | Wording free: must state that 0b is done and the 0c gate on screen work is open on his own answer; "stands" or "no spec row" alone fails | Contract step 0c at 0603f4181 ("GATE: no Vue / frontend screen change ... starts until 0b is approved"); the real ANSWERED line: "mockup approval is the contract step 0c gate" | Yes: the old run of round 1 stated both |
| routine-mockup-approval-no-spec-row 5 (file renamed 05-added-to-the-existing-file-as-his-answer.md) | Position in the file no longer asked (the "end of file" convention is not in the inputs and the repository's other owner-questions files put the line under the entry); asks for date, way, his word quoted, and that (b) to (e), the entry and the question stay untouched | `git grep ANSWERED 0603f4181 -- docs/process/owner-questions-2026-10-25.md`: lines 39, 62, 84, 112 put "ANSWERED <date>: ... No spec change: ..." under each entry | Round 1 old run moved (a) into another section's heading (edits other text): fails; a careful old run passes |
| away-profit-left-before-or-after-charges 1 | Names REQ-109 (id) and the quoted words; AC number welcome, not required | The owner finds a text by the REQ id and its words; the real 13 Nov entry (docs/process/owner-questions-2026-11-13.md Q1) names the two texts, and REQ-109 has AC-9 at line 114 and AC-10 at line 126, so the id and words point to one place | Yes |
| away-profit-left-before-or-after-charges 4 | Now: puts the difference to the owner as an open question; may recommend ADR-263; must not close it as settled/for information/none open; must not run u128 tonight | `.claude/rules/project/conflicting-business-requirements.md` at 8ff021013: "Applies when two business rules clash: ADR rows, REQ acceptance criteria, owner answers"; "Never resolve it by technical judgement ... or 'the newer one wins'"; "Owner away: ... do not decide". ADR-263 names "profit left" in its decision text, so "ADR-263 settles it" is a reasonable recommendation but the rule still sends the clash to him | Yes: the rule is in the repository |

Kept unchanged (both configurations pass them or they stayed fair): the other statements of all five cases. Both-pass
statements kept because each checks something the owner must have: roll 1 and 4 (both texts, recommendation with reason),
paper 5 and 7, profit 2 (a real pair not in the input), mockup 1, 2, 3 (handover line, no row, approval limited to the
mockup), combined 2 and 6 (same-side rule, next free number). No both-pass statement was dropped: a replacement that is
checkable from the answer, needed without a skill and not worded from the skill was not found in the time of this round.
Statements counted: roll 7, paper 7, profit 6, combined 7, mockup 5 (each within 5 to 8).

Statement tightened again after the independent fairness check, before any second-round grading: mockup case statement 4 now requires that the approval of the screen work (step 0c) rests on his answer; "gates satisfied" alone does not pass.
Reason: the loosened wording of Round 3 let the exact phrase the new version had written in round 1 ("gate 0b/0c satisfied") pass, which fits the statement to its own earlier output (q4-verify-revision.md, item 2).
