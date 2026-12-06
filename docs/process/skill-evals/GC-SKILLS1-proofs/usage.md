# GC-SKILLS1 usage: running totals (contract section 5 caps)

Updated in each row's commit. Counted across sessions from this file.

| Counter | Used | Cap |
|---|---|---|
| Helper runs (every helper started: builders, runs, graders, verifiers) | about 385 (265 above plus 120 in the last row; the main session counted 381 transcripts on disk at 05:12 IST and about 4 more were running or to come) | 500 |
| Trigger-test calls (each `claude -p` request run by `run_eval` or `run_loop`) | 254 (unchanged; the 2 load-when-named calls on m and p are counted apart) | 800 |

## Log (one line per row closed)

| Row | Helper runs added | Trigger calls added | Session |
|---|---|---|---|
| s01 | 1 (verifier) | 0 | 1 |
| s02, s03 (started) | 3 (s02 builder; s03 builder twice: the first stopped at once, its worktree was on main and a hook refused the reset the brief named) | 0 | 1 |
| s03 | 1 (verifier) | 0 | 1 |
| s04 | 7 (case builder, 2 runs, 2 graders, benchmark and page, verifier) | 0 | 1 |
| s02 (so far) | 3 (builder round 2, verifier rounds 1 and 2) | 0 | 1 |
| s05 (so far) | 1 (builder) | 2 | 1 |
| s05 | 1 (verifier) | 0 | 1 |
| c1 (started) | 1 (case builder) | 0 | 1 |
| c1 | 5 more (builder round 2, verifier rounds 1 and 2, verifier re-check, Haiku wording fix) | 0 | 1 |
| c2, c3 (so far) | 9 (6 runs, 3 graders) | 0 | 1 |
| c2, c3 | 2 more (benchmark and page helper, verifier) | 0 | 1 |
| c4 (started) | 1 (revision builder) | 0 | 1 |
| c4 | 28 more (second revision, 12 runs, 6 graders, 2 benchmark helpers, verifier; 6 of the runs are iteration 3) | 0 | 1 |
| c5 (so far) | 5 (3 Haiku runs, grader, evidence copy) | 0 | 1 |
| s51 | 2 (builder, verifier; each resumed twice) | 0 | 1 |
| c6, c7 (started) | 2 (third-opinion grader, trigger-test builder) | 0 | 1 |
| c5, c6 | 1 more (verifier, resumed once) | 0 | 1 |
| c7 (so far) | 0 more | 124 (3 rounds x 20 requests x 2 runs = 120, 2 description-improvement calls, about 2 in a stopped false start) | 1 |
| c7, c8 | 1 more (verifier; the c7 builder was resumed twice) | 126 more (4 diagnostic, 122 in the valid second round) | 1 |
| c9 | 2 (packet builder, verifier; each resumed once) | 0 | 1 |
| l1 (started) | 1 (case builder) | 0 | 1 |
| l1 | 2 more (verifier resumed once, Haiku corrections) | 0 | 1 |
| l2, l3 (so far) | 10 (6 runs, 3 graders, benchmark helper) | 0 | 1 |
| l2, l3 | 2 more (verifier resumed once, third-opinion grader) | 0 | 1 |
| l4 (started) | 1 (revision builder) | 0 | 1 |
| l4 | 13 more (6 runs, statement checker, 3 graders, benchmark helper, checker, Haiku one-phrase fix) | 0 | 1 |
| l5, d1 (so far) | 7 (3 Haiku runs, grader, Haiku record helper, d1 case builder, d1 checker) | 2 (two load tests of the manual-only skill; the first ran on Opus by mistake, see Q10) | 1 |
| l8, l9, d1 (so far) | 5 more (l5-l6-l8 checker, packet builder, packet checker resumed once, packet correction helper, d1 correction builder; d1 checker resumed once) | 0 | 1 |
| d1, d2 (started) | 7 (d1 small-touch helper, 6 first-round runs; d1 checker resumed twice) | 0 | 1 |
| d2, d3 | 5 more (3 graders, benchmark helper, checker) | 0 | 1 |
| d4, d5 (so far), u1 (started) | 18 (reviser, revision checker, 6 runs, 3 graders, benchmark helper, checker, 3 Haiku runs, Haiku grader, u1 builder) | 0 | 1 |
| d4, d5, d6, d8, u1 | 4 more (d4 checker, Haiku record helper, d5-d6-d8 checker, u1 checker) | 0 | 1 |
| d9, u1 (round 2), m1, h1 (started) | 6 (packet builder, packet checker resumed once, packet correction helper, u1 correction builder, m1 builder, h1 builder) | 0 | 1 |
| u1, u2 (started) | 7 (u1 statement helper, 6 first-round runs; u1 checker resumed twice) | 0 | 1 |
| u2, u3 (so far), u4 (started), m1, h1 (round 2) | 12 (3 graders, benchmark helper, u3 checker, third-opinion grader, u4 reviser, m1 checker resumed once, m1 correction builder, h1 checker resumed once, h1 correction builder; plus 2 checker starts for m1 and h1) | 0 | 1 |
| u3 (regrade), m2 (started) | 7 (regrade helper, 6 first-round runs of m) | 0 | 1 |
| m2, m3, h2, h3 (so far) | 16 (3 m graders, m benchmark helper, m checker, 6 h runs, 3 h graders, h benchmark helper, h checker) | 0 | 1 |
| u4, m4, h3, h4 (so far) | 26 (m4 reviser, 6 u second-round runs, u4 revision checker, h third-opinion grader, h4 reviser, 6 m second-round runs, m4 revision checker, 2 h regrade helpers, m statement helper, 3 u graders, 3 m graders) | 0 | 1 |
| u4 to u9, m4 to m8, h4, h5, q1, p1 (so far) | 42 more (6 h second-round runs, h4 revision checker, u and m benchmark helpers, h statement helper, u4 and m4 checkers, 6 Haiku runs for u and m, 3 h graders, h benchmark helper, q1 builder, p1 builder, 2 Haiku graders, h4 checker, 3 h Haiku runs, 2 Haiku record helpers, third-opinion grader, regrade helper, h4 second checker, 2 stage checkers, h Haiku grader, drafts-check builder, u9 packet builder, h Haiku record helper, m8 second checker) | 1 (load test of the manual-only draft 5, on Sonnet) | 1 |
| h5 to h9, q1 to q9, p1 to p9, s40, s50, s61 (to the end) | about 120 (brings the total of helper runs to about 385) | 0 (stays 254 of 800), plus 2 load-when-named calls (m, p) counted apart | 1 |
