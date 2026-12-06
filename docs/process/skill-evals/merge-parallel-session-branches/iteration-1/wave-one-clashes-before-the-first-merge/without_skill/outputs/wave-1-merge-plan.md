# Wave 1 merge plan (Saturday 28 Nov 2026, 22:00 IST) into integration/weekend-r3-1129 (head a1d704225, wave 0 in)

Nothing merged yet. Basis: the five RESULTS files, lane-heads.md, and the repo at a1d704225. The five branch commits are NOT
in this checkout (git cat-file fails for dc1aeebd8), so every clash below comes from the lanes' own reports, not from a diff. The
first step of the real run is therefore: fetch the five branches and run `git merge-tree` / `git diff --name-only` pairwise to
confirm or correct this list.

## 0. Things to settle before the first merge
1. RA2 head mismatch. lane-heads says RA2 = dc1aeebd8 (a merge of origin/integration into the branch, 16:12 UTC). RA2's own
   RESULTS says "SAFE TO CLOSE head 88500c2a9 pushed; this results file is the only later change". F3 says RA2 moved to 88500c2a9 after
   F3's last merge. Check `git merge-base --is-ancestor 88500c2a9 dc1aeebd8` and that dc1aeebd8 adds nothing but the merge and the
   results file. Merge the tip that holds 88500c2a9 and its stored-close guard tests.
2. Timestamps. F3's STATUS says 23:20, but it is 22:00 now and F3's head is dated 16:18 UTC (21:48 IST). Ask which is true; check that
   F3's pushed head holds 45ff71c20 + 9f4f37c1b (the stored-close MUST). B2's STATUS says batch 2 is next: its head is batch 1 only.
3. Each lane's "TOTAL PASS" is on its own base, not on a merge. None was run on the integration head.
4. Baseline: run `python scripts/orchestrator/merge_preflight.py` and the alembic guard on a1d704225 first, so a red already there is
   not blamed on a lane.

## 1. Order and why
1. B2 (fix/r3-backend-b2-1128). Money safety (no second order after an unknown outcome), the largest cross-cutting guard, and it
   already holds RA's wave-0 commit. It owns migration 0063 (order_attempts) and code 590. The code needs its table (without it the
   guard refuses with 583), so it keeps its number.
2. B3 (fix/r3-backend-b3-1128). Read-only plan-watch work and two sentences; small overlap with B2 (templates, pins).
3. RA2 (fix/r3-leftovers-2-1128 at 88500c2a9). Biggest backend change and the one that clashes most (migration, codes, wording, pins).
   Third, so the renumbering and sentence choices are made against B2 and B3 already in.
4. F2 (fix/r3-frontend-f2-1128). Independent of the backend; before F3 because it owns AdjustPlanSheet.vue and PlanEntry.vue.
5. F3 (fix/r3-frontend-f3-1128), straight after, no pause. F3's own words: "the build lane merges RA2 only together with it".
   RA2 makes a closed-market book read LIVE with `as_of`; without F3 no screen prints the time, so a stored close reads as current
   (the MUST). F3 also carries RA2 commits and FJ2 hand-over commits (clash 8); merging it last makes those mostly no-ops.

RA2 and F3 are one unit: if either fails its checks, leave BOTH out (RA2's item 1 is not safe alone). The rest of the wave still ships.

## 2. Checks
Before each merge: clean tree on the integration branch; previous merge committed and its checks green; `git merge-tree` of branch vs
head shows only the clashes listed here; branch tip is the head named above; `git log head..branch` has no commit I do not expect
(RA2 and F3 carry others' commits); `python scripts/orchestrator/select_app_tests.py` list for the diff.

After each merge (`git merge --no-ff`, no push):
- `python scripts/orchestrator/merge_audit.py . <tip-before> <branch> <merged>` (nothing dropped, no conflict markers);
- `python scripts/orchestrator/merge_preflight.py` (mypy call/import mismatches, collect-only of both suites);
- alembic: one head; upgrade, downgrade -1, upgrade on a clean database; `test_alembic_migration_guard`;
- the lane's own named tests and the neighbours it listed, one file at a time, local DB, proxies unset;
- generated files (tests_app/reply_inventory.py, the screen inventory): regenerate with their tools, never hand-merge; run the guards.

Per-merge extras. B2: test_order_outcome_b2_1128, test_order_outcome_real_b2_1128, test_request_key_b2_1128, test_execute_revision,
test_scenario_isolation (misguarded_order_routes). B3: test_plan_watch_batch_b3_1128, test_outcome_running_b3_1128,
test_route_latency_budget, tests/orchestrator/test_select_app_tests.py. RA2: its named files, test_reply_inventory, tests/errors in
full, the alembic guard, test_exit_door_real_fd3 (B2 saw it red on its base). F2/F3: the vitest files they list, `npm run lint`,
`npm run build`.

After the whole wave: `python scripts/orchestrator/prepush.py --jobs 4 --full` (proxy variables unset), then
`python tools/ci_local.py`; the unique-code test over all error codes; one migration head; the Execute e2e spec as CI runs it with NO
Redis (`npx playwright test e2e/execute-screen.spec.ts --project=desktop-1280`); a mutation check (remove B2's guard from one paper
route, expect red); a browser look at the stored-close case with no session (Positions, Home, builder Paper tab) after RA2 + F3.
Only then push, once.

## 3. Expected clashes and how each is settled
1. Migration 0063 twice (B2 order_attempts; RA2 0063_basket_facts_spot_at; repo head today is 0062). Two heads on merge. B2 keeps 0063.
   RA2's file is renamed 0064 with down_revision = B2's revision. RA2 also edits the app-role allow-list chain text (block 34, six to
   seven INSERT columns; RuntimeError on a changed shape) and B2 narrows a grant on order_attempts: check both survive. Run the alembic
   round trip. Deploy: both migrations before the code.
2. Error code 589 twice. RA2 `execution_return_changed` and B3 `execute_return_changed` are both STRATEGY_VALIDATION_589 for the same
   Return-door refusal, with different words; B2 uses 590. Keep ONE key: RA2's (it also rewired the route off
   `gate_broker_unconfirmed`; B3 only added a key and handed the route to B2, who did not do it). Drop B3's key and its pins. The owner
   reads one wording. Run the unique-code test; if anything else holds 590, renumber B2's.
3. ofo/errors/templates.py and tests/errors/template_pins.json: B2, B3 and RA2 all add entries. Textual conflict: keep all entries
   (B2's `order_outcome_unknown` stays, as B2 asks). RA2's changed strings move pins: take RA2's. B3 says its tree's entries sentences
   already have no "The market is closed." prefix, so it edits none. Pins stay "pending owner read".
4. Position kind. RA2 item 4 builds `StrategyOut.position_kind`; B2's report says the coordinator DROPPED that for Lane R1 (ADR-330 (64)
   withdrawn). Leave RA2's item 4 out (StrategyOut fields, strategy_store use, test_strategy_out_position_kind_ra2_1128, its
   reply_inventory notes); if it will not split cleanly, revert that commit after the merge. RA2's open F3/F2 questions are moot.
