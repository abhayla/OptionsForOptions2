# Wave 1 merge plan (Sat 28 Nov 2026, 22:00 IST; build lane; nothing merged yet)

Integration branch `integration/weekend-r3-1129`, head `a1d704225` (wave 0 in; REPO HEAD matches). Lanes: B2 `b2e8e29c3`, RA2 `dc1aeebd8`, B3 `ecf8e8f99`, F3 `505542d80`, F2 `4e8074a07`.
Basis: the five RESULTS files, lane-heads.md, and REPO's tree at a1d704225. The lane commits are NOT in my checkout (cat-file fails for dc1aeebd8), so every clash below comes from the reports plus today's tree. Step 0 turns each into a measured fact before any merge.

## Order and why
1. **B2** (order-door guard, migration 0063 `order_attempts`, request-key change). It carries the money guarantee (no second order after an unknown outcome) and the CI Redis fix. It touches paper order routes (4 decorators), the Execute door and `request_key.py`. Merged first, it keeps migration number 0063 and everyone else is judged against it.
2. **RA2** (stored-close book, StrategyOut.position_kind, spot_at migration, worker/monitor fixes, wording). Backend, largest. Its migration is renumbered to 0064 (clash 1).
3. **B3** (plan-watch batch, outcome "Prices are not live", pins). Backend, narrow files; after RA2 so its wording and pin edits are settled against RA2's.
4. **F3** (frontend: as-of on stored-close books, real total after disconnect, 409 text). It is only correct on top of RA2's answers (LIVE + `as_of`). Standing rule from F3's STATUS and the coordinator: RA2 goes in only together with F3.
5. **F2** (frontend plan screens, Execute page lock). Last: it wins on `AdjustPlanSheet.vue` and `PlanEntry.vue` (its STATUS: keep F2's at the build wave), and its Execute lock sits on B2's server block, so B2 must already be in.

Backend before frontend so every page test runs against the real server answers once; B2 first because it is the only lane that changes what an order can do.

## Step 0 (before any merge, nothing changes)
- Fetch the five branches; confirm each tip equals the sha in lane-heads.md. Merge the listed sha, not the branch tip: B2 and RA2 say batch 2 is due 01:30 and will move their tips.
- Report/commit mismatches to settle: F3's STATUS says 23:20 but its commit is 16:18 UTC = 21:48 IST; RA2's report names head 88500c2a9 while lane-heads gives dc1aeebd8 (a later merge of integration into RA2); B2's full gate passed on 507c3c86f, later commits (788fad5c2 review fixes, b2e8e29c3) have no recorded gate; RA2, B3 and F2 say their last gate was pending or running. Treat none of the five heads as gate-green: the wave gate is the proof.
- For each lane: `git merge-base --is-ancestor a1d704225 <sha>` (RA2 and B2 say they contain wave 0), `git diff --stat a1d704225...<sha>` (read the file list against the clash table), `git merge-tree --write-tree a1d704225 <sha>` for each pair in the planned order (dry run, no ref, no tree change) to see the real conflicts.
- Clean tree, a new worktree for the wave with a purpose and 48 h TTL (rule F1); one DB at a time, `OFO_TEST_DB_PER_FILE=1` for any multi-file run; proxy variables unset; install `requirements-dev.txt` (RA2 adds `lupa==2.8`) and `npm ci` first (B3's friction row: a fresh container lacks both).
- Record the one known baseline: `tests_app/test_exit_door_real_fd3.py::test_n7_...` (B2 saw it red on its base, green on its final head).

## Before each merge
1. Tree clean, on the integration branch at the previous step's merge commit (or a1d704225).
2. Lane tip equals the listed sha; the step-0 dry run shows only the conflicts named below.
3. `alembic heads` on the planned merged tree: one head (`test_alembic_migration_guard`).
4. The lane's new template keys and codes checked against the integration tree (`tests/errors/test_template_codes_unique.py`: renumber the new one, no exceptions).
5. The lane's named test files exist on the sha (they are the post-merge check).

## After each merge (merge commit, not squash)
1. `python scripts/orchestrator/merge_audit.py . <integration-before> <lane-sha> <merged-head> [allowed extras]`: nothing dropped, no conflict markers; read the "changed on both sides" list against the clash table.
2. `python scripts/orchestrator/merge_preflight.py` (frontend/dist build, mypy call/import mismatches, collect-only of both suites): a textually clean merge can still break calls.
3. Seconds-long guards: ruff (pinned `ruff==0.15.12`), `tests/errors/test_template_codes_unique.py`, `tests/errors/test_template_pins.py`, `tests_app/test_alembic_migration_guard.py`, `tests_app/test_reply_inventory.py`, `tests/orchestrator/test_select_app_tests.py`.
4. The lane's own new tests, one file at a time through `db_run.py` (listed per lane below), plus the neighbours it names.
5. If any of 1 to 4 is red: one fix round at most; otherwise reset the merge commit and park the lane (issue with evidence). Continue with the next lane only if it does not depend on this one (F3 depends on RA2; F2 on B2).

## Clashes expected and how each is settled
| # | Clash | Lanes | Settlement |
|---|---|---|---|
| 1 | Both add Alembic **0063** (`order_attempts` vs `basket_facts_spot_at`): two heads, the guard fails | B2, RA2 | B2 keeps 0063. RA2's file becomes `0064_basket_facts_spot_at.py`, its `down_revision` points at B2's 0063 revision id; fix names in its tests and comments. RA2 also edits the app-role allow-list chain text inside the migration ("block 34, six to seven INSERT columns", RuntimeError on a changed shape): re-read that chain after B2's grants (B2 narrows grants for `order_attempts`); both must hold. Then upgrade, downgrade -1, upgrade on a clean DB; one head. `record_basket` falls back to the six-column insert, so code/migration order is safe (RA2's note). |
| 2 | Both use code **STRATEGY_VALIDATION_589** for the same Return refusal: RA2 `execution_return_changed` (wired to the route, tested), B3 `execute_return_changed` (not wired; B3 says the raising route is B2's); wordings differ. `test_template_codes_unique` goes red, and two keys for one sentence is a catalogue bug | RA2, B3 | Keep ONE: RA2's (a route raises it, it has tests). In B3's merge delete `execute_return_changed`, its pin in `template_pins.json` and its test lines. Both texts go to the owner (both "pending owner read"). Do not edit `routes/execute.py` for B3's request to B2: moot. |
| 3 | **Code 590** (B2 `order_outcome_unknown`) may collide with another new code (B2 flags it; B3 and R1 also pick codes) | B2 vs all | The unique-code test after each merge. B2 is first, so a later lane renumbers (next free number) and its pin entry moves with it. |
| 4 | `tests/errors/template_pins.json`: B2, RA2, B3 all append "pending owner read" pins; RA2 also moved pins with changed strings | B2, RA2, B3 | Union by key, never one side whole; then `test_template_pins.py`. |
| 5 | `exit_market_closed_entries*`: RA2 adds "The market is closed." as a prefix and moved pins/tests; B3 says the tree has no prefix and changed nothing. On a1d704225 the text has no prefix (`explanations.py:1583-1585`; `test_handovers_fe3_1128.py:23` pins it). RA2 asks the owner whether the page prints the prefix once (Add to Paper dialog shows two lines both starting with it) | RA2, B3, F3 | No file clash with B3. RA2's wording stays as built, with its double-prefix question for the owner. After RA2 and again after F3 run F3's guards `exit-market-closed-adr330-60` and `exit-rule-all-doors-r3-fj` (vitest). |
| 6 | `tests/orchestrator/test_select_app_tests.py` `PR241_SELECTION`: B3 added `test_outcome_running_b3_1128.py`; RA2 reports that any added file breaks `test_pr241_diff_selects_both_red_files_within_the_cap` | B3 vs RA2 | Remove B3's registration line in B3's merge (B2 and RA2 registered nothing); run that test file. |
| 7 | `routes/paper.py`: B2 edits 4 decorators + an import; RA2 edits `_book`, the list, `_closed_row`, adds `_stored_close_snapshot`, `_day_snapshot` | B2, RA2 | Different hunks, expect clean. After: `misguarded_order_routes` still empty, RA2's `test_stored_close_*`, `test_paper_routes`, B2's `test_order_outcome_b2_1128` green. |
| 8 | Execute / Return door: B2 adds the deadline and outcome guard on the Execute door; RA2 changes the Return refusal id (item 9b) | B2, RA2 | Possible same-file hunks; keep both edits; then `test_execute_revision.py` (16) and RA2's wording test. |
| 9 | `request_key.py` and its tests (B2: Redis only a hint; the durable table decides) vs RA2's neighbours `test_order_request_key_*`, `test_exit_door_real_fd3.py` | B2, RA2 | Re-run `test_order_request_key_r2_fd2` (12), `..._durable_fd3` (20), `test_exit_door_real_fd3` (14) after RA2; B2 changed three of these tests. |
| 10 | `paper_monitor.py` `BookUnreadError`: RA2 deletes the class and the "all kinds unknown" guess (still at lines 163 and 292 on a1d704225); B3 calls `kinds_of` once in its prefetch | RA2, B3 | Nothing else imports the class (grep clean). After B3 run B3's batch tests with RA2's `test_missing_row_ra2_1128` and `test_kinds_unread_fe3_1128`. |
| 11 | Generated/pinned counts: RA2 adds `position_kind` (a `kinds_of` read) to the strategy reply and regenerates `reply_inventory.py`; B3 lowers the plan-watch single ceiling 27 to 26, rewrites the latency rig seeding, adds `BATCH9_CEILING` 136 | RA2, B3 | Regenerate generated files with their script after both are in, never hand-merge; then `test_route_latency_budget`, `test_plan_watch_batch_b3_1128`, `test_reply_inventory`. A ceiling may only go down; if one goes up, stop and name the lane. |
| 12 | `adjustment_readers.py`, `plan_watch.py`: only B3 edits them. F2 asks RA2 to send `fires` on the not-computable plan-watch row (W-30) | B3, F2 | No clash. W-30's Positions row is built by nobody (see leave-outs). |
| 13 | F3's branch already merged FJ2's hand-over (f23, `4297f7065`), which is NOT on integration; F2 compared with it but did not merge it. F3's merge brings FJ2's `AdjustPlanSheet.vue`/`PlanEntry.vue` and tests; F2 rewrote the same two files | F3, F2 | F3: accept as is. F2: on those two files take F2's version (its STATUS and the coordinator's choice), then re-run FJ2's `plan-pair-stale-fj2-1128` (F2 says both pass together) and `plan-card-levels-fj2-1128`. The latter pins FJ2's wording ("Target: 50.00 % of max profit") and will be red against F2's "Target: 50 % (Rs 1950.00)": retire or re-express it per F2's note and list the choice for the owner. |
| 14 | `PositionsPage.vue`, `MyStrategiesPage.vue`, `PaperStrategies.vue`, `PaperBookPanel.vue`: F3 (as-of lines, 409 block) vs F2 (W-29 step 57: no Plan watch box on a closed trade; F2 says no PaperStrategies edit needed) | F3, F2 | Expect clean. After F2: `plan-watch-closed-f2-1128` with F3's `stored-close-screens-f3-1128` and `paper-paused-*` together. |
| 15 | Screen inventory (generated): F2 regenerated it after its guard failed; F3 also changed visible text | F3, F2 | Regenerate with its tool after both; the guard must pass. |
| 16 | F3's stored-close tests use a mocked `state: LIVE, as_of: <past>`, not RA2's real reply | RA2, F3 | One wave-end check against the real server answer (below). |
| 17 | `requirements-dev.txt` gains `lupa==2.8` (RA2); B2's CI fix must run Redis-less | RA2, B2 | Install first; wave-end Redis-less `npx playwright test e2e/execute-screen.spec.ts --project=desktop-1280` (B2's recipe). |

