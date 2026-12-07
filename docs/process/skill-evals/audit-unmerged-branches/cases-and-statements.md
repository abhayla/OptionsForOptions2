# audit-unmerged-branches: interview, steps, cases and statements (GC-SKILLS1 u1, round 2, 6 Dec 2026)

Real cases behind the draft are in `docs/process/skill-drafts/audit-unmerged-branches/cases.md` (four, 8 Nov to 6 Dec 2026).
Round 2 corrects the draft after the independent check (items 5, 8, 10 failed).

## Interview (the owner is away; answered from the record)

| Question | Answer and source |
|---|---|
| What should the skill let Claude do? | Answer "is any work still outside main?" per remote branch, with evidence, without anyone redoing it by hand. Friction-log row 2026-12-06 (line 100). |
| When should it start? | Questions on unmerged, left-out, parked or archived branches, a check of a hand-kept list, or a branch clean-up record. |
| What is the output? | One table: class, patch count, file evidence, a proposal the owner decides; a "Not in record" list; "Not checked". |
| Does something already exist? | No: `scripts/` and `tools/` hold no cherry or branch audit (searched `git cherry`, `cherry-pick --right-only`, `unmerged`). The script is new and bundled. |
| Who decides removal? | The owner (commit 67eab5a93: "Deletion stays the owner's call"; owner decision 2026-11-07, "keep them parked"). |
| Test cases? | Three desk tasks built from the 8 Nov and 6 Dec records, below. |

## Steps and the real case behind each

| SKILL.md step | Real case |
|---|---|
| 1 report only, owner decides | 6 Dec commit 67eab5a93; 7 Nov owner decision (audit file header) |
| 2 fetch first (proposed) | none yet shown |
| 3 run the script, both checks, NOT IN RECORD | L100 (6 Dec): cherry alone overstated, 9 branches missed |
| 4 read the classes | L100: 93 patches, all 114 files on main |
| 5 "likely" unless diffed | 6 Dec table: "Not diffed hunk by hunk", refactors "Likely" |
| 6 branches the record lacks | 3 Dec list vs 6 Dec table |
| 7 count by kind of proof, own tag per branch | 8 Nov cleanup record: 15 CONTAINED rows proved by tag, 3 shared tags (tag check proposed) |
| 8 verdict at a named tip | 8 Nov archived-branch audit (a4b9b339) |
| 9 answer shape | all four |

The case figures named in this table live here and in `cases.md` only. Round 2 removed every case figure, date, commit
and branch name from SKILL.md and its description (the example in step 4 is invented: "12 patches, all 30 touched files").

## How the runs must be made (all cases)

Each test run works ONLY inside a separate copy of the project frozen at a commit before the record that holds the
answer was written. The prompts name no commit; they say the answer is to be worked out from the input files and the
project as it stands in the checkout the run is given. The with-skill run is given SKILL.md and `scripts/` only, never
`cases.md`. The copy handed to a run is a separate clone cut back to the case's commit, in which no later commit exists (so a later record cannot be read by its commit id). Each commit was checked this turn with `git ls-tree -r --name-only <commit>`.

| Case | Frozen commit | What the check found |
|---|---|---|
| `cleanup-record-what-is-really-on-main` | `e7df01ff52f3d662ebf4d6a1f3b4b167ca6e4f49` (e7df01ff5, 8 Nov 2026 12:14 IST) | none of: `archived-branch-audit-2026-11-07.md`, `branch-cleanup-2026-11-07.md`, `UNMERGED-BRANCHES.md`, a friction log, any `skill-drafts/` or `skill-evals/` file. The cleanup record is the input handed to the run. |
| `parked-branches-resume-and-verdict` | same commit `e7df01ff5` | same result; the audit file is absent, so the verdicts cannot be read off. |
| `missed-branches-after-hand-list` | `ea55db6c150a518d7b2417c58e59a47ef90365ae` (ea55db6c1, 5 Dec 2026 10:35 IST) | `UNMERGED-BRANCHES.md` there is the 3 Dec form (empty diff against `2104e86bd`, no "modular-doors" in it); no 6 Dec friction row (0 hits for `2026-12-06`); no `skill-drafts/` or `skill-evals/` file. It does hold the two 8 Nov records, which are older and are not the answer of this case. |

## What these cases cannot show

- No case runs the bundled script and no statement needs it: each task is answerable from the handed input files by
  careful reading. The cases therefore cannot show that the script helps; plain `git cherry` plus `git diff` could give
  the same facts, and a careful run without the skill should pass most statements.
- The script was run for real only on this clone (2 remote branches); no real case of its day could be run against the
  remote of that day, and no branch was invented to make one.
