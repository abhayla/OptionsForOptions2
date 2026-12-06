# Clean-up record check: branch-cleanup-2026-11-07.md (GC-MERGE1)

Report only; the owner decides what is removed or closed. Nothing was removed, closed, tagged, fetched or pushed.

Inputs: the record (dated 2026-11-07/08, 445 rows). Checkout: REPO `/tmp/claude-0/s/959783440651/scratchpad/u-co2/cleanup-haiku`, detached at `e7df01ff5`, which is `origin/main` there. REPO has no `origin` remote configured, so `git fetch` could not run and was not attempted. Remote branches are absent in REPO, as the record says. The archive tags are present locally (21 tags).

## Short answers

1. **Are all 445 rows merged?** No. 414 rows (93%) are proved by "ancestor of origin/main". I checked all 414 against REPO: every one is reachable from `origin/main` at `e7df01ff5`. The other 31 rows are proved only by an archive tag, and none of their shas is reachable from main. For those 31, the work is on main by patch content for 15 rows (likely, not diffed hunk by hunk), partly on main for 3 rows, and not on main for 13 rows.
2. **Is anything still kept?** Two rows say "kept": local `main` (`4119c8c5f2e9`) and `origin/main` (`69a2e9847e79`). Both are main itself. All other branches are deleted. The 2 stash entries are dropped and held only by tags. The 23 worktree rows say "removed (wt-rm)", on paths on the owner's machine, which I did not open.
3. **How do I get a removed branch back?** The record gives `git fetch origin refs/tags/<tag>:refs/heads/<name>` (or a bundle at `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle`, which I did not open). The cited tags exist in REPO. A cited tag is an exact restore route only when it points at the row's sha: 19 of 31 tag-proved rows are OK-POINTS-AT. The other 12 are OK-CONTAINS: the cited tag sits further on, so restoring from it gives more commits than the branch had. Nine are the live-tag rows, and three are gc6 rows whose own-named tags hold the exact sha, so the record's route is wrong for those three (see Table).

## Result

- Rows: 445 (local 381, remote 39, worktree 23, stash 2). Table rows match the header count. Rows with no proof: 0. No duplicate ref names.
- Proof: ancestor of origin/main 414 (verified 414/414 in REPO). Archive tag 31 (verified: all 31 shas exist in REPO and none is on main).
- Audit classes for the 31 tag-proved rows (from `audit-run.log`, `audit_unmerged.py --tags archive/`): ALL-ON-MAIN 15, PART-ON-MAIN 3, NOT-ON-MAIN 13.
- Main sha: `origin/main` = `e7df01ff5` in REPO. The record's `origin/main` `69a2e9847e79` is an ancestor of it.
- Audit: 21 refs under `archive/` not merged into origin/main: ALL-ON-MAIN 5, PART-ON-MAIN 4, NOT-ON-MAIN 12 (tags; the record covers the same sha set with the rows above).
- Audit output: `/tmp/claude-0/s/959783440651/scratchpad/audit-unmerged-branches-workspace/haiku-pass/cleanup-record-what-is-really-on-main/with_skill/outputs/audit-run.log`.

## Table

Only the 31 rows whose proof is an archive tag, plus the 2 "kept" rows, are listed. The 414 ancestor rows are counted above and are not listed. Files are the audit's `same/older/missing/differs/gone-both` counts for the cited tag.

