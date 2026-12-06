# Wave 2 merge plan (build lane, night of 28 to 29 Nov 2026, written 01:00 IST)

Nothing is merged or pushed by this plan. Integration branch: `integration/weekend-r3-1129`, head `8425feead` (read in the checkout: HEAD is that commit; RA2 `dc1aeebd8`, B2 `b2e8e29c3`, FJ2 `d93fce449`, F2 `4e8074a07`, F3 `505542d80`, T `5342dcb2c` are in it; B3 `ecf8e8f99` is not).

## 0. What the reports say that changes the plan

1. The heads in lane-heads.md are not all the heads the reports describe. Report claim versus listed head:
   - B1b: report pushed `a9b2d38b4`, "this results file is the only later change"; listed `0724c4956` (00:21 IST). Plausible; check it.
   - B3: report "head 79d523174 plus this STATUS commit"; listed `5e18dadfc`.
   - F3: report gate TOTAL PASS on `cac25b2fb`, then a push of "29 Nov about 01:00"; listed `3de2db17` (00:52 IST).
   - F1b: STATUS 01:00 says "final check running"; the listed head is from 23:19 IST (17:49 UTC), before its round-2 money fix. F1b says the head is pushed only after TOTAL PASS. The listed F1b head may therefore not contain the fix.
   - B2 and F2: STATUS 01:00, listed heads 00:36 and 00:27 IST.
   So I merge by full SHA, never by branch name, and I re-read each head right before its merge (section 1, step 3).
2. Wave 1 on the integration branch is red in the database tests. B2 reports that build `8425feea` broke three DB tests (`test_exit_door.py` x2 on the new foreign key, `test_order_request_key_durable_fd3.py` same-key repeat, `test_d05` double click). The pre-push gate skips every DB test (B2's finding: 2413 skipped), so "TOTAL PASS" never proved them. B2 fixes all three. Hence B2 goes first and I run DB tests myself at every step.
3. B2 edited migration `0064_order_attempts` in place after wave 1 (ON DELETE CASCADE, request_key and body-hash columns, narrower grant). B2 says "not applied anywhere". Wave 1 only ran it on throwaway databases (Z3 hand-over); the PC is at 0061. I confirm on the board that no persistent database ran the old 0064. If unconfirmable the plan still holds: I add a check that upgrades a database from 0063 to head with the new file, and I tell the owner the PC must go from 0061 to head in one run.
4. B1b carries RA2 commits newer than integration's `dc1aeebd8` (`1f8e0018c` is not an object in this checkout, so it is not in integration). It fixes a hole in RA2's code: `regime_inputs._attempt` can write the Kite access token into the log (a transport `ValueError` text). That hole is on the integration branch now. This is why B1b goes second.
5. T's report is missing (test changes only). I do not merge a lane I cannot read about unless its diff proves it is tests-only (section 2, row 4).
6. F1b changes `unknownLocks.js` semantics (a vanished lock is not a decision; `restoreVanished` writes back a held lock with no "decided" marker). F2's Execute page (merged in wave 1 on FJ2's `unknownLocks.js`) drops its `execute:<id>` lock on a usable reply and writes no marker. In a second tab F1b's rule might write that lock back and block Prepare there. I have not run this; it is my reading of two reports. It gets its own test in stage 3.

## 1. Preparation (before anything touches the integration branch)

