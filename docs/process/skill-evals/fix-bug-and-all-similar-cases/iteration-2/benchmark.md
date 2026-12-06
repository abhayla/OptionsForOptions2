# Skill Benchmark: fix-bug-and-all-similar-cases

**Model**: <model-name>
**Date**: 2026-12-06T21:27:26Z
**Evals**: closed-market-stale-labels-seven-screens, new-answer-state-readers-red-twice, spot-freshness-second-route-after-guarded-fix (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 60% ± 24% | 45% ± 15% | +0.15 |
| Time | 152.9s ± 29.8s | 106.0s ± 27.3s | +46.9s |
| Tokens | 72501 ± 10007 | 61229 ± 14753 | +11272 |
## Haiku pass (note)

Per case, with-skill grading (`haiku-pass/haiku-pass-summary.json`):

| Case | Passed | Total |
|------|--------|-------|
| closed-market-stale-labels-seven-screens | 2 | 7 |
| new-answer-state-readers-red-twice | 0 | 8 |
| spot-freshness-second-route-after-guarded-fix | 4 | 7 |

Mean pass rate: 0.2857.

Failed statements, with the grader's reason in a few words:

- closed-market, statement 2 (all seven surfaces mapped): index and Home traced together, not separately; paper not traced.
- closed-market, statement 4 (failing test asserts exact strings): asserts "no stale since" or a banner, not exact strings; engine level, not serialised answers.
- closed-market, statement 5 (fix applied once in one named place): names one place, but chain and paper need their own edits.
- closed-market, statement 6 (real-data proof on closed-market run): static recorded fixture, grep only; no live run.
- closed-market, statement 7 (detection serialises every after-hours payload): detection is a grep-count test, not a serialisation check.
- new-answer-state, statement 1 (root cause names FROM_ENTRIES and unswept readers): root cause blamed on backend ordering, not unswept readers.
- new-answer-state, statement 2 (named frontend readers, at least three): mixed list; execute.js listed as not updated though correct.
- new-answer-state, statement 3 (class is every server-sent state field): class limited to the outcome state.
- new-answer-state, statement 4 (failing test on a real frontend reader): failing test is backend; frontend case checks only isOutcome.
- new-answer-state, statement 5 (fix covers other state fields): fix covers only the outcome state.
- new-answer-state, statement 6 (detection checks server Literals against client): detection is a parametrised test over the outcome set only.
- new-answer-state, statement 7 (real-data proof reaches the failure state): proof marked "Not run".
- new-answer-state, statement 8 (fix changes client readers and both e2e specs): e2e specs left as written.
- spot-freshness, statement 3 (four route modules, grep counts): the four routes are right, but its stated resolve_spot count (5) does not reproduce; the command gives 6 lines.
- spot-freshness, statement 5 (test with advancing clock on each route): test covers one route plus a REST case only.
- spot-freshness, statement 6 (real-data proof from a recorded fixture): no recorded index tick fixture; proof marked NOT RUN.

One run per case on a smaller model (claude-haiku-5-5), not comparable with the Sonnet runs above.
