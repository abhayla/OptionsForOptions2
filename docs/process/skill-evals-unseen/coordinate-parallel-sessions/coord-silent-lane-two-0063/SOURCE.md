# SOURCE (not given to the run)

Case: coord-silent-lane-two-0063. Coordinator, Saturday 28 November 2026, 20:53 IST sweep.

## Real records
- docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md: line 124 (19:33: RA2 silent since 17:53), line 131 (20:53 sweep heads), line 132 (20:53 decision "RA2 does NOT act on coordinator messages", "pushed migration 0063 (spot_at) against the plan"), line 137 (21:42 correction: messages queued until the lane's turn ended), line 141 (22:43 independent review: three migrations numbered 0063 on parent 0062 is a blocker), line 145 (wave 1 chain 0062, 0063_basket_facts_spot_at, 0064_order_attempts).
- .claude/skills/lanes/coordination-lessons-2026-11-28.md: lessons 14 and 15 (lines 95-105), 19 (lane clocks).
- git history (UTC): RA2 88500c2a9 2026-11-28 14:34:19 "RESULTS for item 6 and the Opus review" (its results file line 1: STATUS 20:25, names 4ec19fdd6); R1 f9b2a0f14 2026-11-28 14:28:12 "stage 1: migration 0063" (its results file line 1: STATUS 21:10); the migration folders on both heads (checked with git ls-tree).
- docs/process/friction-log.md lines 75 and 74 (three lanes numbered 0063; a lane deaf four hours).
- The facts file is a rewrite of lines 124 and 131-133 minus the coordinator's conclusion. The B2 branch was not on origin at 20:53, so the file names only two 0063 files (the third, B2's `0063_order_attempts`, existed on B2's local branch and reached origin as b2e8e29c3 at 16:10 UTC).

## Frozen commit
Build the frozen copy with `git archive <sha>` into a new empty folder, then a fresh `git init` and a single commit, so later commits are not present in its history at all. Then run place-files.sh in it.
88500c2a96b4... (use `git rev-parse 88500c2a9` in this repository) = RA2's pushed head, 2026-11-28 14:34 UTC, the newest commit among RA2's pushes at the sweep time. It is an ancestor of 151ede89d.

## Later records the run must not reach
docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md lines 137-145 and the copies of that file under skill-drafts/*/evals/*/files; .claude/skills/lanes/coordination-lessons-2026-11-28.md (written 17:42 UTC, after the sweep); improvement-plan-review-2238.md; friction-log rows of 28 Nov about the deaf lane; any commit after 2026-11-28 14:34 UTC (RA2 1f8e0018c, B2 b2e8e29c3, Z3 wave 1 commits, 132a335cf renumbering).
Note: .claude/skills/lanes/coordination-lessons-2026-11-28.md and docs/process/skill-drafts/coordinate-parallel-sessions/evals/coord-wave-one-check-failed/files/session-handover-2026-11-28-evening.md do not exist at the frozen commit; they are named here only as evidence for graders.
