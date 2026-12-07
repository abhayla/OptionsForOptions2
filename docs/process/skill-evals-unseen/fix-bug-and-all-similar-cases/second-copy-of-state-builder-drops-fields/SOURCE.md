# SOURCE (not given to the run)

Real event: GC-MU step 4 round 1, 2026-11-01. The background role copied adjustment_check.state_of into background.py `light_state`, dropping five fields. Found by the orchestrator reading the private-name guard failure.

Records:
- knowledge/findings/second-state-builder-drops-fields.json (first_seen 2026-11-01; added in commit acf66307e, 2026-11-01 11:29 IST).
- Build commits on build/gcmu-bg: 90bbcead (06:22, round 1 not closed, light_state present, guard red with 5 uses), fix acc92bb93 (06:35, light_state deleted), 98b54260a (06:44).
- Guard output reproduced by running tests/test_no_order_placement.py at 90bbcead (5 lines, as in files/guard-output.md).

Frozen commit: 90bbceadd (the commit that holds the bug and is the last before the fix at 06:35). Time of task 06:25 sits between it (06:22) and the fix (06:35).

Frozen copy: the run's checkout is built as a history-cut copy, not a clone or worktree. Run `git archive 90bbceadd | tar -x -C <empty-dir>`, then `git init` and one new commit in that directory, so no later commit, branch, tag or finding is reachable through git history. Then run place-files.sh in that directory.

Later records the run must not reach (absent at 90bbcead; checked with `git grep` for light_state/second-state in docs, spec, knowledge, views at that commit: only the background docstring and the brief mention light sums): acc92bb93 and later commits; knowledge/findings/second-state-builder-drops-fields.json; any GC-MU close handover (acf66307e); tests_app test_core_background_state_equals_the_screens_state_field_by_field.

Limits stated openly: the background docstring and brief at the frozen commit describe the light state as intended design; REQ-165 and REQ-166 AC-2 are in tension about cost, so grader 07 accepts either route.
