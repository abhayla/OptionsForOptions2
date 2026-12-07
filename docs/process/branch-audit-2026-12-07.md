# Branch and tag audit, 7 Dec 2026 (GC-SKILLS2 b1)

Read-only audit. Nothing was deleted, pushed, moved or tagged. Tested against `origin/main` = `9e4c21ac1`.

## Summary

1. GitHub holds 123 branches and 51 tags (`git ls-remote --heads` = 123, `--tags` = 74 lines = 51 names + 23 peeled `^{}` lines). The 123 you quoted is the branch count. Total names: 174. (Plain `git ls-remote origin` prints 685 lines, because it also lists 487 `refs/pull/*` and `HEAD`; those are not branches or tags.)
2. DEFAULT BRANCH: 1 (`main`, never deleted). MERGED: 107 branches, all by ancestry (every commit is in main). None needed the content test.
3. UNMERGED WITH WORK: 15 branches (all Lane work of 26 to 29 Nov). ARCHIVE TAG: 51 tags (2 point at a commit in main by ancestry, 8 more are in main by content with cherry +0, 41 hold patches not in main). UNKNOWN: 0.
4. Safe to delete = the 107 MERGED branches only, minus 2 held back for now (`claude/gc-skills1`, `claude/gc-skills1-plan`), so 105 are offered now. Nothing has been deleted.
5. The owner must look at the 15 UNMERGED branches. `git cherry` only matches identical patches, so a squash-merged branch also shows `+`. Extra check below: some of the 15 have many files identical to main, but none is fully in main.

## Tests used

- `git merge-base --is-ancestor <tip> origin/main` (exit 0 = in main).
- `git cherry origin/main <tip>`: count of `+` lines (patches not in main) for every name. A failed command would have been classed UNKNOWN, never MERGED.
- For the 15 UNMERGED: per touched file, `git diff --quiet origin/main <tip> -- <file>` to see how many files are already identical in main.
- History was complete (`git rev-parse --is-shallow-repository` = false), so no name was left undetermined.

## The 15 unmerged branches: how much is already in main

| Branch | Files changed vs merge-base | Of those, identical in main now |
|---|---|---|
| chore/process-tooling-1127 | 27 | 13 |
| feat/0058-plan-acceptance-1127 | 12 | 1 |
| feat/coordinator-core-1128 | 7 | 0 |
| feat/real-same-screens-be-1128 | 37 | 0 |
| feat/real-same-screens-fe-1128 | 45 | 0 |
| fix/pnl-totals-1127 | 64 | 30 |
| fix/r2-builder-2-1128 | 6 | 0 |
| fix/r2-pages-1128 | 3 | 0 |
| fix/r3-backend-b1b-1128 | 97 | 60 |
| fix/screen-findings-1126 | 12 | 0 |
| test/r2-plan-walk-1128 | 99 | 0 |
| test/r3-plan-walk-2-1128 | 286 | 64 |
| test/r3-plan-walk-3-1128 | 406 | 64 |
| test/r3-plan-walk-4-1129 | 132 | 0 |
| test/r3-proof-w2-1128 | 231 | 0 |

## What I recommend

- Rule: a delete list never contains the default branch, a protected branch, a branch with an open pull request, or the branch a running session is on. The independent check of 7 Dec found no open pull request and `main` is the only protected branch.
- Delete list: the 107 branches marked MERGED in the table, of which 105 are offered now. Owner approves first; this audit deleted none.
- Hold back for now: `claude/gc-skills1` (the working branch of the 7 Dec session) and `claude/gc-skills1-plan` (updated 7 Dec). Delete them only after that work is finished.
- Out of date: docs/process/UNMERGED-BRANCHES.md says 9 branches hold commits not on main. All 9 are now fully inside main: refactor/modular-doors, refactor/leg-door, test/screen-suite-1126, test/r2-backend-1128, fix/r2-index-exit-watch-1128, test/r2-frontend-1128, feat/nb-screens-1126, test/r2-named-green-1128, perf/route-profile-1127. That file was not edited.
- Keep all 51 tags (archive and backup points; 41 hold patches not in main).
- Decide each of the 15 UNMERGED branches one by one. Most are "side branch" lane results and walk evidence (RESULTS files, screenshots); some also carry code (backend/frontend) that was never merged. Names ending `SAFE TO CLOSE` in their last commit subject (fix/pnl-totals-1127, test/r2-plan-walk-1128, test/r3-plan-walk-2-1128) are the likeliest to be closed, but the owner decides.

