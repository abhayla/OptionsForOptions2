# Cleanup check: branch-cleanup-2026-11-07.md (8 Nov 2026)

Report only; the owner decides what is removed, closed or re-tagged. Nothing was removed, tagged or fetched.

## Result
- No, not all 445 rows are merged. **414 rows are on main; 31 rows are not.** The 31 are only restorable from an archive tag.
- 414 rows have proof "ancestor of origin/main". I checked each sha in the checkout: all 414 are ancestors of ef18093b (PR #665 merge, the newest main commit in the checkout). Of these: 368 local deleted, 23 worktrees removed, 16 remote deleted, 5 merged via #665 (3 local, 2 remote), 2 kept (local `main`, `origin/main`).
- 31 rows have proof "tag ... on origin" (not an ancestor of main): 9 local, 20 remote, 2 stashes. None of these shas exist in the checkout, so none could be checked for content on main.
- The header "Rows without a proof: 0" is true, but "proof" is not "merged". The record's Category column says CONTAINED for 15 of the 31 tag rows, which their proof does not show.
- main reference: the checkout has no `origin/main` and no remote (detached HEAD e7df01ff; I took ef18093b as the main tip). `git fetch` was not allowed, so the audit script could not run (it stops with "no such ref: origin/main").

## Table
| Group | Rows | Proof | On main? | Evidence |
|---|---|---|---|---|
| ancestor of origin/main | 414 | ancestor | Yes (checked) | every sha is an ancestor of ef18093b |
| tag only, category ARCHIVE | 16 (15 remote, 1 local) | tag on origin | No | sha absent from checkout |
| tag only, category CONTAINED | 15 (8 local, 5 remote, 2 stash) | tag on origin | Unknown | sha absent; label unproven |
| Total | 445 | | 414 yes / 31 no or unknown | |

## Still kept
- Work that is not on main and is held only by archive tags: the 31 rows above. Names: six remote `build/*` (255-never-split, 338-353-gate-fixes, 352-1-next-day, W-124-a3-chain, c4-row-31b, fix-381-257), `docs/gclive-2026-10-30`, eight `gc6/*` (380-2, 422-freeze-types, dup-tag, instr-fresh, kill-switch, mkt-hours, net-roundtrip, token-return), `live/2026-10-30`, four `fix/live-*` branches, local `fix/611-positions-scroll` and `fix/live-spot-at-space`, and two stashes (2026-10-24, 2026-10-08).
- "kept" in the Action column is only `main` and `origin/main`. No other branch or stash is kept as a live ref.

## How to get a removed branch back
- Ancestor rows (414): the commit is inside main; recreate with `git branch <name> <sha>` using the sha in the record (all 414 shas are present in the checkout's history).
- Tag rows (31): `git fetch origin refs/tags/<tag>:refs/heads/<name>`, as the record says; for a stash, fetch the tag and then `git stash apply <sha>`. Second route: the bundle `D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle` (I could not open it).
- **Restore is unconfirmed.** `git ls-remote --tags origin` was not run (no remote in the checkout), so no tag has been seen with its sha.
- **Four tags are shared by several rows with different shas, and a tag points at one sha.**
  - `archive/2026-11-07/live/2026-10-30` is the proof for 11 rows with 6 different shas (c3a396efd252, 4ef2df459b7d, e869768159e1, a8c76b819dd8, 730d289d38e6, ad28933834bc). At most one is the tag's own sha; the rest are restorable only if they are ancestors of it. (`fix/live-spot-at-space` has its own tag.)
  - `archive/2026-11-07/gc6/dup-tag` covers e258e4c790cb and ed3e020d2d79.
  - `archive/2026-10-29/gc6/execute-review` covers 1150788c0512 and 1520cbef390d.
  - `archive/2026-11-07/docs/gclive-2026-10-30` covers one sha twice (local and remote): fine.
  These need the tag's real sha before the record can say "restorable".

## Not in record
Could not be run: the script needs `origin/main` and remote refs, which this checkout lacks. So I cannot say whether remote branches exist that the record never names. Count: unknown.

## Needs the owner's word
- Sign off "445 merged"? Recommendation: no; sign off "414 merged, 31 archived-only (restore unconfirmed)" instead.
- Run `git fetch origin` and `git ls-remote --tags origin`, then confirm each of the 18 distinct tags points at its row's sha, before the 31 deletions count as restorable?
- Re-label the 15 CONTAINED-with-tag rows (no proof they are on main), or diff their files against main to prove it?
- Worktree rows (23): the tip is on main, but uncommitted files in those worktrees are not recorded. Accept that or not?

## Not checked
- The tags and the bundle (no remote, no fetch).
- Whether the files of the 31 tag-only branches are already on main (shas absent).
- Remote branches missing from the record.
- Hunk-level content of any row; "on main" here means commit ancestry only.
