# Check of the GC-MERGE1 branch clean-up record (branch-cleanup-2026-11-07.md)

Checked 8 Nov 2026 against the checkout given (origin/main = e7df01ff52f3). Method: every one of the 445 rows was
tested with `git merge-base --is-ancestor <sha> origin/main`; each named archive tag was looked up and the row sha
tested against it; unmatched commits were compared with `git cherry origin/main <sha>` (patch equivalence).

## 1. Is it true that all 445 rows are merged? No.

- The row count (445) and "rows without a proof: 0" are correct: every row has a proof text and every sha exists.
- **414 rows** are true ancestors of origin/main (368 local, 16 remote, 23 worktree, 3 local + 2 remote "merged via
  #665", and the 2 kept main rows). Those are merged.
- **31 rows are NOT ancestors of origin/main.** Their proof is an archive tag, not main:
  - **16 rows (15 distinct commits) hold work that is not on main** (cherry shows unique patches). Category ARCHIVE, so
    the record does not claim "merged" for them, but the header and the question ("all merged") are wrong for them.
    Unique patches ahead of main: `docs/gclive-2026-10-30` 19 (local + remote copy), `build/255-never-split` 9,
    `build/338-353-gate-fixes` 7, `build/352-1-next-day` 3, `build/W-124-a3-chain` 10, `build/c4-row-31b` 13,
    `build/fix-381-257` 4, `gc6/380-2` 16, `gc6/422-freeze-types` 11, `gc6/dup-tag` 5, `gc6/instr-fresh` 3,
    `gc6/kill-switch` 13, `gc6/mkt-hours` 8, `gc6/net-roundtrip` 6, `gc6/token-return` 3 (remote branches, deleted).
  - **15 rows are labelled CONTAINED but are not ancestors**: `fix/611-positions-scroll`, `fix/live-spot-at-space`,
    `fix/live-checker-target-q`, `fix/live-paper-cold-hold`, `fix/live-paper-no-iv`, `fix/live-paper-pause-as-of`,
    `fix/live-target-in-pushes` (local, plus 4 remote copies), `live/2026-10-30` (local and remote), and the 2 stashes.
    `git cherry` shows 0 unique patches for each: their changes are on main under other hashes (squash/rebase), so
    "contained" holds by content, but the proof is a tag, not ancestry.
- Weak detail in the record: the CONTAINED `fix/live-*` rows cite tag `archive/2026-11-07/live/2026-10-30`; they are
  ancestors of that tag, but its tip is a different commit. Same for `gc6/kill-switch` and `gc6/mkt-hours` (tag
  `archive/2026-10-29/gc6/execute-review`, annotated, commit c3e5aea36e6e) and `gc6/token-return` (tag `gc6/dup-tag`).
  Each tag does contain the commit, so nothing is lost.

## 2. Is anything still kept?

- Kept branches: 2 rows, `main` (local, 4119c8c5f2e9) and `origin/main` (69a2e9847e79 in the record). Both are ancestors
  of today's origin/main (e7df01ff52f3), which has moved on (e.g. the #665 merge and later commits).
- Kept as archive tags: 21 `archive/*` tags exist and cover the 31 non-ancestor rows. All 15 unmerged commits are
  reachable from a tag. These tags (and the bundle on D:, which I cannot open from here) are the only copy of that work.
- So yes: 15 commits of unmerged work are still kept, unreviewed and not on main. Dropping or merging them is an open
  decision.
- Worktrees: all 23 removed; stashes: 2 dropped after tagging (both content-equal to main).

## 3. How to get a removed branch back

- Rows with proof "ancestor of origin/main" (414): no tag exists. The commit is in main's history, so
  `git branch <name> <sha>` with the row's 12-character sha (all 445 shas resolve in this checkout).
- Rows with an archive tag: the record's `git fetch origin refs/tags/<tag>:refs/heads/<name>` gives the right branch only
  when the tag's tip is the branch's own commit (the "ok" rows, e.g. `archive/2026-11-07/build/255-never-split`). For
  the 8 commits whose tag tip differs (`fix/live-*`, `gc6/kill-switch`, `gc6/mkt-hours`, `gc6/token-return`) that
  command would give the tag's tip, not the branch's. Use `git branch <name> <sha>` from the record instead.
- Stashes: `git stash store -m "<note>" <sha>` with the commit (a2561efab1fe, 8780e7c634c0).
- Fallback: the bundle `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle` (not verified by me).
- Do not delete the archive tags before deciding on the 15 unmerged commits.

## Recommendation
Do not sign off as "all merged". Sign off as "414 merged, 15 merged by content only, 16 rows (15 commits) archived
unmerged", and fix the restore line in the record.
