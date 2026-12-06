# Parked-branch audit (15 branches) -- report only; the owner decides what is removed or closed

## Result
- Evidence tip: a4b9b339 (an ancestor of origin/main). Checkout origin/main = e7df01ff5, 24 commits later. The audit script compares against e7df01ff5 (it has no tip option). `git diff --stat a4b9b339 origin/main` over execution_return.py, routes/execute.py, ofo/execution/ and the GC-LIVE2 contract is empty, so the line evidence below holds at both.
- Verdicts at a4b9b339 (unchanged at e7df01ff5 for the files I re-read): PRESENT 0, PARTIAL 3 (352-1-next-day, mkt-hours, W-124-a3-chain), MISSING 12 (including docs/gclive, see its row). A verdict holds for that tip only and may change as main moves.
- Script classes (16 archive tags, vs e7df01ff5): ALL-ON-MAIN 0, PART-ON-MAIN 4, NOT-ON-MAIN 12, CANNOT-TELL 0. Patch counts overstate the gap for 352-1-next-day (3 of 10 unmatched) and net-roundtrip (6 of 13), but no branch has all its files on main.
- Record: 16 rows, 15 branches. docs/gclive-2026-10-30 is listed twice (local and origin), both rows with sha c197aee3d5be and tag archive/2026-11-07/docs/gclive-2026-10-30. Rows proved "ancestor of origin/main": 0. Rows proved only by an archive tag (restorable, not on main): 16.
- Restore: every branch has a tag in this checkout holding its row sha. Script RECORD TAG: 13 rows OK-POINTS-AT, 3 rows OK-CONTAINS (kill-switch, mkt-hours, token-return; see Not in record).

## Table
Files = same/older/missing-on-main/differs vs e7df01ff5 (script). Resume: `git fetch origin refs/tags/<tag>:refs/heads/<branch>` (tag prefix archive/2026-11-07/). I did not run it.