Work in a scratch worktree on a local branch `w2-prep` cut from `origin/integration/weekend-r3-1129` at `8425feead`. No remote branch is created; nothing is pushed until a stage's checks are green.
1. Environment (Z3 hand-over and lane friction notes): `pip install ruff==0.15.12`, `pip install -r requirements-dev.txt -r requirements-app.txt` (fakeredis; F2 lost a run for want of `lupa`, so check it imports), `npm ci` in `frontend/`, unshallow the clone. Local PostgreSQL 16 `ofo_test` and Redis as in Z3's hand-over. I do not use `db_run.py` for these proofs (it targets the owner's host; Z3 says never here); one test file at a time with `OFO_TEST_DB_PER_FILE=1`, proxy variables unset.
2. Fetch, then `git ls-remote origin integration/weekend-r3-1129` must still be `8425feead`. If someone pushed on top, start from the new head and redo steps 3 to 5 for it.
3. Pin each head. For every lane: `git rev-parse origin/<branch>` against lane-heads.md and against the SHA named in the report. Then `git log --stat <report sha>..<head>`: the only allowed difference is the RESULTS/STATUS file. A code commit I have not read about = that lane waits and is read first (not merged blind).
4. Ancestry: `git merge-base --is-ancestor 8425feead <head>` for B2, B3, F2, F3 (they say they merged wave 1). Yes means their delta against integration is only their own later work, the small and clean case. No for B1b, F1b, T (not merged with wave 1; F1b is based on `d93fce449`; B1b on RA2).
5. Real delta and overlap map: `git diff --name-only 8425feead...<head>` per lane, then the files named by two or more lanes. Expected overlaps from the reports: `ofo/errors/templates.py` and `tests/errors/template_pins.json` (B2, B3, B1b), `routes/paper.py` (B2 four decorators; B1b items 4 and 5), `test_route_latency_budget.py` (B2, B3), `PR241_SELECTION` (B3), `AdjustPlanSheet.vue`, `PlanEntry.vue` (F2, F3), `PaperStrategies.vue`, `PaperBookPanel.vue` (F3, F1b, F2), `unknownLocks.js`, `SaveDraftBar.vue`, `tracking.js` (F1b, F2), `docs/design/next-batch-2026-11-26/screen-inventory.md/.json` (F1b, possibly F3), `docs/process/friction-log.md`, `knowledge/findings/INDEX.md`.
6. Dry-run every merge in the planned order with `git merge-tree --write-tree` in the scratch worktree (no commit): it lists the conflicts before I spend a check on them. Write the conflict list and the rule I will apply to each into my RESULTS file before I resolve any.
7. Resolution rules (from the wave-1 record and the coordinator's rules): templates and template pins = keep both sides (union of keys; codes 589 RA2 and 590 B2 stay; if a new code collides, the later arriving one is renumbered); F2's `AdjustPlanSheet.vue` and `PlanEntry.vue` win over F3's (coordinator's rule); friction-log rows of both sides; generated files are regenerated, never taken from a side (`python tools/build_findings_index.py .`; screen-inventory JSON with `node frontend/e2e/support/inventory-extract.mjs`, rows of both sides kept); I delete no other lane's test in a merge (Z3 did once and disclosed it); after each resolution `ast`-parse every edited .py file and grep for `<<<<<<<` / `>>>>>>>` (must be empty); each commit is its own call.

## 2. Order

Stage 1 backend (rows 1 to 4), stage 2 frontend (rows 5, 6), stage 3 F1b (row 7) only if its gates pass. Each stage is pushed (fast-forward only, no force) after its own full check is green.

| # | Lane | Why here |
|---|---|---|
| 1 | B2 `4c4464d20` | Fixes the three DB tests red on the integration head; it is the order-door money guard; the others' DB runs are meaningless on a red base. Already contains wave 1. |
| 2 | B1b `0724c4956` | Closes the Kite-token log hole in RA2's code and brings RA2's newer commits; after B2 so the one overlap, `routes/paper.py`, is resolved on top of B2's four decorators. |
| 3 | B3 `5e18dadfc` | Plan-watch prefetch answers the check path's statements from memory by exact SQL text, so it must be tested against the final store code (B2 and B1b first). It also touches `templates.py` and `PR241_SELECTION`. |
| 4 | T `dbb33eb6d` | Tests only, after the code it tests. Merged only if its diff is only under `tests/`, `tests_app/`, `frontend/tests/`, `tests_browser/` and removes or weakens no assertion of another lane (look for the `test_n7... calls["n"] >= 2` line, red since before wave 1). Else left out. |
| 5 | F2 `5e76ece2c` | Coordinator's rule: F2's plan screens win; F3 is merged on top of it. |
| 6 | F3 `3de2db17d` | Overlaps F2 in the plan screens and `PaperStrategies.vue`; after F2. Its `cac25b2fb` gate pass covers wave 1, not F2's newer commits, so it is rechecked here. |
| 7 | F1b (head to be confirmed) | Oldest base, largest overlap with F2 and F3, and not final (check still running at 01:00). Last, so everything else is its regression net. |