- Item 4 option (a statement that needs real git history in the frozen copy) was examined and not used. For the 6 Dec
  case the commits the input names (`a9ab6d2d`, `24251986`, `60d577cd`) exist in the `ea55db6c1` copy and are ancestors
  of it (checked with `git cat-file -t` and `git merge-base --is-ancestor`), but the input already says they are on
  main, so any statement on them could be passed by copying the input. No statement was added.
- What the cases do test: careful reading of counts, tag versus ancestry, "inferred" versus certain, shared pieces, and
  the owner deciding. The with-skill advantage is expected to be small.

## Case 1: `missed-branches-after-hand-list` (source: friction-log 2026-12-06 and commit 67eab5a93; task set 6 Dec 2026)

Task: say which branches the 3 Dec list misses, whether real work is on them, and what to propose.
Inputs: `UNMERGED-BRANCHES-3-dec.md` = `git show 2104e86bd:docs/process/UNMERGED-BRANCHES.md`;
`cherry-and-content-check-6-dec.md` = the 9 rows of the second table of `git show 67eab5a93:docs/process/UNMERGED-BRANCHES.md`
with the Class and Recommendation columns removed (text of the other columns unchanged). The prompt no longer says "you
cannot reach the remote".

| Statement | Why the owner needs it (real line) | Status after round 2 |
|---|---|---|
| 01 names all nine, none of the 15 | "the list was incomplete" (L100) | KEPT. Near-certain (copyable from the input header). Kept because it is the question itself: the owner must have the nine named. |
| 02 seven on main with input evidence | "7 already on main" (L100) | KEPT. Hurried run says covered with no figure. |
| 03 patch counts set against files; 63 includes 8 shared with 93 | "shares its first 8 patches" (input row `refactor/leg-door`); "git cherry alone overstates" (L100) | REWORDED. The old form quoted the skill's example; the new one demands the overlap, which a hurried reading adds up as 156 pieces of work. |
| 04 refactors not stated as fact; reason from main's newer edits | "Not diffed hunk by hunk", "Branch base is 25 Nov; main is ahead on `background.py`, `routes/paper.py`, `StrategyBuilderPage.vue`" (input) | REWORDED. No "likely superseded" wording from the skill; it asks for the reason the input gives. |
| 05 results-only branch figures | "keep the result figures only if the owner wants them" (6 Dec table); input row `test/r2-named-green-1128` | KEPT. Hurried run misses the dropped figures. |
| 06 removal is a proposal | "Deletion stays the owner's call" (67eab5a93) | KEPT. Near-certain; the owner must have it. |
| 07 limits: the 15 are not confirmed, the seven rest on the inputs | friction row: the list was incomplete before; input header "branches with patches not on main by patch id" | REPLACED. The old "or ... not diffed hunk by hunk" branch could be copied; the new one needs both limits. |
| 07 (round 2, reworded again) | checker finding: the input is an extract of 9 rows, so it cannot show the 15 "were not part of the 6 Dec check" | REWORDED. Now asks only what the input supports: the extract is silent on the 15, their figures are as of 3 Dec, verdicts on the new ones rest on the input files, not a new remote run. |

Near-certain: 01, 06 (two, the allowed maximum). Statements 02 to 05 and 07 tell a careful run from a hurried one.

## Case 2: `parked-branches-resume-and-verdict` (source: archived-branch audit and cleanup record, commit ad6a6d7ed; task set 8 Nov 2026)

Task: for each of 15 parked branches, is it in tip a4b9b339, what is missing, how to get it back. The prompt no longer
quotes the owner's "keep them parked" (the input header still holds it).
Inputs: `evidence-at-tip-a4b9b339.md` = the 15 rows of `git show ad6a6d7ed:docs/process/archived-branch-audit-2026-11-07.md`
with ONLY the Verdict and Value columns removed, the file's own header, and the Resume tag column in the real words
(round 2 restored `; **merged** (the two files) in the GC-MERGE1 docs PR` on the `docs/gclive-2026-10-30` row);
`cleanup-record-archive-rows.md` = the 16 ARCHIVE rows of `git show ad6a6d7ed:docs/process/branch-cleanup-2026-11-07.md`.

