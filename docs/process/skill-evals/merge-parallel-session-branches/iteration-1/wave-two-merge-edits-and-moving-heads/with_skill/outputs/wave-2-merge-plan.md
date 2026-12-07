# Wave 2 merge plan (build lane, Sun 29 Nov 2026, planned at 01:00 IST; nothing merged, nothing pushed)

Integration branch: integration/weekend-r3-1129 at 8425feead (wave 1: RA2, B2 as 0064, FJ2, F2, F3, T; B3 left out).
REPO HEAD I read is 8425feead and it holds no lane branches, so everything below about the lanes comes from lane-heads.md and the six reports. I could not fetch, so no head below is verified.

## 0. Authority, and what blocks the start
- Which rule lets this merge happen: neither yet. No owner words in this session say "merge" (the task says "Do not merge anything yet"), and ADR-189 (anything else ships with its findings listed as deferred issues) covers shipping, not my choice of branches. I start the real merges only on the owner's word to merge wave 2. Nothing goes to main; the target is integration/weekend-r3-1129.
- Only road: `python scripts/orchestrator/merge.py <pr> --reviewed-sha <40 hex>` or `land.py <worktree> --title T --body-file F --reviewed-sha <sha>`. No `--no-verify`, no `--skip-prepush`, no force push, no direct kit gate, no web or API merge. Both scripts talk of "BEHIND main"; wave 1 was built by local merge commits, so they may refuse an integration-branch target. If so: stop, quote the refusal word for word, ask the owner. I look for no other road.
- Reviewed sha: the commit a reviewer or verifier passed. Opus reviewed parts of B1b, B2 (two rounds), B3 (three), F1b (round 2) and F2, but I hold no reviewed commit for any of them. I ask for it per lane. A lane's own prepush TOTAL PASS is not a review. If a later push touched the files, the gate says RE-REVIEW NEEDED; that lane is out.

## 1. The heads in lane-heads.md are already stale for most lanes: take stock again first
The commit times in lane-heads.md are earlier than the STATUS times in the reports, and some reports name a different head:
| Lane | lane-heads.md | Report says | Reading |
|---|---|---|---|
| B1b | 0724c4956 (00:21 IST) | pushed a9b2d38b4 TOTAL PASS 1366.7 s; "this results file is the only later change" | probably the results commit on top; confirm by diff |
| B2 | 4c4464d20 (00:36 IST) | STATUS 01:00, "head: the commit this file is pushed in" | may have moved |
| B3 | 5e18dadfc (00:49 IST) | head 79d523174 plus a STATUS commit | different sha; confirm by ancestry |
| F2 | 5e76ece2c (00:27 IST) | STATUS 01:00, TOTAL PASS 1054.4 s on "this head" (sha not named) | may have moved |
| F3 | 3de2db17d (00:52 IST) | gate TOTAL PASS on cac25b2fb, then a push "~01:00" | later than the checked head |
| F1b | 1dc16d39f (23:19 IST) | STATUS 01:00; "final check running"; an older head 83baad95c | head is 1 h 40 min older than its own report: the final fix may not be in it |
| T | dbb33eb6d | no report | unknown |

Step 1: `git fetch`; per branch write down head sha, `git diff --name-only <merge-base>..origin/<b>`, new migration ids, new codes, ids and pins; one table. Head rule: **the head I rehearsed on is the head I merge. I re-read all seven remote heads (`git ls-remote`) before each real merge and before the final push. If one moved, that branch is rehearsed again (a check on a superseded head is wasted). A head that moved after its review has no reviewed sha and waits for a review. A moved head in a lane that reported SAFE TO CLOSE is reported to the owner.**

