# Branches NOT merged into main on 3 Dec 2026 (code outside the tested build)

Main took the 2 Dec tested build (integration/weekend-r3-1129 at ebfb207b8), PR 722's branch and every docs-only branch. These branches hold code that was never in the tested build, so they were left out on purpose. Each needs its own review and the owner's word before it joins main.

| Branch | Commits not on main | Last commit | Why left out |
|---|---|---|---|
| `chore/process-tooling-1127` | 7 | 2026-11-27 | Code not in the tested build; needs review |
| `feat/coordinator-core-1128` | 9 | 2026-11-29 | Code not in the tested build; needs review |
| `feat/0058-plan-acceptance-1127` | 10 | 2026-11-27 | Code not in the tested build; needs review |
| `test/r3-plan-walk-3-1128` | 19 | 2026-11-29 | Test walk results plus test code; not part of the build |
| `fix/r2-pages-1128` | 1 | 2026-11-28 | Code not in the tested build; needs review |
| `test/r2-plan-walk-1128` | 9 | 2026-11-28 | Test walk results plus test code; not part of the build |
| `feat/real-same-screens-be-1128` | 15 | 2026-11-29 | Merged 2026-12-22 onto `claude/project-thread-odbt2o` for ADR-330 (73) (standing direction step 4); not on main until that branch is merged |
| `feat/real-same-screens-fe-1128` | 19 | 2026-11-29 | Merged 2026-12-22 onto `claude/project-thread-odbt2o` for ADR-330 (73) (standing direction step 4); not on main until that branch is merged |
| `fix/r2-builder-2-1128` | 1 | 2026-11-28 | Code not in the tested build; needs review |
| `test/r3-plan-walk-2-1128` | 12 | 2026-11-28 | Test walk results plus test code; not part of the build |
| `fix/r3-backend-b1b-1128` | 4 | 2026-11-28 | Code not in the tested build; needs review |
| `test/r3-proof-w2-1128` | 14 | 2026-11-29 | Test walk results plus test code; not part of the build |
| `fix/pnl-totals-1127` | 6 | 2026-11-27 | Not an ancestor of the build; P&L totals change never tested |
| `test/r3-plan-walk-4-1129` | 3 | 2026-11-29 | Test walk results plus test code; not part of the build |
| `fix/screen-findings-1126` | 3 | 2026-11-27 | Code not in the tested build; needs review |

Also not on main: the PC's local round-3 results (commit cfa3ebfb on the PC) and its 2 Dec final tally file; the PC session was inactive on 3 Dec, so they wait for the PC.

## Found on 6 Dec 2026 (missing from the 3 Dec list)

These 9 branches have commits not on main by patch id, but every file they touch is already on main, in the same or a newer form. Main took the content through the weekend integration merges (`integration/weekend-r2-1128`, `release/main-catchup-1203`). The branch tips are older copies.

| Branch | Unique patches | Last commit | Class | What it holds / proof | Recommendation |
|---|---|---|---|---|---|
| `refactor/modular-doors` | 93 | 2026-11-26 | SUPERSEDED (Likely) | One-door plan, ADR-326/327 docs and Phases 1-5 code and tests. All 114 touched files are on main (54 byte-identical, 60 newer on main), e.g. `backend/ofo_app/market_read.py`, `frontend/src/composables/useLegDoor.js`, `frontend/tests/leg-emitters-guard.test.js`. Branch base is 25 Nov; main is ahead on `background.py`, `routes/paper.py`, `StrategyBuilderPage.vue`. Not diffed hunk by hunk. | Delete after the owner confirms no unmerged Phase 6-8 work was planned here |
| `refactor/leg-door` | 63 | 2026-11-25 | SUPERSEDED (Likely) | Lane B leg-door (Phase 5) cut from `refactor/modular-doors`; shares its first 8 patches. All 90 touched files are on main (39 identical, 51 newer on main). Main has `docs/design/modular-doors-2026-11-25/RESULTS-lane-b.md`. | Delete after the owner confirms |
| `test/screen-suite-1126` | 22 | 2026-11-26 | COVERED (Certain) | Lane T Home / My Strategies / Live / Alerts e2e suites and the screen inventory. Merged into main history by `a9ab6d2d` and `24251986` (26 Nov); all 17 touched files exist on main (12 newer). | Delete |
| `test/r2-backend-1128` | 10 | 2026-11-28 | COVERED (Certain) | Lane TA backend tests (I-02 .. I-107) plus RESULTS. All 18 touched files on main (15 identical; 3 differ only by newer main edits, e.g. `tests_app/test_alert_reason_words_r2_1128.py` 1 line). | Delete |
| `fix/r2-index-exit-watch-1128` | 6 | 2026-11-28 | COVERED (Certain) | Index and leg exit-watch fix: silent index tick, worker readings ride in the monitoring snapshot. On main: `backend/ofo_app/paper_monitor.py:485` `_index_reading`, `:504` `_leg_reading`, `:529` `_index_pass`; `backend/ofo_app/monitoring_state.py:60` `INDEX_READING_TTL_S`, `:456` `read_readings`, `:583` `ExitsPublisher`; tests `tests_app/test_index_exit_watch_fe_1128.py`, `test_leg_exit_watch_fe_1128.py`, `test_review_fixes_fe_1128.py`. Later FE2/FE3/FE4 and B1b commits on main (e.g. `60d577cd`) extend it. The branch tip is the older version. | Delete |
| `test/r2-frontend-1128` | 6 | 2026-11-27 | COVERED (Certain) | Lane TB frontend tests (I-40 .. I-98) plus RESULTS. All 11 touched files on main (7 identical; 4 differ by newer main edits, e.g. `frontend/tests/paper-alerts.r2-1128.test.js`). | Delete |
| `feat/nb-screens-1126` | 3 | 2026-11-26 | COVERED (Certain) | S-18 Home link, S-14 Live card links, S-25 Orderbook cells, S-06 basis line. On main: `frontend/src/lib/strategyLinks.js` (adds `paperExitLinkOf`, which the branch lacks), `HomeOverviewPage.vue:151` (S-18), `PaperBookPanel.vue:83` (S-25). | Delete |
| `test/r2-named-green-1128` | 3 | 2026-11-28 | RESULTS-ONLY (Certain) | Lane TE RESULTS text only (42 named items green, full tests_app run 27 failed / 8090 passed). One file, `docs/design/next-batch-2026-11-26/RESULTS-lane-z.md`; no product code. | Delete (keep the result figures only if the owner wants them) |
| `perf/route-profile-1127` | 2 | 2026-11-27 | COVERED (Certain) | Lane Q1 coordinator report only. Its one file is byte-identical to main (same git blob id on both). | Delete |

Generated by a git cherry check against origin/main at ea55db6c; deletion is the owner's call.
