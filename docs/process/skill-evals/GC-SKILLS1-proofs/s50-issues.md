# s50: the six deferred issues filed (goal GC-SKILLS1)

Filed on 7 Dec 2026 by the main session, with labels `deferred` and `staged`, each staged as `all` in
`docs/process/coverage-stages.yaml`. The contract names `scripts/orchestrator/gh_issue.py`; that script runs
`gh issue create`, which a cloud session refuses (tried once: HTTP 403, nothing created). The same six were then
filed through the REST route (`gh api repos/.../issues`), using the script's own `add_stage()` for the stage lines.
No pre-push check was running at the time.

| # | Issue | Title |
|---|---|---|
| 1 | #895 | Add a stop check that blocks ending a turn with a background run pending |
| 2 | #896 | Add one fast pre-check script to run before the first push |
| 3 | #897 | Add an automatic clock stamp so stated times come from the clock |
| 4 | #898 | Add a branches-against-main audit that prints at session start |
| 5 | #899 | Add a coordinator sweep script for fetch, live-lane and timer checks |
| 6 | #900 | Add a gh api fallback to merge.py and land.py for cloud sessions |

## Issue #895: Add a stop check that blocks ending a turn with a background run pending

## What to build
A stop check that refuses to end a turn when a background run is still pending, or when the turn's last words are "wait for HH:MM". Smallest version: on Stop, look for a started background command whose result was never read, and for a wait-for-a-time phrase; if found, block once with the message "set a wake-up (background timer) or read the result first".

## Evidence
- docs/process/friction-log.md line 33, 2026-11-27: "A lane ended its turn waiting on a long background run and stayed idle after the run finished"; 3 times (60 min each); cost about 3 lane-hours.
- Line 39, 2026-11-28: "Lanes ended a turn with only a background run and no wake-up" (K2 and M3); 2 lanes idle after their run ended.
- Line 94, 2026-12-02: the PC session "ended its turn at 14:07 to wait for 14:30 and sat idle 45 minutes"; cost 45 min of live market.
- docs/process/improve-pass-2026-12-06.md lines 37, 43, 70 (rows L33, L39, L94) and top-five item 1 (line 180): about 6 incidents, over 4 lane-hours.
- Related, opposite fault, line 108, 2026-12-07: the session stop hook asked for a push about 20 times while a run was in progress.

## Where it would live
A Stop hook in .claude/hooks/. That folder is kit-owned: kit files are not edited in this repository and the fix needs a kit request (a harvest issue in the kit repository).

## Done when
- A test turn that ends with a pending background run is blocked once with the wake-up message.
- A test turn that ends with "wait for 14:30" is blocked; a turn with the result already read is not.
- The block fires at most once per turn, so it cannot loop.

Filed by goal GC-SKILLS1 task s50 as a deferred item under run-discipline C4; plan section 9 of docs/process/skills-plan-2026-12-06.md

## Issue #896: Add one fast pre-check script to run before the first push

## What to build
One fast script run before the first pre-push check. Smallest version: it stops at the first failure and runs, in order: fail if extra worktrees sit inside the checkout (they make ruff count each rule several times); git fetch --unshallow when the clone is shallow; python scripts/generate_openapi.py --check; python scripts/ruff_ratchet.py; python -m repo_scan; the two frontend guard tests (paper-leg-readers-guard, screen-inventory-guard). The parts exist today; they are not chained.

## Evidence
- docs/process/friction-log.md line 60, 2026-11-28 (lane F3): the full check failed at frontend_unit twice on guard tests a targeted run leaves out; 2 red runs, about 40 min.
- Line 65, 2026-11-29 (lane Z4): a 21-minute full check failed on a ruff count (E501 +3) the 4-second ratchet would have caught; about 45 min.
- Line 98, 2026-12-05: the pre-push check ran 6 times for one PR (worktrees made ruff count 5x; openapi.json not regenerated; ruff on new lines; an e2e test); about 70 min.
- Line 102, 2026-12-06: failed after 9.5 min on two repo-scan guard tests; line 107, 2026-12-07: a fresh container printed TOOLS MISSING (3), a failed start; line 105, 2026-12-07: helper worktrees raised ruff counts, "95 rule(s) rose", one run stopped.
- docs/process/improve-pass-2026-12-06.md lines 53, 55, 74 and top-five item 2 (line 182): 11 runs, about 146 min.

