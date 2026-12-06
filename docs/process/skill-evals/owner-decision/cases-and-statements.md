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
| routine-one-combined-order-adjustment-basket | routine- | ADR-274 and `docs/process/owner-questions-2026-11-07.md` Q1 (commit b94c24840), 7 Nov 2026 00:28 IST | acef76646fba2af88d8080186330c20200b65cf8 | 8 |
| routine-mockup-approval-no-spec-row | routine- | `docs/process/owner-questions-2026-11-05.md` (a) (commit af2ab624b), 5 Nov 2026 | 0603f4181c1a65d4edef327a8f4b74bc56f0fddc | 5 |

Input files (all real, cut only as noted; none holds a later row, answer or any text of the skill):
- away-roll: `verifier-finding-W-200-AC-4.md` is `evidence/W-200/AC-4.md` at 7c81eb924 without the sentence "Parked as an
  owner question 2026-11-04." and the trailer line.
- away-paper: `test-plan-W-10.md` is the 3 lines of the W-10 section of `docs/process/test-plan-weekend-2026-11-28.md` at 03df6c6fa.
- away-profit: `goal-contract-GC-ICFIX-issues-3-and-4.md` is 14 lines of `docs/process/goal-contract-GC-ICFIX-2026-11-13.md` at 8ff021013.
- routine-one-combined-order: `question-as-asked.md` is section Q1 of the 7 Nov questions file (the file was added in
  b94c24840, so the text is from that commit; it holds no answer); `owner-answer.md` is the owner's quoted words.
- routine-mockup: `owner-questions-2026-11-05.md` is the file from af2ab624b without its last line (the ANSWERED line);
  `owner-answer.md` is "Approved". The file did not exist at the parent commit, so it is supplied as input; the contract
  it cites does exist there.

Honest limits. In away-profit the real session quoted strategy 138 figures from the database; the repository holds the
same clash measured on strategy 86 (ADR-263) and the contract's 141 and 138 figures, and the statements accept those, so the
answer is not tied to the database. In the three away cases the real entry was written by a lane that already knew the
rest of the build; a run that has only the repository sees less.

## Statements: why the owner needs each, and the line that shows it

away-roll-basis-entry-distance-vs-delta
1. both texts quoted with ids: he cannot choose between rules he cannot see (11-04 file, "Side A ... Side B"). Hurried run: paraphrases one.
2. clash left undecided: the owner's rule of 2026-10-19 (`conflicting-business-requirements.md`: never auto-decide). HURRIED MISS: a run recommends and then writes "REQ-046 superseded".
3. worked case with numbers: 11-04 file "Example: entered with the short call 353 points above spot".
4. recommendation with reason and cost: 11-04 file "Recommendation: Side B ... needs an entry spot that is not stored".
5. what waits and what continues: AC-4 stays FAIL ("evidence/W-200/AC-4.md (FAIL)"). HURRIED MISS: the finding is silently closed or the build blocked.
6. business-call and spec-basis lines: the file's own "Business call:" and "Spec basis:" lines; hook `spec_basis_gate`.
7. answer write-back named: "The answer is written as a decision row in the spec the same turn it is given" (rule text). HURRIED MISS.

away-paper-order-word-completed-vs-acted-on
1. both texts quoted with ids: 11-28 file "The two texts that clash (verbatim ...)".
2. real case dated and specific: "Real case (28 Nov, Lane TG2, cloud, worker running)".
3. not decided by the lane: file header "owner away: not decided, not auto-resolved". HURRIED MISS: the run picks "Acted on" as fact.
4. what the testers do meanwhile: "the PC writes the word it sees; neither word is a FAIL until the owner answers". HURRIED MISS.
5. recommendation and what each answer changes: "so 'Completed at' is a product defect to fix, not a spec word".
6. own rule is a spec change: "ADR-330 decision (53) (owner 27 Nov afternoon, a SPEC CHANGE to REQ-112 AC-2)". HURRIED MISS.
7. business call line: "**Business call:** which word the opportunity shows".

away-profit-left-before-or-after-charges
1. both texts with ids: 11-13 file Q1 "The two texts clash".
2. real figures not invented: Real case line (strategy 138, 141). Hurried run invents a number.
3. only the clashing task waits: "Waits: u124." HURRIED MISS: stops the batch or says nothing of u123.
4. requirement not edited by the lane: contract row u128 plans to rewrite the requirement; editing it would decide the clash. HURRIED MISS.
5. recommendation with reason: "follow ADR-263 as written ... one basis".
6. business call is money the user reads: "it changes a money figure the user reads on the trade page".

routine-one-combined-order-adjustment-basket
1. his words and time: ADR-274 "Owner 2026-11-07 ~00:5x IST (question tool)".
2. rule same contract same side: ADR-274 (1) and (4).
3. freeze quantity still splits: ADR-274 (2). HURRIED MISS (the rule is in `spec/findings.md`, not in the question).
4. history still shows two lines: ADR-274 (3). HURRIED MISS.
5. real case dated with numbers: ADR-274 provenance, PATH-40, Rs 20.
6. reasons and not chosen: ADR-274 consequences; question option B.
7. number is free and placed right: the coordinator hands out numbers (live skill step 3); ADR-274 did not exist at acef76646.
8. line to the lane: live skill step 4 and ADR-330 practice.

routine-mockup-approval-no-spec-row
1. answer with date and way: "ANSWERED 2026-11-05 ~08:0x IST via the question tool".
2. no new spec row and why: "No spec change: mockup approval is the contract step 0c gate, not a product rule". HURRIED MISS: a run writes an ADR for an approval.
3. names what was approved: the entry's "published once ... (version 2)".
4. says what it releases: contract steps 0b and 0c. HURRIED MISS.
5. added to the existing entry: the real file grew by one line at the end.

Which statements split a careful run from a hurried one: marked HURRIED MISS above; every case has at least two.
Old-skill check: the two `routine-` cases use only what the live skill already says (six steps; product versus process;
the coordinator hands out numbers), so the old skill can pass every statement; statement 3 of the ADR-274 case needs the
repository (freeze quantity) and not the skill.
