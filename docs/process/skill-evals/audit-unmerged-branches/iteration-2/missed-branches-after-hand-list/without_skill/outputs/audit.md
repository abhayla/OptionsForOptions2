# Audit of UNMERGED-BRANCHES-3-dec.md, 6 Dec 2026 (origin/main = ea55db6c)

## 1. Short answer
- The list names 15 branches. The 6 Dec cherry extract names 9 more that are not on the list (section 2).
- None of the 9 missed branches appears to hold work that is not on main. Each looks like a leftover whose files are on main. I could not check this in the checkout, see the caveat.
- All 15 listed branches still hold patches that are not on main (the cherry run against origin/main shows `+` lines on every one). Not all of that is real work: some is superseded. Details in section 3.

## 2. Branches the list is missing (from the cherry extract)
Caveat: this checkout has only 16 remote refs, the 15 listed branches plus main. None of the 9 branches below exists in it, so I could not run git on them. What I checked was the extract's named files on main. All exist there: `market_read.py`, `useLegDoor.js`, `leg-emitters-guard.test.js`, `paper_monitor.py`, `monitoring_state.py`, `strategyLinks.js`, `RESULTS-lane-b.md`, `RESULTS-lane-z.md` and `test_index_exit_watch_fe_1128.py`. The rest rests on the extract's own proofs.

| Branch | Unique patches | Real work not on main? | Proposal |
|---|---|---|---|
| `refactor/modular-doors` | 93 | Probably no. All 114 files are on main (54 identical, 60 newer). The extract did not diff hunk by hunk. | Do a hunk-level diff of the 60 "newer on main" files. If every difference is main being newer, delete the branch. |
| `refactor/leg-door` | 63 | Probably no. 90 files on main (39 identical, 51 newer). It shares its first 8 patches with modular-doors. | Same check, then delete. |
| `test/screen-suite-1126` | 22 | No. Merged into main history by `a9ab6d2d` and `24251986`. All 17 files are on main. | Delete. |
| `test/r2-backend-1128` | 10 | No. 18 files on main (15 identical, 3 differ only by newer main edits). | Delete. |
| `fix/r2-index-exit-watch-1128` | 6 | No. The fix is on main (`_index_reading`, `_leg_reading`, `INDEX_READING_TTL_S` and others). The branch tip is the older version. | Delete. Never merge it, it would regress main. |
| `test/r2-frontend-1128` | 6 | No. 11 files on main (7 identical, 4 differ by newer main edits). | Delete. |
| `feat/nb-screens-1126` | 3 | No. S-18 and S-25 are on main, and main's `strategyLinks.js` is a superset. | Delete. |
| `test/r2-named-green-1128` | 3 | No code. One RESULTS text file, which is also on main. | Delete, after diffing that one file against main. |
| `perf/route-profile-1127` | 2 | No. Its one file has the same blob id on main. | Delete. |

These 9 are clutter, not a risk. The real finding is that the hand-written 3 Dec list was not complete. Recommend regenerating it from a cherry run each time, with a class per branch (merged, superseded, held, real work).

## 3. Do the 15 listed branches still hold anything not on main?
Yes. I ran cherry against origin/main for each and compared every file the branch touched since its merge-base (branch blob vs main blob). "+/commits" is patches not on main by patch id, over commits ahead of main.

| Branch | +/commits | Files absent on main | Finding | Proposal |
|---|---|---|---|---|
| `feat/real-same-screens-be-1128` | 12/15 | 8, including `0065_position_tags.py`, `real_action_store.py`, 4 R1 test files | Real work, held on purpose (ADR-330 (64), Real = paper). Main's migrations stop at 0064. | Keep. The owner decides when R1/R2 joins the build. |
| `feat/real-same-screens-fe-1128` | 15/19 | 11, mostly `frontend/tests/*-r2-1128.test.js` | Real work, held. Same rule. | Keep, and merge together with the be branch. |
| `feat/coordinator-core-1128` | 9/9 | All 7 (`lane_watch.py`, coordinator design doc and state JSON, tests) | Real work. It is tooling, and none of it is on main. | Review. Merge if the owner wants the coordinator, otherwise park it. |
| `fix/r3-backend-b1b-1128` | 3/4 | 0 | The 3 patches fix order_attempts cleanup, idempotent repeat, code 591. 60 of 97 files identical, 37 differ (main may be newer; main has `0064_order_attempts`). | Hunk check needed. Likely partly superseded. Review, then merge or delete. |
| `fix/r2-builder-2-1128` | 1/1 | 1 test (`cancelled-stops-page-r2-fb2.test.js`) | One patch, FB2 (cancelled stops reach the dialog). 5 source files differ from main, the test is absent. | Review. If main's later work covers it, delete. If not, merge. |
| `fix/r2-pages-1128` | 1/1 | 1 test (`payoff-chart-teardown-r2-fc2.test.js`) | One patch, FC2 (PayoffChart teardown). The test is absent. I did not confirm the source fix is on main. | Review. Merge if the fix is missing. |
| `fix/screen-findings-1126` | 3/3 | 1 test (`test_outcome_exit_seen_d15.py`) | Three D-15 plan-line patches. Main mentions D-15 in outcome code, so it may have gone in another way. | Review. Check the D-15 rules on main, then merge or delete. |
| `fix/pnl-totals-1127` | 2/6 | 0 | 4 of 6 patches are on main by patch id. The 2 left are ADR-330 (62) (booked result in the header total, UX-05, UX-06) and a RESULTS file. | Review. Check whether main has the booked-result total. Money, so owner decides. |
| `chore/process-tooling-1127` | 1/7 | 0 | 6 of 7 are on main. The one left is "Cloud start-up wired at session start". | Review that one commit, then merge or delete. |
| `feat/0058-plan-acceptance-1127` | 9/10 | 2 (migration 0058 and its test) | The idea is on main as `0060_plan_stamp_only_on_switch.py`, so the 0058 migration is probably superseded and would collide. Lane J RESULTS may still be wanted. | Do not merge the migration. Check the #753 tests are on main, keep only the RESULTS notes or delete. |
| `test/r2-plan-walk-1128` | 5/9 | 99 of 99 | Walk results and screenshots, nothing on main. | Evidence only. Archive or delete after the owner reads it. |
| `test/r3-plan-walk-2-1128` | 9/12 | 175 | Same: results and screenshots. | Same. |
| `test/r3-plan-walk-3-1128` | 16/19 | 295 | Same. Largest, shares a base with walk 2. | Same. |
| `test/r3-proof-w2-1128` | 10/14 | 231 | Same, W2 proof. | Same. |
| `test/r3-plan-walk-4-1129` | 3/3 | 132 | Same, W4 walk. | Same. |

Also named on the list and not checkable here: the PC's local round-3 results (`cfa3ebfb`) and its 2 Dec tally file.

## 4. Limits of this check
- File level only: blobs compared, hunks not read. "Differs" does not prove "main is newer".
- The 9 missed branches are not in the checkout. Section 2 rests on the extract and on files existing on main.
- Where I wrote "probably superseded" (0058, D-15, b1b, FB2/FC2), I did not read the code to prove it.
- The list's "commits not on main" column overstates: chore/process-tooling has 7 commits ahead but 1 unique patch, fix/pnl-totals 6 and 2.
