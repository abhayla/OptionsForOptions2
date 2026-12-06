# Wave 1 merge plan (planning only; nothing merged)

Base: integration/weekend-r3-1129, head a1d704225 (wave 0 merged). Checked on that head: main has migrations 0060 to 0062 only; no 0063; no key at code 589 or 590; 587 and 588 are taken by `real_position_open_refused` and `real_position_add_refused`.

Permission: no merge is allowed yet. The owner has not said "merge ..." in this session, and the delivery rule (ADR-189) is not reached. Each merge below needs the owner's words in this session or that rule.

Heads: the heads in `lane-heads.md` are the snapshot of about 16:00 to 16:20 UTC. Several RESULTS files name later pushed heads, so the table gives both. Before any step, run `git ls-remote` for each branch and use the head it returns. Nothing here was fetched, because the desk rules forbid it.

## 1. Stock table (one row per branch)

| Branch | Head in lane-heads | Head named in its RESULTS (later) | Files changed since base | New migration ids | New codes, ids, pins in shared registries | Behaviour it decided (from its report) |
|---|---|---|---|---|---|---|
| RA2 fix/r3-leftovers-2-1128 | dc1aeebd8 | 88500c2a9 (pushed; earlier 77315690e) | paper.py (`_book`, `_figures`, list read), monitoring_state.py, worker rebuild, execute kinds read, outcome-not-connected path, reply_inventory.py (regenerated), requirements-dev.txt (`lupa==2.8`), template files | `0063_basket_facts_spot_at` | `execution_return_changed` STRATEGY_VALIDATION_589; `exit_market_closed_entries` and `_no_day` wording changed (adds "The market is closed."); `paper_exit_fired_loss`, `paper_exit_fired_less_protected`; pins in tests/errors/template_pins.json | Stored close is a LIVE book with `as_of` (option b); no leg `last_close` state (open question); `StrategyOut.position_kind` built; unknown-kind guess removed; forget_unlisted pause starts; T-14 log line; O-P-03 NOT built |
| B2 fix/r3-backend-b2-1128 | b2e8e29c3 (batch-1 RESULTS) | 788fad5c2 (Opus review 2 fixes, named in its results) | request_key.py, new ofo_app/order_outcome.py, paper.py (4 decorators and an import), execute.py deadline, execute tests, scenario_mode guard check, migration | `0063` order_attempts (CLASH with RA2) | `order_outcome_unknown` code 590; `order_request_too_slow` (its report says RA already lists it; RA's report does not); pins in template_pins.json | Redis is a hint, durable table decides; one open attempt per strategy; 120 s window; the Return door is not guarded |
| B3 fix/r3-backend-b3-1128 | ecf8e8f99 | not named (its last STATUS is "PUSH 4 pending check") | adjustment_readers.py, routes/plan_watch.py (`prefetch`), routes/plan_watch_batch.py, routes/adjustment_check.py (`run_check`, its own reads), routes/outcome.py (`_is_running`), test_route_latency_budget.py (rig: ten distinct strategies), PR241_SELECTION (one file added), the execute return key | none | `outcome_running_not_live` "Prices are not live"; `execute_return_changed` at STRATEGY_VALIDATION_589 (second key on the same code as RA2); pins for its two keys | Fail closed per row in the batch; running label only for a readable open position; paper_strategy_id on the outcome request |
| F2 fix/r3-frontend-f2-1128 | 4e8074a07 | not named precisely (batch-1 push 28c0e7be6 named; combined push "pending") | AdjustPlanSheet.vue, PlanEntry.vue, the Execute page and unknownLocks use, the screen inventory (regenerated), stop/target save logic, reset-marker wording | none | PlanEntry wording "Target: 50 % (Rs 1950.00)" which replaces FJ2's words (FJ2 pins on main: plan-card-levels-fj2-1128); "No stop is set for this trade."; "a condition of the playbook" | Both boxes sent only when both were typed; lock 130 s on the page; ADR-330 (57) no Plan watch box on a closed trade |
| F3 fix/r3-frontend-f3-1128 | 505542d80 | 937e80bbe (I-66, the last push), with 45ff71c20 and 9f4f37c1b (MUST) | PositionsPage.vue (merged with FJ2), PositionsTotals.vue, PaperStrategies.vue, PaperBookPanel.vue, paperList.js, HomeOverviewPage.vue, MyStrategiesPage.vue, closed-row cells | none | none in registries; new pins (stored-close, home-reread, paused-mixed) | As-of printed for any LIVE book with `as_of`; a refused read with not-connected = one sentence + Retry; 30 s re-read on Home |

Coupling the reports state and this plan keeps: F3's STATUS says "the build lane merges RA2 (88500c2a9) only together with" F3's MUST commit 45ff71c20. F3's header names RA2 in its base, but its body says RA2 was not merged into its branch. Check the merge-base of F3's head before it joins.

Lists:

**Values taken twice (the clash is the value, whatever the wording):**
1. Migration id `0063`: RA2 (`0063_basket_facts_spot_at`) and B2 (`order_attempts`). Settled by renumbering one side. RA2 keeps 0063: F3's report names RA2 as a base, so RA2 is the side another lane names. B2 becomes `0064_...`, its revision id and module name change, its down_revision is re-pointed to `0063_basket_facts_spot_at`, and its migration guard test is updated. After the wave there must be exactly one migration head.
2. Code 589 with two keys: RA2 `execution_return_changed` and B3 `execute_return_changed`, both STRATEGY_VALIDATION_589, different sentences, both pinned in tests/errors/template_pins.json. Settled by keeping RA2's key (RA2 is the first lane in the order and its key replaced the old `gate_broker_unconfirmed` on the Return refusal). B3 drops its key and its two pins; the wording is the owner's to pick (both texts are "pending owner read").
3. Code 590: only B2 claims it (main has nothing at 589 or 590). Safe once item 2 is settled; the unique-code test checks it.
4. Pins for the entries sentences: RA2 moves them to "The market is closed. Orders can be placed ..." (see the behaviour list). Main and FD4's pins have no prefix, and B3 says it needs no change. Settled by leaving RA2's item 9(a) out (see Left out).
5. PR241_SELECTION (tests/orchestrator/test_select_app_tests.py): an exact pinned set. B3 registered a file; RA2 says a new file would break the exact-set test. Settled by keeping B3's registration only if the exact-set test passes after B3 merges; the test decides, not a text merge.
6. Data file tests/errors/template_pins.json: RA2, B2, B3 and F2 all add or change pins. Data file: union of both sides, then the unique-code test and the template pins test are run.
7. Generated files: tests_app/reply_inventory.py (RA2, regenerated) and the screen inventory (F2, regenerated). Never hand-merged: after each merge, regenerate with the tool and check the diff is only the expected notes.

**Behaviour two branches rule on differently (the rule that changes older pins goes last and alone):**
1. Entries wording (RA2 prefix versus main and B3 no prefix). RA2's rule changes older pins, so RA2's item 9(a) is left out; RA2 otherwise merges first. Owner decides the sentence.
2. PlanEntry wording (F2 "Target: 50 % (Rs 1950.00)" and "No target is set for this trade." versus FJ2's words already on main, pinned by plan-card-levels-fj2-1128). F2's rule changes FJ2's pins, so F2 goes last and alone, and the FJ2 test runs right after it. On red, F2's wording is left out and the owner of the FJ2 test is the FJ2 lane.
3. Return refusal: RA2 (`execution_return_changed`, 589) versus `gate_broker_unconfirmed` on main. Main's Return raisers are in `routes/execution_return.py` (lines 195, 265, 331, 415, 422); B3 names `routes/execute.py _return`, and B2 says the Return door is not on its list. The route file must be confirmed in the merged tree before the key is changed on any route.
4. Unknown-state windows: B2's server window is 120 s and F2's page lock is 130 s. Not a contradiction in code, but two rules for one state. Both tests run; the owner decides whether the numbers should match.
5. Unknown-state sentence: B2's server sentence (590) and F2's Execute page sentence are two texts for one state. Owner read.

## 2. Overlap (overlap_gate.py, to run before each pair meets)

The merge-base commands are run on the real worktrees once the heads are known. Expected shared files from the reports:
- `ofo_app/routes/paper.py`: RA2 (`_book`, `_figures`) and B2 (4 decorators and one import). Overlap gate names it. Take RA2's body, add B2's decorators and import on top, and check that `misguarded_order_routes` still lists the paper order routes.
- `tests_app/test_exit_door_real_fd3.py`: B2 reports the test `test_n7_...` failed on the base and RA2 moved the kind read. Take RA2's version; run the file after RA2 and after B2.
- `tests_app/test_route_latency_budget.py`: B3 changes the rig (ten distinct strategies, 136 ceiling in its own test) and RA2 measured it. Take B3's rig and both sets of ceilings; RA2's 7 passed, 1 xfailed must be rerun.
- `tests/errors/template_pins.json`: see the data-file rule above.
- `ofo_app/routes/outcome.py`: B3 only in code; RA2's O-P-03 design was not built, so no code clash. The gate still names it if RA2 touched `not_connected`.
- `frontend` PositionsPage.vue and PaperStrategies.vue: F3 only. F3 merged FJ2 already.
- `frontend` AdjustPlanSheet.vue and PlanEntry.vue: F2 (the owner-lane line in F3 says "keep F2's"). If F3's head carries these files, F3 must not overwrite F2's versions. Gate names it; F2 wins there.
- `routes/plan_watch.py`: B3 (prefetch). F2 asked for a change there (W-30) for RA2, which was not built. Not in this wave.

For a file both branches changed, the plan names the side that stays and what the other loses (tests included) for the owner. No text merge is left unchecked.

## 3. Order (position, branch, reason)

1. **RA2, head 88500c2a9 (or the head ls-remote returns), then F3 as a pair.** RA2 owns migration 0063, the stored-close backend, the 589 key, `position_kind`, and the kind-read change B2 depends on. F3's frontend reads RA2's LIVE `as_of` and cannot merge without it. Item 9(a) wording is left out of RA2 before this merge (see Left out), so RA2 changes no pinned sentence that older tests check. Checks after RA2 alone, then after F3 is added.
2. **B2, head 788fad5c2 or later.** Renumber its migration to 0064 and re-point it to RA2's 0063. Its test_n7 must be green after RA2's kind-read change. Its paper.py decorators go on top of RA2's body.
3. **B3, head as ls-remote returns.** Its batch rig and ceilings go in; its 589 key and pins are dropped for RA2's. PR241 selection is checked by the exact-set test. Its outcome running label uses `paper_strategy_id`: the page must send it, or the draft label stays (not a regression).
4. **F2, last and alone.** Its PlanEntry wording changes FJ2's pinned words; it goes last, the FJ2 test runs right after, and on red F2's wording is left out. Its Execute lock is checked against B2's 120 s rule.

Before each merge the branch is merged with current main and its changed tests run (step 3 of the skill); no branch joins without that.

## 4. Checks

| Check | On which head | After which merge | How long |
|---|---|---|---|
| `git ls-remote` every branch and compare to the stock table | all five | before each merge and before each long check | seconds |
| `python scripts/orchestrator/pr_close_check.py --pr N` (PR body and commit closing references) | each PR | before its merge | seconds |
| `python scripts/ruff_ratchet.py` and `grep -nE '^(<<<<<<<|=======|>>>>>>>)'` on every hand-edited file | each rehearsal tree | after every hand edit | seconds |
| `python scripts/orchestrator/overlap_gate.py` for each pair | each pair | before the pair meets | seconds |
| migration-head count (must be 1) and the guard test | main after each merge | after RA2+F3, after B2 | seconds |
| `python scripts/orchestrator/merge_preflight.py` (backend type check) | each pair | after each pair meets | minutes |
| frontend build and tests named for F2 and F3 (merge_preflight does not cover the frontend) | F3+F2 pair | before the F2 merge | minutes |
| named tests: RA2 `test_stored_close_*`, `test_strategy_out_position_kind_ra2_1128`, `test_basket_spot_at_ra2_1128`; B2 `test_order_outcome_b2_1128`, `test_order_outcome_real_b2_1128`; B3 `test_plan_watch_batch_b3_1128`, `test_outcome_running_b3_1128`; F2 `plan-card-levels-fj2-1128`, `plan-entry-levels-f2-1128`; F3 `stored-close-screens-f3-1128` | each branch | after its own merge | minutes |
| `python -m pytest tests/orchestrator/test_select_app_tests.py` (PR241 exact set) | main | after B3 | seconds |
| `python scripts/orchestrator/merge_audit.py . <branch-tip-before-merge> <main-ref> <merged-head>` | each merge of main into a branch | before each merge | minutes |
| regenerate `tests_app/reply_inventory.py` and the screen inventory with their tools, diff must be expected notes only | main | after RA2, after F2 | minutes |
| long check `python scripts/orchestrator/prepush.py` (`--full` after the large merge) | final main | two long checks: after B3 (all backend in) and after F2 (with `--full`) | about 20 min each (RA2's prepush ran 1780 s) |
| re-read the heads with `git ls-remote` immediately before each long check | all five | before each long check | seconds |

Long checks: 2 (after B3, and after F2 with `--full`). No per-branch long check. Another long check only if a head changes after one of these two.

After the whole wave: count migration heads (1), read `git merge-base --is-ancestor <head> main` for all five, and check the reply inventory and PR241 test.

## 5. Left out of the wave and why (tell the owner)

- **RA2 item 9(a), the "The market is closed." prefix on the entries sentences.** It changes sentences that main and FD4's pins have without the prefix, and B3 says it needs no change. Left out until the owner reads the wording; RA2's other item 9 parts stay.
- **F2's PlanEntry wording** (see Order 4). Left out on red; the FJ2 words stay on main.
- **B2's claim that `order_request_too_slow` is already listed by RA** is not in RA2's report. Unverified; checked on the merged tree before B2 joins. If it is not on main, it is B2's to list.
- **RA2 O-P-03 design** (`OutcomeRequest.has_orders`): not built. B3's `paper_strategy_id` design is the one in the tree; the owner picks one before the other is built.
- **RA2 open items** (F3 unsent plan row, F2 mixed paper/real, W-28 wording, the market-open clock, plan-watch statements): not built, nothing to merge.
- **RA2 price_state question** (`live` for a stored close versus a new `last_close` state): if the owner picks `last_close`, F3's as-of rules change. Left as it is, the pair merges.
- **B2 Return door not guarded; F3 W-15, 90 s question; W-30 (plan_watch.py) and SaveDraftBar F8 (Lane F1's file):** not in this wave; listed for the owner.
- **lupa==2.8 in requirements-dev.txt** (RA2): stays, but it is a dependency change; the check environment must install it (B3's friction note says fresh checkouts lack dependencies).

## 6. Anything else the owner should know

- Friction: send_message to the coordinator was refused in B2, B3 and F2 (elevated_session_untrusted_device). The STATUS lines are the only report channel. Owner decides on the device trust card.
- Two lanes wrote "pending owner read" wording on the same screens (Return door, Execute page). The owner reads the wording once, before the wave merges, or the pins stay pending.
