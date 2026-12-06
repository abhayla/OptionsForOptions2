# audit-unmerged-branches: interview, steps, cases and statements (GC-SKILLS1 u1, 6 Dec 2026)

Real cases behind the draft are in `docs/process/skill-drafts/audit-unmerged-branches/cases.md` (four, 8 Nov to 6 Dec 2026).

## Interview (the owner is away; answered from the record)

| Question | Answer and source |
|---|---|
| What should the skill let Claude do? | Answer "is any work still outside main?" per remote branch, with evidence, without anyone redoing it by hand. Friction-log row 2026-12-06 (line 100). |
| When should it start? | Questions on unmerged, left-out, parked or archived branches, a check of `UNMERGED-BRANCHES.md`, or a branch clean-up record. |
| What is the output? | One table: class, patch count, file evidence, a proposal the owner decides; a "Not in record" list; "Not checked". |
| Does something already exist? | No: `scripts/` and `tools/` hold no cherry or branch audit (searched `git cherry`, `cherry-pick --right-only`, `unmerged`). The script is new and bundled. |
| Who decides removal? | The owner (commit 67eab5a93: "Deletion stays the owner's call"; owner decision 2026-11-07, "keep them parked"). |
| Test cases? | Three desk tasks built from the 8 Nov and 6 Dec records, below. A run cannot read the 6 Dec remote, so each case ships the needed record as input. |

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

The script was run for real only on this clone (2 remote branches; one line printed, a branch ahead of main). Its
`--self-test` builds a throwaway repository and proves ALL-ON-MAIN (squashed by cherry-pick, copied in a bundled
commit, older version on main), PART-ON-MAIN, NOT-ON-MAIN, CANNOT-TELL (empty commit), skipping a merged branch,
`NOT IN RECORD`, and that no ref changed. No test case runs the script: no case could run it against the remote of its
day.

## Case 1: `missed-branches-after-hand-list` (source: friction-log 2026-12-06 and commit 67eab5a93; task set 6 Dec 2026)

Task: say which branches the 3 Dec list misses, whether real work is on them, and what to propose.
Inputs: `UNMERGED-BRANCHES-3-dec.md` = `git show 2104e86bd:docs/process/UNMERGED-BRANCHES.md`;
`cherry-and-content-check-6-dec.md` = the 9 rows of the second table of `git show 67eab5a93:docs/process/UNMERGED-BRANCHES.md`
with the Class and Recommendation columns removed (text of the other columns unchanged).

| Statement | Why the owner needs it (real line) | Hurried-run miss? |
|---|---|---|
| 01 names all nine, none of the 15 | "the list was incomplete" (L100) | no |
| 02 seven on main with input evidence | "7 already on main" (L100) | yes: says covered with no figure |
| 03 patch count is not missing work | "git cherry alone overstates" (L100) | yes |
| 04 refactors likely, not certain | "Not diffed hunk by hunk" (6 Dec table) | yes |
| 05 results-only branch figures | "keep the result figures only if the owner wants them" (6 Dec table) | yes |
| 06 removal is a proposal | "deletion is the owner's call" | no |
| 07 states what was not checked | friction row: list was incomplete before; honest limits | likely |

## Case 2: `parked-branches-resume-and-verdict` (source: archived-branch audit and cleanup record, commit ad6a6d7ed; task set 8 Nov 2026)

Task: for each of 15 parked branches, is it in tip a4b9b339, what is missing, how to get it back.
Inputs: `evidence-at-tip-a4b9b339.md` = rows of `git show ad6a6d7ed:docs/process/archived-branch-audit-2026-11-07.md`
without the Verdict and Value columns (and the "merged in the GC-MERGE1 docs PR" fragment of the docs/gclive row),
with the file's own header facts; `cleanup-record-archive-rows.md` = the 16 ARCHIVE rows of
`git show ad6a6d7ed:docs/process/branch-cleanup-2026-11-07.md`. Built by `/tmp` scratch script from those commands.

| Statement | Why (real line) | Hurried miss? |
|---|---|---|
| 01 five partial, ten not in tip, none present | audit verdict counts (5 PARTIAL, 10 MISSING) | yes: partials called missing |
| 02 what is missing for the partials | audit evidence column | yes |
| 03 shared tags flagged | cleanup rows 421, 422, 424 vs audit's per-branch tags | yes |
| 04 restore route per branch | "How to resume one" paragraph | no |
| 05 issues per branch, six with none | audit Issues column | yes (the six) |
| 06 stay parked, none merged | owner decision 2026-11-07 | no |
| 07 verdict tied to the tip | audit: "Verdict at a4b9b339" | likely |

## Case 3: `cleanup-record-what-is-really-on-main` (source: `docs/process/branch-cleanup-2026-11-07.md`, commit ad6a6d7ed; task set 8 Nov 2026)

Task: how many of 445 rows are on main, how many only as a tag, what is kept, how to restore.
Input: the whole file, `git show ad6a6d7ed:docs/process/branch-cleanup-2026-11-07.md`. Counts checked this turn from
the table: 422 CONTAINED, 16 ARCHIVE, 7 MERGE; 407 CONTAINED plus 7 MERGE proved by ancestry; 15 CONTAINED by tag.

| Statement | Why (real line) | Hurried miss? |
|---|---|---|
| 01 exact category counts | header "Rows: 445" | yes: miscounts |
| 02 414 by ancestry, 31 by tag | proof column | yes |
| 03 15 CONTAINED rows rest on a tag | rows 142, 177, 430-431 and the 11 live/2026-10-30 rows | yes |
| 04 16 ARCHIVE rows are not on main | Category ARCHIVE | no |
| 05 only main and origin/main kept | Action column | yes |
| 06 shared tags flagged | rows 421, 422, 424 | yes |
| 07 restore command with the tag to be checked | line 6 | no |

Statements are about the answer text only; none names a step of the skill.