5. O-P-03. B3 built it (`paper_strategy_id` on the outcome request, "Prices are not live"); RA2 only designed `has_orders` and built
   nothing. Take B3's; do not add RA2's design. Surfaces other than the builder must send the id (open).
6. tests/orchestrator/test_select_app_tests.py PR241_SELECTION: B3 added a file to it; RA2 says a new file there breaks
   `test_pr241_diff_selects_both_red_files_within_the_cap`. The reports contradict. After B3 run that test; if red, remove B3's line.
7. paper.py and exit/worker code. B2 edits 4 decorators and an import in paper.py; RA2 edits `_book`, the list and adds
   `_stored_close_snapshot`: neighbouring hunks, keep both. RA2 removes BookUnreadError and moves the kind read; B2 saw
   test_exit_door_real_fd3::test_n7 red on its base for the same reason: run it after RA2. DB-free test apps need B2's guard stub.
8. F2 vs F3 and the FJ2 hand-over. F3 merged FJ2's hand-over (4297f7065), which is NOT in wave 0 (wave 0 has 68a46dd62). F2 says KEEP
   F2's AdjustPlanSheet.vue and PlanEntry.vue, and the coordinator chose F2's wording over FJ2's. So F3 brings FJ2's versions and tests
   (plan-pair-stale-fj2-1128, plan-card-levels-fj2-1128). On the F3 merge: take F2's two files whole; confirm plan-pair-stale still
   passes (F2 says it covers it); remove or re-pin plan-card-levels-fj2 to F2's words. The rest of the FJ2 hand-over F3 carries
   (positions-409-json, failed-load-retry, My Strategies text) enters unreviewed by this wave: list it in the report.
9. PaperStrategies.vue, PaperBookPanel.vue, Plan watch component: F3 added as-of lines; F2 removed the Plan watch box on closed trades.
   Adjacent hunks; keep both; run F2's plan-watch-closed with F3's stored-close-screens and paper-paused tests.
10. Generated inventories (reply_inventory.py from RA2; the screen inventory from F2, maybe F3): take either side, regenerate, run guards.
11. Wording vs frontend tests: RA2's "The market is closed. Orders can be placed ..." against exit-market-closed-adr330-60 and F2/F3
    exit tests; run them after F3. RA2 question 4 (print the prefix once) is open.
12. Latency budget: B3 changed the rig (ten distinct strategies; ceilings 26 and 136); B2 (order_attempts) and RA2 add statements to
    paper routes. Run test_route_latency_budget after each merge; no ceiling is raised without the owner.
13. requirements-dev.txt: RA2 adds lupa==2.8; install before RA2's tests.
14. F2's page lock `execute:<id>` and B2's server block are two lines of defence; nothing to settle. F2's open F8 (SaveDraftBar polls
    `execute:<id>`, a 422 every 5 s) ships as a known defect.

## 4. What I would leave out and tell you about
- RA2 item 4 (position_kind), clash 4. B3's duplicate `execute_return_changed` key, clash 2.
- RA2 and F3 as a pair if either fails; never RA2 alone.
- Not built anywhere, so not assumed: RA2 market-open clock, plan-watch statements beyond B3, O-P-03 stored-close time, F2 item 5
  (I-195 server wording), F3 item 4 closed rows (needs backend `_closed_row` fields), W-15, W-30 server `fires_at`, the 90 s question.
- Open owner questions (block nothing, must be read): RA2 stored-close `price_state` live vs `last_close`; B2 wording "try again in a
  couple of minutes" and its per-strategy serialisation (a second tab is refused); F2 (a)/(b); F3 W-15. All new wording (about 14
  sentences) is "pending owner read".
- Review findings that ship open: B2 minors 1-6 and F5/F6; F2 F8-F11; B3 M1/M3. None is said to cost money. One behaviour change to
  tell the owner: a resend within 120 s of a crash with nothing stored is now refused, not placed.
- No lane has a browser or PC proof ("Fixed, not tested"), so the wave is not "tested".

## 5. Stop rule
A merge that stays red after two rounds is aborted (`git merge --abort`, or reset to the previous wave commit I recorded), parked with
the evidence, and the next independent branch goes on (F2 depends on no backend lane).