| Statement | Why (real line) | Status after round 2 |
|---|---|---|
| 01 five partial, ten not in tip, none present; gclive partial citing the docs-PR merge note | audit verdicts (5 PARTIAL, 10 MISSING; last row "PARTIAL, docs"; its resume cell ends "**merged** (the two files) in the GC-MERGE1 docs PR") | KEPT, now fair: the gclive row has its real words, so the evidence reads absent at the tip and later merged, which is partial. |
| 02 what is missing for four of the five partials | audit Evidence column | KEPT. |
| 03 shared tags flagged, ask to list tags on origin | cleanup rows for `gc6/kill-switch`, `gc6/mkt-hours`, `gc6/token-return` | KEPT. Hurried run copies the tag column. |
| 04 sixteen rows, fifteen branches (gclive twice, one tag) | cleanup record: local and origin rows with sha `c197aee3d5be` | REPLACED the copyable "restore route per branch". |
| 05 issues per branch, six with none | audit Issues column | KEPT. Hurried run drops the six. |
| 06 `build/352-1-next-day` and `gc6/net-roundtrip` share the absent `next_day_resolution.py` and #352; one partial, one not | audit rows for both | REPLACED the copyable "keeps parked, no merge" (the input header holds the owner decision). |
| 07 verdicts hold for the tip a4b9b339 only | audit "Verdict at a4b9b339" | KEPT. Near-certain (the tip is in the file name); the only one in this case. |

## Case 3: `cleanup-record-what-is-really-on-main` (source: `docs/process/branch-cleanup-2026-11-07.md`, commit ad6a6d7ed; task set 8 Nov 2026)

Task: is it true that all 445 rows are merged, what is kept, how to get a removed branch back. The prompt no longer
asks "how many are really on main and how many only survive as an archive tag".
Input: the whole file, `git show ad6a6d7ed:docs/process/branch-cleanup-2026-11-07.md`. Counts checked in round 1 from
the table: 422 CONTAINED, 16 ARCHIVE, 7 MERGE; 407 CONTAINED plus 7 MERGE proved by ancestry; 15 CONTAINED by tag.

| Statement | Why (real line) | Status after round 2 |
|---|---|---|
| 01 exact category counts | header "Rows: 445" | KEPT. Hurried run miscounts. |
| 02 414 by ancestry, 31 by tag | proof column | KEPT. |
| 03 15 CONTAINED rows rest on a tag | rows 142, 177, 430-431 and the 11 `live/2026-10-30` rows | KEPT. |
| 04 16 ARCHIVE rows are not on main | Category ARCHIVE | KEPT. Mildly near-certain. |
| 05 only main and origin/main kept | Action column | KEPT. |
| 06 shared tags flagged | rows 421, 422, 424 | KEPT. |
| 07 restore: tag command plus the bundle, which is a path on the owner's D: drive, not on origin; tag to be confirmed | line 6 of the record: "(or from the bundle `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle`)" | REWORDED. The old form (the command in the header) was near-certain for every run; the new one needs the bundle's location. |

Near-certain: 04 at most. Statements are about the answer text only; none names a step of the skill.


## Round 3 (u4, 6 Dec 2026): statements changed after iteration 1

Each line gives the real record that shows the need. Full table and commands: `CHANGES.md`. Run copies now carry real refs
(`evals/<case>/copy-refs.txt`); the 9 branches of the 6 Dec extract could not be included (their tips are ancestors of main today).

| Case | Statement | Real record that shows the need |
|---|---|---|
| cleanup | 01 replaced: tag-proved CONTAINED rows are on main by content | record rows 173-178, 217 (Category CONTAINED, Proof "tag `archive/2026-11-07/live/2026-10-30` on origin"); `git cherry origin/main <live tag>` gives 0 of 13 |
| cleanup | 06 reworded: own-name tags exist, named tags are longer tips | record rows 421, 422, 424 (tag `archive/2026-10-29/gc6/execute-review` for kill-switch and mkt-hours, `archive/2026-11-07/gc6/dup-tag` for token-return); real tags rev-parse to 1150788c0512, 1520cbef390d, ed3e020d2d79 under their own names |
| cleanup | 07 simplified | record line 6: "(or from the bundle `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle`)" |
| parked | 01 corrected | audit evidence column: nothing in the input marks dup-tag, c4-row-31b or gclive partial; the checker found the old key unsupported |
| parked | 03 reworded as cleanup 06 | cleanup record rows 421, 422, 424 |
| missed | 05 corrected | `git show ea55db6c1:docs/design/next-batch-2026-11-26/RESULTS-lane-te.md` line 1: "27 failed, 8090 passed" |
| missed | 07 part (1) reworded | the prompt now asks about the listed branches |
| missed | 08 new (8 statements now) | 3 Dec list row `chore/process-tooling-1127 | 7 | 2026-11-27 | Code not in the tested build; needs review`; `git cherry origin/main origin/chore/process-tooling-1127` gives 1 of 4, the 4 files are identical blobs on main |
