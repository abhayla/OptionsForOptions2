# Check of branch-cleanup-2026-11-07.md (8 Nov 2026)

## Short answer
No. Not all 445 rows are merged. 414 are provably on main. 31 are not on main and rest only on archive tags on origin. Two rows are intentionally kept (local `main`, `origin/main`). Sign-off should wait for the fixes below.

## Method
Counted the 445 table rows by Proof column. Then, in the given checkout (HEAD e7df01ff, a merge of origin/main of 8 Nov, 4629 commits; it has no remote, no tags, one ref), ran `git cat-file -e` and `git merge-base --is-ancestor <sha> HEAD` for every row sha (script: outputs/check.py).

## Is every row merged?
| Group | Rows | Evidence |
|---|---|---|
| Proof "ancestor of origin/main" (incl. 5 MERGE rows via #665) | 414 | all 414 shas exist in the checkout and are ancestors of HEAD: confirmed |
| Proof "tag ... on origin" | 31 | none of their commits exist in the checkout (27 distinct shas missing), so none is in main's history |

The 31: 16 ARCHIVE rows (remote `origin/build/*`, `origin/gc6/*`, `docs/gclive-2026-10-30` local and remote), 13 rows labelled CONTAINED but proved only by a tag (`live/2026-10-30`, `fix/live-*` local and remote, `fix/611-positions-scroll`), and 2 stashes labelled CONTAINED, "dropped after tag". The header says "Rows without a proof: 0" and the CONTAINED label reads as merged. For these rows the "proof" is only that a tag exists on origin. The goal contract (docs/process/goal-contract-GC-MERGE1-2026-11-07.md, section 0 rule 4) allows an archive tag as a reason to delete, so the deletion was permitted, but these are archived, not merged. The CONTAINED label on the 13 tag-backed rows is unproven (a cherry or merge-tree check, if done, is not recorded). I could not check the tags themselves: the checkout has none and no origin.

## Is anything still kept?
- Rows with action "kept": 2 (`main` local, `origin/main`). No other live ref is kept.
- Unique, unmerged work survives only inside the 31 rows above, as archive tags on origin, plus the bundle on D: (`D:/Abhay/scratch/gc-merge1/all-refs-2026-11-07.bundle`, required by contract section 0 rule 2; not reachable from here, so its existence and `bundle verify` result are unconfirmed).
- No stash or worktree is kept (2 stashes dropped, 23 worktrees removed).

## Tag problems that affect getting work back
A tag points at one commit. In the record:
- `archive/2026-11-07/live/2026-10-30` is the proof for 7 different shas (`live/2026-10-30` ad28933834bc plus 6 `fix/live-*` tips; most also remote). One tag cannot restore several different tips unless they are all ancestors of the tagged commit; unverified.
- `archive/2026-10-29/gc6/execute-review` is the proof for `gc6/kill-switch` (1150788c0512) and `gc6/mkt-hours` (1520cbef390d): two shas, one tag.
- `gc6/token-return` (ed3e020d2d79) cites the `gc6/dup-tag` tag, while `gc6/dup-tag` is e258e4c790cb: two shas, one tag.
- The 10-29 tag predates the run; it was not created by it.
Check on origin: `git merge-base --is-ancestor <sha> <tag>` for each of the 31 shas.

## How to get a removed branch back
1. Merged rows (414): the commit is in main. Recreate the name at the recorded sha: `git branch <name> <sha>`.
2. Archived rows (31): the record's command works where the tag name matches that branch: `git fetch origin refs/tags/<tag>:refs/heads/<name>` (tag exactly as in the Proof column). For the shared-tag cases, fetch the tag, then confirm `git rev-parse <name>` equals the recorded sha; if not, use the bundle.
3. Otherwise, or if a tag is missing: from the bundle, `git bundle list-heads <bundle>` for the names, then `git fetch <bundle> refs/heads/<name>:refs/heads/<name>` (remote branches appear as `refs/remotes/origin/<name>`).
4. Stashes: fetch the tag, then `git stash store -m "restored" <sha>`.

## Recommended before sign-off
1. Relabel the 13 tag-backed CONTAINED rows as ARCHIVE; change "Rows without a proof: 0" to say 31 are archive-only, not merged.
2. On origin, verify each of the 31 shas is reachable from its named tag (or add one tag each) and fix the 3 shared-tag cases.
3. Run `git bundle verify` on the D: bundle and record the result.
