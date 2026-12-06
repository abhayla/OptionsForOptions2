# Improve pass, 6 Dec 2026: the friction backlog sorted
Produced by a read-only helper for the owner's review under clean-up D-13.
Statuses in docs/process/friction-log.md were updated from section (A) the same day.

# Friction backlog sort and skill sweep (clean-up D-13), 2026-12-06

Read-only run. Source: docs/process/friction-log.md (89 data rows, lines 13 to 101; 60 with status `new`, one of them
"new (owner approval for the setup script)", L85; 29 already done or mitigated). "L" = line number in the log.
Sources read: friction log (all rows), six SKILL.md headings and descriptions, git log since 2026-10-15 (2009 subjects),
runbook headings and "Before a push", lanes skill sections, scripts/orchestrator (45 files), scripts/hooks (15 files),
.claude/hooks (18 files), tools (35 files), docs/process (390 md files; 142 brief-*, 66 session-handover-*, 12 *verify*),
knowledge/findings (200 json). Not read in full: the 142 briefs and the 66 handovers (file names and counts only, plus
the 28 Nov evening and 6 Dec handovers). Inferred items are marked "inferred".

## (A) All 60 `new` rows
| Row | Date | What happened (first 8 words) | Class | Remedy | Existing file |
|---|---|---|---|---|---|
| L13 | 2026-11-27 | The cloud service's "unpushed commits" reminder fired while | owner-or-platform | Harness reminder script; owner/platform only | - |
| L14 | 2026-11-27 | The pre-push check takes 35 to 45 minutes | already-fixed | Set status done; gate runs side by side, docs path | scripts/orchestrator/prepush.py; docs/process/gate-speed-2026-11-26.md |
| L15 | 2026-11-27 | Fresh lane sessions each lost one check run | already-fixed | Set status done; gate stops with TOOLS MISSING first | scripts/orchestrator/tools_present.py |
| L16 | 2026-11-27 | Every lane brief repeated about 500 words of | already-fixed | Set status done; standing rules live in lanes skill | scripts/orchestrator/make_brief.py; .claude/skills/lanes/check_brief.py |
| L17 | 2026-11-27 | Most lanes cannot message the coordinator ("untrusted device"); | owner-or-platform | Owner trust of devices; STATUS-line workaround stays | - |
| L18 | 2026-11-27 | Each owner answer needed four manual steps: record | already-fixed | Set status done; skill plus row-writing script | .claude/skills/owner-decision/add_decision_row.py |
| L20 | 2026-11-27 | Scheduled wake-ups of the coordinator did not visibly | owner-or-platform | Same cause as 28 Nov timer refusal; owner reports | - |
| L21 | 2026-11-27 | The coordinator misstated the clock time by 5 | hook-or-script | Hook injects IST clock into every coordinator turn | - |
| L22 | 2026-11-27 | A question was put to the owner although | already-fixed | Set status done; search-before-ask step and gate hook | .claude/skills/owner-decision/spec_search.py; .claude/hooks/spec_basis_gate.py |
| L23 | 2026-11-27 | A faster pre-push check, proven on 26 Nov, | already-fixed | Set status done; adopted in prepush (jobs, cheap first) | scripts/orchestrator/prepush.py |
| L24 | 2026-11-27 | The plan gave first-version times 3 to 6 | no-action | One plan, review caught it; no repeat | - |
| L25 | 2026-11-27 | A lane instruction ("fail closed when no freeze | no-action | Single near miss, lane caught it; spec rule exists | - |
| L26 | 2026-11-27 | The PC session posted the server address in | hook-or-script | Add host-address pattern to secret scan on PR comments | (scripts/hooks/secret_scan.py has no address pattern) |
| L27 | 2026-11-27 | Two lanes were asked to edit a file | no-action | One day, 2 lanes; edit one rule line | - |
| L28 | 2026-11-27 | Screen tests of stops, exits and speed can | owner-or-platform | Needs owner's PC and live market hours | - |
| L29 | 2026-11-27 | Two lanes sat blocked waiting for the coordinator | already-fixed | Set status done; first-push time checked, sweep rule | check_brief.py (first push within); lanes SKILL.md sweep section |
| L30 | 2026-11-27 | Four lanes reported installing ruff and three building | already-fixed | Set status done; tool check and postgres starter exist | scripts/orchestrator/tools_present.py; scripts/orchestrator/cloud_services.sh |
| L31 | 2026-11-27 | The coordinator put work off to 'Saturday in | already-fixed | Set status done; no-leftover-waits rule exists | lanes SKILL.md (No leftover waits) |
| L32 | 2026-11-27 | Three server lanes built half a fix and | no-action | One day, one pattern; add one brief checklist line | - |
| L33 | 2026-11-27 | A lane ended its turn waiting on a | hook-or-script | Stop hook: refuse end of turn with pending background run | - |
| L34 | 2026-11-27 | Issues were filed an hour before their stage | hook-or-script | gh_issue.py refuses filing until stage rows are on origin | (scripts/orchestrator/gh_issue.py exists, check not read) |
| L35 | 2026-11-27 | The build lane could merge only clean branches | no-action | One batch of 11 branches; later waves changed method | - |
| L36 | 2026-11-27 | The coordinator told the owner twice that the | hook-or-script | Sweep script runs git fetch --prune before listing branches | - |
| L37 | 2026-11-28 | Every scheduled timer aimed at the coordinator session | owner-or-platform | Scheduled-message access denied; owner checks trust setting | - |
| L38 | 2026-11-28 | One-off timers into the coordinator session re-armed themselves | hook-or-script | Handover script lists and disables finished timers | - |
| L39 | 2026-11-28 | Lanes ended a turn with only a background | hook-or-script | Same hook as the end-of-turn background-run block | - |
| L40 | 2026-11-28 | The hourly scan checked lane sessions and branches | hook-or-script | Sweep script checks every open item names a live lane | - |
| L41 | 2026-11-28 | Lanes started from a build branch could not | already-fixed | Set status done; checker fails old first line | check_brief.py (row says fixed in that commit) |
| L42 | 2026-11-28 | Lanes obeyed their starting brief but declined every | already-fixed | Set status done; Coordinator line is checked | check_brief.py (Coordinator line regex) |
| L43 | 2026-11-28 | The hourly scan checked sessions and branches but | already-fixed | Set status done; first-push time is checked | check_brief.py (first push within) |
| L44 | 2026-11-28 | The coordinator stated clock times three to nine | hook-or-script | Same clock hook as the 27 Nov clock row | - |
| L50 | 2026-11-28 | The short documentation path printed "no test carries | no-action | One run, meaning unknown; read prepush message once | - |
| L51 | 2026-11-28 | The round 2 independent review found the same | no-action | One lane owns the fix; class is in findings | - |
| L55 | 2026-11-28 | A regression against an owner decision (ADR-330 point | hook-or-script | Repo scan rejecting closed-market fixtures with live legs | - |
| L57 | 2026-11-28 | A closed-market test was written with live prices | hook-or-script | Duplicate of the 55-row scan; one repo-scan test | - |
| L58 | 2026-11-28 | Three full-check runs (about 12 minutes each) failed | hook-or-script | One pre-check script: repo scans plus e2e placeholder start | - |
| L59 | 2026-11-28 | The push check did not start in a | already-fixed | Set status done; gate names missing modules, exact fix | scripts/orchestrator/tools_present.py (MODULES) |
| L60 | 2026-11-28 | The full check failed at frontend_unit twice (about | hook-or-script | Add the two guard test files to the pre-check list | - |
| L61 | 2026-11-28 | Messages from the lane to the coordinator are | owner-or-platform | Needs owner's session trust answer | - |
| L62 | 2026-11-28 | The commit hook blocks any call that puts | hook-or-script | Fix commit-hook and prod-gate false matches; test each | scripts/hooks/gate_before_commit.py |
| L63 | 2026-11-28 | Three items (stored stop answer, adx message, unreadable | no-action | One race between successor lanes; rule text exists in lanes | - |
| L64 | 2026-11-29 | The full push check failed 3 app tests: | remove-or-environment | Install lupa in cloud setup script | (requirements-dev.txt pins lupa==2.8; tools_present MODULES omits it) |
| L65 | 2026-11-29 | A 21-minute full check failed on a lint | already-fixed | Set status done; ratchet runs first in the gate | scripts/orchestrator/prepush.py (ruff_ratchet step first) |
| L72 | 2026-11-28 | stale main: main 11 days old, about 1,700 | already-fixed | Set status done; main is current | git: origin/main 315ec07a dated 2026-12-06 |
| L85 | 2026-11-29 | cloud lane boxes lack the Python package lupa: | remove-or-environment | Install lupa in cloud setup script (same as 29 Nov row) | (as above) |
| L86 | 2026-11-29 | CI browser job failed on infrastructure (14:44, the | hook-or-script | Script re-runs a failed infra job once via Actions API | - |
| L87 | 2026-11-29 | coordinator timestamps ran ahead of the clock three | hook-or-script | Same clock hook as the 27 Nov clock row | - |
| L89 | 2026-12-02 | on the live day the coordinator pushed each | remove-or-environment | CI skips docs-only pushes on fix branches | (.claude/project/ci-docs-only-tests.txt exists; not enough alone) |
| L90 | 2026-12-02 | the live-day test list was first built from | skill | live-test-day skill: register step 1 | - |
| L91 | 2026-12-02 | the PC session sat blocked on an owner-only | skill | live-test-day skill: fresh PC start message, direct-message check | - |
| L92 | 2026-12-02 | the coordinator reported "issue 876 reproduced" to the | no-action | One case; kit rule E4 already covers it | .claude/rules/kit/evidence-and-proof.md (E4) |
| L93 | 2026-12-02 | the PC's app stack ran as background children | hook-or-script | Detached start file for the app stack with own logs | - |
| L94 | 2026-12-02 | the PC session ended its turn at 14:07 | hook-or-script | Same hook as the end-of-turn block; background timer | - |
| L95 | 2026-12-02 | the 2 Dec register sent all 86 rows | hook-or-script | Register checker refuses rows with no CLOUD or PC ONLY class | - |
| L96 | 2026-12-04 | Owner, 16:2x IST: "started build work without asking | no-action | One incident, owner to weigh; wording of the row is his | - |
| L97 | 2026-12-04 | A fix lane (TR-074 round 2) changed the | already-fixed | Set status done; fresh throwaway database per run | scripts/orchestrator/db_run_fresh.py |
| L98 | 2026-12-05 | The pre-push check (about 10 min each) ran | hook-or-script | One pre-check: worktree count, openapi --check, ratchet | (scripts/generate_openapi.py, scripts/ruff_ratchet.py exist; not chained) |
| L99 | 2026-12-05 | The owner said "Go with your recommendation" (merge | owner-or-platform | Owner presses Merge or adds a permission rule | - |
| L100 | 2026-12-06 | Owner had to ask whether any work still | hook-or-script | Script lists unmerged branches with cherry plus content check | - |
| L101 | 2026-12-06 | The owner had to ask for a standing | hook-or-script | Sweep script (pending item (a) in the 6 Dec handover) | docs/process/session-handover-2026-12-06-workflow-scan.md |

## (B) Totals per class (60 rows)
| Class | Rows |
|---|---|
| hook-or-script | 22 |
| already-fixed | 16 |
| no-action | 10 |
| owner-or-platform | 7 |
| remove-or-environment | 3 |
| skill | 2 |
Note: only 2 rows are class `skill`, but they are two of the 9 rows that make up candidate 1 below (other rows of that
group are classed hook-or-script or remove-or-environment because each has a stronger single remedy).
Row L57 duplicates L55; L64 and L85 are the same lupa fault; L21, L44, L87 are one clock fault; L33, L39, L94 are one
end-of-turn fault. Row L30 claims "ruff already installed", but tools_present.py checks `python -m ruff` and ignores a
PATH ruff, so both statements are consistent.
Finding while sorting: `requirements-dev.txt` pins `lupa==2.8` but `scripts/orchestrator/tools_present.py` line 19
`MODULES = ("pytest", "mypy", "fastapi", "sqlalchemy")` omits it, so the L64/L85 fault is NOT fixed (read).

## (C) Ranked skill candidates (3 pass the bar)
Rank is by minutes seen in the log rows plus live-market or owner time; where no minutes were logged I say so.

### 1. live-test-day
1. Name: `live-test-day`
2. Description: Use when preparing, running or closing a live market test day (a PC round, a register of checks, a fix
   pulled into the test machine), because the order of steps decides how much of the short market window is lost.
3. Evidence: 9 log rows (L28, L52 done, L89 to L95): 2 Dec rows alone cost about 20 min (L90) + 10 min (L91) + about 60
   min (L93) + 45 min (L94) = about 135 min of live market, plus 7 pushes each running full CI (L89), 86 rows sent
   unclassed (L95). 28 Nov round 1: 75 checks on the PC, 16 plan faults, memory down to 1.7 of 15.7 GB (L52).
   Git: 22 subjects "Live day ..." on 2 Dec, 3 on 4 Nov, 2 on 10 Nov, 3 on 11 Nov, 10 on 27 Nov.
4. Three real cases: (a) 2026-12-02 live day: register without T1 classing, app stack died 11:53 to 12:55, PC idle
   14:07 to 14:52 (L89 to L95; commits 061fa351, 8ad80208). (b) 2026-11-28 round 1: cloud-provable checks on the PC
   (L52; rule .claude/rules/project/cloud-first-testing.md). (c) 2026-11-27 hotfix day, Lane U (13 "Hotfix 27 Nov"
   commits, e.g. f61f7935) and 2026-11-04 live day (docs/process/session-handover-2026-11-04-gcic1-liveday.md).
5. Existing skill: `lanes` has a 15-line section "A live test day" (lines 222 to 236 of its SKILL.md). Extending it
   would add roughly the register step, start file, timers and pull order to a file that is already 241 lines.
   Recommendation (inferred): new skill, and shrink the lanes section to one pointer line.
6. Manual-only: yes (inferred): it starts a PC session against a live feed and the owner's data; no order is placed.
7. Deterministic parts to bundle as scripts: register checker that fails a row with no CLOUD or PC ONLY class (T1);
   detached app-stack start file with its own logs; IST clock stamp; a 30-minute `get_session` timer starter;
   the PULL-order template (merge, build if frontend changed, restart, measure, re-run list).
8. Stronger remedy for parts: register checker, start file and clock stamp are scripts or hooks (see section E);
   the skill remains for sequencing and judgement (what to fix at once, what to defer).

### 2. ci-red-triage
1. Name: `ci-red-triage`
2. Description: Use when a CI run on a pushed branch is red, before any fix or re-push, to classify each failure as
   infrastructure, stale test expectation, real regression or flaky, and fix the class in one push.
3. Evidence: 6 rows: L84 (2 CI runs, 80 to 90 min each), L86 (1 infra red), L98 (2 extra runs, about 70 min total with
   the pre-push runs), L60 (2 red full runs, about 40 min), L58 (3 runs, about 36 min), L64 (1 red run, about 20 min).
   Sum of logged minutes about 310 (rows may overlap). Git: 18 subjects match CI-N or red CI.
4. Three real cases: (a) 2026-11-11 GC-ICSAFE c54, the two CI reds of PR 693 treated as one class (commit 7d96af1a).
   (b) 2026-11-28 Lane F3 CI-2: classification table of the failing screen-spec Playwright tests (commit 17913524).
   (c) 2026-11-29 two browser failures from stale labels (L84) and the 14:44 apt-mirror infra failure (L86); also
   2026-12-05 EXIT-18 e2e missed locally (L98).
5. Existing: none covers post-push CI. `tools/ci_reds.py` (kit-owned) only lists reds. The lanes skill covers only
   pre-push (step 4 of "Before every pre-push check"). New skill, not an extension.
6. Manual-only: no; the skill never pushes (hands the fix to `deliver`). Re-running an infra-failed job once is
   reversible.
7. Deterministic parts: fetch `gh run view --log-failed` per failed job into a file and print only the tail; re-run a
   job once via the Actions API when the failure is an apt/network line; group failures by test file and error text.
8. Stronger remedy for part: the pre-push pre-check script (section E, item 2) removes the L58/L60/L98 share. The
   triage of a CI-only red still needs judgement, so the skill stays.

### 3. defect-class-fix
1. Name: `defect-class-fix`
2. Description: Use when a defect, regression or owner-reported fault is found, to carry the root cause, the class,
   the failing test first, the class-level fix, one real-data proof and the detection change through to a finding record.
3. Evidence: 152 finding files in knowledge/findings with first_seen on or after 2026-10-15 (200 in total; read with a
   script); 6 days with 10 or more new findings (10-19: 12, 10-24: 12, 10-25: 10, 11-01: 10, 11-13: 15, 11-15: 11).
   Log: L51 same exit-resend class in two review rounds, L55/L57 regression past green tests (3 test files). Minutes
   lost were NOT logged for this class: ranking is by count only (inferred).
4. Three real cases: (a) 2026-11-01 `second-state-builder-drops-fields` (GC-MU step 4, commit 90bbcead). (b)
   2026-11-15 `second-computation-of-shared-figure-passes-local-tests` (GC-ICFIX). (c) 2026-11-28 closed-market tests
   with live legs let ADR-330 point 60 break (L55, L57).
5. Existing: kit rule .claude/rules/kit/evidence-and-proof.md E5 states the steps but no skill carries them; `deliver`
   is per work item, not per found defect. New skill.
6. Manual-only: no.
7. Deterministic parts: a script that writes the finding json (id, scope, class, mechanism, first_seen) from
   arguments, searches existing findings by class words first, and runs `scripts/orchestrator/regen.py . --only
   build_findings_index.py`.
8. Stronger remedy: none for the judgement (naming the class); the write-and-index step is the script above.

## (D) Not yet: below the evidence bar or a stronger remedy
- `kit-upgrade`: only 2 real cases found (kit 1.16.0 on 2026-10-26, PRs 571/573; kit 1.21.0 on 2026-11-02 to 11-07, PR 635);
  would be manual-only (it merges). Not read: Startup-Factory repo.
- `session-handover`: 66 handover files, 38 commit subjects mention handover, but no minutes or turns lost are logged;
  the 5-part shape (DONE/PENDING/BLOCKED/PARKED/NEXT) is in run-discipline B3. Below the bar on evidence of loss.
- `unmerged-branch-audit`: 4 real cases (docs/process/branch-cleanup-2026-11-07.md, archived-branch-audit-2026-11-07.md,
  UNMERGED-BRANCHES.md of 2026-12-03, L100 of 2026-12-06) but the stronger remedy is a script plus session-start hook
  (section E, item 4), so it is not a skill.
- `merge-lane-branches`: 122 "Merge remote-tracking" and 56 "Merge branch" subjects, but merge.py, merge_preflight.py,
  land.py, merge_audit.py, overlap_gate.py and alembic_migration_guard.py already exist; the log rows on it (L35, L63,
  L69, L75) are done or no-action. No new skill.
- Other candidates checked and dropped: owner answers (owner-decision skill covers), brief writing (make_brief.py,
  check_brief.py, lanes skill), tests-first build items (deliver; 19 "Tests first" subjects), spec digest regeneration
  (75 "Regenerate" subjects; regen.py exists), independent verifier rounds (12 *verify* briefs; deliver "Builder is
  never the checker", .claude/hooks/verifier_write_guard.py).
- `improve` extension, not a new skill: the sweep of repeats (6 Dec handover item (a)) should be a script surfaced
  beside scripts/hooks/friction_log_due.py, and the `improve` skill already has the 6 Dec wording.

## (E) Top remedies
### Top 5 hook-or-script (of 22 rows)
1. Stop hook that refuses to end a turn with a pending background run or "wait for a time": L33 (3 lanes, 60 min each),
   L39 (2 lanes), L94 (45 min of live market); about 6 incidents, over 4 lane-hours (rows 33, 39, 94).
2. One pre-check script before the first pre-push: remove worktrees, `generate_openapi.py --check`, ruff ratchet,
   `-m repo_scan`, the two frontend guard tests, e2e placeholder starter: L58 (3 runs, 36 min), L60 (2 runs, 40 min),
   L98 (6 runs, 70 min); 11 runs, about 146 min.
3. IST clock stamp injected by a hook each coordinator turn: L21 (6 or more times, 5 to 30 min wrong), L44 (several,
   3 to 9 min), L87 (3 times); at least 12 incidents despite the rule on line 17 of the lanes skill.
4. Branch audit script (cherry patches plus content differing from main) printed at session start: L100 (9 branches
   missed, about 15 min plus owner time).
5. Coordinator sweep script: `git fetch --prune` first (L36, 2 wrong reports), every open item names a live lane (L40, 31
   items, 3 h), list and disable finished timers (L38, 9 stale, 1 near miss), friction-log repeats (L101, 58 rows).
Next in line: commit-hook and prod-gate false matches (L62, 5 retries; this very run hit a prod-gate block on a harmless
grep, inferred same class), closed-market fixture scan (L55/L57), server-address scan in PR comments (L26),
detached app-stack start (L93), register checker (L95), one-shot infra re-run (L86).

### Top remove-or-environment (only 3 rows exist)
1. `lupa==2.8` missing in fresh cloud containers (L64, L85): 3 lanes blocked, 1 red full run of about 20 min; add it to
   the cloud setup script and to `MODULES` in tools_present.py (needs the owner's setup-script approval).
2. Full CI on every docs-only push to fix branches (L89): 7 pushes in one morning, each running full CI on PR 722 and
   waking the coordinator; make CI skip docs-only pushes on fix branches.
3. (Third row: none. The other environment faults, ruff and PostgreSQL, are already fixed: L15, L30, L59.)
