# Skill Benchmark: diagnose-failed-github-checks

**Model**: <model-name>
**Date**: 2026-12-06T19:57:12Z
**Evals**: api-job-one-failing-test, domain-job-missing-module, frontend-job-playwright-with-noise (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 100% ± 0% | 47% ± 12% | +0.53 |
| Time | 60.4s ± 5.6s | 45.3s ± 5.1s | +15.1s |
| Tokens | 54725 ± 10443 | 42728 ± 6795 | +11997 |

## Note: Haiku pass (step c5, 7 Dec 2026)

One with-skill run of every case on the small model (Haiku), graded against the same statements: api-job-one-failing-test 6/6, domain-job-missing-module 7/7, frontend-job-playwright-with-noise 6/6; mean pass rate 1.0. Evidence: `docs/process/skill-evals/diagnose-failed-github-checks/haiku-pass/`. Caveat: in the domain run a broad search printed lines of that case's answer key by accident; the run disclosed it and the grader found no clear sign of use, but influence cannot be ruled out.
