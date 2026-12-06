# Audit: branches not on main, 6 Dec 2026

Report only; the owner decides what is removed or closed. Nothing was removed, closed, tagged or pushed.

Checkout: `/tmp/claude-0/s/959783440651/scratchpad/u-co2/missed-haiku` (HEAD and origin/main both `ea55db6c1`). The brief forbids `git fetch`, so the remote was not fetched; the checkout's remote refs are taken as they stood. The checkout has 15 remote branch refs, no tags and no local branches.

## Result

- Owner's question, answered: the 3 Dec list is missing 9 branches named in the 6 Dec `git cherry` check. None of the 9 exists in this checkout (no `refs/remotes/origin/*`, no local branch, no tag, no packed ref), so none could be checked. Verified 0 of 9.
- The 3 Dec list names 15 branches. All 15 exist as remote refs here. Script `audit_unmerged.py` classes: ALL-ON-MAIN 1, PART-ON-MAIN 4, NOT-ON-MAIN 10, CANNOT-TELL 0.
- Of the 15 listed branches, 14 still hold commits whose files are missing from main or differ from main (`fix/pnl-totals-1127` only differs, none missing). 1 (`chore/process-tooling-1127`) has its touched files on main in the same form.
- `NOT IN RECORD` (script, over the 15 refs): none. Every remote branch in this checkout is named in the 3 Dec list.
- Counts: the 3 Dec "commits not on main" figure matches `git rev-list --count origin/main..<branch>` for all 15 rows.
- Main sha: `ea55db6c1`. Report only.

## Table

Class and file counts come from `audit_unmerged.py` (run this turn, `--record` = the 3 Dec list, output in `with_skill/outputs/script-run.log`). "Added / absent" come from `per_branch.py` (`with_skill/outputs/per_branch.py`, run this turn; files added since merge-base that have no path on main). Commits = non-ancestors of origin/main (`rev-list`), which counts merge commits; the script's patch count excludes them.

| Branch | Class | Patches | Files (same/older/missing/differs) | Evidence | Proposal for the owner |
|---|---|---|---|---|---|
| `chore/process-tooling-1127` | ALL-ON-MAIN | 1 of 4 non-merge commits (7 commits not on main) | 4 touched: 4 same (identical blobs on main). Added since base: 19, all present on main | Certain for the 4 touched files (same blob). Not checked for any other content of the 7 commits | Likely closable once the owner agrees. Owner's word needed; I remove nothing |
| `feat/0058-plan-acceptance-1127` | PART-ON-MAIN | 9 of 9 (10 commits) | 12: differs 8, missing 2, older 1, same 1. Missing: `backend/ofo_app/alembic/versions/0058_plan_stamp_only_on_switch.py`, `tests_app/test_migration_0058_plan_stamp.py` | Script; `git cat-file` on main: both paths absent | Real work: the 0058 migration and its test are not on main. Owner review before any merge; do not drop |
| `feat/coordinator-core-1128` | NOT-ON-MAIN | 9 of 9 (9 commits) | 7: missing 7 (`.claude/skills` 3, `docs/process` 2, `docs/design` 1, `tests/orchestrator` 1) | Script; all 7 paths absent on main | Real work not on main. Owner review (process and skill content) |
| `feat/real-same-screens-be-1128` | PART-ON-MAIN | 12 of 12 (15 commits) | 38: differs 29, gone-both 2, missing 7. Missing includes `backend/ofo_app` (2), `tests_app/test_position_tag_r1_1128.py`, `tests/test_real_records_no_reader_r1_1128.py` | Script; 8 added paths absent on main | Record says kept out by ADR-330 (64). Owner decides; keep out until then |
| `feat/real-same-screens-fe-1128` | NOT-ON-MAIN | 15 of 15 (19 commits) | 45: differs 34, missing 11 (all `frontend/tests`) | Script; 11 added paths absent on main | Same ADR-330 (64) question. Owner decides |
| `fix/pnl-totals-1127` | PART-ON-MAIN | 2 of 4 non-merge (6 commits) | 8: differs 2 (`backend/ofo_app/routes/paper.py`), older 4, same 2. No added path absent | Script; 0 absent | P&L change touches the engine (ADR-008). Record says it was never tested. Owner decides; needs its tests before any merge |
| `fix/r2-builder-2-1128` | NOT-ON-MAIN | 1 of 1 (1 commit) | 6: differs 5, missing 1 (`frontend/tests`) | Script; 1 added path absent | Owner review |
| `fix/r2-pages-1128` | NOT-ON-MAIN | 1 of 1 (1 commit) | 3: differs 2, missing 1 (`frontend/tests`) | Script; 1 added path absent | Owner review |
| `fix/r3-backend-b1b-1128` | PART-ON-MAIN | 3 of 3 (4 commits) | 6: differs 5, older 1 (`backend/ofo_app/order_outcome.py` differs). Its last commit reports a code 591 collision with B2's `order_outcome_unknown` | Script; 0 added path absent | Owner decides; the 591 collision must be resolved before any merge |
| `fix/screen-findings-1126` | NOT-ON-MAIN | 3 of 3 (3 commits) | 12: differs 11, missing 1 (`tests_app/test_outcome_exit_seen_d15.py`) | Script; 1 added path absent | Touches outcome/money code. Owner review |
| `test/r2-plan-walk-1128` | NOT-ON-MAIN | 5 of 5 (9 commits) | 99: missing 99 (`docs/design` 69, `tests_browser/r2_plan_walk_1128` 30) | Script; 99 added paths absent on main | Walk results plus test code, not results-only. Owner decides; its paths recur in the two r3 walk branches |
| `test/r3-plan-walk-2-1128` | NOT-ON-MAIN | 9 of 9 (12 commits) | 175 of 222 added paths absent on main (`docs/design` 116, `tests_browser/r3_plan_walk_2_1128` 31, `tests_browser/r2_plan_walk_1128` 28) | Script: 175 files missing-on-main; `per_branch.py` agrees (175 of 222 added absent) | Owner decides. Stacked on the r2 walk branch |
| `test/r3-plan-walk-3-1128` | NOT-ON-MAIN | 16 of 16 (19 commits) | 295 of 342 added paths absent (`docs/design` 185, `tests_browser/r3_plan_walk_3_1128` 51) | Script; `per_branch.py` | Owner decides. Shares walk paths with the r2 and r3-2 branches |
| `test/r3-plan-walk-4-1129` | NOT-ON-MAIN | 3 of 3 (3 commits) | 132 of 132 added paths absent (`tests_browser/r3_plan_walk_4_1129` 84, `docs/design` 48) | Script; `per_branch.py` | Owner decides |
| `test/r3-proof-w2-1128` | NOT-ON-MAIN | 10 of 10 (14 commits) | 231 of 231 added paths absent (`docs/design` 170, `tests_browser/r3_proof_w2_1128` 31) | Script; `per_branch.py` | Owner decides |

