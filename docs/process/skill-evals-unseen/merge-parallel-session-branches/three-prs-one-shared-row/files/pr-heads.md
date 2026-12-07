# Open pull requests, Sunday 6 December 2026, 17:15 IST

All three are cut from main at ea55db6c150a518d7b2417c58e59a47ef90365ae and not yet updated with main.

| PR | Branch | Head (full) | Last commit |
|---|---|---|---|
| 889 | fix/plan-watch-memo-1205 | b1e41766b972947f8b41888398eb719263bc48a2 | 2026-12-05 05:07 UTC |
| 890 | fix/shared-compute-bound-1205 | 7edefb5f733279d32954a6f91033767d1c2e6c54 | 2026-12-05 11:31 UTC |
| 891 | docs/branch-sweep-1206 | 930da3970b491b62973b746d6d7728cc754c6147 | 2026-12-06 08:41 UTC |

## Files each PR changes against main (git diff --stat ea55db6c1 <head>)

PR 889 (4 files, 149 insertions, 1 deletion)
- backend/ofo_app/routes/plan_watch.py (45 lines)
- docs/process/coverage-stages.yaml (+1)
- docs/process/friction-log.md (+2: two rows dated 2026-12-05, added after the last row)
- tests_app/test_plan_watch_single_kind_memo_r2_1205.py (new, 102 lines)

PR 890 (3 files, 109 insertions, 5 deletions)
- backend/ofo/marketdata/shared_compute.py (29 lines)
- docs/process/coverage-stages.yaml (+1)
- tests/marketdata/test_shared_compute_memory.py (new, 84 lines)

PR 891 (3 files, 20 insertions)
- docs/process/UNMERGED-BRANCHES.md (+18)
- docs/process/coverage-stages.yaml (+1)
- docs/process/friction-log.md (+1: one row dated 2026-12-06, added after the last row)

## The coverage-stages.yaml line, the same in all three PRs (added after the "#886" line)

```
  "#888": S6.7  # PARKED: API memory grows under moving ticks (192 to 380 MB in 4 min); cause not yet named
```

Issue 888 is open. scripts/orchestrator/coverage.py fails when an open issue has no row in coverage-stages.yaml, and main has no row for 888 yet.

## Main today
docs/process/friction-log.md on main has 97 lines; the last row is dated 2026-12-04.
