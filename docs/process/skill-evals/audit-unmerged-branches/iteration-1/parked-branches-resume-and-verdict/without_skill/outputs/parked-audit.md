# Parked-branch audit at integrated main tip a4b9b339 (8 Nov 2026)

Basis: the two input files plus the checkout (a4b9b339 is an ancestor of its HEAD). "In main" = what the branch does
is at the tip. Conflict counts are rough size only. All 14 PRs stay parked under #605 (owner 2026-11-07: keep parked;
order path out of scope, ADR-165). No branch is fully in main; the docs branch's claimed merge is not confirmed.

## Restore (all 15)
`git fetch origin refs/tags/<tag>:refs/heads/<name>`, then `git rev-parse <name>` and compare with the Sha column.
Three rows have a tag that is not their own (see "Record faults"): do the sha comparison before relying on them.

## Verdicts

| # | Branch (PR) | In main? | Missing at tip | Branch sha | Restore tag |
|---|---|---|---|---|---|
| 1 | build/fix-381-257 (#394) | No | Orders read before trades at `routes/execution_return.py:167`; no order swap, no `TradeWithoutOrder` (#381 open) | 03d595d5c1ec | archive/2026-11-07/build/fix-381-257 |
| 2 | build/338-353-gate-fixes (#418) | No | `margin_gate._derive` still blocks a 0-margin closing basket on negative balance; `kite_http.py:66` still flattens the per-module allow-list (#338, #353) | 58b70c7e6f8c | archive/2026-11-07/build/338-353-gate-fixes |
| 3 | build/255-never-split (#420) | No | Placeholder `DEFAULT_FREEZE_UNITS = 1755` still slices Complete/Retry/exit; no `require_within_freeze` (#255, #43, #63) | 57f989fd381c | archive/2026-11-07/build/255-never-split |
| 4 | gc6/422-freeze-types (#456) | No | No TypeError for non-StoredFreeze (`freeze.py:43,61`); no naive `as_of` refusal (`rules/model.py:101`) (#422) | ba413d7708bf | archive/2026-11-07/gc6/422-freeze-types |
| 5 | build/352-1-next-day (#421) | Partly | Present: migration 0019, `reconciliation_store.py`, `unresolved_from_positions`. Missing: `next_day_resolution.py` (#352) | 9703f1236051 | archive/2026-11-07/build/352-1-next-day |
| 6 | gc6/token-return (#453) | No | No `read_refusal`; `routes/execute.py:175` still answers `gate_broker_unconfirmed` for a read failure | ed3e020d2d79 | record cites archive/2026-11-07/gc6/dup-tag (WRONG branch); own tag per evidence: archive/2026-11-07/gc6/token-return |
| 7 | gc6/dup-tag (#454) | No | `execution_return.py:137` catches only "more filled than planned"; not a cancelled 0-fill twin or a working twin | e258e4c790cb | archive/2026-11-07/gc6/dup-tag |
| 8 | gc6/mkt-hours (#455) | Partly | Present: gate (`market_calendar.py:110,120`, `routes/execute.py:66`, `safety.py:358`). Missing: GET `/execute/market-status`, disabled Execute screen, clock-read fix | 1520cbef390d | record cites archive/2026-10-29/gc6/execute-review (SUSPECT); evidence: archive/2026-11-07/gc6/mkt-hours |
| 9 | gc6/kill-switch (#463) | No | `broker/flags.py:17` only mentions it; no owner-switch route, no Execute gate | 1150788c0512 | record cites archive/2026-10-29/gc6/execute-review (SUSPECT); evidence: archive/2026-11-07/gc6/kill-switch |
| 10 | gc6/instr-fresh (#459) | No | No `INSTRUMENT_LIST_PUBLISH_IST` in code (only `spec/findings.md:830`) | 03d12b15a209 | archive/2026-11-07/gc6/instr-fresh |
| 11 | gc6/net-roundtrip (#470) | No | No `next_day_resolution.py`; nothing decides earlier-day plans from the next-day net (#352) | 85e9ed6a4388 | archive/2026-11-07/gc6/net-roundtrip |
| 12 | gc6/380-2 (#478) | No | `routes/execute.py:535` still calls `ep.strategy_blocked`; `reconcile_attribution.py` used only by `routes/positions.py:108` (#380, #605) | 3bbf99ee1c61 | archive/2026-11-07/gc6/380-2 |
| 13 | build/W-124-a3-chain (#509) | Partly | Present: `engine/chain_values.py` (copied). Missing: `user_setting_store.py`, per-user strikes setting, chain preview (REQ-031 AC-14), stale-spot tests. Its migration 0022 number is taken: renumber on resume | 57a30ca033d2 | archive/2026-11-07/build/W-124-a3-chain |
| 14 | build/c4-row-31b (#557) | No | REQ-085 exists, but no `outcome/warnings.py`, no `unhedged_short`. Itself parked (#558, Tier A MAJOR): resume only with that review | 44cacfdc8b4f | archive/2026-11-07/build/c4-row-31b |
| 15 | docs/gclive-2026-10-30 (no PR) | Unconfirmed | Evidence: `goal-contract-GC-LIVE-2026-10-30.md` absent; GC-LIVE2 contract lacks its LAND appendix (#606). Record says "merged (the two files)" | c197aee3d5be | archive/2026-11-07/docs/gclive-2026-10-30 |

Row 15 detail: the checkout has only the GC-LIVE2/3/4 contracts under `docs/process/`, no
`goal-contract-GC-LIVE-2026-10-30.md`, and the GC-LIVE2 contract has no LAND appendix (a grep for "LAND" finds only
"land.py" and "Landing" lines). So the record's "merged" is not borne out; treat it as not merged until the GC-MERGE1
docs PR is shown to contain both files. If those two files are all that matters, copy them out of the restored branch
with `git show <name>:docs/process/<file>` instead of merging the branch.

## Record faults (archive-rows file vs evidence file)
1. gc6/token-return (ed3e020d2d79): the record's Proof cites tag `archive/2026-11-07/gc6/dup-tag`, which is gc6/dup-tag (e258e4c790cb). Fetching it gives the wrong branch.
2. gc6/kill-switch (1150788c0512) and gc6/mkt-hours (1520cbef390d): the record's Proof cites one shared tag `archive/2026-10-29/gc6/execute-review`, dated 10-29. One tag matches at most one sha. The evidence file names per-branch 11-07 tags.
   Action: run `git ls-remote origin 'refs/tags/archive/*'` and match each tag's sha to the Sha column. Use the per-branch tag if it exists. If only execute-review exists, fetch it, see which sha it is, and for the other branch try `refs/pull/<N>/head` (PRs #455, #463).
   I could not check this: desk task, no remote access, and the checkout holds no archive tags. None of the tags is verified to exist.
3. The task says 15 branches; the record has 16 rows because docs/gclive-2026-10-30 is listed both local and remote (same sha, same tag).

## Order if resuming
Nothing is to be implemented before the live Kite gate (#605). When it is: #394 first (2 conflicts); then the 3-conflict
group #421, #453, #454, #470 (#421 and #470 both need `next_day_resolution.py` for #352, so do them together); then
#459, #478, #455. Heavy (10-19 conflicts): #418, #420, #456, #463, #509, #557 (#557 is blocked on #558).