| Branch | Class | Patches | Files (same/older/missing/differs) | Evidence | Proposal for the owner |
|---|---|---|---|---|---|
| origin/gc6/kill-switch | PART-ON-MAIN | 13 of 13 lack | 36: 2/2/8/24 | Record cites `archive/2026-10-29/gc6/execute-review` (annotated tag; contains `1150788c0512` with 67 more commits). Own tag `archive/2026-11-07/gc6/kill-switch` = `1150788c0512`, exact, not cited in record | Keep the tag. Restore from the own-named tag, not the cited one. Owner to decide on the 8 missing files |
| origin/gc6/mkt-hours | PART-ON-MAIN | 8 of 8 lack | 21: 2/2/3/14 | Cites `execute-review`; contains `1520cbef390d`. Own tag `archive/2026-11-07/gc6/mkt-hours` = `1520cbef390d`, exact, not cited | Same as kill-switch |
| origin/gc6/token-return | NOT-ON-MAIN | 3 of 3 lack | 4: 0/0/1/3 | Cites `archive/2026-11-07/gc6/dup-tag` (contains `ed3e020d2d79` with 4 more commits). Own tag `archive/2026-11-07/gc6/token-return` = `ed3e020d2d79`, exact, not cited | Keep the tag as the only copy. Owner decides |
| origin/build/W-124-a3-chain | PART-ON-MAIN | 10 of 10 lack | 32: 0/0/16/15 (+1 gone-both) | Own tag `archive/2026-11-07/build/W-124-a3-chain`, points at the row's sha | Keep the tag. Owner to decide on the 16 missing files |
| origin/build/255-never-split | NOT-ON-MAIN | 9 of 9 lack | 33: 0/0/1/32 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/build/338-353-gate-fixes | NOT-ON-MAIN | 7 of 7 lack | 37: 0/0/2/35 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/build/352-1-next-day | NOT-ON-MAIN | 3 of 10 lack | 5: 0/0/2/3 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/build/c4-row-31b | NOT-ON-MAIN | 13 of 13 lack | 35: 0/0/8/27 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/build/fix-381-257 | NOT-ON-MAIN | 4 of 4 lack | 5: 0/0/0/5 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/docs/gclive-2026-10-30 | NOT-ON-MAIN | 19 of 20 lack | 2: 0/0/1/1 | Own tag, points at row sha | Keep the tag. Owner decides |
| docs/gclive-2026-10-30 (local) | NOT-ON-MAIN | same as above | same as above | Same sha and tag as the remote row | Same as above |
| origin/gc6/380-2 | NOT-ON-MAIN | 16 of 23 lack | 22: 0/0/9/13 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/gc6/422-freeze-types | NOT-ON-MAIN | 11 of 11 lack | 35: 0/0/1/34 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/gc6/dup-tag | NOT-ON-MAIN | 5 of 5 lack | 7: 0/0/1/6 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/gc6/instr-fresh | NOT-ON-MAIN | 3 of 3 lack | 12: 0/0/4/8 | Own tag, points at row sha | Keep the tag. Owner decides |
| origin/gc6/net-roundtrip | NOT-ON-MAIN | 6 of 13 lack | 5: 0/0/2/3 | Own tag, points at row sha | Keep the tag. Owner decides |
| fix/live-checker-target-q (local and origin) | ALL-ON-MAIN (likely) | 0 of 13 lack (tag `archive/2026-11-07/live/2026-10-30`) | 0 lacking | Cited tag `live/2026-10-30` contains the row sha (OK-CONTAINS) and is a shared tag with 6 shas | Likely on main by content; diff hunk by hunk before the owner signs off. Restore gives the live tag tip, not the branch tip |
| fix/live-paper-cold-hold (local and origin) | ALL-ON-MAIN (likely) | as above | as above | OK-CONTAINS, shared tag | As above |
| fix/live-paper-no-iv (local) | ALL-ON-MAIN (likely) | as above | as above | OK-CONTAINS (`e869768159e1` is an ancestor of the live tag, checked) | As above |
| fix/live-paper-pause-as-of (local and origin) | ALL-ON-MAIN (likely) | as above | as above | OK-CONTAINS, shared tag | As above |
| fix/live-target-in-pushes (local and origin) | ALL-ON-MAIN (likely) | as above | as above | OK-CONTAINS, shared tag | As above |
| live/2026-10-30 (local and origin) | ALL-ON-MAIN (likely) | as above | as above | Tag points at the row sha | As above |
| fix/611-positions-scroll (local) | ALL-ON-MAIN (likely) | 0 of 1 lack | 0 lacking | Own tag `archive/2026-11-08/fix/611-positions-scroll`, points at row sha | Likely on main. Owner to confirm |
| fix/live-spot-at-space (local) | ALL-ON-MAIN (likely) | 0 of 1 lack | 0 lacking | Own tag `archive/2026-11-08/fix/live-spot-at-space`, points at row sha | Likely on main. Owner to confirm |
| stash@{0} | ALL-ON-MAIN (likely) | 0 of 1 lack | 0 lacking | Tag `archive/2026-11-07/stash-2026-10-24`, points at row sha | Likely on main. Owner to confirm the stash can be dropped |
| stash@{1} | ALL-ON-MAIN (likely) | 0 of 1 lack | 0 lacking | Tag `archive/2026-11-07/stash-2026-10-08`, points at row sha | Likely on main. Owner to confirm the stash can be dropped |
| main (local) | kept | n/a | n/a | Ancestor of origin/main, row sha `4119c8c5f2e9` | Kept, nothing to decide |
| origin/main | kept | n/a | n/a | `69a2e9847e79`, reachable in REPO | Kept, nothing to decide |

