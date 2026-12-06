# GC-SKILLS1 usage: running totals (contract section 5 caps)

Updated in each row's commit. Counted across sessions from this file.

| Counter | Used | Cap |
|---|---|---|
| Helper runs (every helper started: builders, runs, graders, verifiers) | 16 | 500 |
| Trigger-test calls (each `claude -p` request run by `run_eval` or `run_loop`) | 2 | 800 |

## Log (one line per row closed)

| Row | Helper runs added | Trigger calls added | Session |
|---|---|---|---|
| s01 | 1 (verifier) | 0 | 1 |
| s02, s03 (started) | 3 (s02 builder; s03 builder twice: the first stopped at once, its worktree was on main and a hook refused the reset the brief named) | 0 | 1 |
| s03 | 1 (verifier) | 0 | 1 |
| s04 | 7 (case builder, 2 runs, 2 graders, benchmark and page, verifier) | 0 | 1 |
| s02 (so far) | 3 (builder round 2, verifier rounds 1 and 2) | 0 | 1 |
| s05 (so far) | 1 (builder) | 2 | 1 |
