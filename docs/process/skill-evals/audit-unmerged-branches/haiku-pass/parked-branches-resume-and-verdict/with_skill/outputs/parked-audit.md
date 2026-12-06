# Parked branches under #605 and docs/gclive-2026-10-30: audit (8 Nov 2026)

Report only; the owner decides what is removed or closed. Nothing was removed, closed, tagged or pushed.

Checkout: REPO = /tmp/claude-0/s/959783440651/scratchpad/u-co2/parked-haiku, HEAD and origin/main = e7df01ff5.
Integrated tip the evidence was read at: a4b9b339 (an ancestor of origin/main; origin/main is 24 commits ahead of it).
Verdicts below are for the tip a4b9b339. The key symbols were re-checked on origin/main e7df01ff5 and gave the same result, but the verdict may change as main moves.

## Result

- main: origin/main e7df01ff5 (tip a4b9b339 re-checked by hand). Report only.
- Script run: `python3 -I audit_unmerged.py --repo REPO --record cleanup-record-archive-rows.md --tags archive/` (exit 0; log at `with_skill/outputs/audit-run1.log`). REPO has no remote branches (`origin/main` only); the 15 branches exist only as archive tags, so the audit read 16 tags (15 branch tags plus `archive/2026-10-29/gc6/execute-review`).
- Script classes over 16 refs: ALL-ON-MAIN 0, PART-ON-MAIN 4 (`gc6/kill-switch`, `gc6/mkt-hours`, `build/W-124-a3-chain`, and the shared `execute-review` tag), NOT-ON-MAIN 12, CANNOT-TELL 0.
- Verdicts for the 15 branches at a4b9b339: PRESENT 0, PARTIAL 3 (`build/352-1-next-day`, `build/W-124-a3-chain`, `gc6/mkt-hours`), MISSING 12.
- Restore routes: all 15 branches have a tag of their own that holds the row's sha exactly (see Table). Three record rows cite a different tag (see Not in record).
- Record counts. Proof by "ancestor of origin/main": 0 of 16 rows (every row is proved by a tag). Proof by archive tag: 16 of 16 rows. Tag holds the row's sha (`RECORD TAG` OK-POINTS-AT): 13 rows. Tag sits further on (OK-CONTAINS): 3 rows (`gc6/kill-switch`, `gc6/mkt-hours`, `gc6/token-return`). Restorable exactly from the row's own cited tag: 13 rows, which is 12 distinct branches plus the duplicated `docs/gclive-2026-10-30` row.
- Rows vs branches: the record has 16 rows for 15 branches. `docs/gclive-2026-10-30` is listed twice (local row and `origin/` row); both carry sha c197aee3d5be and tag `archive/2026-11-07/docs/gclive-2026-10-30`.

## Table

Verdict is at tip a4b9b339. Files column is the script's count as same/older/missing/differs against origin/main (the script's own figures; the "same" and "older" counts are not a file-by-file diff). "Patches" is commits with no patch-equivalent on main. Resume tag is the branch's own tag (`archive/2026-11-07/...`, which holds the row's sha).

