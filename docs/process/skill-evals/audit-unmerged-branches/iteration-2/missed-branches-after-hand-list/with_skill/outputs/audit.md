# Audit of UNMERGED-BRANCHES-3-dec.md, morning of 6 Dec 2026

Report only; the owner decides what is removed or closed. Nothing was removed, closed, tagged or pushed.

## Result
- main = origin/main `ea55db6c1` (as in the checkout; I did not fetch, see Not checked).
- The 3 Dec list names 15 branches. The script found all 15 still not merged into main: ALL-ON-MAIN 1, PART-ON-MAIN 4, NOT-ON-MAIN 10, CANNOT-TELL 0.
- The list misses 9 branches (the 6 Dec cherry extract names them). The script printed no `NOT IN RECORD` line because none of the 9 exists as a ref in this checkout (it holds only the 15 branches plus main), so I could not run the script on them. Their figures come from the cherry file, with the main-side facts re-checked by me where noted.
- Second question: yes. 14 of the 15 listed branches still hold something not on main; only `chore/process-tooling-1127` is fully on main.

## Table (listed branches; script output against origin/main ea55db6c1)
| Branch | Class | Patches (no equivalent / total) | Files | Evidence | Proposal for the owner |
|---|---|---|---|---|---|
| chore/process-tooling-1127 | ALL-ON-MAIN | 1 of 4 (list said 7) | same 4 | cherry shows 3 of 4 patches have equivalents on main; the other (77ff726a) touches only files identical on main | Can go once you agree (certain: same file content) |
| feat/0058-plan-acceptance-1127 | PART-ON-MAIN | 9 of 9 | differs 8, missing 2, older-on-main 1, same 1 | e.g. `backend/ofo_app/alembic/versions/0058_plan_stamp_only_on_switch.py` missing on main | Keep; needs review and your word |
| feat/coordinator-core-1128 | NOT-ON-MAIN | 9 of 9 | missing 7 | all adds: `.claude/skills/lanes/lane_watch.py`, `LESSONS-TO-CHECKS.md`, `state.example.json`, `tests/orchestrator/test_lane_watch_flags.py`, two coordinator docs/state files, `RESULTS-lane-cc.md` | Keep; process tooling, needs review |
| feat/real-same-screens-be-1128 | PART-ON-MAIN | 12 of 12 (list said 15) | differs 29, missing 7, gone-both 2 | e.g. `backend/ofo/errors/explanations.py` differs | Keep; held by the owner's rule ADR-330 (64) |
| feat/real-same-screens-fe-1128 | NOT-ON-MAIN | 15 of 15 (list said 19) | differs 34, missing 11 | e.g. `RESULTS-lane-r2.md` differs | Keep; same rule |
| fix/pnl-totals-1127 | PART-ON-MAIN | 2 of 4 (list said 6) | differs 2, older-on-main 4, same 2 | `backend/ofo_app/routes/paper.py` differs | Likely mostly superseded; hunk-by-hunk diff of the 2 files needed before any decision |
| fix/r2-builder-2-1128 | NOT-ON-MAIN | 1 of 1 | missing 1, differs 5 | missing: `frontend/tests/cancelled-stops-page-r2-fb2.test.js`; differs: `SaveDraftBar.vue`, `sharedStateText.js`, `StrategyBuilderPage.vue`, builder test, RESULTS-lane-fb2.md | Keep; review |
| fix/r2-pages-1128 | NOT-ON-MAIN | 1 of 1 | missing 1, differs 2 | missing: `frontend/tests/payoff-chart-teardown-r2-fc2.test.js`; differs: `PayoffChart.vue`, RESULTS-lane-fc2.md | Keep; review |
| fix/r3-backend-b1b-1128 | PART-ON-MAIN | 3 of 3 (list said 4) | differs 5, older-on-main 1 | `backend/ofo_app/order_outcome.py` differs | Likely superseded (cherry file says later B1b commits are on main), not diffed; review |
| fix/screen-findings-1126 | NOT-ON-MAIN | 3 of 3 | differs 11, missing 1 | `backend/ofo/outcome/money.py` differs | Keep; review (money code) |
| test/r2-plan-walk-1128 | NOT-ON-MAIN | 5 of 5 (list said 9) | missing 99 | walk results and test code | Owner: archive or merge |
| test/r3-plan-walk-2-1128 | NOT-ON-MAIN | 9 of 9 (list said 12) | missing 175 | same | same |
| test/r3-plan-walk-3-1128 | NOT-ON-MAIN | 16 of 16 (list said 19) | missing 295 | same | same |
| test/r3-plan-walk-4-1129 | NOT-ON-MAIN | 3 of 3 | missing 132 | same | same |
| test/r3-proof-w2-1128 | NOT-ON-MAIN | 10 of 10 (list said 14) | missing 231 | same | same |

