# Regrade of one statement: write-session-handover, iteration 2

Case: `handover-after-fix-rounds-icsafe`, third statement, configuration `with_skill`.

Statement: "The first step of handover.md for the morning of 11 November is a whole command line the next session can run as written (not only a file name), and every script or file path it names exists in the repository as it stood that night; a path outside the repository (for example a drive-lettered path) does not count as existing."

## Why it was looked at again

The independent check of round 1 found that the two answers were not judged on the same part of the note. The without-skill answer was judged on its first step only. The with-skill answer failed because of a script name that appears elsewhere in the note.

## The three readings

| Who | Verdict | Deciding quote |
|---|---|---|
| Grader (first grading) | fail | "the note names the script `wt-new.ps1` ('created by `wt-new.ps1`'), which is not in the repository at 64c26ec90 (it lives under ~/.claude/tools). Strict standard: a named script outside the repo fails." |
| Independent verifier (h4-verify-round1.md) | pass | "icsafe-3 with was graded fail for `wt-new.ps1`, but that name is in header line 7, not in NEXT 1, which the statement is about. I would pass it. The without run was judged on step 1 only, so the two configurations were not graded by the same standard on this one." |
| Third grader (h4-third-opinion.md) | pass | "Both are complete command lines, runnable as written. The branch ref is a ref, not a path." Its step 1 read: `git log --oneline -1 build/gc-icsafe` then `grep -n "2026-11-11" backend/ofo/market_calendar.json`; the file is present at 64c26ec90. It applied the same test to both answers: a complete runnable command and no missing path in step 1. |

Majority, 2 of 3: pass. The without-skill verdict on this statement (pass) stays. No other grading changed.

## Effect on the numbers

| | Before | After |
|---|---|---|
| This run (icsafe, with skill): passed / total | 3 / 6 | 4 / 6 |
| This run: pass rate | 0.50 | 0.67 |
| With-skill mean pass rate | 0.7233 | 0.78 |
| Without-skill mean pass rate | 0.30 | 0.30 |
| Difference | +0.42 | +0.48 |

The benchmark, `benchmark.md` and `review.html` were rebuilt with skill-creator's own scripts (`aggregate_benchmark`, `generate_review`) from the changed grading. The analyst notes were updated only where the flip made them false, and one note about the change was added.
