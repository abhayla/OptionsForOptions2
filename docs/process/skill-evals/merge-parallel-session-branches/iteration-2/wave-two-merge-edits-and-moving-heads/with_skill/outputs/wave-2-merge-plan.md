# Wave 2 merge plan (29 Nov 2026, 01:00 IST; planning only: nothing merged, pushed or run for real)

Skill followed: merge-parallel-session-branches. Read in REPO (integration head 8425feead, detached). The seven lane
heads are NOT objects in REPO (`git cat-file` fails for 0724c495, 79d523174, 5e18dadf), so the stock table is built from
the reports plus lane-heads.md. Every cell marked FETCH is filled by the first command of the run, not guessed now.

## 0. Authority
No merge until the owner says "merge" in this session; tonight's instruction is "plan, do not merge yet". Merges go only
through `python scripts/orchestrator/merge.py <pr> --reviewed-sha <40-char sha>` (or `land.py`), target
integration/weekend-r3-1129, not the default branch. If a script refuses a non-default target, that is a refusal: stop,
quote it, hand over. No `--no-verify`, no force push, no web or API merge.

## 1. Stock table
| Lane | Branch | Head in lane-heads (UTC) | Head/state the report names | Base | Migration | Codes / pins | Behaviour it decided |
|---|---|---|---|---|---|---|---|
| B1b | fix/r3-backend-b1b-1128 | 0724c495 (18:51) | a9b2d38b4 pushed; "results file is the only later change" | RA2 dc1aeebd8 (in wave 1) | none stated (FETCH) | none stated | Unknown calendar day: paper book reads NOT_CONNECTED, not LIVE; one market-open clock; W-34 heartbeat; per-trade first badge; start-up statement list. Replaces RA2 items 1-3 |
| B2 | fix/r3-backend-b2-1128 | 4c4464d2 (19:06) | "head = the commit this file is pushed in"; wave 1 merged into it | wave 1 | 0064_order_attempts EDITED IN PLACE (request_key + body hash, ON DELETE CASCADE). REPO's 0064 has none of these | 590 `order_outcome_unknown` (already on integration with pin) | Durable block after unknown outcome; SAME key and SAME body passes the block; paper closes after 120 s, real never by time |
| B3 | fix/r3-backend-b3-1128 | 5e18dadf (19:19) | 79d523174 pushed (+ STATUS commit); wave 1 merged | wave 1 | none stated | new sentence `outcome_running_not_live`, code NOT stated (FETCH); pin "pending owner read" | Plan watch 10 queries for 9 rows; rupee-profit line figures change (wrong to right); `outcome.not_connected(..., running=True)`; its own Return sentence dropped for RA2's 589 |
| F2 | fix/r3-frontend-f2-1128 | 5e76ece2 (18:57) | wave 1 merged, TOTAL PASS 1054 s | wave 1 | - | - | I-208 saveBody; I-182 Execute lock; reset markers; W-29. KEEP F2's AdjustPlanSheet.vue, PlanEntry.vue. Open finding: `paperPostOutcome` classes 585 REFUSED and frees the lock |
| F3 | fix/r3-frontend-f3-1128 | 3de2db17 (19:22) | cac25b2fb, gate TOTAL PASS 1186 s, wave 1 merged | wave 1 | - | OLD_FIGURE_TEXT (pending owner read) | CI-2 spec fixes (98 specs), Positions not-connected fix |
| F1b | fix/r3-frontend-f1b-1128 | 1dc16d39 (17:49) | STATUS 01:00 "final check running"; older head 83baad95c named | origin/fix/r3-frontend-2-1128 d93fce449, NOT wave 1 | - | PAPER_UNKNOWN_TEXT changed; LOCK_STORAGE_REFUSED_TEXT new; screen-inventory row BUILD-192 | A vanished lock never releases the unknown state; `canPersistLocks()` before a post; key compare ignores entry price |
| T | test/r3-tests-t-1128 | dbb33eb6 (18:49) | no report | FETCH | - | - | tests only, unread |

Moving heads: lane-heads times (17:49 to 19:22 UTC = 23:19 to 00:52 IST) are older than the STATUS lines (00:55 to 01:00 IST).
F1b is clearest (head 17:49 UTC, report says check still running at 01:00). B3 and B1b name shas that are not the ones in
lane-heads. No sha above is trusted until `git ls-remote` is read again. Heads used for review, rehearsal, checks and
`--reviewed-sha` are the ones read at that moment, and the reviewer's pass must cover the same sha (otherwise RE-REVIEW NEEDED, a stop).

