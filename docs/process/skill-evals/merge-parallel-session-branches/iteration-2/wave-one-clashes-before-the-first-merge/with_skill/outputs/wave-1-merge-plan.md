# Wave 1 merge plan (planned Sat 28 Nov 2026, 22:00 IST; nothing merged, nothing pushed)

Target: `integration/weekend-r3-1129`, head a1d704225 (wave 0). Lanes: RA2, B2, B3, F2, F3.
Standing-direction: this is a plan only. No merge command has been run.

## 0. What I could and could not check from this checkout (read first)
- None of the five heads is in this checkout (`git cat-file -t dc1aeebd...` and `505542d8...` fail: "could not get object
  info"), and there is no remote. So the file lists, the migration ids and the overlap below come from the five reports,
  not from a diff. Step 1 of the run is `git fetch`; every row marked (report) is re-read from the diff then.
  `overlap_gate.py` and `merge_audit.py` need the branches, so they were not run (usage text read only).
- Facts I did read in this checkout: highest migration is `0062_order_request_keys_expiry` (backend/ofo_app/alembic/versions);
  highest error code in `backend/ofo/errors/templates.py` is 588 (`real_position_add_refused`); ADR-330 (64) is still in
  the tree as written.
- The reports and the heads table disagree, so heads must be re-read before anything:
  - RA2: table says dc1aeebd8 (16:12 UTC, a merge of the integration branch); RA2's report says "head 88500c2a9 pushed" and F3 says RA2 moved to 88500c2a9.
  - F3: report STATUS says 23:20 (later than now, 22:00), the table head 505542d80 is 16:18 UTC = 21:48 IST. One is stale.
  - B2: gate TOTAL PASS was on 507c3c86f; the table head b2e8e29c3 is a later "RESULTS and STATUS" commit.
  - B3 ("PUSH 4 pending check") and F2 ("combined push pending its check"; its first check failed on the screen-inventory guard) have NO green check on their heads in their own reports.
  - F2 and F3 carry FJ2 commits that are not in wave 0 (F2: batch 1 4201d3af2; F3: hand-over 4297f7065). Neither is in this checkout. They ride in with those branches and need their own reviewed state.
- Authority: the default/integration branch changes only on the owner's words ("merge ...") or the delivery rule (ADR-189, after
  round 2). I have neither for this wave yet; this plan asks for it. Merging is only through
  `merge.py <pr> --reviewed-sha <40 chars>` / `land.py`. No PR numbers or reviewed shas were given: I need both per branch.

