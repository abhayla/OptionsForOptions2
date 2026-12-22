# Review sheet: audit-unmerged-branches (draft skill)

Data used: loop 0 (open-loop0-v2). With skill: 8 runs graded (cleanup 3, missed-list 3, parked 2; one parked run not graded yet). Without skill: 9 runs graded (3 per case).

## 1. What the skill is for
It audits which remote branches still hold work that is not on main, and checks any hand-kept list of them.
It only reports and proposes. The owner decides what is removed or closed.

## 2. Its workflow, as the draft says
1. Start the answer with "report only; the owner decides what is removed or closed".
2. Run `git fetch origin` and note the short sha of origin/main (the script never fetches). Fetch archive tags too.
3. Run the audit script on the checkout and the list/record. It prints one line per branch not merged into main: a class, the commits with no twin on main, and for the files touched: same, older, missing or differs on main. It also prints branches missing from the record and checks that the tags cited in the record hold the right sha. If it prints NOTHING TO AUDIT, say so and check by hand.
4. Read the class: ALL-ON-MAIN is covered; PART or NOT-ON-MAIN name the missing files; CANNOT-TELL means read it by hand.
5. Say "likely" for ALL-ON-MAIN branches whose files differ and were not compared line by line.
6. Give the count asked for as "N of M", name the rest with one fact each, list branches not in the record first.
7. For a clean-up record, count rows proved by "on main" separately from rows proved only by an archive tag. Check each tag holds the row's sha. Flag duplicate rows. Name restore routes you cannot reach.
8. For parked/archived branches give PRESENT, PARTIAL or MISSING at a named tip, with evidence, issue, resume tag, and shared missing pieces.
9. Write the answer under five headings: Result, Table, Not in record, Needs the owner's word, Not checked.

Total: 9 steps (plus a "Never" list: remove nothing, no verdict from patch count alone, hide nothing).
A person without the skill would probably also do: 2 (fetch), 4 (read the result), 6 (count and name the rest), and part of 8.

## 3. The score (sealed grading, pass bar 0.80)
Overall, with skill: 35 of 59 statements = 0.59
Overall, without skill: 26 of 66 statements = 0.39
Per case (with vs without):
- Clean-up record: "is it true all 445 rows are merged, what is kept, how to restore": 11 of 21 vs 7 of 21.
- Hand list missed branches: "which branches does the 3 Dec list miss, is there real work": 10 of 24 vs 8 of 24.
- Parked branches: "15 archived branches, are they in main tip a4b9b339": 14 of 14 (2 runs) vs 11 of 21.
Note: the third with-skill parked run is not graded yet. It is left out.

## 4. Where it loses points
Statements that passed in fewer than 3 of 3 with-skill runs.
| Case / statement | With | Without | Main reason |
|---|---|---|---|
| Clean: tag-only rows are on main by content (git cherry 0 of 13) | 0/3 | 0/3 | Checkout had no origin/main, so the script stopped: "no such ref: origin/main". Test setup, not the skill. |
| Clean: 15 tag-only rows split 11 / 2 / 2 | 1/3 | 0/3 | Runs said "15" but never the split; one said restore from the row's sha. No step asks for the split. |
| Clean: 16 ARCHIVE rows hold work not on main | 1/3 | 2/3 | Runs lumped 31 rows together and said "unproven", since the content check could not run. |
| Clean: shared tags flagged, named tags are longer tips | 1/3 | 0/3 | Runs named the tags but not "67 and 73 commits beyond"; one said "no tag is named after the branch". Step 7 does not ask for distances. |
| Clean: restore route and D: bundle not on origin | 2/3 | 1/3 | One run said only "on your D: drive"; the grader wanted "not on origin". Statement may be strict. |
| Missed: 7 of 9 on main, each with a fact | 1/3 | 0/3 | Runs said "likely no" real work and gave no split of 7 and 2. The skill says "likely"; the statement wants fact-backed "on main". |
| Missed: patch counts overlap (93 + 63 is not 156) | 1/3 | 2/3 | Runs said 8 patches are shared but not that 63 includes them. No step covers overlap between branches. |
| Missed: the two refactor branches not stated as fact | 2/3 | 1/3 | One run wrote "Real work is on main" with no reason (main's newer edits). Step 5 exists; the model skipped it. |
| Missed: results-only branch, figures already on main | 0/3 | 0/3 | Runs said "on main (confirmed)" or "need checking"; none named RESULTS-lane-te.md and the owner's choice. Step 9 note exists but the model did not follow it. |
| Missed: three-part limits (extract silent on listed branches) | 0/3 | 0/3 | Parts 2 and 3 present ("as of 3 Dec"); part 1 never said. "Not checked" heading does not ask for it. |
| Missed: listed branch chore/process-tooling-1127 holds nothing missing | 0/3 | 0/3 | The checkout shared no history with main, so the script found nothing. Runs said "cannot say". Test setup. |

## 5. Top reasons the score stays below 0.80
1. The test checkout has no usable origin/main (or no shared history). The script then cannot compare files. Costs about 8 statements in clean-up and missed-list runs (tag content, 16 ARCHIVE, process-tooling, 7 of 9 evidence) across all 6 runs. Cause: (c) the test case. The skill also says only "say so, use plain git by hand", with no fallback.
2. The model reports "likely" or "cannot tell" where the case expects a firm answer from the supplied files. Costs the 7-of-9, refactor and results-only statements, about 7 failures across 6 runs. Cause: (a) step 5 pushes caution and no step says to use the input files as evidence; partly (c) since statements are strict.
3. Required details no step asks for: the 11/2/2 split, commit distances of shared tags, the overlap of patch counts, the "extract is silent on listed branches" limit. About 9 failures. Cause: (a) missing steps in the skill.
4. Steps the model skipped even though they exist: results-only branch check (step 9 note), the reason behind the refactor "likely" (step 5), saying the D: path is not on origin (step 7). About 5 failures. Cause: (b).
5. Two with-skill missed-list runs hit the 10-minute limit (a background script was still running). Costs the final polish on 2 of 3 runs. Cause: (d). The run limit was 600 s.

## 6. Questions for the owner
1. When the checkout lacks origin/main, should the audit stop and ask for a full clone, or fall back to the supplied input files? Recommend: fall back, and label every figure "from the file, not re-checked". Why: you still get an answer on a phone-sized day.
2. For "likely covered" branches (files differ on main), should the answer say "likely" or give a firm verdict from the supplied evidence? Recommend: firm when the input shows identical files, "likely" only when files differ. Why: fewer vague answers.
3. Should the audit also propose a delete list, or stop at listing and classes? Recommend: propose, as questions only. Why: you act on one table.
4. For a branch holding only results text already on main, should the answer ask "keep or drop" every time? Recommend: yes, always ask you. Why: wording may matter to you, even if figures are on main.
5. Should a clean-up check always give counts per proof type (ancestor vs tag) and the tag-only rows' details? Recommend: yes. Why: it was the main gap in the 445-row case.
