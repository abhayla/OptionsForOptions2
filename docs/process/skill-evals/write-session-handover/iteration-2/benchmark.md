# Skill Benchmark: write-session-handover

**Model**: <model-name>
**Date**: 2026-12-06T22:34:08Z
**Evals**: handover-after-fix-rounds-icsafe, handover-after-standing-rule-change, handover-with-ten-loose-follow-ups (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 78% ± 19% | 30% ± 12% | +0.48 |
| Time | 173.8s ± 18.4s | 78.5s ± 23.0s | +95.3s |
| Tokens | 75849 ± 25321 | 66219 ± 6398 | +9629 |

## Haiku pass (note)

Model: claude-haiku-5-5 (read from each run's transcript; see `haiku-pass/RUN-RECORD.md`). Source: `haiku-pass/haiku-pass-summary.json`.

| Case | Passed / total |
|------|----------------|
| handover-after-fix-rounds-icsafe | 0 / 6 |
| handover-after-standing-rule-change | 3 / 6 |
| handover-with-ten-loose-follow-ups | 2 / 5 |

Mean pass rate: 0.3000

Failed statements (grader reason in a few words):

- icsafe (all 6 failed): no `handover.md` was written; the run's file writes were refused by a machine guard (prod-gate). Not a draft failure alone.
- standing-rule: names the owner's review page without the artifact address or "private to the owner"; first step is a command that names a scratch path outside the repo; the `improve` skill is not named as the pass for the friction-log rows.
- ten-follow-ups: calls the front-end run "recorded, not green" but does not say the cause was undiagnosed; the four later commits are not stated as unreviewed; the first step is "Owner first: answer the D-59 question" with no runnable command.

One run per case on a smaller model (Haiku), so these rates are not comparable to the with-skill runs above.