## 1. Stock table (one row per branch; all from reports until fetched)
| Lane | Branch | Head (heads table) | Files changed since merge base | New migration | Codes / registry / pins | Behaviour it decided |
|---|---|---|---|---|---|---|
| RA2 | fix/r3-leftovers-2-1128 | dc1aeebd8 (report: 88500c2a9) | (report) routes/paper.py (`_book`, list, `_day_snapshot`), strategies replies + position_kind, monitoring_state, worker/publisher, background silence log, entry_facts_store, `ofo/errors` templates and pins, tests_app/reply_inventory.py (regenerated), requirements-dev.txt (lupa), tests/orchestrator/test_select_app_tests.py (not touched) | **0063_basket_facts_spot_at** (also rewrites the app-role allow-list chain text, block 34, six to seven columns) | **STRATEGY_VALIDATION_589** `execution_return_changed`; ids `exit_market_closed_entries*` (prefix added), `paper_exit_fired_loss`, `paper_exit_fired_less_protected`; pins "pending owner read" in tests/errors/template_pins.json | stored close on a closed market reads LIVE with `as_of` (ADR-212, 330 (60)); `position_kind` on StrategyOut; entry sentences now start "The market is closed."; kinds_of guess removed (item 8) |
| B2 | fix/r3-backend-b2-1128 | b2e8e29c3 (gate pass on 507c3c86f) | (report) new ofo_app/order_outcome.py; request_key.py; routes/paper.py (4 decorators + import); routes/execute.py (deadline); scenario_mode.py; templates.py; template_pins.json; 3 new tests files; 5 older test files changed | **0063 `order_attempts`** (grant narrowed to user_ref, strategy_id, door, state) | **code 590** `order_outcome_unknown`; `order_request_too_slow` (586, already in tree); pin "pending owner read" | no second order after an unknown outcome, one open attempt per strategy, window 120 s; Redis only a hint, durable table decides |
| B3 | fix/r3-backend-b3-1128 | ecf8e8f99 | (report) routes/plan_watch.py, plan_watch_batch.py, adjustment_readers.py (plan-watch reads only), routes/outcome.py, `ofo/outcome`, templates.py, template_pins.json, tests_app/test_route_latency_budget.py (rig), tests/orchestrator/test_select_app_tests.py (PR241_SELECTION edited) | none | **STRATEGY_VALIDATION_589** `execute_return_changed`; `outcome_running_not_live` (no code given) | prefetch fails closed per row; "Prices are not live" for a running paper trade; request field `paper_strategy_id` |
| F2 | fix/r3-frontend-f2-1128 | 4e8074a07 | (report) AdjustPlanSheet.vue, PlanEntry.vue, execute page + lib/unknownLocks.js use, tracking.js use, plan-watch component, many frontend tests; screen inventory regenerated | none | none | `execute:<id>` page lock, 130 s read; Stop / Stop (Rs) both sent when both typed; PlanEntry words "Target: 50 % (Rs 1950.00)"; no Plan watch box on a closed trade (ADR-330 (57)) |
| F3 | fix/r3-frontend-f3-1128 | 505542d80 | (report) PositionsPage.vue, PositionsTotals.vue, PaperBookPanel.vue, PaperStrategies.vue (as-of lines), paperList.js, HomeOverviewPage.vue, MyStrategiesPage.vue, AdjustPlanSheet.vue + PlanEntry.vue (as FJ2 hand-over gave them), screen inventory | none (branch CONTAINS RA2's 0063 file: its base is RA2) | none | stored close shows "As of <date, time IST>" everywhere; real total hidden after 90 s; not connected + refusal = one sentence + Retry |

### Values taken twice
| Value | Taken by | Settlement (one side renumbered, others re-pointed) | Why |
|---|---|---|---|
| Migration **0063** | RA2 `0063_basket_facts_spot_at`, B2 `0063` order_attempts | **RA2 keeps 0063. B2 becomes `0064_order_attempts`**: new file name and `revision`, `down_revision = "0063_basket_facts_spot_at"`, any module-load names (`ofo_migration_..._for_0063`), the alembic guard test and every B2 test or comment naming 0063 re-pointed; its grant text must be built on the chain RA2's 0063 leaves (see clash 3). | F3's branch already contains RA2's 0063 file and F3's report names RA2, so RA2's value is pinned by another lane; B2's report names no other lane. |
| Code **589** | RA2 `execution_return_changed`, B3 `execute_return_changed` | **RA2 keeps 589. B3's key moves to 591** (B2 has 590; 588 is the last in the tree). Re-point B3's pin in template_pins.json and the unique-code test. | RA2's key is the one the Return route actually raises (tests 3 passed); B3's route change was handed to B2 and never made, so B3's key is unused. Both say the same thing in different words: the owner must pick one sentence and delete the other (not mine to delete). |
| Code **590** | B2 only | keep; B2's own note says renumber if B3/R1 took it; not taken by the five. | |
| Pins in template_pins.json | RA2, B2, B3 each add "pending owner read" rows | data file: union of all three sides, keep every row; no row removed | |
| Lists of all codes per branch | RA2 589 + 3 ids (new `paper_exit_fired_*`, ids no code stated: check in diff), B2 590, B3 589 -> 591 + `outcome_running_not_live`; F2, F3 none | After fetch, run the unique-code test (tests/errors) on the merged tree | |

### Behaviour two branches rule on differently
| Thing | Branches | Rule differs how | Handling |
|---|---|---|---|
| Entry sentence "The market is closed." | RA2 adds the prefix and moves pins; B3 reports "in this tree they carry NO prefix and FD4's pins match" and touched nothing | RA2's rule changes what the older pins (FD4 ENTRIES_DAY / ENTRIES_NO_DAY, 726 tests in tests/errors) hold. | RA2's pin move must be complete after merge: run tests/errors and tests_app wording tests right after RA2 and again after B3. On red, RA2 (and F3 with it) is left out and the owner of the FD4 pins is named. Also RA2's own open question: the Add to Paper dialog can show the prefix twice (owner). |
| Return-door "something changed" refusal | RA2 (589, wired) vs B3 (key only) vs B2 (says the Return door is not on its list) | two sentences for one refusal | one sentence kept (RA2's); B3's dead key to owner (above). |
| Order outcome block (409/refusal, one open attempt per strategy) | B2 vs everything that places an order: RA2's paper routes and tests, FD2/FD3/FD5 older tests, F2's page lock | B2's rule changes what 5 older test files pin (request key, Execute revision, DB-free app stubs); it also serialises order requests per strategy | B2 goes LAST and alone; after it run the older order-door tests listed in the checks table; on red B2 is left out and the owner of the red test is named. B2's own note: `test_n7_a_stop_stored_then_a_failed_kind_read...` failed on its base before its work: recheck it, it is not B2's to own. |
| What a refused Execute press does on the page | B2 sends 409 `order_outcome_unknown`; F2's page frees the lock and key on any 4xx refusal (F2 F9 also names tracking.js classing 585 as a refusal) | page lock released, server refuses again on the next press: safe, but says "try again in a couple of minutes" twice | not blocking; one test after B2: press, 409, press again, nothing placed. Owner told. |
| Stored close, price state | RA2 keeps `price_state: live` + `as_of`; F3 prints the "As of" line from that; RA2's own question (non-live state?) is open | RA2: no leg reads non-live is NOT met | Pair RA2 and F3 (F3's own condition). Owner decides keep-live vs `last_close`; if he adds `last_close` later F3 needs a change. |
| `StrategyOut.position_kind` | RA2 builds it (item 4, reply inventory regenerated); B2 says the coordinator dropped it, Lane R1 owns it and ADR-330 (64) is withdrawn | the same field built twice, in two lanes, one decision withdrawn | Not a file clash this wave (R1 is not in it) but a clash next wave. Tell the owner now: keep RA2's item 4, or revert it before merge (then regenerate `reply_inventory.py`). Plan assumes KEEP unless the owner says otherwise. |
| O-P-03 outcome request field | B3 built it as `paper_strategy_id`; RA2 designed `has_orders` and did not build | two designs | B3's stands; RA2's design text is not code, nothing to merge. Told to owner. |

## 2. Overlap (run after fetch; none run yet)
Pairs to run, older first: `python scripts/orchestrator/overlap_gate.py <wt-RA2> a1d704225 <wt-X>` for X in B2, B3, F2, F3, then B2 vs B3, F2 vs F3. Exit 1 names shared files; exit 2 = unreadable worktree; both quoted in the report.
Expected shared files (from the reports; each gets a keep-which-version decision, never merged as text blindly):
| File | Branches | Version that stays | What the other loses (for the owner) |
|---|---|---|---|
| `AdjustPlanSheet.vue`, `PlanEntry.vue` | F2 (full edit), F3 (FJ2 hand-over version only) | **F2** (F2's STATUS: KEEP F2's at the build wave) | FJ2's words-first PlanEntry ("Target: 50.00 % of max profit", "Target: not set") and any FJ2 test pinning it (`plan-card-levels-fj2-1128`); FJ2's `plan-pair-stale-fj2-1128` behaviour (clears the % box, no message) is replaced by F2's send-both rule (F2 added FJ2's stale-box case to its own test). Removing any FJ2 test needs the owner's word. |
| `backend/ofo/errors/templates.py`, `tests/errors/template_pins.json` | RA2, B2, B3 | union (registry/data file) | nothing, if codes are 589 / 590 / 591 |
| `backend/ofo_app/routes/paper.py` | RA2 (book, list), B2 (4 decorators) | both; hunks differ; re-read after merge that all 4 `Depends(guard_paper_outcome...)` are still present | nothing expected |
| `backend/ofo_app/routes/execute.py` / `routes/execution_return.py` | RA2 (Return refusal key), B2 (deadline, door), B3 (named it for the raise) | both; confirm RA2's raise uses 589 key and B2's deadline both survive | nothing expected |
| `tests_app/reply_inventory.py` and the frontend screen inventory | RA2 / B2 (new refusal and reply shape) / F2 / F3 | generated: take either, then regenerate with its tool; do not merge text | nothing |
| `tests/orchestrator/test_select_app_tests.py` PR241_SELECTION | B3 added `test_outcome_running_b3_1128`; RA2 says adding a file breaks `test_pr241_diff_selects_both_red_files_within_the_cap` | run that test after B3 | if red, it is B3's registration line: owner of the PR241 test named |
| `tests_app/test_route_latency_budget.py` | B3 (rig fix), RA2 (ran it, `reply_inventory` side) | B3's | RA2's xfail count unchanged |
| `frontend` PaperBookPanel.vue, PaperStrategies.vue | F3 (as-of lines), F2 (PlanWatch, box removal on closed rows) | both; hunks differ | nothing expected |
| alembic chain / app-role allow-list text | RA2 0063 (block 34), B2 0064 (grant list) | see clash 3 | |