| Branch (PR) | Verdict @a4b9b339 | Patches | Files | Evidence | Open issue | Resume tag / proposal |
|---|---|---|---|---|---|---|
| build/fix-381-257 (#394) | MISSING | 4 of 4 | 0/0/0/5 | `routes/execution_return.py:167` reads orders before trades (input); no `TradeWithoutOrder` on main (grep 0) | #381 | build/fix-381-257; keep parked |
| build/338-353-gate-fixes (#418) | MISSING | 7 of 7 | 0/0/2/35 | `margin_gate._derive`, `kite_http.py:66` (input, not re-read) | #338, #353 | build/338-353-gate-fixes; 19 conflicts, most rework |
| build/255-never-split (#420) | MISSING | 9 of 9 | 0/0/1/32 | `execution/sequence.py:85` `DEFAULT_FREEZE_UNITS: Final = 1755` (read); `require_within_freeze` absent (grep 0) | #255, #43, #63 | build/255-never-split |
| gc6/422-freeze-types (#456) | MISSING | 11 of 11 | 0/0/1/34 | `execution/freeze.py:43,61`, `rules/model.py:101` (input, not re-read) | #422 | gc6/422-freeze-types; same freeze area as 255 |
| build/352-1-next-day (#421) | PARTIAL | 3 of 10 | 0/0/2/3 | Migration 0019, `reconciliation_store.py` present (input); missing `next_day_resolution.py` (absent in ls-tree) | #352 | build/352-1-next-day; missing the next-day module |
| gc6/token-return (#453) | MISSING | 3 of 3 | 0/0/1/3 | no `read_refusal` (grep 0); `routes/execute.py:175` answers `gate_broker_unconfirmed` | none listed | gc6/token-return (own tag) |
| gc6/dup-tag (#454) | MISSING | 5 of 5 | 0/0/1/6 | `ofo_app/execution_return.py:137` handles only "more filled than planned" | none listed | gc6/dup-tag |
| gc6/mkt-hours (#455) | PARTIAL | 8 of 8 | 2/2/3/14 | present: `safety.py:358` MARKET_CLOSED gate (read); missing: GET `/execute/market-status` (grep 0), disabled Execute screen, clock-read fix | none listed | gc6/mkt-hours (own tag) |
| gc6/kill-switch (#463) | MISSING | 13 of 13 | 2/2/8/24 | `broker/flags.py:17` mentions kill-switch in a docstring only; no owner-switch route or Execute gate | none listed | gc6/kill-switch (own tag) |
| gc6/instr-fresh (#459) | MISSING | 3 of 3 | 0/0/4/8 | `INSTRUMENT_LIST_PUBLISH_IST` only at `spec/findings.md:830` (grep, no code hit) | none listed | gc6/instr-fresh |
| gc6/net-roundtrip (#470) | MISSING | 6 of 13 | 0/0/2/3 | `next_day_resolution.py` absent | #352 | gc6/net-roundtrip |
| gc6/380-2 (#478) | MISSING | 16 of 23 | 0/0/9/13 | `routes/execute.py:535,543` still calls `ep.strategy_blocked` (read); also `execution_return.py:186` | #380, #605 | gc6/380-2 |
| build/W-124-a3-chain (#509) | PARTIAL | 10 of 10 | 0/0/16/15 (+1 gone both) | `engine/chain_values.py` and `tests/engine/test_chain_values.py` on main (read); missing `user_setting_store.py` (absent), per-user strikes setting, chain preview (REQ-031 AC-14), stale-spot tests; migration 0022 number taken (input) | none listed | build/W-124-a3-chain; renumber the migration |
| build/c4-row-31b (#557) | MISSING (code; spec has it) | 13 of 13 | 0/0/8/27 | `spec/requirements/REQ-085.md:47,51` names `unhedged_short`; no `outcome/warnings.py` on main; itself parked | #558 (Tier A MAJOR) | build/c4-row-31b |
| docs/gclive-2026-10-30 (no PR) | MISSING; contradicts the input | 19 of 20 | 0/0/1/1 | Input says the two files were merged in the GC-MERGE1 docs PR. At e7df01ff5 `docs/process/goal-contract-GC-LIVE-2026-10-30.md` is absent (only LIVE2/3/4 exist) and the GC-LIVE2 contract has no LAND section (tag has `## LAND` at line 257; tag vs main = +217 and +33 lines) | #606 | docs/gclive-2026-10-30 (both record rows: same sha, same tag) |

Shared work: 352-1-next-day and net-roundtrip both lack `next_day_resolution.py` and both serve #352, so one piece of work finishes both. fix-381-257, dup-tag, 352-1-next-day and net-roundtrip all touch `ofo_app/execution_return.py`; 255-never-split, 422-freeze-types and fix-381-257 all touch `ofo/errors/templates.py`: expect conflicts between them.

## Not in record
The script printed NOT IN RECORD for the tags gc6/kill-switch, gc6/mkt-hours and gc6/token-return. The branches have rows, but the rows cite other tags:
- kill-switch (row sha 1150788c0512) and mkt-hours (1520cbef390d) both cite `archive/2026-10-29/gc6/execute-review` (SHARED TAG, OK-CONTAINS: 24 commits, 48 files, further on than either branch). Restoring from it gives more than the branch had. Own tags exist and hold the row shas: propose rows citing `archive/2026-11-07/gc6/kill-switch` and `archive/2026-11-07/gc6/mkt-hours`.
- token-return (ed3e020d2d79) cites `archive/2026-11-07/gc6/dup-tag` (SHARED TAG with the dup-tag row, e258e4c790cb; OK-CONTAINS). Own tag `archive/2026-11-07/gc6/token-return` holds ed3e020d2d79: propose a row citing it.
- `archive/2026-10-29/gc6/execute-review` is itself an unmerged ref (PART-ON-MAIN) matching none of the 15; flagged only.

## Needs the owner's word
1. Correct the three record rows above to their own tags? (nothing edited)
2. docs/gclive-2026-10-30: the input says merged, main says the files are absent. Which is right? Restore and merge the two files, or keep parked?
3. For each of the 12 MISSING and 3 PARTIAL branches: keep parked per the 2026-11-07 decision, or restore? Nothing here proposes removal.
4. Resume 352-1-next-day and net-roundtrip together (one missing module)?

## Not checked
- No `git fetch` (the brief forbids it; no remote). No tag restored, no merge run.
- Taken from the input as of tip a4b9b339 (read 2026-11-07, not re-read by me): 338-353 `_derive` and `kite_http.py:66`; 422 `freeze.py:43,61` and `model.py:101`; 352 migration 0019 and `reconciliation_store.py`; mkt-hours `market_calendar.py:110,120`; 380-2 `reconcile_attribution.py` use; W-124 migration 0022; fix-381 `execution_return.py:167` body; all conflict counts (merge-tree not re-run).
- Script figures are against e7df01ff5, not a4b9b339. No file diffed hunk by hunk; "differs" is by blob only.
- Absence greps cover origin/main backend and spec only; zero hits prove only that those patterns failed.