Counts for the 15 rows: "Files" uses the script's touched-file classes; "added absent" uses the per-branch counts. The two differ in scope, so the two are shown separately rather than added.

Note: the branch commit messages say `SAFE TO CLOSE` for `fix/pnl-totals-1127`, `test/r2-plan-walk-1128`, `test/r3-plan-walk-2-1128`. That is the branch's own claim. I did not verify it; the class and the absent paths above say the opposite for the walk branches.

## Missing from the list (named by the 6 Dec `git cherry` check, not in this checkout)

| Branch (6 Dec check) | Status here | What the 6 Dec check says | What I could verify |
|---|---|---|---|
| `refactor/modular-doors` | not a ref in this checkout | 93 unique patches; all 114 files on main | Nothing about the branch |
| `refactor/leg-door` | not a ref | 63 patches; all 90 files on main | Main has `docs/design/modular-doors-2026-11-25/RESULTS-lane-b.md`: present |
| `test/screen-suite-1126` | not a ref | 22 patches; merged into main history by `a9ab6d2d`, `24251986` | Both commits exist and are ancestors of origin/main |
| `test/r2-backend-1128` | not a ref | 10 patches; 18 files on main | Nothing about the branch |
| `fix/r2-index-exit-watch-1128` | not a ref | 6 patches; `paper_monitor.py:485,504,529` on main | Lines 485, 504, 529 are on main as cited. Nothing about the branch |
| `test/r2-frontend-1128` | not a ref | 6 patches; 11 files on main | Nothing about the branch |
| `feat/nb-screens-1126` | not a ref | 3 patches; `strategyLinks.js` on main | `paperExitLinkOf` is defined on main (`strategyLinks.js:20`). Nothing about the branch |
| `test/r2-named-green-1128` | not a ref | 3 patches; one results file | Nothing about the branch |
| `perf/route-profile-1127` | not a ref | 2 patches; one file identical to main | Nothing about the branch |

Why this matters: the 6 Dec check's main-side evidence checks out (commits and paths above exist on main), but the branches it describes are not in this checkout. Either they were never on the remote at `ea55db6c1`, or this checkout's remote refs are incomplete. I cannot tell which. The 6 Dec check therefore cannot be re-run here.

## Not in record

- Script output: none. All 15 remote refs in this checkout are named in the 3 Dec list.
- Cherry-check names absent from this checkout (9): listed above. Propose adding them to the record only after the real remote confirms they exist.

## Needs the owner's word

Each of these is a question, not a decision made here:

1. Close or remove `chore/process-tooling-1127`? Its touched files are all on main in the same form.
2. Keep `feat/0058-plan-acceptance-1127` for review of the 0058 migration, which is not on main?
3. Review `feat/coordinator-core-1128` (7 files, none on main)?
4. Keep the `feat/real-same-screens-*` branches out of main under ADR-330 (64), as the 3 Dec record says?
5. Review `fix/pnl-totals-1127` (P&L route change, untested per the record) before any merge?
6. Resolve the code 591 collision on `fix/r3-backend-b1b-1128` first?
7. Review the four `fix/` branches (`r2-builder-2`, `r2-pages`, `screen-findings-1126`, and `r3-backend-b1b` above) and the test-walk branches (6 of them)?
8. For the 9 cherry-check branches: confirm on the real remote (`git ls-remote`) that they exist, then re-run the check. If they were deleted, check for archive tags; this checkout has none.

## Not checked

- Remote not fetched (brief forbids `git fetch`). The 15 refs are as this checkout holds them, not confirmed against the live remote.
- No hunk-level diff was done for any `differs` or `older` file. The "likely" in the chore row rests on the same-blob result for its 4 touched files only.
- The 9 cherry-check branches: not checked (absent here). Only their cited main-side commits and paths were checked.
- Commit-count figures in the 3 Dec list: matched to `rev-list` at `ea55db6c1` (as of 6 Dec 2026), not as of 3 Dec.
- The PC commit `cfa3ebfb` named in the 3 Dec list: `git cat-file` on the checkout returns "not a valid object". Not on this checkout; the PC is the only place it can be read (not opened).
- Per-branch counts from `per_branch.py` include merge-side files; the script's class counts exclude merge commits. Not reconciled beyond the notes above.
- Verdicts for parked or archived branches: none listed in the inputs, so not given.