If a lane drops out, the rest keep their order. Dependencies: 2 needs 1 only for the `paper.py` text; 3 does not need 2; 6 needs 5; 7 needs 5 and 6.

## 3. Checks, and when

After EACH merge, before the next (minutes):
- conflict-marker grep, `ast` parse, `python scripts/orchestrator/merge_preflight.py` (mypy call/name mismatches over every file, collect-only, repo scans; the runbook says to run it after any merge of two branches);
- the lane's own new test files, one at a time (names are in each report), and the neighbours it names;
- `alembic heads` is one head.

Per lane, DB tests (not covered by the pre-push gate), one file at a time with `OFO_TEST_DB_PER_FILE=1`:
- after B2: the 69 order-door files plus `test_execution_plan_store.py` that B2 ran (2203 passed, 1 failed: `test_n7...` in `test_exit_door_real_fd3.py`, known red, B1's stale `>= 2`); the three tests broken by wave 1; `tests/errors` (code uniqueness); migration: fresh database up to head, down to 0062, up again, `alembic heads` = `0064_order_attempts`, plus an upgrade from 0063 with the edited file;
- after B1b: the neighbours it lists (`test_paper_monitor`, `test_monitoring_state`, `test_background_worker`, `test_background_cycle`, `test_worker_j3`, `test_plan_stop_worker_chain`, `test_worker_heartbeat`, `test_report_race`, `test_monitor_reports_fe2`, `test_held_stop_ra`, `test_monitoring_status_route`) and its new files (`test_five_closed`, `test_unknown_calendar_book`, `test_history_stored_close`, `test_market_clock`, `test_t106`, `test_review_closes`, `test_restart_report`, `test_first_badge`, all `_b1b_1128`), plus B2's order-outcome files again (the `paper.py` overlap);
- after B3: `test_plan_watch_batch_b3_1128` (statement count must be the same for 3 and 9 rows), `test_plan_watch_fires_at_b3_1128`, `test_outcome_running_b3_1128`, `test_route_latency_budget`, the test that every statement copy equals the store's own text, and the B1b and B2 files again (store text may have changed);
- after T: the files T changes, and `test_pr241_diff_selects_both_red_files_within_the_cap` (B1b warns a new `PR241_SELECTION` entry breaks it; B3 added one).

Checkpoints with the full gate:
- End of stage 1 (rows 1 to 4): `python scripts/orchestrator/prepush.py --jobs 4` (about 20 min), then the DB sets above once more on the final tip. B2 saw one timing flake in `test_feed_control` (passes alone); a flake is rerun alone once and recorded, never ignored.
- End of stage 2 (rows 5, 6): full prepush again; the Plan block pins (`plan-entry-levels-f2-1128`) with F3's as-of tests (`stored-close-screens-f3-1128`, 9); and `frontend/tests/plan-card-levels-fj2-1128.test.js` must not have come back (wave 1 deleted it; F3's branch could restore it).
- Stage 3 (F1b): its own tests (`exit-lock-wipe-f1b`, `exit-lock-wipe-builder-f1b`, `unknown-locks-f1b`, `save-bar-f1b`, `builder-add-key-f1b`, `dialog-unknown-f1b`, `dialog-note-first-f1b`, `builder-open-retry-f1b`) AND F2's `execute-lock-f2-1128` and the two re-expressed `group-a-r3-one-key-r3-fj` cases together; a new test for risk 0.6 (two tabs, Execute lock dropped by a reply in tab A, tab B must not write it back); the whole vitest suite once (F1b lost three 22-minute gate runs to tests only the whole suite catches); the browser specs F3 rewrote, which may pin the old unknown-outcome sentence F1b changes ("Check Orderbook before trying again"); then full prepush.
- After each push: CI on the pushed commit (PR 881; the browser step takes 15 to 18 minutes on the 2-worker runner). The STATUS line states "CI on <sha>: green, red or still running", nothing more.

## 4. When something fails

