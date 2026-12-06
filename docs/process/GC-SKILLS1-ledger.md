# GC-SKILLS1 ledger

Contract: `docs/process/goal-contract-GC-SKILLS1-2026-12-07.md` (full "done when" lines in its section 3). Plan:
`docs/process/skills-plan-2026-12-06.md`. Checked by `python scripts/process/goal_ledger_check.py` (task s02).

Status words: `TODO`, `IN PROGRESS`, `DONE`, `DECLINED`, `PARKED`, `BLOCKED-OWNER`, `N/A`. A row is `DONE` only with a
proof (a backticked command, then `->` and its result line), an evidence file that exists in the repository, and a
`Verified by` entry from a helper that did not build it. `DECLINED` gives both pass rates. `PARKED` names its issue.
`N/A` and `BLOCKED-OWNER` give a reason. Update a row in the same turn its state changes.

| Id | Task | Status | Proof (command -> result line) | Evidence file | Verified by |
|---|---|---|---|---|---|
| s01 | Start: branch from main, confirm rule I4 is on main | TODO |  |  |  |
| s02 | Ledger checker with tests | TODO |  |  |  |
| s03 | Check for live skills (--check-skills) | TODO |  |  |  |
| s04 | Core proof: one real case with and without the skill, graded, benchmarked, results page | TODO |  |  |  |
| s05 | Trigger test proven safe from a scratch copy | TODO |  |  |  |
| c1 | ci-red-triage: Test cases from real dated cases | TODO |  |  |  |
| c2 | ci-red-triage: Iteration 1 runs, with and without the skill | TODO |  |  |  |
| c3 | ci-red-triage: Grade, benchmark, results page published | TODO |  |  |  |
| c4 | ci-red-triage: Revise and full re-run (iteration 2) | TODO |  |  |  |
| c5 | ci-red-triage: Haiku pass | TODO |  |  |  |
| c6 | ci-red-triage: Verdict against the bar | TODO |  |  |  |
| c7 | ci-red-triage: Trigger test | TODO |  |  |  |
| c8 | ci-red-triage: Independent verification | TODO |  |  |  |
| c9 | ci-red-triage: Go live or hand to the owner | TODO |  |  |  |
| l1 | live-test-day: Test cases from real dated cases | TODO |  |  |  |
| l2 | live-test-day: Iteration 1 runs, with and without the skill | TODO |  |  |  |
| l3 | live-test-day: Grade, benchmark, results page published | TODO |  |  |  |
| l4 | live-test-day: Revise and full re-run (iteration 2) | TODO |  |  |  |
| l5 | live-test-day: Haiku pass | TODO |  |  |  |
| l6 | live-test-day: Verdict against the bar | TODO |  |  |  |
| l7 | live-test-day: Trigger test | TODO |  |  |  |
| l8 | live-test-day: Independent verification | TODO |  |  |  |
| l9 | live-test-day: Go live or hand to the owner | TODO |  |  |  |
| d1 | defect-class-fix: Test cases from real dated cases | TODO |  |  |  |
| d2 | defect-class-fix: Iteration 1 runs, with and without the skill | TODO |  |  |  |
| d3 | defect-class-fix: Grade, benchmark, results page published | TODO |  |  |  |
| d4 | defect-class-fix: Revise and full re-run (iteration 2) | TODO |  |  |  |
| d5 | defect-class-fix: Haiku pass | TODO |  |  |  |
| d6 | defect-class-fix: Verdict against the bar | TODO |  |  |  |
| d7 | defect-class-fix: Trigger test | TODO |  |  |  |
| d8 | defect-class-fix: Independent verification | TODO |  |  |  |
| d9 | defect-class-fix: Go live or hand to the owner | TODO |  |  |  |
| s40 | Always-loaded text: the cuts named in D2 | TODO |  |  |  |
| s50 | File the five top hook-or-script fixes as issues | TODO |  |  |  |
| s51 | List kit-owned fixes for the owner | TODO |  |  |  |
| s60 | Pre-push check, push, pull request, online checks, merge if D3 allows | TODO |  |  |  |
| s61 | Handover, friction log, reviewed-patterns list | TODO |  |  |  |
| s62 | Final report with the checker's LEDGER COMPLETE line | TODO |  |  |  |