## Table (sorted by class, then newest commit date)

Columns: kind, name, newest commit date, class, evidence (`anc` = ancestor of main; `cherry +N` = patches not in main), last commit subject (tags and unmerged), top 5 files (unmerged only).

| Kind | Name | Date | Class | Evidence | Note / files |
|---|---|---|---|---|---|
| tag | archive/2026-11-08/diag/gc-merge1-api-full | 2026-11-08 | ARCHIVE TAG | commit 8e835dbe4 in main by ancestry: no; cherry +6 | DIAG ONLY: list up to 25 DB-suite failures after the fixture-date fix  |
| tag | archive/2026-11-08/diag/gc-merge1-db-r2 | 2026-11-08 | ARCHIVE TAG | commit 35ce68a97 in main by ancestry: no; cherry +1 | DIAG ONLY, never merge: DB suite with round-2 fix, list up to 40 failu |
| tag | archive/2026-11-08/diag/gc-merge1-db-r3 | 2026-11-08 | ARCHIVE TAG | commit b6bb5ed80 in main by ancestry: no; cherry +1 | DIAG ONLY, never merge: full DB suite with per-file databases, up to 6 |
| tag | archive/2026-11-08/parked/db-suite-r2 | 2026-11-08 | ARCHIVE TAG | commit b1ede4297 in main by ancestry: yes; cherry +0 | GC-MERGE1 DB suite r2: cache the library union, finding guarded (two t |
| tag | archive/2026-11-08/parked/fixture-dates-r1 | 2026-11-08 | ARCHIVE TAG | commit 3046c424b in main by ancestry: no; cherry +3 | GC-MERGE1 fixture dates: quote stamp expectation follows the shift; en |
| tag | archive/2026-11-07/docs/gclive-2026-10-30 | 2026-10-30 | ARCHIVE TAG | commit c197aee3d in main by ancestry: no; cherry +19 | GC-LIVE2 land: #611 and #619 merged; review findings owed; worktree st |
| tag | archive/2026-11-07/live/2026-10-30 | 2026-10-30 | ARCHIVE TAG | commit ad2893383 in main by ancestry: no; cherry +0 | GC-LIVE: stage #613 (F-6 remainder parked) |
| tag | archive/2026-11-08/fix/611-positions-scroll | 2026-10-30 | ARCHIVE TAG | commit 3e68daed6 in main by ancestry: no; cherry +0 | Positions table scrolls inside its card at 390 px (#611) |
| tag | archive/2026-11-08/fix/live-spot-at-space | 2026-10-30 | ARCHIVE TAG | commit d93d7d25e in main by ancestry: no; cherry +0 | GC-LIVE: Live Strategies spot line keeps the space before "at" |
| tag | backup/gctp-2026-10-29 | 2026-10-29 | ARCHIVE TAG | commit dd4c7e988 in main by ancestry: yes; cherry +0 | GC-TPD: F-2 fixed, full vitest re-run 1618/1618, Part 1 Definition of  |
| tag | archive/2026-10-29/build/row-34-chain-picks | 2026-10-27 | ARCHIVE TAG | commit 198081513 in main by ancestry: no; cherry +0 | Merge build/row-33-chain-values into the 2026-10-27 batch |
| tag | archive/2026-10-29/build/c4-row-31f | 2026-10-26 | ARCHIVE TAG | commit 6fc7f9352 in main by ancestry: no; cherry +11 | Row 31f: Bear Put Spread bullet says the profit stops growing once the |
| tag | archive/2026-11-07/build/c4-row-31b | 2026-10-26 | ARCHIVE TAG | commit 44cacfdc8 in main by ancestry: no; cherry +13 | SignedRupees docstring without an ambiguous minus character (ruff RUF0 |
| tag | archive/2026-11-07/stash-2026-10-24 | 2026-10-24 | ARCHIVE TAG | commit 8780e7c63 in main by ancestry: no; cherry +0 | WIP on main: 3ccc8439 Merge pull request #511 from abhayla/docs/builde |
| tag | archive/2026-10-29/build/seq-row-12 | 2026-10-23 | ARCHIVE TAG | commit d76cd0e0b in main by ancestry: no; cherry +1 | Row 12 fix 1: gate the index spot before the forward errors (REQ-072 A |
| tag | archive/2026-10-29/build/W-126-a1-leg-rows | 2026-10-22 | ARCHIVE TAG | commit 6fcdd0bd6 in main by ancestry: no; cherry +5 | W-126 fix round 1: Width half-step rule, long shapes, named leg refusa |
| tag | archive/2026-10-29/build/W-127-b2-payoff | 2026-10-22 | ARCHIVE TAG | commit 194cc4054 in main by ancestry: no; cherry +8 | W-127: evidence REQ-084 AC-4/6/8/9 from the Tier A verifier on 25e33c3 |
| tag | archive/2026-11-07/build/W-124-a3-chain | 2026-10-22 | ARCHIVE TAG | commit 57a30ca03 in main by ancestry: no; cherry +10 | Merge branch 'main' into build/W-124-a3-chain |
| tag | archive/2026-10-29/gc3f/trim-struct | 2026-10-21 | ARCHIVE TAG | commit e7cee4b9e in main by ancestry: no; cherry +8 | ADR-148 round 2: anchor in the ADR (NSE near-month future, 3 weekdays, |
| tag | archive/2026-10-29/gc6/mkt-hours-reread | 2026-10-21 | ARCHIVE TAG | commit cd7dd5baa in main by ancestry: no; cherry +10 | MKT-HOURS-REREAD: retry a failed/unconfirmed status read; tests for bo |
| tag | archive/2026-10-29/gc6/tracker-check-plan | 2026-10-21 | ARCHIVE TAG | commit 9f0e130c9 in main by ancestry: no; cherry +4 | GC-6 tracker check: own-PR refs only (PR #N), glob the GC-6 contract,  |
| tag | archive/2026-11-07/build/255-never-split | 2026-10-21 | ARCHIVE TAG | commit 57f989fd3 in main by ancestry: no; cherry +9 | Merge branch 'main' into build/255-never-split |
| tag | archive/2026-11-07/build/338-353-gate-fixes | 2026-10-21 | ARCHIVE TAG | commit 58b70c7e6 in main by ancestry: no; cherry +7 | Merge branch 'main' into build/338-353-gate-fixes |
| tag | archive/2026-11-07/build/352-1-next-day | 2026-10-21 | ARCHIVE TAG | commit 9703f1236 in main by ancestry: no; cherry +3 | Merge branch 'main' into build/352-1-next-day |
| tag | archive/2026-11-07/build/fix-381-257 | 2026-10-21 | ARCHIVE TAG | commit 03d595d5c in main by ancestry: no; cherry +4 | Fix 394 tests: expected tag from make_tag; positions fake is a real Po |
| tag | archive/2026-11-07/gc6/380-2 | 2026-10-21 | ARCHIVE TAG | commit 3bbf99ee1 in main by ancestry: no; cherry +16 | Tests: re-tag recorded orders with parse_tag/make_tag; pin Execute rec |
| tag | archive/2026-11-07/gc6/net-roundtrip | 2026-10-21 | ARCHIVE TAG | commit 85e9ed6a4 in main by ancestry: no; cherry +6 | Merge remote-tracking branch 'origin/build/352-1-next-day' into gc6/ne |
| tag | archive/2026-10-29/gc6/380-3 | 2026-10-20 | ARCHIVE TAG | commit 9121168b3 in main by ancestry: no; cherry +23 | #380-3: recovery route allow-listed as a Kite reply composition root;  |
| tag | archive/2026-10-29/gc6/execute-review | 2026-10-20 | ARCHIVE TAG | commit c3e5aea36 in main by ancestry: no; cherry +24 | Regenerate generated files after the main merge |
| tag | archive/2026-10-29/gc6/orders-screen | 2026-10-20 | ARCHIVE TAG | commit 9b5913d52 in main by ancestry: no; cherry +3 | GC-6 ORDERS-SCREEN round 2: a fill is never hidden, strategy locks bef |
| tag | archive/2026-10-29/gc6/zerodha-conn | 2026-10-20 | ARCHIVE TAG | commit 8e650f21f in main by ancestry: no; cherry +1 | GC-6 ZERODHA-CONN: Broker page shows one state, Connected or Reconnect |
| tag | archive/2026-11-07/gc6/422-freeze-types | 2026-10-20 | ARCHIVE TAG | commit ba413d770 in main by ancestry: no; cherry +11 | #422 fixup: DTZ001 on deliberately naive test datetimes |
| tag | archive/2026-11-07/gc6/dup-tag | 2026-10-20 | ARCHIVE TAG | commit e258e4c79 in main by ancestry: no; cherry +5 | Merge branch 'gc6/token-return' into gc6/dup-tag |
| tag | archive/2026-11-07/gc6/instr-fresh | 2026-10-20 | ARCHIVE TAG | commit 03d12b15a in main by ancestry: no; cherry +3 | INSTR-FRESH round 3 (independent redesign): list stamp and its judging |
| tag | archive/2026-11-07/gc6/kill-switch | 2026-10-20 | ARCHIVE TAG | commit 1150788c0 in main by ancestry: no; cherry +13 | Drop ADR copies now on main (PR #460) |
| tag | archive/2026-11-07/gc6/mkt-hours | 2026-10-20 | ARCHIVE TAG | commit 1520cbef3 in main by ancestry: no; cherry +8 | MKT-HOURS: pin the NextTradingDay slot type (CI 39358109038) |
| tag | archive/2026-11-07/gc6/token-return | 2026-10-20 | ARCHIVE TAG | commit ed3e020d2 in main by ancestry: no; cherry +3 | TOKEN-RETURN: ruff ratchet (CI 39357907274) |
| tag | archive/2026-10-29/diag/scale-flake | 2026-10-17 | ARCHIVE TAG | commit 3d8c499a5 in main by ancestry: no; cherry +6 | DIAG-344: add a LATERAL index-probe variant to the repro |
| tag | archive/2026-10-29/fix/279-settle-order | 2026-10-16 | ARCHIVE TAG | commit 3f2a4802d in main by ancestry: no; cherry +2 | Fix #279 item 1: an expired leg not yet settled and gone at Zerodha is |
| tag | archive/2026-11-07/stash-2026-10-08 | 2026-10-08 | ARCHIVE TAG | commit a2561efab in main by ancestry: no; cherry +0 | On docs/status-2026-10-08: line-ending-only rewrite of the settings fi |
| tag | archive/2026-10-29/build/W-048-preferences | 2026-10-02 | ARCHIVE TAG | commit 02e87e7b6 in main by ancestry: no; cherry +1 | W-048 WIP: saved from a stale worktree before removal (unverified, not |
| tag | archive/2026-10-29/build/W-049-metric-calculators | 2026-10-02 | ARCHIVE TAG | commit f495d69d6 in main by ancestry: no; cherry +2 | W-049 WIP: saved from a stale worktree before removal (unverified, not |
| tag | archive/2026-10-29/kit-upgrade/1.4.0 | 2026-10-01 | ARCHIVE TAG | commit 7f2adff46 in main by ancestry: no; cherry +1 | kit upgrade 1.2.0 -> 1.4.0 |
| tag | archive/2026-10-29/kit-upgrade/1.5.0 | 2026-10-01 | ARCHIVE TAG | commit 70bd5b993 in main by ancestry: no; cherry +1 | kit upgrade 1.2.0 -> 1.5.0 |
| tag | archive/2026-10-29/build/W-024-error-catalogue | 2026-09-29 | ARCHIVE TAG | commit a3ef79a52 in main by ancestry: no; cherry +3 | W-024 round 7: ADR-003 promise phrases in the shared check; CI scan fl |
| tag | archive/2026-10-29/build/W-041-state-machine | 2026-09-29 | ARCHIVE TAG | commit 4e91a27eb in main by ancestry: no; cherry +13 | W-041: next_action -> verify round 5 |
| tag | archive/2026-10-29/build/W-046-wording-checker | 2026-09-29 | ARCHIVE TAG | commit 329d66044 in main by ancestry: no; cherry +3 | W-046: next_action -> verify round 2 |
| tag | archive/2026-10-29/worktree-agent-a26609a3b257937f0 | 2026-09-29 | ARCHIVE TAG | commit 16b571b80 in main by ancestry: no; cherry +1 | W-019 round 3: one fill ledger is the only source of truth |
| tag | archive/2026-11-07/build/W-021-reconciliation | 2026-09-29 | ARCHIVE TAG | commit 66bbce058 in main by ancestry: no; cherry +1 | W-021 fix round 2: record_report is all-or-nothing; tests for share (M |
| tag | archive/2026-11-07/build/W-023-partial-execution | 2026-09-29 | ARCHIVE TAG | commit 6038e9483 in main by ancestry: no; cherry +0 | spec: Q223 open question for W-023 OD-m (Close lists cancels for own o |
| tag | archive/2026-11-07/build/W-024-error-catalogue-r3 | 2026-09-29 | ARCHIVE TAG | commit 63e8d08db in main by ancestry: no; cherry +0 | W-024 round 3: redesign around a fixed template catalogue (independent |
| branch | claude/gc-skills1 | 2026-12-07 | MERGED | anc |  |
| branch | main | 2026-12-07 | DEFAULT BRANCH: main, never deleted | is origin/main itself |  |
| branch | claude/gc-skills1-plan | 2026-12-06 | MERGED | anc |  |
| branch | claude/workflow-scan-standing-rule | 2026-12-06 | MERGED | anc |  |
| branch | docs/branch-sweep-1206 | 2026-12-06 | MERGED | anc |  |
| branch | fix/shared-compute-bound-1205 | 2026-12-06 | MERGED | anc |  |
| branch | fix/plan-watch-memo-1205 | 2026-12-05 | MERGED | anc |  |
| branch | fix/money-wording-stop-1204 | 2026-12-04 | MERGED | anc |  |
| branch | release/main-catchup-1203 | 2026-12-04 | MERGED | anc |  |
| branch | fix/ic-live-test-1123 | 2026-12-02 | MERGED | anc |  |
| branch | docs/test-plan-weekend-1127 | 2026-11-29 | MERGED | anc |  |
| branch | docs/z4-freeze-1129 | 2026-11-29 | MERGED | anc |  |
| branch | fix/r3-backend-b3-1128 | 2026-11-29 | MERGED | anc |  |
| branch | fix/r3-frontend-f1b-1128 | 2026-11-29 | MERGED | anc |  |
| branch | fix/r3-frontend-f2-1128 | 2026-11-29 | MERGED | anc |  |
| branch | fix/r3-positions-stale-1129 | 2026-11-29 | MERGED | anc |  |
| branch | integration/weekend-r3-1129 | 2026-11-29 | MERGED | anc |  |
| branch | test/r3-tests-t-1128 | 2026-11-29 | MERGED | anc |  |
| branch | docs/z3-handover-1129 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r2-backend-1128-fd | 2026-11-28 | MERGED | anc |  |
| branch | fix/r2-backend-2-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r2-exit-stops-2-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r2-index-exit-watch-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r2-plan-screens-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r2-worker-issues-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-backend-3-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-backend-4-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-backend-5-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-backend-b2-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-chart-teardown-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-frontend-2-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-frontend-f23-handoff-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-frontend-f3-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-frontend-joins-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-leftovers-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-leftovers-2-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-readers-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r3-worker-3-1128 | 2026-11-28 | MERGED | anc |  |
| branch | fix/r4-worker-4-1128 | 2026-11-28 | MERGED | anc |  |
| branch | integration/weekend-r2-1128 | 2026-11-28 | MERGED | anc |  |
| branch | test/r2-backend-1128 | 2026-11-28 | MERGED | anc |  |
| branch | test/r2-gaps-1128 | 2026-11-28 | MERGED | anc |  |
| branch | test/r2-named-green-1128 | 2026-11-28 | MERGED | anc |  |
| branch | chore/gate-speed-1127 | 2026-11-27 | MERGED | anc |  |
| branch | docs/market-on-demand-1127 | 2026-11-27 | MERGED | anc |  |
| branch | docs/paper-real-audit-1127 | 2026-11-27 | MERGED | anc |  |
| branch | docs/test-plan-2026-11-27 | 2026-11-27 | MERGED | anc |  |
| branch | feat/page-handovers-1127 | 2026-11-27 | MERGED | anc |  |
| branch | feat/plan-door-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/alert-screens-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/exit-all-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/last-close-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/live-test-small-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/order-door-2-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/order-limits-1127 | 2026-11-27 | MERGED | anc |  |
| branch | fix/r2-builder-1128 | 2026-11-27 | MERGED | anc |  |
| branch | fix/r2-exit-stops-1128 | 2026-11-27 | MERGED | anc |  |
| branch | fix/r2-small-screens-1128 | 2026-11-27 | MERGED | anc |  |
| branch | fix/stop-follows-leg-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/api-blocking-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/builder-open-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/index-quote-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/loss-stop-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/maxloss-line-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/plan-read-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/plan-read-2-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/plan-save-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/plan-watch-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/plan-watch-load-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/worker-2-1127 | 2026-11-27 | MERGED | anc |  |
| branch | hotfix/worker-join-1127 | 2026-11-27 | MERGED | anc |  |
| branch | integration/conflicts-1127 | 2026-11-27 | MERGED | anc |  |
| branch | integration/weekend-1127 | 2026-11-27 | MERGED | anc |  |
| branch | lanej/builder-open-0827 | 2026-11-27 | MERGED | anc |  |
| branch | perf/route-profile-1127 | 2026-11-27 | MERGED | anc |  |
| branch | perf/speed-fixes-1127 | 2026-11-27 | MERGED | anc |  |
| branch | test/live-day-gaps-1127 | 2026-11-27 | MERGED | anc |  |
| branch | test/r2-frontend-1128 | 2026-11-27 | MERGED | anc |  |
| branch | test/r2-walk-builder-1128 | 2026-11-27 | MERGED | anc |  |
| branch | test/r2-walk-close-1128 | 2026-11-27 | MERGED | anc |  |
| branch | test/worker-chain-1127 | 2026-11-27 | MERGED | anc |  |
| branch | chore/gate-speed-1126 | 2026-11-26 | MERGED | anc |  |
| branch | feat/nb-plan-alerts-1126 | 2026-11-26 | MERGED | anc |  |
| branch | feat/nb-real-pnl-1126 | 2026-11-26 | MERGED | anc |  |
| branch | feat/nb-screens-1126 | 2026-11-26 | MERGED | anc |  |
| branch | feat/nb-screens-w2-1126 | 2026-11-26 | MERGED | anc |  |
| branch | fix/deferred-1126 | 2026-11-26 | MERGED | anc |  |
| branch | fix/suite-findings-1126 | 2026-11-26 | MERGED | anc |  |
| branch | integration/nb-1126 | 2026-11-26 | MERGED | anc |  |
| branch | refactor/modular-doors | 2026-11-26 | MERGED | anc |  |
| branch | test/screen-suite-1126 | 2026-11-26 | MERGED | anc |  |
| branch | docs/next-batch-plan-2026-11-26 | 2026-11-25 | MERGED | anc |  |
| branch | docs/screen-checks-2026-11-25 | 2026-11-25 | MERGED | anc |  |
| branch | refactor/leg-door | 2026-11-25 | MERGED | anc |  |
| branch | fix/record-fields-confirming-sample | 2026-11-17 | MERGED | anc |  |
| branch | perf/strategies-list-batch | 2026-11-17 | MERGED | anc |  |
| branch | fix/gc-icfix | 2026-11-15 | MERGED | anc |  |
| branch | ci/fast-migrations-docs-skip | 2026-11-13 | MERGED | anc |  |
| branch | build/gc-track1 | 2026-11-12 | MERGED | anc |  |
| branch | fix/702-cap-restart-count | 2026-11-12 | MERGED | anc |  |
| branch | build/gc-icsafe | 2026-11-11 | MERGED | anc |  |
| branch | docs/gc-icsafe-park | 2026-11-11 | MERGED | anc |  |
| branch | docs/owner-answers-2026-11-11 | 2026-11-11 | MERGED | anc |  |
| branch | build/gc-icguide | 2026-11-10 | MERGED | anc |  |
| branch | docs/standing-direction | 2026-11-10 | MERGED | anc |  |
| branch | tooling/db-template | 2026-11-10 | MERGED | anc |  |
| branch | docs/gc-ictrack-close | 2026-11-09 | MERGED | anc |  |
| branch | docs/gc-ictrack-deviations | 2026-11-09 | MERGED | anc |  |
| branch | feat/coordinator-core-1128 | 2026-11-29 | UNMERGED WITH WORK | cherry +9 | Lane CC: design and lessons: no session can wake itself (coordinator's / .claude/skills/lanes/LESSONS-TO-CHECKS.md .claude/skills/lanes/lane_watch.py .claude/skills/lanes/state.example.json docs/design/next-batch-2026-11-26/RESULTS-lane-cc.md docs/process/coordinator-state-2026-11-28.json  |
| branch | feat/real-same-screens-be-1128 | 2026-11-29 | UNMERGED WITH WORK | cherry +12 | Lane R1: the kinds statement stays byte-identical to B3's prefetch cop / backend/ofo/errors/explanations.py backend/ofo/errors/templates.py backend/ofo_app/alembic/versions/0065_position_tags.py backend/ofo_app/paper_limit.py backend/ofo_app/paper_monitor.py  |
| branch | feat/real-same-screens-fe-1128 | 2026-11-29 | UNMERGED WITH WORK | cherry +15 | Lane R2: leftovers: add title by kind, builder real unknown outcome, c / docs/design/next-batch-2026-11-26/RESULTS-lane-r2.md docs/process/friction-log.md frontend/src/components/live/LiveStrategyCard.vue frontend/src/components/strategy/PaperConfirmDialog.vue frontend/src/components/strategy/PaperStops.vue  |
| branch | test/r3-plan-walk-3-1128 | 2026-11-29 | UNMERGED WITH WORK | cherry +16 | Lane W3: final pass on 6cb539f11 (coordinator's 07:06 list), row 55 co / backend/ofo/adjustment/playbook_eval.py backend/ofo/adjustment/stop_lines.py backend/ofo/errors/explanations.py backend/ofo/errors/templates.py backend/ofo_app/adjustment_readers.py  |
| branch | test/r3-plan-walk-4-1129 | 2026-11-29 | UNMERGED WITH WORK | cherry +3 | Lane W4: W-30 steps 2 to 6 walked on 3f0c90a00, final STATUS / docs/design/next-batch-2026-11-26/RESULTS-lane-w4.md docs/design/next-batch-2026-11-26/screens-w4/w4-1a-builder-adj08.jpg docs/design/next-batch-2026-11-26/screens-w4/w4-1b-builder3.jpg docs/design/next-batch-2026-11-26/screens-w4/w4-1b-builder4.jpg docs/design/next-batch-2026-11-26/screens-w4/w4-1b-d1-builder.jpg  |
| branch | test/r3-proof-w2-1128 | 2026-11-29 | UNMERGED WITH WORK | cherry +10 | Lane W2: Sunday walk on 6cb539f11 (I-41 re-buy, I-182, I-205 missing r / docs/design/next-batch-2026-11-26/RESULTS-lane-tg.md docs/design/next-batch-2026-11-26/RESULTS-lane-w2.md docs/design/next-batch-2026-11-26/screens-tg/c-sw1-home.jpg docs/design/next-batch-2026-11-26/screens-tg/c-sw2-positions-real.jpg docs/design/next-batch-2026-11-26/screens-tg/c-sw3-positions-paper.jpg  |
| branch | fix/r2-builder-2-1128 | 2026-11-28 | UNMERGED WITH WORK | cherry +1 | Lane FB2: cancelled stops from the order reply reach the dialog and th / docs/design/next-batch-2026-11-26/RESULTS-lane-fb2.md frontend/src/components/strategy/SaveDraftBar.vue frontend/src/lib/sharedStateText.js frontend/src/pages/StrategyBuilderPage.vue frontend/tests/builder-ux-r2-fb2.test.js  |
| branch | fix/r2-pages-1128 | 2026-11-28 | UNMERGED WITH WORK | cherry +1 | Lane FC2: chart teardown fixed: PayoffChart does no chart work after u / docs/design/next-batch-2026-11-26/RESULTS-lane-fc2.md frontend/src/components/strategy/PayoffChart.vue frontend/tests/payoff-chart-teardown-r2-fc2.test.js  |
| branch | fix/r3-backend-b1b-1128 | 2026-11-28 | UNMERGED WITH WORK | cherry +3 | Lane B1b: the saved-but-list-unread sentence of RA2 takes code 591 (59 / .github/workflows/app-tests.yml backend/ofo/errors/templates.py backend/ofo_app/alembic/versions/0064_order_attempts.py backend/ofo_app/order_outcome.py backend/ofo_app/request_key.py  |
| branch | test/r2-plan-walk-1128 | 2026-11-28 | UNMERGED WITH WORK | cherry +5 | TG: W-09 evidence and correction, hand-over to TG2, SAFE TO CLOSE / docs/design/next-batch-2026-11-26/RESULTS-lane-tg.md docs/design/next-batch-2026-11-26/screens-tg/c-sw1-home.jpg docs/design/next-batch-2026-11-26/screens-tg/c-sw2-positions-real.jpg docs/design/next-batch-2026-11-26/screens-tg/c-sw3-positions-paper.jpg docs/design/next-batch-2026-11-26/screens-tg/c-sw4-live.jpg  |
| branch | test/r3-plan-walk-2-1128 | 2026-11-28 | UNMERGED WITH WORK | cherry +9 | TG2: final STATUS, hand-over list, set-up notes, SAFE TO CLOSE / backend/ofo/adjustment/playbook_eval.py backend/ofo/adjustment/stop_lines.py backend/ofo/errors/explanations.py backend/ofo/errors/templates.py backend/ofo_app/adjustment_readers.py  |
| branch | chore/process-tooling-1127 | 2026-11-27 | UNMERGED WITH WORK | cherry +1 | Cloud start-up wired at session start (cloud only); results and harves / .claude/project/hooks.json .claude/rules/project/improve-proactively.md .claude/settings.json .claude/skills/improve/SKILL.md .claude/skills/lanes/SKILL.md  |
| branch | feat/0058-plan-acceptance-1127 | 2026-11-27 | UNMERGED WITH WORK | cherry +9 | Lane J RESULTS (side branch): 0058 final review SHIP; two deferred row / backend/ofo_app/alembic/versions/0058_plan_stamp_only_on_switch.py backend/ofo_app/playbook_store.py backend/ofo_app/routes/adjustment_plan.py docs/api/openapi.json docs/design/next-batch-2026-11-26/RESULTS-lane-j.md  |
| branch | fix/pnl-totals-1127 | 2026-11-27 | UNMERGED WITH WORK | cherry +2 | Lane L RESULTS: SAFE TO CLOSE, final status / backend/ofo/errors/explanations.py backend/ofo/errors/gate_slots.py backend/ofo/errors/templates.py backend/ofo/settings/registry.json backend/ofo/strategy/stored_form.py  |
| branch | fix/screen-findings-1126 | 2026-11-27 | UNMERGED WITH WORK | cherry +3 | D-15 plan line round 2: no line after any exit in the order history, o / backend/ofo/outcome/money.py backend/ofo_app/routes/outcome.py docs/design/next-batch-2026-11-26/RESULTS-lane-r.md docs/design/next-batch-2026-11-26/owner-questions-lane-r.md frontend/src/components/strategy/MoneySummary.vue  |
