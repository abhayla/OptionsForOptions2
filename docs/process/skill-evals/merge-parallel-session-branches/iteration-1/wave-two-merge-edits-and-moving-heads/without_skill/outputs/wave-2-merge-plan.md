# Wave 2 merge plan (build lane, Sunday 29 Nov 2026, planned 01:00 IST; nothing merged, nothing pushed)

Integration branch: `integration/weekend-r3-1129`, head `8425feead` (wave 1: RA2 dc1aeebd8, B2 b2e8e29c3, FJ2 d93fce449, F2 4e8074a07, F3 505542d80, T 5342dcb2c; B3 left out).
Candidates: B1b `0724c495`, B2 `4c4464d2`, B3 `5e18dadf`, F2 `5e76ece2`, F3 `3de2db17`, T `dbb33eb6`, F1b `1dc16d39` (heads from lane-heads.md).
Sources: the six RESULTS files, lane-heads.md, `docs/design/next-batch-2026-11-26/RESULTS-lane-z3.md` (how wave 1 was built), `docs/process/runbook.md` (Before a push, Merge), `scripts/orchestrator/{merge_preflight,merge_audit,prepush,select_app_tests}.py`, `knowledge/findings/merge-leaves-conflict-markers.json`.

## 1. What I found in the inputs that shapes the plan

1. **The recorded heads do not all match the reports.** The lane-heads times are UTC; now is 19:30 UTC.
   - F1b: head `1dc16d39` is from 17:49 UTC (23:19 IST), but its report is stamped 01:00 IST. It describes Opus round 2 fixes, "full vitest 4337/4337, final check running", and a hand-over commit "pushed after TOTAL PASS". The listed head is therefore older than the report and has no recorded TOTAL PASS. It also lacks the round-2 money fix (builder add path: a vanished lock released with no marker check, so a second add could go out under a new key).
   - B1b, B3, F3: the gated commits differ from the listed heads. B1b gated `a9b2d38b4`, head `0724c495`. B3 gated `79d523174`, head `5e18dadf`. F3 gated `cac25b2fb`, head `3de2db17`. The later commits are said to be RESULTS/STATUS only. I have not seen that: it is checked in step A4.
   - B2: `18bc08178` had one TOTAL FAIL (timing flake in `test_feed_control`, passes alone). The report says the final head passed, but its 00:05 fix commits came after.
   - T: no report, no gate line.
   Rule for the whole wave: I merge by full SHA, never by branch name, and I fetch before every merge. A branch that moved is a new input (A4), not something I take silently.