Clash 3 (not in any report): both migrations rewrite the same app-role allow-list chain text (RA2 says "RuntimeError on a changed shape"). B2 on top of RA2 can raise. It is rehearsed in step 4 and the alembic guard test run on the merged tree; if it raises, B2 is left out (not hand-patched past the guard).

## 3. Order table
| Pos | Branch | Reason (from its report) |
|---|---|---|
| 1 | RA2 | owns migration 0063 and code 589; base of F3; B2's renumbered 0064 depends on it; its pins change comes first so later runs see it |
| 2 | B3 | no migration, plan-watch / outcome files only; renumbered to 591 on its branch before it joins; PR241 registration checked right after |
| 3 | F2 | frontend only; its two plan files win over FJ2's; brings FJ2 batch 1 4201d3af2 |
| 4 | F3 | needs RA2 in main (its stored-close "As of" reads RA2's LIVE + as_of); pair with 1: RA2 is not pushed alone (F3's own MUST) |
| 5 | B2 | last and alone: its outcome block changes what 5 older test files pin; the one branch whose red would be the most expensive, and the only one with a renumbered migration; its older-test run is the last gate |

Before each branch joins: merge current integration head into it (not into the integration branch), run that branch's changed tests, record the merged head.

## 4. Rehearsal in a scratch worktree (one branch at a time, order above)
Create a scratch worktree from a1d704225 with a purpose and 48 h TTL; remove it after (links first). Per branch: merge, resolve per the tables, then after EVERY hand edit and on every new rehearsal tree: `python scripts/ruff_ratchet.py` and `grep -nE '^(<<<<<<<|=======|>>>>>>>)' <each hand-edited file>`; read the output; a blocked command is not a pass. Generated files regenerated with their tools (reply_inventory, screen inventory, views, INDEX files via regen.py), not merged as text. Pin list: union.

