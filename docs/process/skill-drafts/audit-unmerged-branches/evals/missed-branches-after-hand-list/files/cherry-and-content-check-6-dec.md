# git cherry check against origin/main at ea55db6c, 6 Dec 2026 (branches with patches not on main by patch id)

Class and recommendation columns are not part of this extract.

| Branch | Unique patches | Last commit | What it holds / proof |
|---|---|---|---|
| `refactor/modular-doors` | 93 | 2026-11-26 | One-door plan, ADR-326/327 docs and Phases 1-5 code and tests. All 114 touched files are on main (54 byte-identical, 60 newer on main), e.g. `backend/ofo_app/market_read.py`, `frontend/src/composables/useLegDoor.js`, `frontend/tests/leg-emitters-guard.test.js`. Branch base is 25 Nov; main is ahead on `background.py`, `routes/paper.py`, `StrategyBuilderPage.vue`. Not diffed hunk by hunk. |
| `refactor/leg-door` | 63 | 2026-11-25 | Lane B leg-door (Phase 5) cut from `refactor/modular-doors`; shares its first 8 patches. All 90 touched files are on main (39 identical, 51 newer on main). Main has `docs/design/modular-doors-2026-11-25/RESULTS-lane-b.md`. |
| `test/screen-suite-1126` | 22 | 2026-11-26 | Lane T Home / My Strategies / Live / Alerts e2e suites and the screen inventory. Merged into main history by `a9ab6d2d` and `24251986` (26 Nov); all 17 touched files exist on main (12 newer). |
| `test/r2-backend-1128` | 10 | 2026-11-28 | Lane TA backend tests (I-02 .. I-107) plus RESULTS. All 18 touched files on main (15 identical; 3 differ only by newer main edits, e.g. `tests_app/test_alert_reason_words_r2_1128.py` 1 line). |
| `fix/r2-index-exit-watch-1128` | 6 | 2026-11-28 | Index and leg exit-watch fix: silent index tick, worker readings ride in the monitoring snapshot. On main: `backend/ofo_app/paper_monitor.py:485` `_index_reading`, `:504` `_leg_reading`, `:529` `_index_pass`; `backend/ofo_app/monitoring_state.py:60` `INDEX_READING_TTL_S`, `:456` `read_readings`, `:583` `ExitsPublisher`; tests `tests_app/test_index_exit_watch_fe_1128.py`, `test_leg_exit_watch_fe_1128.py`, `test_review_fixes_fe_1128.py`. Later FE2/FE3/FE4 and B1b commits on main (e.g. `60d577cd`) extend it. The branch tip is the older version. |
| `test/r2-frontend-1128` | 6 | 2026-11-27 | Lane TB frontend tests (I-40 .. I-98) plus RESULTS. All 11 touched files on main (7 identical; 4 differ by newer main edits, e.g. `frontend/tests/paper-alerts.r2-1128.test.js`). |
| `feat/nb-screens-1126` | 3 | 2026-11-26 | S-18 Home link, S-14 Live card links, S-25 Orderbook cells, S-06 basis line. On main: `frontend/src/lib/strategyLinks.js` (adds `paperExitLinkOf`, which the branch lacks), `HomeOverviewPage.vue:151` (S-18), `PaperBookPanel.vue:83` (S-25). |
| `test/r2-named-green-1128` | 3 | 2026-11-28 | Lane TE RESULTS text only (42 named items green, full tests_app run 27 failed / 8090 passed). One file, `docs/design/next-batch-2026-11-26/RESULTS-lane-z.md`; no product code. |
| `perf/route-profile-1127` | 2 | 2026-11-27 | Lane Q1 coordinator report only. Its one file is byte-identical to main (same git blob id on both). |
