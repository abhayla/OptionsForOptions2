# Audit of the 3 Dec unmerged-branch list (6 Dec 2026)

Report only; the owner decides what is removed or closed. Nothing was removed, closed, tagged or pushed.

## Result
- Main: the checkout's HEAD is `ea55db6c1` (the sha the 6 Dec extract names as origin/main). The checkout has no remote and no branch refs, so `git fetch origin` failed and `audit_unmerged.py` stopped with "no such ref: origin/main". The script's per-branch classes could not be produced. The classes below come from the 6 Dec extract plus my own spot checks of main (HEAD). They are weaker than a script run.
- The 3 Dec list names 15 branches. The 6 Dec extract names 9. None of the 9 is in the list, so the list is missing all 9. Neither file shows what happened to the 15 listed branches (the extract only shows branches with patches off main, so they either landed or were not re-run).
- Of the 9 missing branches: none is shown to hold work that is missing from main. 4 are on main (3 likely, 1 certain by merge ancestry), 1 is on main by named functions with file and line, 1 is byte-identical per the extract, 1 is only partly proven, 1 is results text only (no product code).

## Table
| Branch | Class | Patches | Files (same/older-on-main/missing/differs) | Evidence | Proposal for the owner |
|---|---|---|---|---|---|
| `refactor/modular-doors` | ALL-ON-MAIN (likely) | 93 | 54 / 60 / 0 / not diffed (114 files) | Extract: all 114 files on main, 60 newer on main, not diffed hunk by hunk. I confirmed `backend/ofo_app/market_read.py`, `frontend/src/composables/useLegDoor.js`, `frontend/tests/leg-emitters-guard.test.js` exist on main. | Add to the list as "on main (likely)". Propose a hunk diff of the 3 files main moved on (`background.py`, `routes/paper.py`, `StrategyBuilderPage.vue`), then an archive tag and removal. |
| `refactor/leg-door` | ALL-ON-MAIN (likely) | 63 (8 shared with modular-doors) | 39 / 51 / 0 / not diffed (90 files) | Extract: all 90 files on main. I confirmed `docs/design/modular-doors-2026-11-25/RESULTS-lane-b.md` is on main. | Same as `refactor/modular-doors`; decide both together. |
| `test/screen-suite-1126` | ALL-ON-MAIN | 22 | 5 / 12 / 0 / 0 (17 files) | `a9ab6d2d` and `24251986` are both ancestors of HEAD (`git merge-base --is-ancestor`, both true). Patch ids differ because it landed in bundled commits. | Add as "on main"; propose removal after the tag check. |
| `test/r2-backend-1128` | ALL-ON-MAIN (likely for 3 files) | 10 | 15 / 0 / 0 / 3 (18 files) | The 3 differ only by newer main edits per the extract, e.g. `tests_app/test_alert_reason_words_r2_1128.py` (file exists on main). | Add; propose diffing the 3 files, then removal. |
| `fix/r2-index-exit-watch-1128` | ALL-ON-MAIN (branch tip is the older version) | 6 | not counted in the extract | Verified on main: `paper_monitor.py:485 _index_reading`, `:504 _leg_reading`, `:529 _index_pass`; `monitoring_state.py:60 INDEX_READING_TTL_S`, `:456 read_readings`, `:583 ExitsPublisher`; `tests_app/test_index_exit_watch_fe_1128.py` exists. | Add; the code is on main in a newer form. Propose removal after the tag check. |
| `test/r2-frontend-1128` | ALL-ON-MAIN (likely for 4 files) | 6 | 7 / 0 / 0 / 4 (11 files) | 4 differ by newer main edits, e.g. `frontend/tests/paper-alerts.r2-1128.test.js` (exists on main). | Add; propose diffing the 4 files, then removal. |
| `feat/nb-screens-1126` | Covered in part, not proven for all four items | 3 | not counted | Verified: `frontend/src/lib/strategyLinks.js:20 paperExitLinkOf`; `HomeOverviewPage.vue:151` carries the S-18 comment; `frontend/src/components/strategy/PaperBookPanel.vue:83` carries the S-25 comment. S-14 (Live card links) and S-06 (basis line) not checked on main. | Add; do not call it covered until S-14 and S-06 are found on main with file and line. |
| `test/r2-named-green-1128` | Results text only, no product code | 3 | 1 file, `RESULTS-lane-z.md`; it exists on main under `docs/design/next-batch-2026-11-26/`, content not compared | Extract: RESULTS text only (full tests_app run 27 failed / 8090 passed; 42 named items green). | Ask the owner: keep the figures or not. Removal drops them. |
| `perf/route-profile-1127` | ALL-ON-MAIN | 2 | 1 same / 0 / 0 / 0 | Extract: same git blob id on both sides. I could not re-run the blob check (branch ref absent here). | Add; propose removal. |

## Not in record
The list is incomplete: all 9 branches in the 6 Dec extract are absent from it. Rows to add: the 9 above, each with the class and proposal shown. The 15 older rows are not in the extract; do not drop them from the record until someone re-runs them. The PC commit `cfa3ebfb` named at the foot of the 3 Dec list is not an object in this checkout, so it is unchecked.

## Needs the owner's word
1. May the six ALL-ON-MAIN branches (`refactor/modular-doors`, `refactor/leg-door`, `test/screen-suite-1126`, `test/r2-backend-1128`, `test/r2-frontend-1128`, `perf/route-profile-1127`) and `fix/r2-index-exit-watch-1128` be removed, after an archive tag is pushed and the remote's tag list shows its sha?
2. `test/r2-named-green-1128`: keep its results figures (27 failed / 8090 passed, 42 named green) or not?
3. `feat/nb-screens-1126`: may it wait until S-14 and S-06 are located on main?
4. Should the 3 Dec list be re-issued with these 9 rows and a re-run of its 15 older rows?

## Not checked
- No remote or branch refs in the checkout: no fetch, no script classes, no patch counts re-run. All patch and file counts are the extract's.
- No hunk-by-hunk diff of any file that differs from main.
- The 15 branches of the 3 Dec list were not re-run (their refs are absent).
- Archive tags on the remote not checked.
- `feat/nb-screens-1126` S-14 and S-06; `RESULTS-lane-z.md` content against the branch.
