# Skill Benchmark: run-live-market-test-day

**Model**: <model-name>
**Date**: 2026-12-06T20:44:58Z
**Evals**: live-day-watch-and-report-plan, pc-round-after-75-checks, register-classing-86-rows (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 89% ± 19% | 62% ± 26% | +0.27 |
| Time | 78.1s ± 42.5s | 80.9s ± 31.0s | -2.8s |
| Tokens | 52435 ± 17911 | 49662 ± 14327 | +2773 |

## Haiku pass (note)

Per case, passed of total: live-day-watch-and-report-plan 5 of 7 (0.7143); pc-round-after-75-checks 2 of 6 (0.3333); register-classing-86-rows 6 of 6 (1.0). Mean 0.6825.

Failed statements (grader reason in a few words):

- live-day-watch-and-report-plan: no backstop that does not rely on the background timer (only a last_run check and a 5-minute read); the state note is not said to be kept outside the coordinator session.
- pc-round-after-75-checks: no per-row CLOUD or PC ONLY class for the 15 rows; the 10-row fault check names no rows and no before-start gate; PC round not stated as smaller than 75 checks; no one-tester rule for W-02, W-03, W-13 and no API-log time.

One run per case on a smaller model (Haiku), so this is a single sample, not a comparison with the Sonnet iteration.