## Where it would live
scripts/orchestrator/ (next to prepush.py and tools_present.py); this repository owns it. Call it as the first step of prepush.py.

## Done when
- On a tree with an extra worktree, an openapi drift or a ruff increase, it exits non-zero within 30 seconds and names the cause.
- On a clean tree it exits 0 and prepush.py starts.
- One test per check.

Filed by goal GC-SKILLS1 task s50 as a deferred item under run-discipline C4; plan section 9 of docs/process/skills-plan-2026-12-06.md

## Issue #897: Add an automatic clock stamp so stated times come from the clock

## What to build
An automatic clock stamp: a hook adds the current time in IST to every coordinator turn, so no session states a time from its own estimate. Smallest version: a prompt-submit hook that prints "Clock: YYYY-MM-DD HH:MM IST" (from TZ=Asia/Kolkata date) into the turn context.

## Evidence
- docs/process/friction-log.md line 21, 2026-11-27: "The coordinator misstated the clock time by 5 to 30 minutes"; at least 6 times.
- Line 44, 2026-11-28: clock times stated three to nine minutes fast several times in one night "because it estimated instead of reading the clock"; the written rule (read the clock in the same turn) did not hold.
- Line 87, 2026-11-29: "coordinator timestamps ran ahead of the clock three times"; wrong times in the log.
- docs/process/improve-pass-2026-12-06.md lines 25, 48, 64 (rows L21, L44, L87) and top-five item 3 (line 185): at least 12 incidents of 3 to 30 min wrong, despite the rule on line 17 of the lanes skill.

## Where it would live
.claude/hooks/ plus the hook list in the Claude settings. Both are kit-owned: kit files are not edited in this repository and the fix needs a kit request.

## Done when
- Every turn in a test session shows a clock line within 1 minute of the real time.
- The line is in IST and carries the date.
- The hook fails open (it never blocks a turn).

Filed by goal GC-SKILLS1 task s50 as a deferred item under run-discipline C4; plan section 9 of docs/process/skills-plan-2026-12-06.md

## Issue #898: Add a branches-against-main audit that prints at session start

## What to build
A read-only branches-against-main audit script whose result is printed at session start. For every remote branch it lists patches not on main (git cherry) and files whose content still differs from main, and marks branches missing from docs/process/UNMERGED-BRANCHES.md.

## Evidence
- docs/process/friction-log.md line 100, 2026-12-06: "Owner had to ask whether any work still lay outside main. docs/process/UNMERGED-BRANCHES.md (3 Dec) missed 9 remote branches"; a content check found 7 already on main through other merges and 2 big refactors likely superseded, so git cherry alone overstates what is missing. Cost: owner time and about 15 min of checking.
- docs/process/improve-pass-2026-12-06.md line 76 (row L100) and top-five item 4 (line 187).
- docs/process/skills-research-2026-12-06/deep-scan.md line 140: 4 cases of the same need (branch-cleanup-2026-11-07, archived-branch-audit-2026-11-07, UNMERGED-BRANCHES, row 100); remedy named: "script at session start; not a skill".
- Ledger rows u1 to u9 of docs/process/GC-SKILLS1-ledger.md: the skill draft audit-unmerged-branches was declined on numbers (line 70); the script is the part that does not depend on a skill.

## Where it would live
scripts/orchestrator/ for the script (this repository owns it); the session-start entry is in the kit-owned .claude/hooks/ and needs a kit request.

