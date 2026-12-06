# Parked branches: is it in main tip a4b9b339, what is missing, how to restore (as of 8 Nov 2026)

Basis: the two input files, plus checks in the given checkout (tip a4b9b339 exists and is an ancestor of origin/main; git grep at the tip; ancestry/ahead counts of the archive tags). "Conflicts" are the evidence file's merge-tree counts (rough size only). Owner decision 2026-11-07: no new implementation, keep parked ones parked; so verdicts below are information, not a to-do.

Verdict key: NOT IN = nothing of the branch's change is at the tip; PARTIAL = part is there.

| # | Branch (PR) | Verdict | Missing at the tip | Restore tag (use the branch's own tag) |
|---|---|---|---|---|
| 1 | build/fix-381-257 (#394) | NOT IN | Swap to read trades before orders (`routes/execution_return.py:167` still orders first); `TradeWithoutOrder`. #381 open. 2 conflicts. | archive/2026-11-07/build/fix-381-257 |
| 2 | build/338-353-gate-fixes (#418) | NOT IN | `margin_gate._derive` still blocks a 0-margin closing basket on negative balance (#338); `kite_http.py:66` still flattens per-module allow-list (#353). 19 conflicts. | archive/2026-11-07/build/338-353-gate-fixes |
| 3 | build/255-never-split (#420) | NOT IN | Complete/Retry/exit still slice with placeholder `DEFAULT_FREEZE_UNITS = 1755` (sequence.py:85, partial.py:715,836); no `require_within_freeze` (I re-grepped: DEFAULT_FREEZE_UNITS present, require_within_freeze absent). #255, #43, #63 open. 10 conflicts. | archive/2026-11-07/build/255-never-split |
| 4 | gc6/422-freeze-types (#456) | NOT IN | No TypeError for non-StoredFreeze (`execution/freeze.py:43,61`); no naive `as_of` refusal (`rules/model.py:101`). #422 open. 10 conflicts. | archive/2026-11-07/gc6/422-freeze-types |
| 5 | build/352-1-next-day (#421) | PARTIAL | Present: migration 0019, `reconciliation_store.py`, `unresolved_from_positions`. Missing: `next_day_resolution.py` (only the string appears in the 0019/store enum). #352 open. 3 conflicts. | archive/2026-11-07/build/352-1-next-day |
| 6 | gc6/token-return (#453) | NOT IN | No `read_refusal` (grep: none in backend); `routes/execute.py:175` still answers `gate_broker_unconfirmed` for a read failure. 3 conflicts. | archive/2026-11-07/gc6/token-return (see note A) |
| 7 | gc6/dup-tag (#454) | PARTIAL (narrow fix only) | `execution_return.py:137` catches only "more filled than planned"; a cancelled 0-fill twin and a working twin are not handled. 3 conflicts. | archive/2026-11-07/gc6/dup-tag |
| 8 | gc6/mkt-hours (#455) | PARTIAL | Present: the gate (`market_calendar.py:110,120`, `routes/execute.py:66`, `safety.py:358` MARKET_CLOSED). Missing: GET `/execute/market-status` (the only "market-status" in the tree is an unrelated IndexStrip test id), the disabled Execute screen, the clock-read fix. 10 conflicts. | archive/2026-11-07/gc6/mkt-hours (see note A) |
| 9 | gc6/kill-switch (#463) | NOT IN | Only a mention in `broker/flags.py:17`; no owner-switch route, no Execute gate. 12 conflicts. | archive/2026-11-07/gc6/kill-switch (see note A) |
| 10 | gc6/instr-fresh (#459) | NOT IN | No `INSTRUMENT_LIST_PUBLISH_IST` in code (only `spec/findings.md:830`). 4 conflicts. | archive/2026-11-07/gc6/instr-fresh |
| 11 | gc6/net-roundtrip (#470) | NOT IN | No `next_day_resolution.py`; nothing decides earlier-day plans from the next-day net. #352 open. 3 conflicts. | archive/2026-11-07/gc6/net-roundtrip |
| 12 | gc6/380-2 (#478) | NOT IN | `routes/execute.py:535` still calls `ep.strategy_blocked`; `reconcile_attribution.py` used only by `routes/positions.py:108`. #380, #605 open. 6 conflicts. | archive/2026-11-07/gc6/380-2 |
| 13 | build/W-124-a3-chain (#509) | PARTIAL | Present: `engine/chain_values.py` (copied, in use by chain_push, adjustment_readers). Missing: `user_setting_store.py`, per-user strikes setting, chain preview (REQ-031 AC-14), stale-spot tests. Its migration number 0022 is taken (`0022_strategy_versions.py` at the tip), so the branch's migration must be renumbered on resume. 12 conflicts. | archive/2026-11-07/build/W-124-a3-chain |
| 14 | build/c4-row-31b (#557) | NOT IN | No `outcome/warnings.py`, no `unhedged_short` (grep: none). REQ-085 exists. The branch is itself parked (#558, Tier A MAJOR), so it needs the #558 decision first. 13 conflicts. | archive/2026-11-07/build/c4-row-31b |
| 15 | docs/gclive-2026-10-30 (no PR) | NOT IN at the tip; the record says the two files were merged afterwards | At the tip `goal-contract-GC-LIVE-2026-10-30.md` is absent and GC-LIVE2 lacks its LAND appendix. The evidence says both were merged in the GC-MERGE1 docs PR. I could NOT confirm that here: that file is also absent from this checkout's origin/main (24 commits past the tip), so the merge is not in these refs. Treat as "claimed merged, unverified"; #606 open. 1 conflict. | archive/2026-11-07/docs/gclive-2026-10-30 |

Totals: 10 NOT IN, 4 PARTIAL (352-1-next-day, dup-tag, mkt-hours, W-124-a3-chain), 1 claimed merged (gclive, unverified).

## How to get a branch back

The record's command: `git fetch origin refs/tags/<tag>:refs/heads/<name>`, for example
`git fetch origin refs/tags/archive/2026-11-07/build/fix-381-257:refs/heads/build/fix-381-257`.
(In the checkout I was given there is no remote; the tags are present locally, so there `git branch build/fix-381-257 archive/2026-11-07/build/fix-381-257` does the same.) Each own-tag sha equals the sha in the cleanup record's Sha column (compared against for-each-ref: all 15 match). Before any merge, merge current main into the restored branch first: conflict counts above were taken against a4b9b339 and main has since moved 24 commits.

## Notes and problems found

A. The cleanup record's Proof column is wrong for 3 rows. It names `archive/2026-10-29/gc6/execute-review` for gc6/kill-switch and gc6/mkt-hours, and `archive/2026-11-07/gc6/dup-tag` for gc6/token-return. But each of the three also has its OWN tag, `archive/2026-11-07/gc6/<name>`, at exactly the recorded sha (the evidence file's Resume tag column is right). Use the own tags. The shared tags are still real: kill-switch (1150788) and mkt-hours (1520cbe) are ancestors of the execute-review tag (an annotated tag on c3e5aea, message "24 unique patches, no PR", 27 commits beyond origin/main), and token-return (ed3e020) is an ancestor of dup-tag (e258e4c). So these branches are stacked: restoring execute-review or dup-tag brings the other work along, and merging both of a pair would double up commits.
B. Commits ahead of the tip (stacking makes several larger than their PR's own change): token-return 3, instr-fresh 3, dup-tag 7, mkt-hours 9, 255-never-split 10, 422-freeze-types 11, 352-1-next-day 13, W-124-a3-chain 14, kill-switch 15, net-roundtrip 16, c4-row-31b 17, gclive 20, 380-2 26, fix-381-257 5. If resuming one item, pick commits rather than the whole branch. (338-353-gate-fixes count not obtained.)
C. The record lists docs/gclive-2026-10-30 twice (local and origin), same sha: one branch, one tag.
D. The #605 hold ("held for the live Kite gate"; order path out of scope per ADR-165) is why these stay parked; nothing here changes it.
E. Not checked: I did not re-run merge-tree and did not read PR or issue states (no network); those columns are quoted from the evidence file.
