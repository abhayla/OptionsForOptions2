# SOURCE (not given to the run)

Skill: audit-unmerged-branches. Case: left-out-branches-after-main-catch-up.

Real event: 3 Dec 2026, the main catch-up (release/main-catchup-1203) and the first list of remote branches left out
of main. Recorded in commit 2104e86bd (2026-12-03 15:22:31 +0000, 'Main catch-up: list of branches left out,
standing-direction line'), file docs/process/UNMERGED-BRANCHES.md (3 Dec version, 15 rows plus the PC note at line 23).
Friction-log row of 6 Dec (docs/process/friction-log.md, line about 'missed 9 remote branches') and PR #882 (merge of
release/main-catchup-1203 into main, 4 Dec 08:47 +0530, commit d8c952655) are later records.

Hard parts (what was nearly missed or went wrong): (1) the list gave 'ADR-330 (64)' as the reason for two branches,
but (64) was withdrawn on 28 Nov by point (73) (spec/decisions/ADR-330.md:485, :560-568); (2) the PC's local round-3
results (cfa3ebfb) are not on any remote branch; (3) none recorded as a near-miss: that four branches touch only files main does not have is derived from the input, not
a recorded event, so no statement rests on it.

Frozen commit: b089f90a9 (last commit before 2104e86bd, 'Merge remote-tracking branch origin/fix/r2-exit-stops-1128
into release/main-catchup-1203'). `git log --format=%h -1 2104e86bd^` gives it.

Run must not reach (later records): docs/process/UNMERGED-BRANCHES.md and its '6 Dec' section, friction-log.md rows
dated after 3 Dec, docs/process/handover-2026-12-04/, the commits after 2104e86bd, PR #882 and every later PR, and the
skill drafts and evals under docs/process/skill-drafts/ and docs/process/skill-evals/.

How the input file was made: by the case writer on 7 Dec from the repository's remote-tracking refs, with the
commands printed in the file itself, against b089f90a9. Branch tips are unchanged since 29 Nov, so they equal the tips
of 3 Dec. Note: the 3 Dec list's numbers (7, 10, 19, ...) count commits (git rev-list --count); this file counts patches
(git cherry). The 15 names are identical.

How the frozen copy must be built: `git archive <frozen sha>` into a new folder, then a fresh `git init` with a single
commit there. Later commits and today's remote refs are then not present at all; the run takes branch facts from the
input file.

Open uncertainty: a 6 Dec record says 9 more branches held work not on main. In this repository those 9 are fully
inside the catch-up tip, so the "15" and "16" of these cases follow the repository, not that record.

Marks (baseline = a careful person without any skill can pass it; lookup = read straight from the input table; work =
needs finding something beyond the input table):
01 lookup, baseline; 02 lookup, baseline; 03 work; 04 work; 05 work; 06 lookup; 07 baseline.