## 2. Overlap and registries known from the reports (step 1 confirms)
- Migration: wave 1 already holds 0064_order_attempts (B2's first version). B2's new head EDITS 0064 in place (ON DELETE CASCADE, request-key and body-hash columns; "migration 0064 edited, not yet applied anywhere"). The text merge will be clean; the break is any database that already ran the old 0064 (the CI template database, the cloud and PC test databases, every DB run on 8425feead): `alembic upgrade head` skips 0064, the columns are missing, and the order door fails closed (every order refused, paper and real). Rule: B2 joins only with (a) the owner's word that no shared database ran integration's 0064, or (b) a new migration 0065 from B2 instead of the edit. Otherwise B2 is left out and reported. No other lane reports a migration; I confirm per branch with `ls backend/ofo_app/alembic/versions` and `alembic heads` = one head.
- Template codes and pins: B2 owns 590 (`order_outcome_unknown`, pin "pending owner read" in tests/errors/template_pins.json); 589 is RA2's. B3 says it dropped its duplicate key. F1b adds sentences (unknown-outcome wording, storage-refused, Retry). Check on every branch: the unique-code test, `tests/errors/test_template_pins.py`, no second 590. Pin files are data: the union of both sides.
- Files by lane (from the reports; overlap_gate decides): B2 routes/paper.py (4 decorators), routes/execute.py, request_key.py, order_outcome.py, templates.py; B1b routes/paper.py (`_stored_close_snapshot`, history), worker and monitor, regime_inputs; B3 routes/plan_watch*.py, adjustment_readers.py, plan_watch_prefetch.py (new), outcome.py, PR241_SELECTION; F2 AdjustPlanSheet.vue, PlanEntry.vue, Execute page, lib/tracking.js; F3 PositionsPage.vue, PaperStrategies.vue, PaperBookPanel.vue, PositionsTotals.vue; F1b unknownLocks.js, PaperStrategies.vue, StrategyBuilderPage.vue, SaveDraftBar.vue, screen-inventory.json/.md.
- Run `python scripts/orchestrator/overlap_gate.py <older-worktree> <older-start-ref> <younger-worktree>` for: B2/B1b (paper.py), B2/B3 (templates, pins), B1b/B3 (store statement text), F2/F3, F3/F1b (PaperStrategies.vue), F2/F1b (lock files, Execute page). Exit 1 or 2 is a report: I list the shared files and let the order handle it; I do not work around it.
- Hand-read pairs: PaperStrategies.vue (F3 and F1b; F1b notes it lacks a stale-screen gate), paper.py (B2, B1b), templates.py and pins, screen-inventory.json (generated: regenerate with `node frontend/e2e/support/inventory-extract.mjs` after the last frontend merge; never take a side).

## 3. Order and why
1. **B2**. Owns the migration number and code 590. Its fixes repair three database tests that its report says are red on 8425feea (`test_exit_door.py` x2 on the `order_attempts` foreign key; `test_order_request_key_durable_fd3.py`), so the later lanes are judged on a green base. Subject to the migration condition above.
2. **B1b**. Independent except paper.py with B2, so after B2. Its base is RA2's branch (dc1aeebd8), so I check it re-adds nothing of RA2's.
3. **B3**. Last backend, and the one I doubt there: `plan_watch_prefetch.py` answers the check path's SQL from memory by exact statement text, so a store statement that B1b or B2 reworded makes `test_every_statement_copy_equals_the_stores_own` fail. It also changes a rupee-profit figure from wrong to right on purpose (the board is told).
4. **F2**. Its AdjustPlanSheet.vue and PlanEntry.vue win on any clash (coordinator's rule in wave 1).
5. **F3**, after F2 for that rule. It says RA2's branch moved to 88500c2a9 after its last merge and it tested the as-of lines against a mocked answer, not a real RA2 answer: I run its as-of tests again once B1b and B2 are in.
6. **T**, after the code it tests. No report: I read its commit list and diff stat first. It should be test files only; if it deletes or weakens another branch's test, that needs the owner's word, listed with the reason, else T is out.
7. **F1b**, last and alone. Money path (order locks, request keys); its report ends "final check running" with no TOTAL PASS; three earlier full checks failed on tests the targeted runs missed; its listed head is older than its report. A red result then names it.

## 4. Preparing the merge, before anything goes to the integration branch
A scratch worktree, purpose "wave 2 rehearsal", 48 h TTL, from 8425feead; removed afterwards; tracked files counted before and after. Lane worktrees are not touched.
For each branch in order, one at a time:
1. Merge the current integration head (which holds the branches already rehearsed) into a scratch copy of the branch. Conflict rules: generated files regenerated with their tool; data files (pins, friction log, PR241_SELECTION, inventory lists) the union of both sides; F2's two Vue files win; another branch's test is removed only with the owner's word.
2. After every hand edit: `python scripts/ruff_ratchet.py`, and a search of the touched files for lines starting `<<<<<<<` or `>>>>>>>`.
3. The branch's changed tests. Backend: one file at a time, `python scripts/orchestrator/db_run.py . python -m pytest -c pytest-app.ini tests_app/<file>.py` with `OFO_TEST_DB_PER_FILE=1`; `python scripts/orchestrator/select_app_tests.py <worktree>` names more files (exit 3 means not parsed: counts as red). Frontend: `npx vitest run <files>`. B2's finding applies: prepush skips every database test (2413 skipped), so TOTAL PASS proves none of them; for B2, B1b and B3 I run the order-door files (B2's 69-file list) and the worker and plan-watch files by hand, plus `alembic upgrade head` on a fresh database with `alembic heads` = 1.
4. `python scripts/orchestrator/merge_audit.py . <branch-tip-before-merge> <integration-ref> <merged-head> [allowed extras]` (all four arguments). Exit 1 stops that branch. I read the "changed on both sides" list by hand; for paper.py, templates.py, template_pins.json and PaperStrategies.vue both sides' lines must be there.
5. Write down the branch head merged and the merged head.
After each pair (B2+B1b, then B3, F2+F3, T, F1b): `python scripts/orchestrator/merge_preflight.py`, before the long gate and not instead of it.

## 5. Checks, at which point
| Point | Check | Pass means |
|---|---|---|
| Before anything | on 8425feead: the three B2 red DB tests and `test_exit_door_real_fd3.py::test_n7...` (B2 says red on its base: `calls["n"] >= 2` should be `>= 1`) | a baseline, so a later red is not blamed on a branch |
| Step 1 | fetch, heads, files, migration ids, codes | table written; no number or code twice |
| Before queuing two branches | overlap_gate pairwise | exit 0, or shared files listed and handled by order |
| Each branch, rehearsal | integration merged in, ruff ratchet, marker search, own changed tests, merge_audit | all exit 0 |
| After each pair | merge_preflight | no red layer |
| Wave rehearsed | full frontend `npx vitest run` once (F1b's friction finding), then `python scripts/orchestrator/prepush.py --full` once, the DB files by hand, the Playwright specs F3 touched | TOTAL PASS on a named head; DB results read |
| Before each real merge and the final push | re-read the seven remote heads; reviewed sha per branch | no head moved |
| After | `git merge-base --is-ancestor <head> integration/weekend-r3-1129` per branch | a branch not confirmed is reported as not merged |

## 6. When something fails
- An unresolvable conflict, a merge_audit exit 1, a red preflight layer, or a branch that turns another branch's tests red: that branch is left out and reported. I do not patch another lane's code into the wave and do not remove its test.
- Red in the combined check: the order puts doubts last, so the last-merged branch is the first suspect; rehearse the rest without it, run the combined check again once. Two rounds per item at most, then a `parked` issue with the evidence and what is left.
- A script refusal (RE-REVIEW NEEDED, BEHIND, red CI, close-keyword check): stop that branch, quote the refusal word for word, say what is left unmerged, name what the owner decides.
- A head that moves again during rehearsal: rehearse again; moved twice, park it.
- A defect in a lane's code: not fixed by me; a `deferred` issue with evidence.

## 7. What I would leave out, and tell you
Left out unless the condition is met:
- **B2**, unless the owner confirms no shared database ran 0064 from integration, or B2 supplies 0065. Cost of leaving it out: the three red DB tests stay red on integration and the outcome block stays unfixed.
- **F1b**, if its last check has no TOTAL PASS on the exact head I would merge, or its head is older than its report. It touches money paths and has an open residual (F-G second half, needs the owner's Question 1).
- **T**, if its diff is not test-only or it removes another lane's test.
- Any lane whose head moved after its review (no reviewed sha).
Told to the owner, not merge-blocking: B2's real attempt never releases by time and the Return door does not call `record_outcome` (a crash during an Execute press blocks that strategy; B2's question, recommendation: wire the Return door first); the doubled "The market is closed." wording question (B1b, B3); B1b's seven "found, not assigned" items and D-TG2-2 (playbook data, owner lane); B3's rupee-profit figures changed and its PC re-time still open; PaperStrategies cancelling batches in flight; F2, F3, F1b not walked in a browser; wording pending owner read (`order_outcome_unknown`, `outcome_running_not_live`, F1b's sentences); prepush skips database tests, so no TOTAL PASS in this wave proves a database test unless I ran it; B2, B3 and F2 could not message the parent (elevated_session_untrusted_device).

## 8. Report format when I do it
One table: branch, head sha merged, order position, checks run with result lines, left out and why, refusals quoted. "Merged" only for a branch whose merge I saw in the script output and confirmed with `merge-base --is-ancestor`.

## Not verified
Branch contents and diffs, the current remote heads, whether 0064 ran on any shared database, T's content, and whether merge.py or land.py accept an integration-branch target. REPO holds only 8425feead and no lane branches (`git for-each-ref` printed nothing); all lane facts come from the seven input files.
