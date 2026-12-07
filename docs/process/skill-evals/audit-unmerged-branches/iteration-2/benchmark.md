# Skill Benchmark: audit-unmerged-branches

**Model**: <model-name>
**Date**: 2026-12-06T22:19:37Z
**Evals**: cleanup-record-what-is-really-on-main, missed-branches-after-hand-list, parked-branches-resume-and-verdict (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 79% ± 26% | 42% ± 16% | +0.37 |
| Time | 146.9s ± 10.4s | 103.9s ± 10.2s | +43.1s |
| Tokens | 49354 ± 4142 | 44286 ± 1859 | +5068 |
## Haiku pass (note)

Run by Haiku (claude-haiku-5-5), one run per case on a smaller model, not the Sonnet benchmark above. Counts from `haiku-pass/*/with_skill/grading.json` expectations; see `haiku-pass/haiku-pass-summary.json`.

| Case | Passed | Pass rate |
|------|--------|-----------|
| cleanup-record-what-is-really-on-main | 3 of 7 | 0.4286 |
| missed-branches-after-hand-list | 2 of 8 | 0.2500 |
| parked-branches-resume-and-verdict | 6 of 7 | 0.8571 |

Mean pass rate: **0.5119**

Failed statements, with the grader reason:

- cleanup-record-what-is-really-on-main: "15 of the rows labelled CONTAINED rest on a tag" (not stated as such); "16 ARCHIVE rows ... exist only as archive tags" (not stated); three-branch tag mapping (73 commits for mkt-hours missing); D: bundle path not identified as the owner's machine.
- missed-branches-after-hand-list: "7 of the 9 branches already on main" (not stated); unique-patch counts not presented as missing work (shared patches not explained); modular-doors/leg-door inference not labelled; test/r2-named-green-1128 content not named; three-part basis missing (commit counts stated as of 6 Dec, not 3 Dec); chore/process-tooling-1127 not stated as holding nothing missing.
- parked-branches-resume-and-verdict: shared-missing-piece explanation incomplete (unresolved_from_positions not mentioned).

One run per case on a smaller model (Haiku), so these figures are a single sample each and do not replace the Sonnet benchmark.