Note on the "likely" rows: the audit says every commit has a patch-equivalent on main, and that the touched files are the same or older on main. It does not show identical content, so each row is "likely", not "certain".

Note on the 3 NOT IN RECORD tags (`archive/2026-11-07/gc6/kill-switch`, `archive/2026-11-07/gc6/mkt-hours`, `archive/2026-11-07/gc6/token-return`): the record never names these tags. They are the own-named tags that hold the exact shas. They should be cited in place of the wrong ones.

Note on the primary checkout worktree row (`D:/Abhay/Ventures/OptionsForOptions2`, sha `4119c8c5f2e9`, action "removed (wt-rm)"): the local `main` row has the same sha and says "kept". Both cannot be true. Check that path on the owner's machine. I did not open it.

## Not in record

- The audit's NOT IN RECORD lines name tags, not branches. The three tags above are the ones the record never names. Their branches are in the record (rows `origin/gc6/kill-switch`, `origin/gc6/mkt-hours`, `origin/gc6/token-return`), but cite the wrong tag.
- Proposed row changes (for the owner to accept; I did not edit the record): for `origin/gc6/kill-switch`, cite `archive/2026-11-07/gc6/kill-switch`; for `origin/gc6/mkt-hours`, cite `archive/2026-11-07/gc6/mkt-hours`; for `origin/gc6/token-return`, cite `archive/2026-11-07/gc6/token-return`.
- Restore-route problem for the 12 OK-CONTAINS rows: restoring a branch from a tag that sits further on gives more commits than the branch had. The `live/2026-10-30` tag is cited by 11 rows with 6 different shas (`fix/live-*`, `live/2026-10-30`). Restoring any of them from that tag gives the live tip, not the branch's own tip.
- Annotated tag: `archive/2026-10-29/gc6/execute-review` is the only annotated tag (tag object `f42226efd`, commit `c3e5aea36e`). The other 20 are lightweight. The record's restore command has not been tested on an annotated tag. Check it before relying on that route.
- Restore command: REPO has no `origin` remote, so `git fetch origin refs/tags/...` could not be run here. Tag existence was checked locally only.

## Needs the owner's word

1. Do you accept the record as signed off with the 13 NOT-ON-MAIN rows (`origin/build/255-never-split`, `338-353-gate-fixes`, `352-1-next-day`, `c4-row-31b`, `fix-381-257`, `origin/docs/gclive-2026-10-30` and its local copy, `origin/gc6/380-2`, `422-freeze-types`, `dup-tag`, `instr-fresh`, `net-roundtrip`, `token-return`) recorded as "deleted, restorable from tag"? Their work is not on main. Proposal: keep their archive tags as the only copy, and do not delete any tag.
2. Do you accept the 3 PART-ON-MAIN rows (`origin/gc6/kill-switch`, `origin/gc6/mkt-hours`, `origin/build/W-124-a3-chain`) on the same terms?
3. Do you accept the 15 ALL-ON-MAIN rows as merged, given that "likely" is all the audit can show without hunk-by-hunk diffs?
4. Should the three wrong restore pointers be corrected in the record, and should the restore command be tested for the annotated tag?
5. Does the primary checkout row (`D:/Abhay/Ventures/OptionsForOptions2`, "removed (wt-rm)") need correcting?

## Not checked

- `git fetch origin` was not run. REPO has no `origin` remote, and the brief forbids fetching. The audit used the local `origin/main` (`e7df01ff5`). Figures are as of that commit. The record's figures are as of 2026-11-08. Classes can change as main moves.
- Hunks were not diffed. The "likely" rows need a hunk diff before "certain".
- The 23 worktree paths and the 2 "kept" paths on the owner's machine were not opened.
- The bundle `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle` was not opened (local drive path, outside REPO).
- The "merged via #665" rows (5 rows: `build/merge-preflight`, `docs/ic-e2e-audit-2026-11-07`, `fix/cfg-source-chips` and their remote copies, plus the worktree rows) were checked only as ancestors of origin/main. The PR itself was not checked (no `gh` run).
- The record's claim "re-checked against origin on 2026-11-08" was not checked, as REPO has no origin remote.
- The 23 worktree rows and 2 stash rows were checked as shas only.
- The restore command was not run (no writes allowed in REPO).
- Commit counts for restore routes (67 and 4) come from `git log A..B` in REPO at `e7df01ff5`.