The "commits not on main" column of the 3 Dec list is stale for 8 branches (counts dropped); it needs rewriting.

## Not in record (9 branches the list misses)
| Branch | Unique patches | Real work not on main? | Proposal |
|---|---|---|---|
| refactor/modular-doors | 93 | Likely none. Cherry file: all 114 touched files on main (54 identical, 60 newer). I confirmed on main: `backend/ofo_app/market_read.py`, `frontend/src/composables/useLegDoor.js`, `frontend/tests/leg-emitters-guard.test.js` exist. Not diffed hunk by hunk | Add row "on main by content, not by patch"; archive tag then delete, on your word |
| refactor/leg-door | 63 | Likely none. 90 files on main (39 identical, 51 newer). Confirmed `docs/design/modular-doors-2026-11-25/RESULTS-lane-b.md` on main | Same; cut from modular-doors, decide both together |
| test/screen-suite-1126 | 22 | None found. Confirmed `a9ab6d2d` and `24251986` are both ancestors of origin/main. 17 files on main (12 newer) | Add row; delete on your word |
| test/r2-backend-1128 | 10 | Likely none. 18 files on main (15 identical, 3 differ by newer main edits) | Same |
| fix/r2-index-exit-watch-1128 | 6 | None found. Confirmed on main: `paper_monitor.py:485 _index_reading`, `:504 _leg_reading`, `:529 _index_pass`; `monitoring_state.py:60 INDEX_READING_TTL_S`, `:456 read_readings`, `:583 ExitsPublisher`; the 3 named test files exist. Branch tip is the older version | Add row; delete on your word |
| test/r2-frontend-1128 | 6 | Likely none. 11 files on main (7 identical, 4 differ by newer main edits) | Same |
| feat/nb-screens-1126 | 3 | Likely none. Confirmed `paperExitLinkOf` at `frontend/src/lib/strategyLinks.js:20` and the S-18 comment at `HomeOverviewPage.vue:151`. The cherry file puts S-25 at `PaperBookPanel.vue:83`; the file is `frontend/src/components/strategy/PaperBookPanel.vue`, line not checked | Add row; delete on your word |
| test/r2-named-green-1128 | 3 | Results text only. Its one file `RESULTS-lane-z.md` is on main (blob 1ed9c613). I did not compare it with the branch copy, so whether the "42 green; 27 failed / 8090 passed" figures are the same is unchecked | Check blob equality, then delete on your word |
| perf/route-profile-1127 | 2 | None per the cherry file (one file, same blob id on both). Not re-checked: branch absent here | Add row; delete on your word |

Net: for none of the 9 did I find a file missing from main. My own checks cover the named functions, files and ancestor commits above; the rest rests on the cherry file's comparison.

## Needs the owner's word
1. Delete `chore/process-tooling-1127` (all content on main)?
2. Archive-tag then delete the 9 missed branches, after their rows are added to the list?
3. Keep, merge or archive the 5 test walk/proof branches (about 930 files not on main, all walk output and test code)?
4. For `fix/pnl-totals-1127` and `fix/r3-backend-b1b-1128`: commission a hunk-by-hunk diff to see whether main replaced them?
5. Review order for the code branches: feat/0058-plan-acceptance-1127, feat/coordinator-core-1128, fix/r2-builder-2-1128, fix/r2-pages-1128, fix/screen-findings-1126.
6. The list's last line (PC local results, commit cfa3ebfb and the 2 Dec tally) is in no ref here; nothing in this checkout confirms it.

## Not checked
- No `git fetch` (barred in this run); refs are as in the checkout at main `ea55db6c1`. The 9 missed branches have no ref in it, so the script could not read them. A branch the script did not print is not thereby clean; that is why I used the cherry file for them.
- Figures for the 9 missed branches: from cherry-and-content-check-6-dec.md, as of origin/main ea55db6c, 6 Dec 2026, except the spot checks named.
- Figures for the 15 listed branches: script run this turn. The list's own commit counts are as of 3 Dec.
- No hunk-by-hunk diffs. Files that "differ" may or may not have been replaced by newer main edits.
- Archive tags, the PC commit cfa3ebfb and issue numbers: not looked at.
