# GC-SKILLS1 ledger

Contract: `docs/process/goal-contract-GC-SKILLS1-2026-12-07.md` (full "done when" lines in its section 3). Plan:
`docs/process/skills-plan-2026-12-06.md`. Checked by `python scripts/process/goal_ledger_check.py` (task s02). The
list holds exactly 37 ids, each once. The final report is not a row.

Status words: `TODO`, `IN PROGRESS`, `DONE`, `DECLINED` (c6, l6, d6 only), `N/A` (s40 and c7, l7, d7 only),
`BLOCKED-OWNER` (s60 only), `PARKED` (with `#<issue>`, never on s01 to s05, c1 to c9, s60, s61). A row is `DONE` only
with a proof (a backticked command, then `->` and its result line, found in
`docs/process/skill-evals/GC-SKILLS1-proofs/<id>.txt`), a tracked evidence file under `docs/process/skill-evals/`, and
a `Verified by` helper that is not the `Built by` helper, with `<id>-verify.md` beside the proof. `DECLINED` and the
verdict rows are checked against the final `benchmark.json`.
Update a row in the same turn its state changes.

| Id | Task | Status | Built by | Proof (command -> result line) | Evidence file | Verified by |
|---|---|---|---|---|---|---|
| s01 | Start: branch from main or the plan branch, confirm rule I4 | TODO |  |  |  |  |
| s02 | Ledger checker with tests | TODO |  |  |  |  |
| s03 | Check for skills (--check-skills, --require-evals, --drafts) | TODO |  |  |  |  |
| s04 | Core proof: one real case with and without the skill, graded, benchmarked, results page | TODO |  |  |  |  |
| s05 | Trigger test proven safe from a scratch copy | TODO |  |  |  |  |
| c1 | ci-red-triage: Test cases from real dated cases | TODO |  |  |  |  |
| c2 | ci-red-triage: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| c3 | ci-red-triage: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| c4 | ci-red-triage: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| c5 | ci-red-triage: Haiku pass | TODO |  |  |  |  |
| c6 | ci-red-triage: Verdict against the bar | TODO |  |  |  |  |
| c7 | ci-red-triage: Trigger test | TODO |  |  |  |  |
| c8 | ci-red-triage: Independent verification | TODO |  |  |  |  |
| c9 | ci-red-triage: Owner packet | TODO |  |  |  |  |
| l1 | live-test-day: Test cases from real dated cases | TODO |  |  |  |  |
| l2 | live-test-day: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| l3 | live-test-day: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| l4 | live-test-day: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| l5 | live-test-day: Haiku pass | TODO |  |  |  |  |
| l6 | live-test-day: Verdict against the bar | TODO |  |  |  |  |
| l7 | live-test-day: Trigger test | TODO |  |  |  |  |
| l8 | live-test-day: Independent verification | TODO |  |  |  |  |
| l9 | live-test-day: Owner packet | TODO |  |  |  |  |
| d1 | defect-class-fix: Test cases from real dated cases | TODO |  |  |  |  |
| d2 | defect-class-fix: Iteration 1 runs, with and without the skill | TODO |  |  |  |  |
| d3 | defect-class-fix: Grade, benchmark, analyst pass, results page | TODO |  |  |  |  |
| d4 | defect-class-fix: Revise and full re-run (iteration 2) | TODO |  |  |  |  |
| d5 | defect-class-fix: Haiku pass | TODO |  |  |  |  |
| d6 | defect-class-fix: Verdict against the bar | TODO |  |  |  |  |
| d7 | defect-class-fix: Trigger test | TODO |  |  |  |  |
| d8 | defect-class-fix: Independent verification | TODO |  |  |  |  |
| d9 | defect-class-fix: Owner packet | TODO |  |  |  |  |
| s40 | Always-loaded text: the cuts named in D2 | TODO |  |  |  |  |
| s50 | File the five top hook-or-script fixes as issues | TODO |  |  |  |  |
| s51 | List kit-owned fixes for the owner | TODO |  |  |  |  |
| s60 | Pre-push check, push, pull request, online checks, merge if D3 allows | TODO |  |  |  |  |
| s61 | Handover, friction log, reviewed-patterns list | TODO |  |  |  |  |