| Branch | Class | Patches | Files (same/older/missing/differs) | Evidence | Proposal for the owner |
|---|---|---|---|---|---|
| build/fix-381-257 (#394) | NOT-ON-MAIN | 4 of 4 | 0/0/0/5 | MISSING. Swap of orders-before-trades absent: `backend/ofo_app/routes/execution_return.py:167` still `orders, trades = reads.fetch_orders(), reads.fetch_trades()`; `TradeWithoutOrder` absent (grep, no hit). Open: #381. Resume tag `archive/2026-11-07/build/fix-381-257` | Keep parked; resume from tag when #381 is picked up |
| build/338-353-gate-fixes (#418) | NOT-ON-MAIN | 7 of 7 | 0/0/2/35 | MISSING. `backend/ofo/broker/kite_http.py:66` still flattens `_ALLOWED_CALLS` into one allow-list; `backend/ofo/execution/margin_gate.py:76` `_derive` present (the 0-margin closing-basket fix not re-read line by line). Open: #338, #353. Resume tag `archive/2026-11-07/build/338-353-gate-fixes` | Keep parked |
| build/255-never-split (#420) | NOT-ON-MAIN | 9 of 9 | 0/0/1/32 | MISSING. `backend/ofo/execution/sequence.py:85` `DEFAULT_FREEZE_UNITS: Final = 1755` and `:103` still the fallback; no `require_within_freeze` (grep, no hit). The freeze module exists (`backend/ofo/execution/freeze.py`) but the placeholder path is unchanged. Open: #255, #43, #63. Resume tag `archive/2026-11-07/build/255-never-split` | Keep parked; #255 shares the freeze-limit work with #422 (see below) |
| gc6/422-freeze-types (#456) | NOT-ON-MAIN | 11 of 11 | 0/0/1/34 | MISSING. `backend/ofo/execution/freeze.py` has no `TypeError` for a non-`StoredFreeze` (grep, no hit); `backend/ofo/rules/model.py:101` `as_of` is a plain `datetime` field with no naive-time refusal. Open: #422. Resume tag `archive/2026-11-07/gc6/422-freeze-types` | Keep parked; same freeze area as #255 |
| build/352-1-next-day (#421) | NOT-ON-MAIN | 3 of 10 | 0/0/2/3 | PARTIAL. Present: migration `backend/ofo_app/alembic/versions/0019_reconciliation_store.py` (lists `next_day_resolution`) and `backend/ofo_app/reconciliation_store.py:50`. Missing: `backend/ofo_app/next_day_resolution.py` (absent from tree; `ls-tree` at tip). Open: #352. Resume tag `archive/2026-11-07/build/352-1-next-day` | Keep parked; the missing module also blocks gc6/net-roundtrip |
| gc6/token-return (#453) | NOT-ON-MAIN | 3 of 3 | 0/0/1/3 | MISSING. No `read_refusal` in code (grep, no hit). `backend/ofo_app/routes/execute.py:175` answers `gate_broker_unconfirmed` on a decryption/read failure (`routes/execute.py:169-175`). No open issue in the evidence; `build-ahead-tracker.md` lists it as held #453. Resume tag `archive/2026-11-07/gc6/token-return` (the record cites `archive/2026-11-07/gc6/dup-tag`, which does not hold this sha) | Keep parked; correct the record proof (see Not in record) |
| gc6/dup-tag (#454) | NOT-ON-MAIN | 5 of 5 | 0/0/1/6 | MISSING. `backend/ofo_app/execution_return.py:137` catches only "more filled than planned" (lines 130-140 read at tip; the 137 check is the only duplicate-order case in that block). The cancelled 0-fill twin and working twin cases were not searched for separately. No open issue listed. Resume tag `archive/2026-11-07/gc6/dup-tag` | Keep parked |
| gc6/mkt-hours (#455) | PART-ON-MAIN | 8 of 8 | 2/2/3/14 | PARTIAL. Present: gate `backend/ofo/market_calendar.py:110,119` (`market_status`, `is_market_open`), `backend/ofo_app/routes/execute.py:66` (shared check), `backend/ofo/execution/safety.py:358` (`MARKET_CLOSED`). Missing: GET `/execute/market-status` (absent, grep); the disabled Execute screen; the clock-read fix. No open issue listed; tracker lists held #455. Resume tag `archive/2026-11-07/gc6/mkt-hours` (the record cites `archive/2026-10-29/gc6/execute-review`, which contains more than this branch) | Keep parked; correct the record proof |
| gc6/kill-switch (#463) | PART-ON-MAIN | 13 of 13 | 2/2/8/24 | MISSING for the feature. `backend/ofo/broker/flags.py:17` mentions kill-switch in a comment only; no kill-switch reference anywhere else under `backend/` at tip (grep). No owner-switch route, no Execute gate. The script's PART-ON-MAIN comes from a few identical or older shared files, not from the feature. No open issue listed; tracker lists held #463. Resume tag `archive/2026-11-07/gc6/kill-switch` (the record cites `archive/2026-10-29/gc6/execute-review`, which contains more) | Keep parked; correct the record proof |
| gc6/instr-fresh (#459) | NOT-ON-MAIN | 3 of 3 | 0/0/4/8 | MISSING. `INSTRUMENT_LIST_PUBLISH_IST` absent from code (grep, no hit); only `spec/findings.md:830` names it. `backend/ofo/timeutil.py` exists but without the publish setting. `docs/process/builder-scope-briefs/C4-four-indices-and-instruments.md:20` names this branch as the copy source for C4. No open issue listed. Resume tag `archive/2026-11-07/gc6/instr-fresh` | Keep parked; C4 brief still plans to copy from it |
| gc6/net-roundtrip (#470) | NOT-ON-MAIN | 6 of 13 | 0/0/2/3 | MISSING. `backend/ofo_app/next_day_resolution.py` absent; nothing decides earlier-day plans from the next-day net. Shares the missing module with build/352-1-next-day. Open: #352 (the evidence names it). Resume tag `archive/2026-11-07/gc6/net-roundtrip` | Keep parked; one piece of work serves #352 and #470 |
| gc6/380-2 (#478) | NOT-ON-MAIN | 16 of 23 | 0/0/9/13 | MISSING. `backend/ofo_app/routes/execute.py:543` still calls `ep.strategy_blocked(positions.net, platform)` (the evidence's `:535` is the docstring above it); `backend/ofo_app/reconcile_attribution.py` is imported only by `backend/ofo_app/routes/positions.py:38` (alias `ra`). Open: #380, #605. Resume tag `archive/2026-11-07/gc6/380-2` | Keep parked under #605 |
| build/W-124-a3-chain (#509) | PART-ON-MAIN | 10 of 10 | 0/0/16/15 (+1 gone-both) | PARTIAL. Present: `backend/ofo/engine/chain_values.py` (copied in and since edited; the branch's version differs from main's). Missing: `backend/ofo_app/user_setting_store.py` (absent, `ls-tree`); per-user strikes setting; chain preview (no `chain_preview` file or test at tip); stale-spot tests (the branch's test file names not re-read; `tests/engine/test_iv_source_stale.py` exists on tip). Migration 0022 number is taken: `backend/ofo_app/alembic/versions/0022_strategy_versions.py`. `docs/process/builder-sequence-briefs/build-row-33.md:24` says not to merge #509 as it is. No open issue listed. Resume tag `archive/2026-11-07/build/W-124-a3-chain` | Keep parked; do not merge the branch (it would collide on 0022) |
| build/c4-row-31b (#557) | NOT-ON-MAIN | 13 of 13 | 0/0/8/27 | MISSING. `spec/requirements/REQ-085.md` exists; `backend/ofo/outcome/warnings.py` absent (`ls-tree`); `unhedged_short` appears only in the spec and docs, not in code. Itself parked: #558 (Tier A MAJOR). Resume tag `archive/2026-11-07/build/c4-row-31b` | Keep parked under #558 |
| docs/gclive-2026-10-30 (no PR; listed twice) | NOT-ON-MAIN | 19 of 20 | 0/0/1/1 | MISSING at tip and on origin/main. `docs/process/goal-contract-GC-LIVE-2026-10-30.md` is absent from both trees; `git log origin/main -- <that path>` returns no commit. The record says it was "merged in the GC-MERGE1 docs PR"; REPO does not show that merge. `goal-contract-GC-LIVE2-2026-10-30.md` has no LAND appendix (grep for "appendix": none). Open: #606. Resume tag `archive/2026-11-07/docs/gclive-2026-10-30` (contains the file) | Owner decides: re-land the file from the tag, or record the merge claim as wrong; see Needs the owner's word |

Not a branch, listed for completeness: `archive/2026-10-29/gc6/execute-review` (annotated, object f42226efd, peels to c3e5aea36). It is cited as the proof for `gc6/kill-switch` and `gc6/mkt-hours` with two different shas (SHARED TAG); both rows are OK-CONTAINS.

## Not in record

The script printed NOT IN RECORD for these refs (not fully on main, and the record never names their own tags):

1. `tag:archive/2026-11-07/gc6/kill-switch` (PART-ON-MAIN). Own tag holds sha 1150788c0512, which equals the row's sha. Proposed row correction: Proof column to `archive/2026-11-07/gc6/kill-switch`.
2. `tag:archive/2026-11-07/gc6/mkt-hours` (PART-ON-MAIN). Own tag holds sha 1520cbef390d, which equals the row's sha. Proposed correction: Proof to `archive/2026-11-07/gc6/mkt-hours`.
3. `tag:archive/2026-11-07/gc6/token-return` (NOT-ON-MAIN). Own tag holds sha ed3e020d2d79, which equals the row's sha. The record cites `archive/2026-11-07/gc6/dup-tag` (sha e258e4c790cb, a different branch's row), which is OK-CONTAINS. Proposed correction: Proof to `archive/2026-11-07/gc6/token-return`.

Also: `archive/2026-10-29/gc6/execute-review` is a shared tag with two differing shas (SHARED TAG), and `archive/2026-11-07/gc6/dup-tag` is shared by two rows with differing shas (`e258e4c790cb` for gc6/dup-tag, `ed3e020d2d79` for gc6/token-return). Both are resolved by the corrections above.

Rows vs branches: `docs/gclive-2026-10-30` is the only duplicate (16 rows, 15 branches). Both rows carry the same sha and the same tag.

Evidence citations that need correcting (the evidence file's paths or lines; the claims stand):
- `routes/execution_return.py:167` is `backend/ofo_app/routes/execution_return.py:167`.
- `execution_return.py:137` is `backend/ofo_app/execution_return.py:137`.
- `routes/execute.py:535` for the `ep.strategy_blocked` call: the call is at `backend/ofo_app/routes/execute.py:543`; line 535 is its docstring.
- `partial.py:715,836`: those lines call `seq.orders` and `exit_orders` (the W-032 freeze slices). They do not name `DEFAULT_FREEZE_UNITS` themselves; the placeholder enters through `sequence.py:85,103`.

## Needs the owner's word

1. Keep all 15 archive tags as restore routes, with no removal? (Proposed: yes. Nothing here removes a tag.)
2. Correct the record's Proof column for `gc6/kill-switch`, `gc6/mkt-hours` and `gc6/token-return` to their own tags, as listed in Not in record? (Proposed: yes.)
3. The `docs/gclive-2026-10-30` row says "merged in the GC-MERGE1 docs PR", but the two files are not on origin/main at e7df01ff5 or at tip a4b9b339. Re-land the two files from `archive/2026-11-07/docs/gclive-2026-10-30`, or correct the record? (Owner decides; #606 is the open issue.)
4. Remove one of the two `docs/gclive-2026-10-30` rows from the record? (Proposed: keep one; it is a duplicate, not a second branch.)
5. Close #352 or #605, or any issue, because its parked work is now only restorable from a tag? (Not proposed. Parked issues stay open per the 2026-11-07 owner decision.)

## Not checked

- `git fetch origin` was not run: the brief forbids fetch, and REPO holds the remote's refs as they stood. The remote may have moved since; the audit covers REPO only.
- `git merge-tree` conflict counts from the evidence file were not re-run.
- Hunk-by-hunk diffs were not made for any ALL-ON-MAIN or PART-ON-MAIN file. No branch is ALL-ON-MAIN, so no "likely" is needed.
- The evidence file's claims were re-read at a4b9b339 for the key symbols (grep and `show`). Not re-read: the margin-gate allow logic line by line (`margin_gate._derive`), `partial.py` in full, `freeze.py:61`, and the W-124 stale-spot test filenames on its branch.
- Figures taken from inputs: evidence-at-tip-a4b9b339.md (read at a4b9b339, 8 Nov 2026) and cleanup-record-archive-rows.md (record of GC-MERGE1, 7 Nov 2026). Script figures are as of REPO's origin/main e7df01ff5.
- The `origin/gc6/...`, `origin/build/...` branch refs themselves are not in REPO; only their tags are. Branch-level diffs were taken from the tags.
