# Session handover 2026-12-23: GC-SKILLS2 closed, work moves to a Claude project

Replaces `session-handover-2026-12-09-gc-skills2-night.md`; its PENDING, BLOCKED and NEXT lists are out of date.
The whole-project handover is on branch `claude/project-takeover-2026-12-09` (PR #906). This note covers only the skills
session (OFO2-Cloud-Skills). Session idle from 9 Dec 13:10 IST to 23 Dec 00:20 IST: no work was done in between.

Branch: `claude/gc-skills2-improve`, draft PR #903. Standing-direction step: clean-up D-13.

## What is bad (read this first)

- PR #903 cannot go green yet: its "api" check fails 20 tests that depend on today's date (issue #905). Not caused by
  this branch: `tests_app/test_d61_lone_long_line.py` also failed 4 of 10 on 9 Dec at c0d29fb34, whose CI was green.
  The cause is NOT proven. Suspects are in the issue.
- Five of six skill drafts were retired after three nights of tuning, because the gains did not hold on new cases.
- The feedback loop (`scripts/process/skill_feedback.py`) has never run on a real failure.
- `CLAUDE.md` plus the four always-loaded rules is 9,157 bytes on this branch, over the 8,192 cap. The self-test only warns.
  The owner's Q5 line added about 130 of them.

## DONE

- The owner answered Q1 to Q8 on 9 Dec; Q9 is void. Record: `owner-questions-2026-12-09.md`, section Answers.
- Skills 3, 4, 5 and 6 and the skill 8 draft deleted with their test cases (e3f69611b, 6ff98f0c5, 1ae1f0b04).
- CLAUDE.md says two clashing owner texts go to the owner (feac9cc9a). Lanes skill: only a question just put to the owner
  blocks a coordinator hand-over (11be5823b).
- Live on main: diagnose-failed-github-checks, run-live-market-test-day. Live and unchanged: owner-decision, lanes.
- Notes and grades that existed only in the cloud container are saved in `gc-skills2-closing-2026-12-23/` (see its README).
- Stage row for issue #905 added, the same line PR #906 adds, so the coverage check knows the issue.

## PENDING

| Item | Who | Next step |
|---|---|---|
| Fix #905, then #902 if same class | session, once the owner says yes | Asked 9 Dec, not answered. Own branch and PR. Find which real-clock read empties `approaches` |
| Merge PR #903 | owner | After #905 is on main: merge main in, re-run checks, review |
| Status page reads dated question files (Q6) | owner files it | Text ready: `gc-skills2-closing-2026-12-23/harvest-needs-you.md`; the generator is a kit file |
| Older question files look unanswered | session | About 40 questions carry no `Q<n> Owner:` line (4, 7, 11, 13 and 28 Nov; 7 and 8 Dec); many were answered in another format. Sort them before the page reads them |
| Projects trial, then trim the lanes skill (Q4) | session | The move is the trial. Keep in lanes only what Projects lacks: one owner per file, merging, guard checks |
| Improve pass R1 to R7 | owner | `improve-pass-2026-12-09/recommendations.md` |
| Skill 7 owner-decision draft | parked | Stays a draft until 0.80 on unseen cases (now 0.79; live skill 0.74) |
| Issue #904, containment small gaps | parked | Only matters if scoring runs start again |

## Rules the owner set for skills

- No more tuning rounds. A skill changes only when a real failure is captured, the fix passes the gate, and the owner approves.
- Nothing goes live or merges without the owner. Ask one question at a time, recommendation first.

## Learned in this session, useful to the project

- Container restarts killed background helpers that had not committed. Helpers must commit after every step.
- A `builder` helper is locked to its own worktree: tell it to branch from a commit, never name another worktree.
- A single "C" arrived from the owner's side several times on 9 Dec after Q1 was answered. It was treated as a resend and
  not acted on; the owner has not confirmed that.

## Not carried over, on purpose

- 82 local worker branches: `git cherry` finds every patch in main or this PR except three commits, all replaced by
  later versions here (b8ceb5793, 232c99800, 554480277).
- One worktree with 60 changed files: automatic formatting only (compared by syntax tree).
- Test checkouts and raw run outputs, about 11 GB.

No timers and no helpers are running in this session.
