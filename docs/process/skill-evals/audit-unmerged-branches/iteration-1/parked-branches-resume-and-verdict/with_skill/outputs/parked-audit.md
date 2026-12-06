# Parked-branch audit at tip a4b9b339 (as of 8 Nov 2026)

Report only; the owner decides what is removed, closed, restored or merged. Every proposal below is a proposal.

## Result
- 15 branches (14 PRs under #605 plus docs/gclive-2026-10-30). Verdicts hold for tip a4b9b339 only. The checkout HEAD is e7df01ff, 24 commits later (the only backend change since the tip is `ofo_app/scenario_mode.py`); lines I re-read at HEAD match the evidence file.
- PRESENT 0, PARTIAL 4 (352-1-next-day, mkt-hours, W-124-a3-chain, c4-row-31b), MISSING 11. None is fully on main.
- Archive-row proof: 0 of 16 rows are proved "ancestor of origin/main"; all 16 rows (15 branches, docs/gclive listed twice) are archive-tag only: restorable, not merged.
- The skill's script could not run: this checkout has no `origin` remote, no `origin/main`, and none of the 15 branches or tags. So there are no patch counts or touched-file classes. Verdicts rest on the evidence file plus my reads and greps of the checkout. No tag is confirmed on origin (`git ls-remote --tags origin` was impossible here).

## Table
Resume any branch: `git fetch origin refs/tags/<tag>:refs/heads/<name>`. Conflicts = CONFLICT lines of merge-tree vs a4b9b339 (rough size, from the evidence file).

| Branch (PR) | Verdict @a4b9b339 | Evidence (file:line or absent) | What is missing | Open issue | Resume tag | Conflicts |
|---|---|---|---|---|---|---|
| build/fix-381-257 (#394) | MISSING | routes/execution_return.py:167 reads orders, then trades (re-read at HEAD); `TradeWithoutOrder` absent (grep) | the order swap and the new type | #381 | archive/2026-11-07/build/fix-381-257 | 2 |
| build/338-353-gate-fixes (#418) | MISSING | `margin_gate._derive` blocks a 0-margin closing basket; kite_http.py:66 flattens allow-list (evidence file, not re-read) | both fixes | #338, #353 | archive/2026-11-07/build/338-353-gate-fixes | 19 |
| build/255-never-split (#420) | MISSING | execution/sequence.py:85 `DEFAULT_FREEZE_UNITS = 1755` (re-read); `require_within_freeze` absent (grep) | never-split and within-freeze check | #255, #43, #63 | archive/2026-11-07/build/255-never-split | 10 |
| gc6/422-freeze-types (#456) | MISSING | freeze.py:43,61 no TypeError; rules/model.py:101 no naive as_of refusal (evidence file) | both refusals | #422 | archive/2026-11-07/gc6/422-freeze-types | 10 |
| build/352-1-next-day (#421) | PARTIAL | alembic 0019_reconciliation_store.py:24,85 has `unresolved_from_positions`; reconciliation_store.py present; `next_day_resolution.py` absent | next_day_resolution.py | #352 | archive/2026-11-07/build/352-1-next-day | 3 |
| gc6/token-return (#453) | MISSING | `read_refusal` absent (grep); routes/execute.py:175 answers gate_broker_unconfirmed (evidence file) | read_refusal mapping to a session-expired answer | none | record row names `archive/2026-11-07/gc6/dup-tag` (not its own, see Not in record); evidence file names archive/2026-11-07/gc6/token-return | 3 |
| gc6/dup-tag (#454) | MISSING | execution_return.py:137 catches only "more filled than planned" (re-read) | cancelled 0-fill twin, working twin | none | archive/2026-11-07/gc6/dup-tag | 3 |
| gc6/mkt-hours (#455) | PARTIAL | gate on main: market_calendar.py (market_status), routes/execute.py:66, safety.py:358 (evidence file); no `/execute/market-status` route in backend (grep; only an unrelated frontend testid) | GET /execute/market-status, disabled Execute screen, clock-read fix | none | record row names `archive/2026-10-29/gc6/execute-review` (not its own); evidence file names archive/2026-11-07/gc6/mkt-hours | 10 |
| gc6/kill-switch (#463) | MISSING | broker/flags.py:17 mentions it only (re-read); no owner-switch route | PUT /admin/kill-switch, Execute gate | none | record row names `archive/2026-10-29/gc6/execute-review` (not its own); evidence file names archive/2026-11-07/gc6/kill-switch | 12 |
| gc6/instr-fresh (#459) | MISSING | `INSTRUMENT_LIST_PUBLISH_IST` only in spec/findings.md:830 and docs text (grep) | the 08:30 freshness rule and stamp seam | none | archive/2026-11-07/gc6/instr-fresh | 4 |
| gc6/net-roundtrip (#470) | MISSING | `next_day_resolution.py` absent (file list) | next-day net decision for earlier-day plans | #352 | archive/2026-11-07/gc6/net-roundtrip | 3 |
| gc6/380-2 (#478) | MISSING | routes/execute.py:535-543 still calls `ep.strategy_blocked` (re-read) | the change off strategy_blocked | #380, #605 | archive/2026-11-07/gc6/380-2 | 6 |
| build/W-124-a3-chain (#509) | PARTIAL | engine/chain_values.py on main; `user_setting_store.py` absent; alembic 0022_strategy_versions.py exists, so the branch's 0022 is taken | user_setting_store.py, per-user strikes setting, chain preview (REQ-031 AC-14), stale-spot tests; migration needs a new number | none | archive/2026-11-07/build/W-124-a3-chain | 12 |
| build/c4-row-31b (#557) | PARTIAL | REQ-085 exists (spec/requirements/REQ-085.md:47,51); `outcome/warnings.py` absent; `unhedged_short` only in spec and a brief | warnings.py, unhedged_short; branch itself parked (#558, Tier A MAJOR) | #558 | archive/2026-11-07/build/c4-row-31b | 13 |
| docs/gclive-2026-10-30 (no PR) | MISSING in this checkout (evidence file says the two files were merged in the GC-MERGE1 docs PR; I could not see that here) | `goal-contract-GC-LIVE-2026-10-30.md` absent; goal-contract-GC-LIVE2-2026-10-30.md has no LAND appendix (grep "LAND": prose at lines 37, 82 only) | the two files | #606 | archive/2026-11-07/docs/gclive-2026-10-30 | 1 |

## Not in record
The script's NOT IN RECORD check could not run. By name, all 15 branches have a record row (docs/gclive twice). But three rows carry a tag that is not the branch's own:
- gc6/kill-switch (sha 1150788c0512) and gc6/mkt-hours (sha 1520cbef390d) both cite `archive/2026-10-29/gc6/execute-review`. One tag cannot be both shas, and it is an older 29 Oct tag.
- gc6/token-return (sha ed3e020d2d79) cites `archive/2026-11-07/gc6/dup-tag`, which is gc6/dup-tag's tag (sha e258e4c790cb).
Until `git ls-remote --tags origin` shows each of these at the sha in the record, the restore of these three is unconfirmed. Likely (not checked): the tracker says dup-tag merged token-return (e258e4c) and kill-switch merged mkt-hours (d9b25a8), so the shared tags may still hold the commits, but the record should name each branch's own tag. Proposed rows to add or fix: archive/2026-11-07/gc6/token-return, .../gc6/mkt-hours, .../gc6/kill-switch (if they exist).

## Needs the owner's word
- Your 2026-11-07 decision keeps the 14 parked, so nothing is proposed for merge. Shall I run `git ls-remote --tags origin` and correct the three tag rows in the clean-up record?
- Is the docs/gclive merge in the GC-MERGE1 docs PR confirmed? This checkout still lacks goal-contract-GC-LIVE-2026-10-30.md.
- On resuming W-124-a3-chain: accept that its migration must be renumbered (0022 is taken)?

## Not checked
- Remote not fetched (no origin here); tags and shas unconfirmed; no patch counts, no touched-file classes, no hunk diffs.
- Rows marked "evidence file" were not re-read in the checkout. HEAD e7df01ff is 24 commits past the tip; verdicts are for a4b9b339.