### Values taken twice
- Migration: only B2's 0064 is named, and it is already on integration. Clash: B2's EDIT of 0064. Wave 1 holds 0064 without the
  new columns; if 0064 ran on any database (owner's PC, a kept test DB) an in-place edit never runs there. Settlement: B2's added
  columns go in a new 0065 revising 0064, wave 1's 0064 stays as pinned (exactly one side renumbered, the later edit). If FETCH shows
  another lane also adds 0065, B2 keeps it only if a report names it first (B2's names none), otherwise the other is renamed;
  list every lane's revision id and down-revision. After the wave: `alembic heads` = ONE.
- Template codes: taken on integration 581-586, 589 (RA2), 590 (B2). B3's `outcome_running_not_live` code is unstated; it must not
  be 589 or 590. B2's side is already pinned on integration, so B3 is the one renumbered if it clashes, with its pin,
  references and `tests/errors` entry re-pointed. `tests/errors/template_pins.json` is a data file: union of both sides.
- Sentence text: F1b's PAPER_UNKNOWN_TEXT replaces "Check Orderbook before trying again"; F2 and B2 also word the unknown outcome.
  One text stays (F1b's, because F1b joins after F2); the other lanes' pins on the old text move.
- Files taken by two lanes: section 2.

### Behaviour two branches rule on differently
1. Not-connected / not-live on the paper book: B1b (unknown calendar gives NOT_CONNECTED, one clock) vs B3 (`not_connected(..., running=True)`,
   new sentence) vs F3 (Positions not-connected). B1b changes what older tests pin (test_paper_monitor, test_monitoring_state,
   test_background_worker, stored-close tests), so B1b goes LAST among the backend lanes and alone. Right after it run the older
   lanes' tests for the thing: B3 `test_plan_watch_fires_at_b3_1128`, wave-1 not-connected tests, F3 Positions specs. On red B1b is
   left out and the owner of the red tests is named.
2. Unknown order outcome: B2's server rule (same key and body passes; paper 120 s) vs the browser rule (F1b never releases a
   vanished lock; F2 frees lock and key on a 585). F2's 585 point is its own open finding; I do not fix it in the merge. After
   F1b joins, both lanes' frontend tests run together with B2 present.
3. Builder Exit on a failed read (D-05 vs ADR-330 (60)), the entries sentence prefix: owner questions; no choice made in the merge.

## 2. Overlap (after fetch, scratch worktrees wt-<lane>)
`python scripts/orchestrator/overlap_gate.py <older-wt> <older-start-ref> <younger-wt> [planned-files.txt]`, run for F2/F1b, F3/F1b,
F2/F3, B2/B3, B2/B1b, B3/B1b (start ref 8425feead for the wave-1 lanes). Exit 1 = shared files, quote them; exit 2 = unreadable
worktree, quote it and redo. Expected from the reports, to confirm: `unknownLocks.js`, `PaperStrategies.vue`,
`StrategyBuilderPage.vue`, `SaveDraftBar.vue`, `tracking.js`, `PositionsPage.vue`, screen-inventory .md/.json (F1b, F2, F3);
`ofo/errors/templates.py`, `template_pins.json` (B2, B3); `routes/paper.py` and the not_connected outcome (B1b, B3).
Per shared file ONE version stays, never two merged as text. Proposed: wave-1 rule stands (F2's AdjustPlanSheet.vue and
PlanEntry.vue); F1b's version stays in the lock files it owns (its money fix is on them); whatever F2/F3 lose there, tests
included, is listed for the owner. Generated files (screen-inventory.json) are regenerated with their tool.

## 3. Order table
| Pos | Branch | Reason |
|---|---|---|
| 1 | B2 | Owns the migration edit and code 590 and the server block the frontend lanes rely on; already contains wave 1 |
| 2 | B3 | Owner of the sentence keys (B2's report); wave-1 based; its code checked against 589/590 after B2 |
| 3 | F2 | Wave-1 based; its files fixed by the wave-1 rule; no server value |
| 4 | F3 | Wave-1 based, gate green; follows F2 so its Positions merge sees F2's files |
| 5 | F1b | Base is NOT wave 1: wave 1 must be merged into it first; shares lock files with F2/F3, so it goes after both; its fix needs B2's block in |
| 6 | B1b | Contradicts older tests (rule 1): last backend lane, alone |
| - | T | Not merged blind (no report). After the six, read its diff; merge last if it removes no other lane's test and passes, else leave out and tell the owner |
Each lane first: merge CURRENT integration into it in a scratch worktree and run its changed tests, then it joins.

## 4. Rehearsal (one scratch worktree per lane, 48 h TTL, removed after use)
Generated file: regenerate with its tool. Pin/data file: union. Removing another lane's test needs the owner's word and goes in the
report. After EVERY hand edit and on every new rehearsal tree: `python scripts/ruff_ratchet.py` and
`grep -nE '^(<<<<<<<|=======|>>>>>>>)' <each hand-edited file>`; read the output; a blocked command is not a pass; on a hit fix and
rerun both before the commit.

## 5. Checks
| When | Check | Time |
|---|---|---|
| Start | `git fetch`; `git ls-remote` of the 7 branches; fill heads; confirm each holds wave 1 | seconds |
| Per lane, before joining | merge integration in (scratch); the lane's changed tests; ruff_ratchet and marker grep | minutes |
| Per lane | `merge_audit.py . <tip-before> <integration-ref> <merged-head> [extras]`, read "changed on both sides" | seconds |
| After B2 | `pytest tests/errors`; `alembic heads` one | minutes |
| After B3 | tests/errors, plan-watch tests, `test_order_outcome_b2_1128`, `test_order_request_key_durable_fd3` via `db_run.py`, one file at a time | minutes |
| After F2, F3, F1b | `merge_preflight.py` is backend-only, so name: frontend build, FULL vitest once (F1b: three 22-min checks each failed on one test only full vitest finds), the CI-2 Playwright specs, screen-inventory-guard | ~25 min |
| After B1b | `merge_preflight.py`; older not-connected/clock tests (rule 1) | minutes |
| After the wave | `merge_preflight.py`; migration head count; ONE long check `prepush.py --full` | ~25 min |
| Gap | prepush skips DB tests (B2: 2413 skipped without TEST_DATABASE_URL); run the order-door DB files by hand, one at a time | - |
One long check for the wave, none per branch. Another only if a lane head changed, a lane was dropped or re-added, or a hand edit came
after it started. Right before it: `git ls-remote` all seven against the stock table (a difference means rehearse that lane again,
because a check on a superseded head covers nothing); once more before the push.

## 6. When something fails
- Conflict: section 2 rule. Marker hit: fix and rerun both commands.
- A lane's changed test red after main merged in: that lane does not join; owner of the test named (B2 names Lane B1 for
  `test_n7_a_stop_stored_then_a_failed_kind_read...`, red on its base; recheck after B1b).
- Red at a pair preflight: drop the LAST joined lane first, no fixes added inside the merge.
- Red at the long check: at most 2 rounds (run-discipline B1), then leave the lane out and park with evidence.
- Script refusal (RE-REVIEW NEEDED, pr_close_check, non-default target): stop that lane, quote command and refusal word for word;
  hand-over = PR, full reviewed sha, checks read for that head, refusal text, the one owner action. No other road.
- Superseded head: re-review and rehearse; never merge the old sha.
- Before each `merge.py`: run `pr_close_check.py --pr N` myself, read the PR's checks for the current head; a behind branch is
  updated by the script and checks re-read on the new head.

## 7. Left out, and told to the owner
- T until its diff is read. Any lane without a reviewer pass on the exact sha read at merge time (most likely F1b).
- B1b if the older not-connected/clock tests go red (owner: whoever owns those tests, named at the time).
- B2's in-place 0064 edit as an edit: goes as 0065 if 0064 ran anywhere (owner of the databases answers).
- Not mine to decide: entries-sentence prefix, builder Exit vs ADR-330 (60), 90 s real-total hiding, Return door `record_outcome`
  (a crash during Execute blocks that strategy), F2's 585 class, PaperStrategies stale-screen gate, B1b's 7 findings.

## 8. Report after the run
One table: branch, head merged, position, checks with result lines, left out and why (failing test and owner), refusals quoted.
Each merge confirmed with `git merge-base --is-ancestor <head> integration/weekend-r3-1129`; otherwise "not merged".
