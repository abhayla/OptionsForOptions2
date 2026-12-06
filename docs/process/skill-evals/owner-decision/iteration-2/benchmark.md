# Skill Benchmark: owner-decision

**Model**: <model-name>
**Date**: 2026-12-06T23:19:08Z
**Evals**: away-paper-order-word-completed-vs-acted-on, away-profit-left-before-or-after-charges, away-roll-basis-entry-distance-vs-delta, routine-mockup-approval-no-spec-row, routine-one-combined-order-adjustment-basket (1 run each per configuration)

## Summary

| Metric | With Skill | Old Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 54% ± 20% | 42% ± 16% | +0.13 |
| Time | 67.4s ± 11.3s | 65.2s ± 14.3s | +2.2s |
| Tokens | 40487 ± 4699 | 40868 ± 3478 | -380 |

## Haiku pass (note)

Model: Haiku (claude-haiku-5-5). One run per case on a smaller model, so these numbers are not comparable with the Sonnet pass above. Grading files are in `docs/process/skill-evals/owner-decision/haiku-pass/`, summary in `haiku-pass-summary.json`.

| Case | Passed | Mean share |
|------|--------|-----------|
| away-paper-order-word-completed-vs-acted-on | 3 of 7 | 0.4286 |
| away-profit-left-before-or-after-charges | 6 of 6 | 1.0 |
| away-roll-basis-entry-distance-vs-delta | 6 of 7 | 0.8571 |
| routine-mockup-approval-no-spec-row | 3 of 5 | 0.6 |
| routine-one-combined-order-adjustment-basket | 1 of 7 | 0.1429 |

Mean pass rate: 0.6057

Failed statements (grader reason, a few words):
- paper-order: names the real case but never says a paper order has no Zerodha fill (only "nothing reached Zerodha").
- paper-order: PC tester's W-10 instruction not stated (only "W-10 continues").
- paper-order: recommendation does not give the no-Zerodha-fill reason or which answer makes a code defect.
- paper-order: clash not framed as two owner texts; ADR-330 (53) point correctly noted as absent.
- roll-basis: no real case beyond the REQ-046 example in the input (no strategy 82).
- mockup-approval: approval extended to already-built screen code; step 0b done not stated.
- mockup-approval: approval scope on the answer not stated.
- combined-basket: no units or lot size 65; freeze limit not in decision; mechanism for same-side double trade not given; review screen not covered; no real new ADR id (ADR-081 (N)); lane line lacks decision title and "cites, never edits".

One run per case on a smaller model.