2. **TOTAL PASS from `prepush.py` does not cover any database test** (B2 finding: 2413 skipped; `TEST_DATABASE_URL` is unset by the brief's own command). B2, B1b and B3 all changed money or worker paths and their proofs are DB tests. So every gate below has a separate DB step on the local PostgreSQL 16 `ofo_test` (as in the Z3 hand-over: `OFO_REQUIRE_DB_TESTS=1`, `OFO_TEST_DB_PER_FILE=1`, `TEST_DATABASE_URL` as `ofo_app`, `TEST_ADMIN_DATABASE_URL` as postgres, redis). Never `db_run.py` in this container: it targets the owner's host, which also serves production (CLAUDE.md, runbook).
3. **Known red on the base, not a merge artefact:** `tests_app/test_exit_door_real_fd3.py::test_n7_a_stop_stored_then_a_failed_kind_read...` (`calls["n"] >= 2`, got 1; Z3 defect D1, B2 and B1b both list it). I run the DB set on `8425feead` first (A5) so every later red is classed "on the base" or "new".
4. **B2's migration was edited in place after wave 1.** `0064_order_attempts` is on the integration branch (renumbered by Z3). B2's later commits change it again: `ON DELETE CASCADE` on `strategy_id`, plus `request_key` and a body hash on the attempt; the report says "not yet applied anywhere". That is only safe if no database has 0064 applied. Z3 ran it on a throw-away database only, and "round 3 ready for the PC: no". I confirm this (A6) before merging B2. If any real database has 0064, the edit must become a new 0065 file instead (and then R1's `0063_position_tags` renumber moves to 0066).
5. **Overlap map (what two lanes both touch), from the reports, to be confirmed with the real diffs:**
   - `ofo/errors/templates.py`, `tests/errors/template_pins.json`: B2 (590), B3 (`outcome_running_not_live`), maybe B1b. Codes must stay unique; the pins file is merged as data (union of keys).
   - `routes/paper.py`: B2 (4 decorators + import), B1b (`_stored_close_snapshot`, `_adjustment_marks` area). Text overlap is likely.
   - `tests_app/test_route_latency_budget.py`: B2 (statement ceilings, guard adds statements) and B3 (ten distinct strategies, ceilings). Semantic clash possible with no text conflict.
   - `PR241_SELECTION`: B3 registered an entry; B1b says a new entry breaks `test_pr241_diff_selects_both_red_files_within_the_cap`. Run that test after B3.
   - Frontend: F1b (unknownLocks.js, PaperStrategies.vue, StrategyBuilderPage.vue, SaveDraftBar.vue, PaperBookPanel.vue, screen-inventory .md/.json) against F2 (Execute page uses the same lock store; PaperStrategies summary field) and F3 (PaperStrategies.vue, PaperBookPanel.vue, PositionsPage.vue, paperList.js). F1b is based on FJ2 `d93fce449` and has neither F2 nor F3.
   - `docs/process/friction-log.md`: rows of both sides. `knowledge/findings/INDEX.md`, `screen-inventory.json`: generated, regenerated, never taken from a side.
6. **Z3's rules for wave 2 stand:** F2's versions win on `AdjustPlanSheet.vue` and `PlanEntry.vue` (coordinator's rule); do not delete another lane's tests in a merge; B3 had to drop its duplicate Return template (it did: RA2's 589 is used); R1/R2 (`feat/real-same-screens-*`) stay out until the coordinator names a commit.

## 2. Preparation (nothing touches `integration/weekend-r3-1129` until section 4)

Purpose: wave 2 build, TTL 48 h, removed after the final push (F1).
- A1. Work in a new worktree on a local branch `build/w2-1129` cut from `origin/integration/weekend-r3-1129`. Environment as in the Z3 hand-over: `pip install ruff==0.15.12`, `pip install -r requirements-dev.txt -r requirements-app.txt`, `npm ci` in `frontend/`, `git fetch --unshallow`, start PostgreSQL 16 and redis, migrate `ofo_test` to head. Run the gate with proxies unset and `--jobs 4`. Each `git commit` is its own call (hook).
- A2. `git fetch origin`. Confirm `origin/integration/weekend-r3-1129` is still `8425feead`. If it moved, read `git log 8425feead..origin/...`: records only, merge it in and carry on; code, rebuild the baseline (A5) on the new head.
- A3. For each lane: `git rev-parse origin/<branch>` against lane-heads.md. Same SHA: go on. Different: A4.
- A4. Moved or gated-commit-differs check. For each lane, `git diff --stat <gated sha> <head>` and `git log <gated>..<head> --format=%h %s`. Only RESULTS, STATUS, docs/records paths (`tools/change_scope.py` `path_is_docs`): the head is as proven as the gated commit. Any code or test path: the head is unproved, so that lane needs its own targeted tests (and prepush if the change is more than a few lines) before it goes in, or it is left out. A head newer than lane-heads: I read its commits and its STATUS line first; code in them, with no TOTAL PASS stated, means I stay on the SHA of lane-heads.md and list the newer push for the owner.
- A5. Baseline on the unmerged `8425feead` (run in the background while I read diffs): `prepush.py --jobs 4` (the integration head's last recorded gate is wave 0, 954.9 s; wave 1 has only a combined check pending), plus the DB set: every `tests_app` file that any lane's diff touches or adds, the 69 order-door files B2 listed (grep of /orders, /execute, tracking/exit, /triggers, /keep, request_key, guard names), and `select_app_tests.py` output. Save per-test results as `baseline.txt`. Reds here are "on the base".
- A6. Migration question (finding 4): ask the coordinator/Z3 notes whether any real database (CI database of pull 881, the PC) already ran `0064_order_attempts`. Evidence to read: Z3's statement above, the CI log of pull 881, `alembic_version` of any database I can reach. Unknown means treat it as applied: B2's edit goes in as a new `0065` file, and I tell the owner.
- A7. Read the real overlap before merging: `git diff --name-only 8425feead <head>` per lane, intersect the lists (the shared-file list of `overlap_gate.py` does the same by machine), compare with the map in finding 5. Read, in full, B1b's test-only hooks `OFO_TEST_QUERY_DELAY_MS` / `OFO_TEST_QUERY_ECHO`: they must be dead unless `APP_ENV=test` (production code with a switch an env var can turn on is not acceptable; see section 5). Read T's diff (`git diff --stat 5342dcb2c dbb33eb6` and the changed tests): no report exists, so the diff is the report.
- A8. Dry run of every textual conflict on a throw-away branch: `git merge --no-commit --no-ff <sha>` in order, then `git merge --abort`. This tells me the conflict files and size before I commit to the order. The real merges happen on `build/w2-1129`.

## 3. Order, and what runs after each merge

Order is by risk and dependency: the lane that holds the base for the others first; the lane with the oldest base and the money clock last among the backends; tests after the code they test; frontend after backend (F2's W-30 line needs B3's `fires_at`; F3's as-of needs RA2/B1b's stored-close `as_of`).

| # | Merge (by SHA) | Why here | Expected conflicts |
|---|---|---|---|
| 1 | B2 `4c4464d2` | Holds wave 1 (8425feea) already, so it should merge as fast-forward; carries the order guard and the 0064 edit that the other backends' tests meet; migration proof is cheapest on a clean base | none expected; templates/pins if B3 moved first (it does not) |
| 2 | B3 `5e18dadf` | Holds wave 1; read-only plan-watch work; RA2's 589 already used | `templates.py`, `template_pins.json` (B2 590), `test_route_latency_budget.py`, `PR241_SELECTION`, friction log |
| 3 | B1b `0724c495` | Oldest base (RA2 `dc1aeebd8`, not B2/B3); worker, monitor, stop-firing clock: the riskiest backend, so it goes on a tree already proven with B2 and B3 | `routes/paper.py`, templates/pins, worker tests; check `git log integration..B1b` for RA2 commits beyond `dc1aeebd8` (Z3: "RA2 newer only through B1b") and list them |
| 4 | T `dbb33eb6` | Tests only; goes on the finished backend so its tests meet all backend code | test files that B2/B3/B1b also changed |
| | **Backend gate + checkpoint push A** (section 4) | | |
| 5 | F2 `5e76ece2` | Holds wave 1; plan screens and Execute page lock | `AdjustPlanSheet.vue`, `PlanEntry.vue` (F2's wins), friction log |
| 6 | F3 `3de2db17` | Holds wave 1 but not F2's later work | `PaperStrategies.vue`, `PaperBookPanel.vue`, `PositionsPage.vue`, `AdjustPlanSheet.vue`/`PlanEntry.vue` (F2's wins, as in wave 1; F3's `levelText` duplicate declaration happened last time) |
| 7 | F1b: only if its final head arrives, see section 5 | Money-path lock logic, largest frontend overlap | `unknownLocks.js`, `PaperStrategies.vue`, `PaperBookPanel.vue`, `SaveDraftBar.vue`, screen-inventory (regenerate) |
| | **Frontend gate + checkpoint push B** | | |

After EVERY merge (cheap, minutes), before the next one starts:
1. `git grep -nE '^(<<<<<<< |>>>>>>> )'` empty, and `python -c "import ast; ..."` / `node --check` on each resolved file (wave 1 committed a file with markers once; the ratchet caught it late). `python scripts/orchestrator/merge_audit.py . <tip-before> <lane-sha> <merged-head>` exits 0 (it fails on markers and on a dropped change of either side). I read the "changed on both sides" list; I do not skim it.
2. `alembic heads` shows one head (`0064_order_attempts`, or `0065` under A6); `python scripts/alembic_migration_guard.py`.
3. Generated files regenerated, not merged: `python tools/build_findings_index.py .` and `--check`; `template_pins.json` merged as union of keys; unique error code test (`tests/errors`).
4. The lane's own new test files, run one file at a time (DB files with the local-database environment above), plus the neighbour files it names in its report. After B2: its 3 new files, `test_order_request_key_durable_fd3`, `test_execute_revision`, `test_route_latency_budget`, `test_exit_door`. After B3: `test_plan_watch_batch_b3_1128`, `test_outcome_running_b3_1128`, `test_plan_watch_fires_at_b3_1128`, `test_route_latency_budget`, the PR241 test. After B1b: its 8 new files (`test_five_closed`, `test_unknown_calendar_book`, `test_history_stored_close`, `test_market_clock`, `test_t106`, `test_review_closes`, `test_restart_report`, `test_first_badge`) and the neighbours it lists (monitor, worker, heartbeat, plan_stop chain).
5. `python scripts/orchestrator/merge_preflight.py` (mypy of changed files, collect-only of both suites, repo scans): the cheap catch for a clean textual merge that no longer runs. Frontend merges: `npm run lint`, `npm run build`, then the vitest files each lane names plus every file touching `unknownLocks.js` / `PaperStrategies.vue` (not only the targeted ones: F1b's own friction note says three 22-minute gates failed on one frontend test each that the targeted runs missed, so I run the whole vitest suite once at the frontend step).
6. A WIP commit per merge so a hard stop never loses work.

## 4. The two gates and the pushes

**Backend gate (after merge 4).** On `build/w2-1129`: `prepush.py --jobs 4` (about 18 to 25 min; the preflight inside it stops a bad merge early), then the DB set: all `tests_app` files the merged diff touches + `select_app_tests.py` output + the 69 order-door files, one file at a time with `OFO_TEST_DB_PER_FILE=1`. Compare with `baseline.txt`: same reds as the base (D1 only) is a pass; any other red is new. Migration proof on a fresh database: upgrade head, down to 0062 (the Z3 pattern: 81 s up, 59 s down), up again; `alembic heads` one. Then a rerun of `test_feed_control` alone if prepush shows it red (B2's known flake).
If green: checkpoint push A, a fast-forward of `integration/weekend-r3-1129` from `build/w2-1129` (re-fetch first; if the remote moved, merge it, re-run the files it touched, then push). One push, with the wave line in STATUS: merged SHAs, check lines, counts, left-out lanes.

**Frontend gate (after merge 6, or 7).** `npm run lint`, `npm run build`, full `vitest`, `prepush.py --jobs 4`, the Playwright specs F3 changed (its CI-2 list: the 8 screen specs, positions and index-view specs) once at 4 workers (F3 measured about 9 min; CI at 2 workers will take 15 to 18). F3 reports 20 specs flaky-on-retry: I record which ones, I do not call them regressions unless they fail on all retries. Then checkpoint push B. CI of the pushed head is the final judge: STATUS carries "CI on <commit>: green / red / running", not a guess.

Time (IST): A1 to A8 and the baseline 01:00 to about 01:50; merges 1 to 4 with their cheap checks to about 02:40; backend gate to about 03:30; merges 5 to 6 and the frontend gate to about 05:00; leaves 3 hours before the 08:00 final wave. Run the long checks in the background and read other lanes' diffs meanwhile; do not wait on a gate with nothing else done.

## 5. What I do when something fails

General rules: a gate that fails stops the next merge. I name the cause before I rerun anything (a rerun is not a fix). At most two rounds per lane, then it is parked: out of the wave, a `parked` issue with the evidence (run output, the file, the test) and what is left (B1). I never edit a lane's product code or delete a lane's test to get green; I only resolve a textual conflict, and I write the resolution and the side taken into STATUS (wave 1's table is the format). On a failure I restore `build/w2-1129` to the last green tip (`git reset --hard <tip>` on this local scratch branch only; the integration branch was never touched).

| Failure | Action |
|---|---|
| Textual conflict | Resolve by the rules in 1.6 (F2 wins on the two plan files, both gates in templates, union in pins, friction rows of both, generated files regenerated). Any conflict in a money path (`routes/paper.py` stop/exit/order code, `order_outcome.py`, `unknownLocks.js`, worker/monitor clock) where I cannot tell which intent wins: stop, do not guess, leave that lane out and report both sides. |
| Clean merge, red on a lane's own new test | Cause is the merge or the lane? Run the same test on the lane's own head. Red there too: the lane's gate was wrong; lane out, report. Green there: the merge changed something under it; find the other lane by merging in the opposite order on a throw-away branch. The later lane in the table is the one left out. |
| Red old test, listed in `baseline.txt` | Not new. Recorded, not fixed (D1: owner lane decides if the assertion is stale). |
| Red old test not in the baseline | New regression. Name which merge brought it (the per-merge checks narrow it to one lane). That lane is out unless the fix is a conflict repair; two rounds, then parked. |
| Statement-ceiling tests (`test_route_latency_budget`, `BATCH9_CEILING`) | Both lanes raised or shaped these. Do not raise a ceiling to pass. Report the measured count and which lane added statements. |
| Migration: more than one head, or down/up fails, or a duplicate revision | Stop. One head only. Renumber the later file (as Z3 did for B2); never edit a migration that A6 shows applied. |
| Duplicate error code or template pin | Renumber the later lane's code, say so (B2 note: "if B3 or R1 picked 590, renumber mine"). |
| prepush red only in the preflight | Fix the merge cause (generated file, call shape), do not skip the preflight. |
| `prepush` red, a timing flake (B2's `test_feed_control`) | Run the file alone; pass alone and red once in the batch is recorded as a flake with both outputs, not a fix. |
| Frontend: a test pinning old behaviour fails because the other lane changed the behaviour | The lane's own test with the newer behaviour wins per the coordinator's rule; I do not delete a test, I list it for the lane to re-write (Z3 removed one test and disclosed it; I would not). |
| CI red after the push | Name the failing test, reproduce locally first, then the same two-round rule; a red that is also in wave 0 (4 known) is listed as such. |
| Remote integration head moved while I work | Merge it into `build/w2-1129`, re-run what it touched, then continue. No force push, ever. |

## 6. What I would leave out, and tell you

1. **F1b: out unless its final head arrives, passes, and I can read it.** The head I was given (`1dc16d39`, 17:49 UTC) is older than its report: the report's round-2 money fix and "final check running" are not in it, and it has no TOTAL PASS. It is also the lane with the biggest overlap with F2/F3 and it changes what blocks a second order. If the head is still the same when I reach merge 7, F1b waits for wave 3 (08:00). Cost of leaving it out: the browser-side wipe hole stays open (B2's server block is the guarantee that covers it; the browser lock is "a courtesy" per B2). If a newer head is pushed, with TOTAL PASS in its STATUS and a code diff that is only the round-2 fix, I take it after F3, with conflicts resolved per the frontend row above and `screen-inventory.json` regenerated, not merged.
2. **T: out unless I can read what it changes.** No report. In if: tests only, no product file, and green against the merged backend. Out if any of its tests fail on code it is not about, or it deletes or loosens another lane's test.
3. **A newer push on any lane that carries code the report does not describe:** I stay on the SHA in lane-heads.md and list the newer one (A4).
4. **B1b hooks:** if `OFO_TEST_QUERY_DELAY_MS` / `OFO_TEST_QUERY_ECHO` work without `APP_ENV=test` (A7), I leave those hunks out (or hold B1b) and ask. They sit in code that runs in production.
5. **B2's 0064 edit as an in-place edit:** if A6 cannot show 0064 is unapplied everywhere, I do not merge the in-place edit; it becomes 0065 (or B2 waits).
6. **R1, R2 (`feat/real-same-screens-*`), `fix/r3-frontend-f23-handoff-1128`, RA2 beyond `dc1aeebd8`:** not in wave 2; R1 needs the coordinator's named commit and a 0065+ renumber.

Things I merge but flag to you (decisions or risks that are yours):
- **B2 Return door:** `routes/execution_return.py` does not call `record_outcome`. After a crash during an Execute press with nothing stored, that strategy refuses orders (paper and real) with `order_outcome_unknown` until stored evidence appears or someone fixes the row. B2's own recommendation is 3 lines in the Return door, then an "I did not send it" answer. Do you want that wired before the PC round? It is your call (product behaviour); I do not wire it in a merge.
- **B1b item 6 (one market-open clock) changes when a stop can fire at 09:15 and 15:30;** it has an Opus review and a fixed MAJOR, tests at the bell, but "Fixed, not tested" with no PC run. It needs a PC look first thing Monday.
- **B3:** the rupee-profit target line's figures change from wrong to right; the board should be told. W-02 batch answer 10 queries instead of 219: the PC re-time on your connection is still open.
- **F3:** W-15 (leg side toggle) and the 90 s hide for the Real total are your questions; ADR-330 (60) against D-05 on the builder's Exit when a read fails is a clash I do not decide.
- **Wording pending your read:** 590 sentence (B2), "Prices are not live" (B3), two F1b sentences (if merged), "As of ..." (F3), the F2 plan lines, the Execute page sentence. The doubled "The market is closed." prefix question (B1b, B3) is still open.
- **Tests that prepush skips:** every DB test. I run them by hand and say so in STATUS; a green TOTAL PASS in the wave line will always be followed by the DB counts next to it.

## 7. What STATUS will say when I report

Merged SHAs in order; left-out lanes with the reason and the evidence; each conflict with the side taken; check lines per gate (prepush time and result, the DB counts against the baseline, migration up/down times); the open owner questions above; "CI on <commit>:" with the real answer. Commit and push only at the two checkpoints; the worktree and `build/w2-1129` are removed when the last push is done, with tracked-file counts before and after.