1. Name the cause by three points: the same test on (a) the integration parent, (b) the lane head alone, (c) the merge. Red only at (c) = merge defect (mine); red at (a) = already red on integration (known: `test_n7`, wave 0's four CI reds, the three DB tests B2 fixes); red at (a) and (b) = the lane's own defect; red only in the gate and green alone = flake.
2. Merge defect: fix it in the merge commit (one side, a renumbering, a double declaration like wave 1's `levelText`), failing test first where code changes, and record it with its side. At most two rounds per lane.
3. Lane defect, or still red after two rounds: reset the scratch branch to the commit before that merge (nothing was pushed), skip the lane, continue with the rest, and write a parked entry with the failing test, the three-point result and what is left. Never `--no-verify`, never skip or delete a test to get green, never edit a lane's code beyond what the merge needs.
4. A red on a money path (order guard, request key, lock release, stop) stops the stage: nothing from that stage is pushed until the cause is named, even if the gate is otherwise green.
5. Integration moved while I worked: fetch, merge the new head into `w2-prep`, redo section 3 for what changed. A rejected push is never forced.
6. Environment failures (missing ruff, fastapi, lupa, fakeredis; a hook refusing a chained commit) are fixed, not worked around, and logged in the friction log.

## 5. What I would leave out, and tell you

Left out unless its gate passes (default expectation at 01:00: left out):
- F1b. Its final check was still running at 01:00; the listed head (23:19 IST) predates its round-2 money fix (the builder Add path released a vanished lock; two posts in the reviewer's run). Gates: the pushed head contains the test "same-tab wipe without an event" in `builder-add-key-f1b-1128`, the report shows TOTAL PASS on that head, and F2's Execute lock test passes with it. If not, I tell you the lane is not in, and that B2's server block is the only guarantee meanwhile.
- T, if its diff is not tests only or it weakens another lane's assertion.
- Any lane whose head moved beyond its report with a code commit I have not read.

Merged, but you should know:
- B2: a REAL Execute attempt that stored nothing never releases by time. Until the Return door calls `order_outcome.record_outcome` (about 3 lines in `routes/execution_return.py`, on no lane's list), a crash during an Execute press blocks that strategy's paper and real orders. B2 asks you; my recommendation is to wire the Return door before the PC pull. I do not build it (outside a merge brief).
- B2's migration 0064 was edited after wave 1 (0.3); its sentence `order_outcome_unknown` (code 590) is "pending owner read".
- B3: the rupee profit target line on Plan watch changes figures (wrong to right), so tell the board. B3's prefetch serves the check path's statements from memory by exact text: same answers, tested row by row against the single route, Opus-reviewed twice, but new machinery on the plan-watch display.
- B1b: the first-report delay after a worker restart is reduced (heartbeat, per-trade badge), not removed; the list is still read whole before the first check (about 40 s for nine trades on your link). The finding "stale quote served as LIVE on a day the calendar cannot answer" is recorded, not fixed.
- Open and not in any merge: `PaperStrategies.vue` cancels the in-flight plan batch on every refresh; SaveDraftBar polls `execute:<id>` (422 every 5 s); `tracking.js` classes a 585 as refused; builder Exit greyed on a failed read (D-05) against ADR-330 (60).

Questions waiting for you (none blocks the merge; I record, I do not decide): wording of the closed-market entries sentence (build has "The market is closed." first; possible double print); permanent block versus "I checked the Orderbook" on unreadable lock storage (F1b Q1, F2 Q a); B2's real-attempt release; W-15 side toggle (F3); whether the 90 s stale rule for the Real total is right; whether the table total follows "Add booked P&L" (F2 b); T-09 playbook label needs a new playbook version.

## 6. Timing and record

Start 01:00. Preparation 15 min; stage 1 about 90 min including one full gate; stage 2 about 60; stage 3 about 45. Done about 05:00, before the 08:00 final wave and the 10:00 freeze. At 80 percent of any stage's time I stop starting new lanes, commit what is verified and report. The record is `RESULTS-lane-z4.md` (STATUS line first: heads merged by SHA, heads left out and why, conflicts and sides, checks with result lines, CI state), written from commands run, not from the lanes' reports.

## Basis and limits

Written from the six reports, lane-heads.md and the checkout at `8425feead` (read: Z3's results, `merge.py`, `merge_preflight.py`, `prepush.py`, the runbook). The lane branches are not in this checkout, so I ran no diff, merge-tree or test; every overlap and risk above comes from the reports, and section 1 steps 3 to 6 turn them into facts before the first merge.
