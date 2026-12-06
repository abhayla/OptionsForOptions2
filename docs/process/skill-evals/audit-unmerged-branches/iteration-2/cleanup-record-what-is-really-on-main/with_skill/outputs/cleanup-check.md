# Cleanup check: branch-cleanup-2026-11-07.md (GC-MERGE1)

Report only; the owner decides what is removed or closed. I removed, closed and tagged nothing.

## Result
Checked against origin/main = `e7df01ff5` (the checkout's own refs; not fetched, there is no remote; treated as the remote state on 8 Nov 2026).

- **Is it true that all 445 rows are merged? No.** The row count is right (381 local, 39 remote, 23 worktree, 2 stash = 445).
  - **414 rows** are proved by "ancestor of origin/main". I re-ran `merge-base --is-ancestor` on every one: 414 of 414 are ancestors. These are on main.
  - **31 rows** are proved by an archive tag, not by main. That proof means "restorable", not "merged". The audit script (`--tags archive/`) splits them:
    - **15 rows are on main by patch equivalence** (tags ALL-ON-MAIN, every commit has a patch-equivalent on main): 11 rows on tag `archive/2026-11-07/live/2026-10-30`, 2 stash rows, `fix/611-positions-scroll`, `fix/live-spot-at-space`. They landed by squash or copy, not as ancestors.
    - **16 rows are NOT fully on main**: 15 distinct branches (`docs/gclive-2026-10-30` is listed twice, local and remote, same sha `c197aee3d5be`, same tag, so no conflict). They are kept only as archive tags: 4 PART-ON-MAIN, 12 NOT-ON-MAIN (counted over the 16 tags audited, which include the shared and own-named tags below).
  - So on main: **429 of 445** (414 by ancestry, 15 by patch equivalence). Not on main: **16 of 445**.
- **Is anything still kept?** Two rows have action `kept`: local `main` (`4119c8c5f2e9`) and `origin/main` (`69a2e9847e79`); both are ancestors of origin/main, so fine. The real "kept" is the 16 rows above: the branch is deleted but its unmerged work lives only in a tag. The record labels them ARCHIVE or CONTAINED with "Rows without a proof: 0"; the proof is real, but it is a restore proof, not a merge proof.

## Table
Class is for the tag tip. Patches = commits with no patch-equivalent on main. Files = counts of same / older-on-main / missing-on-main / differs.

| Branch (record rows) | Class | Patches | Files | Evidence | Proposal for the owner |
|---|---|---|---|---|---|
| origin/gc6/kill-switch | PART-ON-MAIN | 13 of 13 | same 2, older 2, missing 8, differs 24 | `backend/ofo/errors/checkcode_map.py` differs | keep tag; owner decides |
| origin/gc6/mkt-hours | PART-ON-MAIN | 8 of 8 | same 2, older 2, missing 3, differs 14 | `backend/ofo/errors/gate_slots.py` differs | keep tag; owner decides |
| origin/build/W-124-a3-chain | PART-ON-MAIN | 10 of 10 | missing 16, differs 15, gone-both 1 | `backend/ofo/engine/chain_values.py` differs | keep tag; owner decides |
| tag gc6/execute-review (cited by kill-switch and mkt-hours rows) | PART-ON-MAIN | 24 of 24 | same 4, older 2, missing 13, differs 29 | `checkcode_map.py` differs | shared tag, see restore section |
| origin/build/255-never-split | NOT-ON-MAIN | 9 of 9 | missing 1, differs 32 | `backend/ofo/errors/templates.py` differs | keep tag |
| origin/build/338-353-gate-fixes | NOT-ON-MAIN | 7 of 7 | missing 2, differs 35 | `backend/ofo/broker/kite_endpoints.py` differs | keep tag |
| origin/build/352-1-next-day | NOT-ON-MAIN | 3 of 10 | missing 2, differs 3 | `backend/ofo_app/execution_return.py` differs | keep tag |
| origin/build/c4-row-31b | NOT-ON-MAIN | 13 of 13 | missing 8, differs 27 | `backend/ofo/engine/decay.py` missing on main | keep tag |
| origin/build/fix-381-257 | NOT-ON-MAIN | 4 of 4 | differs 5 | `errors/templates.py` differs | keep tag |
| docs/gclive-2026-10-30 (local and remote rows) | NOT-ON-MAIN | 19 of 20 | missing 1, differs 1 | `docs/process/goal-contract-GC-LIVE-2026-10-30.md` missing on main | keep tag; both rows same sha and tag |
| origin/gc6/380-2 | NOT-ON-MAIN | 16 of 23 | missing 9, differs 13 | `backend/ofo_app/eligibility_from_zerodha.py` differs | keep tag |
| origin/gc6/422-freeze-types | NOT-ON-MAIN | 11 of 11 | missing 1, differs 34 | `errors/templates.py` differs | keep tag |
| origin/gc6/dup-tag | NOT-ON-MAIN | 5 of 5 | missing 1, differs 6 | `execution_return.py` differs | shared tag, see restore section |
| origin/gc6/instr-fresh | NOT-ON-MAIN | 3 of 3 | missing 4, differs 8 | `backend/ofo/timeutil.py` differs | keep tag |
| origin/gc6/net-roundtrip | NOT-ON-MAIN | 6 of 13 | missing 2, differs 3 | `execution_return.py` differs | keep tag |
| origin/gc6/token-return | NOT-ON-MAIN | 3 of 3 | missing 1, differs 3 | `backend/ofo_app/kite_reads.py` differs | keep tag |
| 11 rows on tag live/2026-10-30 | ALL-ON-MAIN | 0 of 13 | n/a | all patches matched; each row sha is contained in the tag | none |
| stash@{0}, stash@{1} | ALL-ON-MAIN | 0 of 1 each | n/a | patch-equivalent | none |
| fix/611-positions-scroll, fix/live-spot-at-space | ALL-ON-MAIN | 0 of 1 each | n/a | patch-equivalent | none |

"Differs" only means main has the file in another form; I did not diff hunks, so I cannot say how much of each file is really missing.
Several tags miss the same files, so one piece of work may serve more than one: `errors/templates.py` (255-never-split, fix-381-257, 422-freeze-types) and `ofo_app/execution_return.py` (352-1-next-day, dup-tag, net-roundtrip).

## Not in record
Three tags exist, named after their branch and holding the row's exact sha, but the record never mentions them (the rows cite a different, shared tag):
- `archive/2026-11-07/gc6/kill-switch` (`1150788c0`), PART-ON-MAIN
- `archive/2026-11-07/gc6/mkt-hours` (`1520cbef3`), PART-ON-MAIN
- `archive/2026-11-07/gc6/token-return` (`ed3e020d2`), NOT-ON-MAIN

Proposed row edits: in the Proof column of `origin/gc6/kill-switch`, `origin/gc6/mkt-hours` and `origin/gc6/token-return`, cite these tags instead of `gc6/execute-review` (two rows) and `gc6/dup-tag`.

## How to get a removed branch back
The record's command is `git fetch origin refs/tags/<tag>:refs/heads/<name>`. It gives the exact branch only when the tag holds the row's sha. Checked for all 31 tag rows (RECORD TAG):
- **19 rows OK-POINTS-AT**: the tag is at the row's sha; the command restores exactly the branch.
- **12 rows OK-CONTAINS**: the tag sits further on, so the command gives more than the branch had.
  - Five live-fix branches (`fix/live-checker-target-q`, `fix/live-paper-cold-hold`, `fix/live-paper-pause-as-of`, `fix/live-target-in-pushes` as local and remote rows, plus local-only `fix/live-paper-no-iv`) cite the shared tag `archive/2026-11-07/live/2026-10-30` (`ad2893383`, cited with 6 different shas). Restore the tag, then `git branch <name> <row sha>`; the row sha is inside the tag.
  - `gc6/kill-switch`, `gc6/mkt-hours` cite shared `archive/2026-10-29/gc6/execute-review`; `gc6/token-return` cites shared `archive/2026-11-07/gc6/dup-tag`. Use their own-named tags (see Not in record).
- **Stash rows** are tagged at the exact sha (`stash-2026-10-24` `8780e7c63`, `stash-2026-10-08` `a2561efab`). A branch ref is the wrong thing to make from them; use `git stash store -m <msg> <sha>`. The record's one command does not say so.
- **414 ancestor rows** have no tag: recreate with `git branch <name> <row sha>`. All 414 shas exist in the checkout. Uncommitted content of the 23 removed worktrees is not covered by any route I can see.
- The bundle `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle` is on the owner's local drive; I did not open it and cannot say it exists or is complete.

## Needs the owner's word
1. May the record say "429 merged, 16 archived and not merged" instead of "all merged"?
2. For each of the 16 unmerged rows (15 branches): keep as tag only, port the missing files, or drop?
3. Add the three own-named tags to the Proof column of kill-switch, mkt-hours, token-return?
4. Add the `git stash store` instruction for the two stash rows, and the `git branch <name> <sha>` step for OK-CONTAINS rows?

## Not checked
- No `git fetch` (no remote); refs are as of origin/main `e7df01ff5`, 8 Nov 2026. I re-checked ancestry of the 414 rows myself; the record's own proof column was last re-checked 8 Nov 2026 per its header.
- No hunk-by-hunk diff; the 15 ALL-ON-MAIN rows rest on patch equivalence only.
- Not opened: the bundle on `D:`, uncommitted worktree content.
- Local vs remote rows of the same branch name were compared for sha only for `docs/gclive-2026-10-30`.
