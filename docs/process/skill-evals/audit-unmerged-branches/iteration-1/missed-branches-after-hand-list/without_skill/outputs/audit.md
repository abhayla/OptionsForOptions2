# Audit of UNMERGED-BRANCHES-3-dec.md, 6 Dec 2026 (main at ea55db6c1)

## Where the list stands
- The 3 Dec list names 15 branches. The 6 Dec cherry check names 9 branches. No branch is on both, so all 9 are missing from the list.
- The list was a hand list built from the question "what was left out of the 2 Dec tested build". It never asked "which branches have patches not on main by patch id". It cannot be trusted as complete.
- The 9 missing branches hold no real unique work that I can find. Every file they touch is on main, and the claims I re-checked against main's files at HEAD hold (details below).
- Limits: this checkout has no branches or remotes, so I could not rerun the cherry check or look at the 15 listed branches. I did not re-judge the 15 listed branches. The list's "PC local round-3 results (cfa3ebfb)" line cannot be checked here: that commit is not in this checkout.

## The 9 missing branches
| Branch | Real work not on main? | Proposal |
|---|---|---|
| `refactor/modular-doors` (93 patches) | No, as far as the check shows. All 114 files on main (54 identical, 60 newer on main). Caveat: the check says "not diffed hunk by hunk", so "newer on main" is by file, not proven line by line. Spot check: `market_read.py`, `useLegDoor.js`, `leg-emitters-guard.test.js`, `RESULTS-lane-b.md` exist on main. | Add to the list as "superseded". Before deleting, run one hunk diff of the 60 "newer" files against the branch tip. Delete if only main's later edits show. |
| `refactor/leg-door` (63) | No. 90 files on main (39 identical, 51 newer). Shares 8 patches with modular-doors. Same hunk caveat. | Same diff pass as above, then delete. |
| `test/screen-suite-1126` (22) | No. All 17 files on main. `a9ab6d2d` and `24251986` are both ancestors of HEAD (checked with merge-base --is-ancestor). Patch ids differ because of rebase or squash. | Delete. |
| `test/r2-backend-1128` (10) | No. 18 files on main, 3 differ only by newer main edits. `tests_app/test_alert_reason_words_r2_1128.py` exists. | Delete. |
| `fix/r2-index-exit-watch-1128` (6) | No. The fix is on main and newer. I found `_index_reading` (paper_monitor.py:485), `_leg_reading` (:504), `_index_pass` (:529), `INDEX_READING_TTL_S` (monitoring_state.py:60), `read_readings` (:456), `ExitsPublisher` (:583), and the three test files. Line numbers match the check. `60d577cd` is an ancestor of HEAD. The branch tip is the older version, so merging it would go backwards. | Do not merge. Delete. |
| `test/r2-frontend-1128` (6) | No. 11 files on main, 4 differ by newer main edits. `frontend/tests/paper-alerts.r2-1128.test.js` exists. | Delete. |
| `feat/nb-screens-1126` (3) | No. `paperExitLinkOf` is at `frontend/src/lib/strategyLinks.js:20`, which the branch lacks, so main is ahead. The other cited lines (HomeOverviewPage.vue:151, PaperBookPanel.vue:83) I did not re-open. | Delete. |
| `test/r2-named-green-1128` (3) | Almost none. The branch changes only `RESULTS-lane-z.md`. Main's copy of that file does not contain the "42 named green, 27 failed / 8090 passed" text. But the same result is on main in `docs/design/next-batch-2026-11-26/RESULTS-lane-te.md` (lines 1 and 93: 27 failed, 8090 passed, items 1-42 PASS). The numbers are kept; only the lane-z wording is not. | Owner's choice. I recommend delete. Alternative: cherry-pick the 3 docs patches if lane-z must carry the line. |
| `perf/route-profile-1127` (2) | No. Its one file is byte-identical to main (same blob id per the check); `RESULTS-lane-q1.md` is on main. | Delete. |

## Proposals
1. Add these 9 to the list now, marked "superseded, on main", so the list is complete as of 6 Dec.
2. With the owner's word, delete 7 branches now: screen-suite, r2-backend, r2-index-exit-watch, r2-frontend, nb-screens, route-profile, r2-named-green. Keep modular-doors and leg-door until one hunk diff of the "newer on main" files is done, then delete them too.
3. Build the list from `git cherry origin/main <branch>` over every remote branch, not by hand from the build. Log it in `docs/process/friction-log.md` (the hand list missed 9 of 24 branches).
4. Not covered: the 15 listed branches were not run through cherry. Some may also be superseded. Example: the list says `fix/pnl-totals-1127` was "never tested", yet `RESULTS-lane-z.md` line 55 names pnl-totals inside the tagged build. Run the same cherry plus content check on those 15 before the owner decides on any.