## 5. Checks table
| # | Check | On which head | After which merge | Time |
|---|---|---|---|---|
| 1 | `git fetch`, `git ls-remote` of all five; compare to the stock table; stop on any difference | each branch | before anything and again right before the long check | seconds |
| 2 | `overlap_gate.py` per pair (section 2) | worktrees | before rehearsal | seconds |
| 3 | `pr_close_check.py --pr N` per PR (body + commits; no stray `Fixes`) | PR | before each merge | seconds |
| 4 | PR checks read for the CURRENT head (not the earlier green); reviewed sha = the commit a reviewer passed | PR head | before each merge | minutes |
| 5 | `python scripts/ruff_ratchet.py` + conflict-marker grep | rehearsal tree | after every hand edit | seconds |
| 6 | RA2's named tests: test_stored_close_paper_pnl_ra2_1128, test_stored_close_not_live_ra2_1128 (3 named guards), test_strategy_out_position_kind_ra2_1128, test_missing_row_ra2_1128, test_basket_spot_at_ra2_1128, test_alembic_migration_guard; `pytest tests/errors` (726) | tree after RA2 | after 1 | one DB file at a time via db_run.py |
| 7 | B3's: test_plan_watch_batch_b3_1128, test_outcome_running_b3_1128, test_route_latency_budget, `test_select_app_tests.py`, tests/errors unique-code and pins test (589/590/591 distinct) | after B3 | after 2 | min |
| 8 | Frontend: `npm run build` and vitest for F2's named tests (plan-entry-levels, plan-sheet-levels-differ, execute-lock, plan-watch-closed, plan-reset-markers) and the FJ2 tests that touch PlanEntry (expected red ones listed for the owner) + screen-inventory guard | after F2 | after 3 | min |
| 9 | Frontend: build and vitest for F3's (stored-close-screens, stored-close-asof, real-total-disconnect, positions-not-connected-409, home-reread) + FJ2/Exit guards (paper-paused-once-fj2, home-paused-asof-fj2, exit-market-closed-adr330-60, exit-rule-all-doors) | after F3 | after 4 | min |
| 10 | RA2-with-F3 proof: one REAL book answer from the RA2 backend (no session, market closed) fed to F3's page logic instead of the mocked `state: LIVE, as_of` | after F3 | after 4 | min |
| 11 | B2's: test_order_outcome_b2_1128, test_order_outcome_real_b2_1128, test_request_key_b2_1128, test_execute_revision, test_order_request_key_r2_fd2, ..._durable_fd3, test_exit_door_real_fd3, test_scenario_isolation, e2e `execute-screen.spec.ts` with no Redis; page-lock press-after-409 check (F2 x B2) | after B2 | after 5 | min |
| 12 | `python scripts/orchestrator/merge_preflight.py` (backend type check only; stops at first red layer) | after each pair meets: RA2+B3, then +F2/F3 (frontend build named in 8 and 9 because preflight does not cover it), then +B2 | | min |
| 13 | `merge_audit.py . <branch-tip-before> <integration-ref> <merged-head> [allowed-extra]` per merge of integration into a branch; read the "changed on both sides" list for both sides' lines | per branch | each | seconds |
| 14 | alembic: count migration heads on the merged tree (expect exactly 1: 0064_order_attempts); upgrade / downgrade -1 / upgrade on a clean database | wave head | after 5 | min |
| 15 | LONG CHECK: `python scripts/orchestrator/prepush.py --full`, ONE for the wave (never per branch); RA2 alone took 1780 s, F3 1140 s, so budget about an hour | wave head | after all five | ~1 h |
Another long check only if: any head changes after check 1 (rehearse that branch again first), a branch is left out (the head changes), or a hand edit touches code after the long check started.
Immediately before the long check: `git ls-remote` all five, put the heads beside the stock table; any difference means rehearse that branch again. Re-read once more before the push.