Per-lane post-merge test lists (on top of the common five steps):
- B2: `test_order_outcome_b2_1128` (10), `test_order_outcome_real_b2_1128` (1), `test_request_key_b2_1128` (4), `test_execute_revision` (16), `test_order_request_key_r2_fd2` (12), `..._durable_fd3` (20), `test_execution_plan_store` (103), `test_exit_door_real_fd3` (14), the scenario-isolation test.
- RA2: `test_stored_close_paper_pnl_ra2_1128` (3), `test_stored_close_not_live_ra2_1128` (3), `test_strategy_out_position_kind_ra2_1128` (2), `test_missing_row_ra2_1128` (3), `test_t106_ra2_1128` (2), `tests/adjustment/test_silent_reason_ra2_1128` (4), `test_exit_slot_cleanup_ra2_1128` (2), `test_restored_pause_ra2_1128` (2), `test_basket_spot_at_ra2_1128` (4), `test_wording_ra2_1128` (4), `tests/errors` whole (726), `test_review_fe3_1128`.
- B3: `test_plan_watch_batch_b3_1128`, `test_outcome_running_b3_1128` (8), `test_route_latency_budget`, `tests/errors` pins.
- F3 (vitest, one file at a time): `stored-close-screens-f3-1128` (9), `stored-close-asof-f3-1128`, `real-total-disconnect-f3-1128`, `positions-not-connected-409-f3-1128`, `home-reread-f3-1128`, FJ2 guards (`paper-paused-once-fj2-1128`, `home-paused-asof-fj2-1128`, `exit-market-closed-adr330-60`, `positions-409-json-fj2-1128`, `failed-load-retry-fj2-1128`); `npm run lint`, `npm run build`.
- F2: `execute-lock-f2-1128` (8+5), `plan-sheet-levels-differ-f2-1128`, `plan-entry-levels-f2-1128` (8), `plan-reset-markers-f2-1128`, `plan-watch-closed-f2-1128`, `builder-money-figures-f2-1128`, the two re-expressed `group-a-r3-one-key-r3-fj` tests, the screen-inventory guard.

