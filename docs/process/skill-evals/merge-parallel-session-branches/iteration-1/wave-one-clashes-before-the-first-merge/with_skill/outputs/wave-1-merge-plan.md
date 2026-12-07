# Wave 1 merge plan (Saturday 28 Nov 2026, 22:00 IST, build lane)

Target: `integration/weekend-r3-1129`, head a1d704225 (wave 0 merged; migrations end at 0062). Nothing is merged by this
plan. Every merge below goes through `python scripts/orchestrator/merge.py <pr> --reviewed-sha <40 chars>` (or `land.py`),
never another road.

Spec basis: `docs/process/runbook.md` "Merge" (merge main into the branch, run changed tests, `merge_audit.py`; the gate
answers RE-REVIEW NEEDED when a later push touches the PR's files); ADR-189 (delivery); ADR-016 to ADR-019 (order safety).
Not read from the repo: ADR text itself, beyond what the runbook and the lane reports quote.

## 0. Things I could not confirm from the files I was given (read before the order)
1. Heads and "checked" heads differ. The five heads in `lane-heads.md` are not all the heads the lanes' green checks ran on:
   - RA2 head dc1aeebd8 is a merge of origin/integration/weekend-r3-1129 into the branch. Its own report says the checked,
     pushed head was 88500c2a9 ("this results file is the only later change"). A merge commit is more than a results file.
   - B2: TOTAL PASS was on 507c3c86f; the review fixes (788fad5c2) and the RESULTS commit (head b2e8e29c3) come after. I
     cannot tell from the report whether the pass covers them.
   - B3 STATUS says "PUSH 4 pending check"; F2 STATUS says "combined push pending its check" (its first check failed on the
     screen-inventory guard, then the inventory was regenerated). No green line exists for these two heads.
   - F3 STATUS is stamped 23:20, which is after now (22:00 IST); its last commit is 16:18 UTC = 21:48 IST. Treat F3's
     STATUS times as unreliable; the commit time is the fact.
   Action before any merge: for each branch run `git fetch`, then `git diff --stat <last-checked-sha>..<head>` and list the
   files. Where that touches a Tier A path (`docs/process/runbook.md` Delivery section: order, reconciliation, money,
   liveness, migrations, auth, hooks, Execute/Return routes) the gate will answer RE-REVIEW NEEDED; that is a stop for that
   branch, not a retry. Reviewed shas are NOT in the files you gave me (they name Opus reviews of earlier states only), so
   I will ask for the sha the reviewer passed per branch, or re-run the review.
2. Authority: you told me to write the plan only. Merging into the integration branch needs your word "merge" in this
   session (skill rule: the owner's words, or the ADR-189 delivery rule). I treat tonight's plan as not yet authorised.
3. PR numbers for the five branches are not in the inputs; `merge.py` takes a PR number. `land.py` opens one if missing.

## 1. Order and why

| # | Lane / branch | Head (lane-heads.md) | Why here |
|---|---|---|---|
| 1 | B2 `fix/r3-backend-b2-1128` | b2e8e29c3 | Owns migration 0063 (`order_attempts`) and error code 590. Tier A order-door guard; every later branch (and F2's page lock, which says the server is the first line) leans on it. Merged first so the clash on number 0063 is settled by renumbering the later one, not this one. |
| 2 | RA2 `fix/r3-leftovers-2-1128` | dc1aeebd8 | Backend half of the stored-close fix. F3's screens only mean something with it (F3's own line: merge RA2 "only together with" F3). Takes migration 0064 after renumbering. Carries the Return-door key 589. |
| 3 | F2 `fix/r3-frontend-f2-1128` | 4e8074a07 | Frontend, independent of the backend lanes. Must precede F3: the coordinator chose F2's AdjustPlanSheet.vue and PlanEntry.vue ("KEEP F2's ... at the build wave"). |
| 4 | F3 `fix/r3-frontend-f3-1128` | 505542d80 | Needs RA2 (as_of on a LIVE book) and F2 (two shared files). Its base already holds an earlier RA2 head and FJ2's hand-over 4297f7065, so merging it before RA2 or F2 would carry those in by the back door. |
| 5 | B3 `fix/r3-backend-b3-1128` | ecf8e8f99 | The branch I doubt most and put last and alone: unchecked head, reads in `adjustment_readers.py` (shared read path), a template code that collides with RA2's, a registration in the pinned #241 selection. If the wave goes red after it, it is the name. |

Not a strict dependency chain among 3 and 4 versus 1, 2, 5; the order above only fixes the real ones (1 before 2; 2 and 3 before 4;
5 last).

## 2. Clashes I expect and how each is settled

| # | Clash | Evidence in the reports | Settlement |
|---|---|---|---|
| C1 | Migration number 0063 taken twice | B2: `0063 public.order_attempts`. RA2: `0063_basket_facts_spot_at`. Latest in tree: 0062 | No text conflict (different file names), so git merges clean and Alembic then shows two heads. B2 keeps 0063. RA2's file is renamed `0064_basket_facts_spot_at`, its `Revises` set to B2's revision id, and RA2's own tests and the "one head" guard re-run. Reason for this direction: B2 is order safety, RA2's spot_at has no reader yet ("nothing reads spot_at back"). |
| C2 | Allow-list chain text (`ofo_assert_app_role_allowlist`) rewritten by both new migrations | RA2 "moves block 34 from six to seven INSERT columns inside the migration (RuntimeError on a changed shape)"; B2 narrows grants on its table (F7) and adds a table. Each migration rewrites the previous one's chain text and fails closed on a changed shape | The second migration (RA2's) must be rewritten against the chain text B2's migration produces, not the 0062 text. Run `upgrade head`, `downgrade -1`, `upgrade head` on a clean database and `test_alembic_migration_guard`. A hand edit of the chain text is a Tier A migration edit: show it to the reviewer. |
| C3 | Error code 589 on two keys | RA2: `execution_return_changed` = STRATEGY_VALIDATION_589 (wired to the Return refusals). B3: `execute_return_changed` = STRATEGY_VALIDATION_589 (key only; B3 says the route that should raise it, `routes/execute.py` `_return`, is B2's and nobody changed it). Also the unique-code test fails on duplicates | Same meaning, two keys, one code. Recommended: keep RA2's (it is wired and tested) and drop B3's key and its two pins. Dropping B3's pins removes another lane's work, so it needs YOUR word (item A below). Without it, B3 is left out of the wave rather than patched. Fallback if you want both: renumber B3's to the next free code after grepping the registry on the merged tree; B2's 590 stays. |
| C4 | `tests/errors/template_pins.json` and `ofo/errors/templates.py`: B2, RA2, B3 all add keys and pins | B2 pin `order_outcome_unknown` 590; RA2 four sentence pins plus moved pins ("pending owner read"); B3 two keys | A data file: the union of both sides (rule). Re-run `tests/errors`. Search for conflict markers. |
| C5 | Wording of the market-closed entries sentences | RA2 adds the prefix "The market is closed." to `exit_market_closed_entries` (and `_no_day`). B3 says its tree has NO prefix and FD4's pins match that | Not a text clash if B3 did not touch them, but a pin clash: RA2 moves the pins with the strings. After RA2, B3's tree must be merged with main so the pin is RA2's. F3's guard `exit-market-closed-adr330-60` and the backend `tests_app/test_exit_market_adr330_60.py` run after the merge. Also RA2's own open question 4: the Add to Paper dialog can print the prefix twice (page decision, yours). |
| C6 | Generated reply inventory (`tests_app/reply_inventory.py`) | RA2 regenerated it (2 notes). B2 adds a 409 reply and a route dependency; B3 changes batch plan-watch and outcome replies | Never take a side: after each merge run its tool (`regen`) and `test_reply_inventory`. Same for the frontend screen-inventory that F2 regenerated and F3's text changes touch. |
| C7 | Frontend: AdjustPlanSheet.vue and PlanEntry.vue changed by F2, and carried by F3 "as the merge gave them" (with FJ2's 4297f7065) | F2: FJ2's plan-card words ("Target: 50.00 % of max profit") vs F2's ("Target: 50 % (Rs 1950.00)"); the coordinator chose F2's | Take F2's version of both files when F3 meets F2 (the stated choice). FJ2's `plan-card-levels-fj2-1128` test pins the other wording and will go red. Removing another lane's test needs your word (item B). F2 already folded in FJ2's `plan-pair-stale` case. |
| C8 | `PaperBookPanel.vue`, `PaperStrategies.vue` (F3 edited "as-of lines only"), F2's Plan watch removal on closed trades (box also leaves the settled rows via PaperStrategies's embed) | F2: four old tests now pin "no box"; F3: new as-of lines in the same components | Both sides' lines must survive (audit's "changed on both sides" list, read by hand). Run both lanes' named tests together: `plan-watch-closed-f2-1128`, `stored-close-screens-f3-1128`, `paper-paused-once-fj2-1128`. |
| C9 | `StrategyOut.position_kind` | RA2 item 4 built it (and reply inventory notes). B2 reports the coordinator DROPPED it from B2 because Lane R1 owns it and ADR-330 (64) is withdrawn; RA's F3 and F2 are "overtaken" | RA2's item 4 contradicts that ruling. This is not mine to settle: see "Leave out / tell you", item 1. |
| C10 | Removed class `BookUnreadError` (RA2 item 8) | Still named in `backend/ofo_app/paper_monitor.py`, `ofo/errors/templates.py`, `ofo/execution/safety.py`, `kite_reads.py`, `routes/execute.py`, `routes/execution_return.py` at today's head (grep of the files in my checkout; some may be the unrelated word) | A clean text merge can leave a caller of the removed name in B2 or B3 code. `merge_preflight.py` (name-defined) is the detector; run it after RA2 meets B2 and again after B3. |
| C11 | `tests/orchestrator/test_select_app_tests.py` `PR241_SELECTION` | RA2: adding a file breaks `test_pr241_diff_selects_both_red_files_within_the_cap`, so it registered none. B3 says it registered `test_outcome_running_b3_1128.py` there. New test files from B2, RA2, B3 may also join the selection by naming a key | Run that test after each backend merge. If red, the fix is the listed-with-why entry in the set (the file's own comment says each joiner is listed), done by hand after reading the diff, not by deleting a test. |
| C12 | `tests_app/test_route_latency_budget.py`: B3 changed the rig (ten distinct strategies); RA2 ran it and describes the rig as broken (ten ids = 1) | RA2's item 7 is "not built" for that reason | No conflict in files unless RA2 touched it (it says no ceiling touched). B3's rig fix makes RA2's note obsolete. Run the file once after B3. |
| C13 | O-P-03 | RA2: not done, proposes `OutcomeRequest.has_orders`. B3: done, with `paper_strategy_id` on the request (frontend `bookedFields` already sends it) | No code clash. Tell you so nobody builds RA2's design on top. |
| C14 | Behavioural: B2's per-strategy block and F2's page lock, and B2's 120 s window | B2 item 4: a resend within 120 s of a crash with no stored rows now reads `order_outcome_unknown`. F2's lock releases after 130 s | Not a merge clash; one combined thing to prove after the wave (see section 4, check W6). |
| C15 | `paper.py`: B2 edits four decorators plus an import; RA2 edits `_book`, the list, `_day_snapshot` | Hunks are far apart | Expect clean text. Read the "changed on both sides" list anyway. |

## 3. Checks, per merge

Before each branch joins (in a scratch worktree on a copy of the integration head; skill steps 1 to 4):
1. `git fetch`; record the branch head sha, `git diff --name-only <merge-base>..<head>`, new migration ids, new template
   codes and keys, new pins.
2. `python scripts/orchestrator/overlap_gate.py <older-worktree> <older-start-ref> <younger-worktree>` for the pairs that
   share files (B2/RA2, B2/B3, RA2/B3, F2/F3). Exit 1 is a report; each shared file above is already listed in section 2.
   Exit 2 (unreadable worktree) is a stop.
3. Merge the current integration head into the branch; resolve by the rules (generated file regenerated, data file union,
   no removed tests without your word). After every hand edit: `python scripts/ruff_ratchet.py`, and a search of touched
   files for lines starting `<<<<<<<` or `>>>>>>>`.
4. Run that branch's changed test files, one file at a time (the shared test database also serves production), e.g.
   `python scripts/orchestrator/select_app_tests.py <worktree>` to pick the tests, then
   `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`. Frontend: the named
   Vitest files.
5. Per branch, extra:
   - B2: `test_order_outcome_b2_1128` (10), `test_order_outcome_real_b2_1128` (1), `test_request_key_b2_1128` (4),
     `test_execute_revision`, `test_scenario_isolation`, `tests/errors` pins.
   - RA2 (after renumbering): `test_basket_spot_at_ra2_1128` (4), `test_alembic_migration_guard`, upgrade/downgrade/upgrade,
     `test_stored_close_paper_pnl_ra2_1128`, `test_stored_close_not_live_ra2_1128`, `test_review_fe3_1128`, `tests/errors`.
   - F2: `plan-sheet-levels-differ-f2-1128`, `plan-entry-levels-f2-1128`, `execute-lock-f2-1128`, `plan-reset-markers-f2-1128`,
     `plan-watch-closed-f2-1128`, `builder-money-figures-f2-1128`, and the screen-inventory guard that failed its first check.
   - F3: `stored-close-screens-f3-1128` (9), `stored-close-asof-f3-1128`, `real-total-disconnect-f3-1128`,
     `positions-not-connected-409-f3-1128`, `home-reread-f3-1128`, plus FJ2 guards (`positions-409-json-fj2-1128`, etc.).
   - B3: `test_plan_watch_batch_b3_1128`, `test_outcome_running_b3_1128`, `test_route_latency_budget`, `tests/errors`.

After each pair meets (B2+RA2, then B3 on top; F2+F3 for the frontend): `python scripts/orchestrator/merge_preflight.py`
(stops at the first red layer; look first for removed names and new required arguments).

After each merge of main into a branch (the proof nothing was lost):
`python scripts/orchestrator/merge_audit.py <repo-dir> <branch-tip-before-merge> <main-ref> <merged-head> [allowed-extra-file...]`
All four arguments are required. Exit 1 means a dropped branch change, a dropped main change, an unexpected difference or
a conflict marker. The "changed on both sides" list is read by hand for C1 to C4, C7, C8, C15.

The merge itself, after your word: `python scripts/orchestrator/merge.py <pr> --reviewed-sha <sha>`, one branch at a time.
If it refuses (RE-REVIEW NEEDED or any other word) I stop for that branch, quote the refusal word for word, and report what
is left. I do not look for another road.

After each merge (the actual one): confirm from the script's output that it merged; `git merge-base --is-ancestor <head>
<integration>`; re-run `git fetch` and read the integration head so I know what I am building on.

## 4. After the whole wave (once, not per branch)
- W1: `python scripts/orchestrator/prepush.py` (add `--full` because this wave has a migration and an order-door guard).
  Once, on the rehearsed combined head. Record the head sha and the TOTAL line.
- W2: before the final push, re-read the remote heads of all five branches; if one moved, rehearse that one again.
- W3: `merge_preflight.py` result on the final head; `python scripts/ruff_ratchet.py`.
- W4: migrations: `alembic upgrade head` on a clean database shows exactly one head; downgrade -1 and up again.
- W5: unique codes and registry: no two keys on one STRATEGY_VALIDATION code (589, 590 checked by name).
- W6: the one cross-lane behaviour: an unknown-outcome Execute (B2 server block 120 s, F2 page lock 130 s) shows no second
  order and a sentence on both sides; `execute-lock-f2-1128` plus `test_order_outcome_real_b2_1128` together, then (by you
  or the PC) one real run. Browser proof is not claimed for any frontend item: the lanes say "not tested in a browser".
- W7: stored-close chain end to end: RA2 server (state LIVE with `as_of`, no session, market closed) rendering through F3's
  screens, with a real RA2 answer, not F3's mocked one. F3 says its test used a mock; this is the one place the pair has never run together.
- W8: Playwright `e2e/execute-screen.spec.ts` without Redis, as B2 ran it.
- A branch that turns another branch's tests red is left out and reported, not patched into the wave.

## 5. Leave out of the wave, and tell you

Decisions I need from you before the merge (each one is a stop for the branch named if I get no word):
- A (blocks B3's key hunk): C3 above. Drop B3's `execute_return_changed` and its two pins in favour of RA2's wired
  `execution_return_changed`? Default if you say nothing: B3 stays out.
- B (blocks F3's two shared files): C7 above. FJ2's `plan-card-levels-fj2-1128` test pins the wording you chose against.
  Remove or re-express it? Default: F3 stays out.
- C (RA2): item 4, `StrategyOut.position_kind`. Your coordinator withdrew it from B2 for Lane R1 (ADR-330 (64) withdrawn per B2's
  report). RA2 built it anyway, with a regenerated reply inventory. Options: merge RA2 whole and let R1 rebase; or revert RA2's
  item 4 commits in the rehearsal before it joins. I recommend reverting, with your word; I will not decide it.

Left out by me regardless of the above (not code to merge, but things I will not do or will say are open):
- Nothing from RA2's "Not done" list is in the branch (market-open clock, item 7 plan-watch statements, O-P-03, W-28); B3 holds
  the Plan sheet and I-25 as "under budget in cloud, PC retime needed". None is claimed fixed.
- Anything in B2, B3, RA2, F2, F3 marked "pending owner read" is wording the owner has not read. The wave does not
  decide it; it goes in the report.
- F3's I-91 closed rows are only half done (the server sends no fields); F3 W-15 and the 90 s question are owner questions.
- Open design questions from the lanes (RA2 F3/F2/W-28, F2 (a)(b), B2 wording, F3 W-15) stay open.
- The send_message refusal and the lanes' friction rows (missing installs, hook refusing chained commands) go to the friction log;
  they are not merge work.

If the pre-merge check (section 0, item 1) shows a branch's checked head is not its pushed head and the difference is a
Tier A file, that branch is left out until re-reviewed. Likeliest candidates: RA2 (merge commit after 88500c2a9), B2 (review fixes
after 507c3c86f), B3 and F2 (no green line at all).

## 6. Report table to fill after the merges (empty tonight)

| Branch | Head sha merged | Order | Checks and result lines | Left out and why | Refusals quoted |
|---|---|---|---|---|---|
| B2 | | 1 | | | |
| RA2 | | 2 | | | |
| F2 | | 3 | | | |
| F3 | | 4 | | | |
| B3 | | 5 | | | |

Nothing has been run or merged for this plan. Facts above come from the five RESULTS files, lane-heads.md, and read-only
looks at the checkout (migration list ends at 0062, `BookUnreadError` users, `PR241_SELECTION` comment, script usage
text).