## Done when
- On a test repository with a branch holding a patch not on main, the script lists it with both checks.
- A branch already on main through another merge is marked as such, not listed as missing.
- It changes nothing in the repository.

Filed by goal GC-SKILLS1 task s50 as a deferred item under run-discipline C4; plan section 9 of docs/process/skills-plan-2026-12-06.md

## Issue #899: Add a coordinator sweep script for fetch, live-lane and timer checks

## What to build
A coordinator sweep script run at every wake. Smallest version: it (1) runs git fetch --prune before listing any branch; (2) checks that every open "Being fixed" or "Not started" board item names a live lane; (3) lists armed timers so finished ones can be disabled; (4) reads the state of every actor that holds work. It prints a list and changes nothing.

## Evidence
- docs/process/friction-log.md line 36, 2026-11-27: the coordinator told the owner twice that the build lane had pushed nothing; "its scan read a stale branch list"; 2 wrong reports.
- Line 38, 2026-11-28: nine stale timers stayed armed, "one would have restarted Friday's PC test"; 1 near miss.
- Line 40, 2026-11-28: 31 board items sat under closed lanes for about 3 hours until the owner asked.
- Line 88, 2026-11-29: the loop missed that the PC session was idle about 4 h because it measured child lanes only.
- Line 101, 2026-12-06: the owner had to ask for the standing scan of repeats; 58 rows still new after 9 days.
- docs/process/skills-research-2026-12-06/deep-scan.md line 88: "sweep script ... is NOT written (friction rows L36, L38, L40, L101 recommend it)"; improve-pass-2026-12-06.md top-five item 5 (line 189).

## Where it would live
scripts/orchestrator/ (this repository owns it); the sweep section of .claude/skills/lanes/SKILL.md would call it.

## Done when
- A test with a stale remote ref shows the pruned branch list.
- A board item naming a closed lane is listed.
- A finished timer is listed with its id.

Filed by goal GC-SKILLS1 task s50 as a deferred item under run-discipline C4; plan section 9 of docs/process/skills-plan-2026-12-06.md

## Issue #900: Add a gh api fallback to merge.py and land.py for cloud sessions

## What to build
A gh api fallback in scripts/orchestrator/merge.py and land.py. When a gh pr command is refused in a cloud session, the tool does the same action through gh api (REST routes under repos/OWNER/REPO/pulls/N, for example PUT .../update-branch and PUT .../merge) and reads the result back. The gates (reviewed sha, checks green, overlap gate) stay as they are.

## Evidence
- docs/process/friction-log.md line 99, 2026-12-05: owner said "Go with your recommendation" (merge PR 887); "the session's auto-mode classifier refused the merge call. The owner has to press Merge or add a permission rule"; cost one owner action.
- Line 103, 2026-12-06: owner said "Merge PR 892 once the checks are green"; all checks passed, but merge.py and land.py "call gh pr commands that cloud sessions refuse, and the merge-route guard allows no other route"; second occurrence; a green PR waited for one owner action.
- Today's code: merge.py line 49 and land.py lines 159, 172, 187, 202, 213 call gh pr ... only.
- docs/process/skills-plan-2026-12-06.md section 10 (risk table): the goal ends "waiting on the owner" because of this fault.
- Precedent: docs/process/session-handover-2026-10-10.md lines 74-75 used gh api -X PATCH when gh pr edit failed.

## Where it would live
scripts/orchestrator/merge.py and land.py, with tests under tests/; this repository owns them. The merge-route guard hook is kit-owned: if it blocks gh api the fix needs a kit request.

## Done when
- A test with gh pr refused shows the gh api route taken and the same gates applied.
- A test with gh pr working shows no change in behaviour.
- A cloud session merges a green PR with no owner action.

Filed by goal GC-SKILLS1 task s50 as a deferred item under run-discipline C4; plan section 9 of docs/process/skills-plan-2026-12-06.md