## After the whole wave
1. `merge_audit.py` over the whole wave (a1d704225 to the final head), `merge_preflight.py`, then `python scripts/orchestrator/prepush.py --full --jobs 4` on the clean committed tree (the lanes' own runs took 1140 to 1780 s). Red anywhere: name the lane that owns the file; do not push.
2. Migrations: clean DB, upgrade to head, downgrade -1, upgrade; one head; old code on the migrated DB (RA2's deploy note); the app role can use `order_attempts` and insert the seven `basket_facts` columns.
3. Cross-lane proofs no single lane could give:
   - Stored close end to end: no session, market closed, a real RA2 answer (`LIVE` + `as_of`) rendered by F3's pages (list row, Positions totals, Home, builder), and nothing fires or fills from it (RA2's three guard tests).
   - Unknown outcome end to end: B2's server refusal (590) with F2's page lock after a timed-out Prepare; the page must never free before the server (B2 window 120 s, F2 130 s: the intended order).
   - Plan-watch batch with RA2's `kinds_of` change: nine distinct rows, a real-book row, another user's row (404).
   - Redis-less Execute e2e; `scenario_mode.misguarded_order_routes` empty.
4. Highest claim for everything: "Fixed, not tested" (no PC run; F2 and F3 prove nothing in a browser). Update the handover.
5. Push once, only when step 1 is green; PR body with the Spec-deviation block; no `Fixes #N` on a partial issue.

## What I would leave out or hold, and tell you
- **Hold RA2 unless F3 goes in with it.** RA2 makes a closed-market book read LIVE with only `as_of` marking it as a stored close; without F3's as-of lines a stored close reads as current (the coordinator's MUST). If F3 turns red and is not fixed in one round, RA2 and F3 both stay out of the integration branch, not just F3.
- **Lines I will not take** (the lanes stay in): B3's duplicate `execute_return_changed` key and B3's `PR241_SELECTION` line (clashes 2 and 6).
- **Not in the wave because nobody built it** (so nobody assumes it arrived): W-30 Positions Plan-watch figure (needs RA2 to send `fires` in `plan_watch.py`); O-P-03 stored-close time on "Prices are not live"; closed-row P&L fields (F3 item 4 needs backend `_closed_row` fields); the market-open clock (RA2 item 3: touches the fire path, needs an Opus review); a non-live `price_state` for a stored close (RA2 guard 1 only half met: each leg still reads `live`); SaveDraftBar polling `execute:<id>` ids (F2 F8, Lane F1's file); F2 F9 (a 585 answer frees the lock); B2's Opus minors F5/F6; the Return door closing the open attempt.
- **Owner decisions the merge cannot make:** which Return sentence (RA2's or B3's text); the double "The market is closed." prefix; `price_state` live vs `last_close` for a stored close; "try again in a couple of minutes" wording; B2's per-strategy serialisation (a second tab gets the unknown-outcome sentence); no early user release of F2's page lock; FJ2 vs F2 plan-card wording; W-15 toggle and the 90 s hide (F3); RA2's open F3/F2/W-28 questions.
- Anything newer than the five listed shas (B2 and RA2 batch 2 due 01:30) goes in wave 2.