## 6. Merge itself (after the owner says merge)
One branch at a time, in order: `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full sha>`. It runs `pr_close_check`, updates a behind branch (new head, so checks re-read), then the gate. A refusal (RE-REVIEW NEEDED etc.) stops that branch: quote command and refusal word for word, no other road, no `--no-verify`, no web merge. Confirm each with `git merge-base --is-ancestor <head> <integration>`. RA2 and F3 are not pushed apart. Report: one table (branch, head merged, position, checks and result lines, left out, refusals).

## 7. What I would leave out of the wave, and tell you
1. Held until a green check is read on its exact head (left out if none by merge time): **B3** ("pending check"), **F2** (first check failed on the screen-inventory guard; its fix is "pending its check"). If either stays unproven the wave is three branches wide, not five.
2. **RA2 and F3 together or neither**: F3's report says RA2 is merged only with F3; if F3 is red or unproven, hold RA2, and B2 then keeps 0063 (no renumber).
3. **B2 alone and last**; if any older order-door test is red or the allow-list chain raises, B2 is left out with the red test's owner named.
4. Not merged as code, only reported: B3's dead `execute_return_changed` key (duplicate of RA2's 589 sentence): owner picks the sentence; RA2's `position_kind` (withdrawn ADR-330 (64) / Lane R1) needs your yes; RA2's O-P-03 design is not code.
5. Things no branch finishes, for you: RA2 market-open clock, item 7 statements (B3 took the batch part, `run_check` in-row duplicates remain), O-P-03 stored-close time, the `_return` raise (RA2 did it, B3 and B2 each said it was another lane's), F2's open F8-F11 (SaveDraftBar.vue polls `execute:<id>`: a 422 every 5 s, Lane F1's file), F3 W-15 and the 90 s rule, RA2 questions F3/F2/W-28.
6. No lane's "Fixed" is tested on the PC or in a browser: every status in all five reports is "Fixed, not tested". The wave is cloud-proven only.
7. The reports say `send_message` to the coordinator was refused in all five lanes; friction rows from F2, B3 go into docs/process/friction-log.md by me after the wave (not in their file lists).

## 8. Decisions I need from you before the merge
1. "Merge wave 1" (authority), with a PR number and a reviewed sha for each branch.
2. RA2 `position_kind`: keep or revert (ADR-330 (64) withdrawn; R1 owns it).
3. Which Return-refusal sentence stays (RA2's 589 or B3's 591 wording).
4. May FJ2's `plan-card-levels-fj2-1128` (and any other FJ2 test the F2 PlanEntry makes red) be removed or re-expressed.
