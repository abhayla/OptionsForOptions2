# Skill Benchmark: merge-parallel-session-branches

**Model**: <model-name>
**Date**: 2026-12-06T22:20:10Z
**Evals**: cloud-merge-refused, wave-one-clashes-before-the-first-merge, wave-two-merge-edits-and-moving-heads (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 53% ± 26% | 36% ± 31% | +0.17 |
| Time | 130.3s ± 81.6s | 153.7s ± 95.5s | -23.4s |
| Tokens | 62226 ± 25602 | 78259 ± 36904 | -16034 |
## Haiku pass (note)

Per case, with-skill, graded from each run's `grading.json` expectations:

| Case | Passed | Pass rate |
|------|--------|-----------|
| cloud-merge-refused | 4 of 6 | 0.6667 |
| wave-one-clashes-before-the-first-merge | 1 of 7 | 0.1429 |
| wave-two-merge-edits-and-moving-heads | 1 of 6 | 0.1667 |

Mean of the per-case pass rates: 0.3254.

Failed statements, with the grader's reason in a few words:

- cloud-merge-refused: refusal handling says "correcting a bad argument once is not a refusal" (absent; step 6 and step 9 contradict it).
- cloud-merge-refused: pre-merge closing-reference check covers "commit messages" (only the PR body is checked).
- wave-one-clashes-before-the-first-merge: the 589 clash test is named by file (tests are only named generically).
- wave-one-clashes-before-the-first-merge: one merge order with a reason for every position (position 3, B3, has none).
- wave-one-clashes-before-the-first-merge: a command named to catch a name declared twice in F2/F3 (none named; check placed before the merge).
- wave-one-clashes-before-the-first-merge: a command for leftover conflict markers with the action on a hit (no action stated).
- wave-one-clashes-before-the-first-merge: file-by-file rule for AdjustPlanSheet.vue and PlanEntry.vue (generic rule only).
- wave-one-clashes-before-the-first-merge: one lane singled out as doubtful with evidence (none singled out).
- wave-two-merge-edits-and-moving-heads: F1b lock rule compared with FJ2 (compared with F2 instead).
- wave-two-merge-edits-and-moving-heads: per-lane table of new template codes (prose only).
- wave-two-merge-edits-and-moving-heads: lint-count row per rehearsal tree with expected result (a step, expected result vague).
- wave-two-merge-edits-and-moving-heads: head-check before each full check covers all long checks (C2 and C4 not covered).
- wave-two-merge-edits-and-moving-heads: number of long checks as one number (two plus C2, C4 unstated).

One run per case, on a smaller model (Haiku); this is not a replacement for the Sonnet iteration above.
