# Remote branches that still hold patches not on the catch-up tip, 3 Dec 2026

Base: b089f90a9 (tip of release/main-catchup-1203, the main catch-up, before its last docs commit). Every remote
branch was compared with it. Only branches with at least one patch not on the base are listed (15 of 123).
Commands, run in a clone with the remote branches: `git cherry b089f90a9 <tip>` (count of lines starting with +),
`git merge-base b089f90a9 <tip>`, `git diff --name-only <merge-base> <tip>` for the files the branch's own commits
touch, then for each such file `git rev-parse b089f90a9:<file>` against `git rev-parse <tip>:<file>`.

Columns: patches = patches not on the base (git cherry); touched = files the branch's own commits touch; differ =
of those, files that exist on both sides with different content; missing = files that exist on the branch and not at
all on the base.

| branch | tip | last commit | patches | touched | differ | missing | tip commit subject |
|---|---|---|---|---|---|---|---|
| chore/process-tooling-1127 | 77ff726ad | 2026-11-27 | 1 | 27 | 9 | 0 | Cloud start-up wired at session start (cloud only); results and harvest note for Lane P1 |
| feat/0058-plan-acceptance-1127 | f963ab6c2 | 2026-11-27 | 9 | 12 | 9 | 2 | Lane J RESULTS (side branch): 0058 final review SHIP; two deferred rows from it |
| feat/coordinator-core-1128 | 275994da6 | 2026-11-29 | 9 | 7 | 0 | 7 | Lane CC: design and lessons: no session can wake itself (coordinator's facts of 29 Nov) |
| feat/real-same-screens-be-1128 | 60f0f0efc | 2026-11-29 | 12 | 37 | 29 | 8 | Lane R1: the kinds statement stays byte-identical to B3's prefetch copy; tags read by their own statement; cei |
| feat/real-same-screens-fe-1128 | 8ddf15958 | 2026-11-29 | 15 | 45 | 34 | 11 | Lane R2: leftovers: add title by kind, builder real unknown outcome, confirmKind pass-through, Alerts done lin |
| fix/pnl-totals-1127 | 4c82c88b7 | 2026-11-27 | 2 | 64 | 33 | 0 | Lane L RESULTS: SAFE TO CLOSE, final status |
| fix/r2-builder-2-1128 | 3b9b1b930 | 2026-11-28 | 1 | 6 | 5 | 1 | Lane FB2: cancelled stops from the order reply reach the dialog and the page, outcomeLoading to PlanWatch, the |
| fix/r2-pages-1128 | 8f3310625 | 2026-11-28 | 1 | 3 | 2 | 1 | Lane FC2: chart teardown fixed: PayoffChart does no chart work after unmount or without a document |
| fix/r3-backend-b1b-1128 | dfc8df5b9 | 2026-11-28 | 3 | 97 | 30 | 0 | Lane B1b: the saved-but-list-unread sentence of RA2 takes code 591 (590 belongs to B2's order_outcome_unknown: |
| fix/screen-findings-1126 | 92a13ce77 | 2026-11-27 | 3 | 12 | 11 | 1 | D-15 plan line round 2: no line after any exit in the order history, one match per plan leg, pinned side/units |
| test/r2-plan-walk-1128 | 639cddb38 | 2026-11-28 | 5 | 99 | 0 | 99 | TG: W-09 evidence and correction, hand-over to TG2, SAFE TO CLOSE |
| test/r3-plan-walk-2-1128 | 9416fccd8 | 2026-11-28 | 9 | 286 | 46 | 175 | TG2: final STATUS, hand-over list, set-up notes, SAFE TO CLOSE |
| test/r3-plan-walk-3-1128 | 0e0a1ea9e | 2026-11-29 | 16 | 406 | 46 | 295 | Lane W3: final pass on 6cb539f11 (coordinator's 07:06 list), row 55 corrected, RESULTS |
| test/r3-plan-walk-4-1129 | ab8966a25 | 2026-11-29 | 3 | 132 | 0 | 132 | Lane W4: W-30 steps 2 to 6 walked on 3f0c90a00, final STATUS |
| test/r3-proof-w2-1128 | 4eb860c74 | 2026-11-29 | 10 | 231 | 0 | 231 | Lane W2: Sunday walk on 6cb539f11 (I-41 re-buy, I-182, I-205 missing row, I-91, I-191) |

Not visible from here: any work that exists only on another machine (a local commit never pushed).
