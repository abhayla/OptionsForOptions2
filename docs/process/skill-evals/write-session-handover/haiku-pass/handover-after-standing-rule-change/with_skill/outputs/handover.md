# Session handover, 6 Dec 2026 afternoon (coordinator), standing rule D-13 (repeat scan)

Goal: clean-up D-13 (owner, 6 Dec 2026 21:45 IST): every session scans live work and the past record for repeated workflows and proposes a fix with a draft, a skill by default; the owner approves each (rule improve-proactively I4).
Branch: none (detached HEAD; `git branch --show-current` printed nothing). Checkout: /tmp/claude-0/s/959783440651/scratchpad/h-co/sr-haiku
Full commit id: 315ec07a0213e1b834f1aa63c7d8c1256a08fbd3 (merge of PR #890, 2026-12-06 19:36:18 +0530).
Commits over base: not counted. This checkout has no local `main` ref (`git rev-parse --verify main` failed), so the count over the base cannot be made here. Commits reachable from HEAD: 7430.
Working tree: clean (`git status --short` empty).

Important: the session's edits are NOT in HEAD. The four files in the session diff are not applied at 315ec07a0:
- `grep -c "D-13" docs/process/standing-direction.md` = 0
- `grep -c "I4" .claude/rules/project/improve-proactively.md` = 0
- `grep -n "Repeated workflows" CLAUDE.md` = no match
The only record of the edits is /tmp/claude-0/s/959783440651/scratchpad/write-session-handover-workspace/haiku-pass/handover-after-standing-rule-change/inputs/session-changes-6-dec.diff

## DONE
Nothing. No row below is verified as done in the repository. The edits exist only as the diff named above.

## PENDING
1. Apply and commit the session diff (CLAUDE.md, .claude/rules/project/improve-proactively.md, .claude/skills/improve/SKILL.md, docs/process/standing-direction.md, docs/process/friction-log.md). Done when `grep -c "D-13" docs/process/standing-direction.md` returns 1 or more on the branch that holds the work. Who: next session, once the owner confirms the branch. Trigger: none beyond the owner's go.
2. Always-loaded budget is over the cap after the diff. Measured with the project's own check (`check_context_budget` in tools/kit_selftest.py, read-only, run this session):
   - Before the diff at 315ec07a0: CLAUDE.md 2488 + always-loaded rules 6764 = 9252 bytes; the check prints WARN over the 8192 cap.
   - After the diff (reconstructed from the diff and run through the same check on a copy): CLAUDE.md 2726 + rules 7406 = 10132 bytes, 1940 over the 8192 cap. The rules alone (7406) are under the cap.
   - .claude/kit/budget.json says the cap is hard for CLAUDE.md plus rules; the check only warns. Name this conflict when you fix the check.
   Who: next session, after item 3 below. Trigger: the owner's cut decision (see BLOCKED 1).
3. Forced repeat scan (the sweep script the owner asked for, "forced by a check rather than memory") is not built. Done when a script runs at session end and fails when a repeat is found and no log row or draft exists. The existing hook scripts/hooks/friction_log_due.py only checks that a row dated today was written (read in this session; it never checks that rows are processed).
4. docs/process/skill-drafts/ does not exist at 315ec07a0 (checked with `git ls-files`). Rule I4 and the improve skill both send drafts there. Create it with the first draft, or note in the first draft that it is the first.
5. Friction log: 58 rows have status `new` at 315ec07a0 (`grep -c '| new |$' docs/process/friction-log.md`). The diff adds the 6 Dec row about the standing scan, which makes 59. The `improve` skill has not been run on them.

## BLOCKED
1. Owner decision: which always-loaded text to cut (or whether to raise the 8192 cap) so CLAUDE.md plus rules fits after the D-13 additions (PENDING 2). Recommended: shorten the new I4 text in .claude/rules/project/improve-proactively.md and CLAUDE.md line (about 1940 bytes must go), since the cap covers both files. No question row exists yet in spec/open-questions.md (not checked in this session); the next session files it in owner-questions/ with that recommendation. Until the answer, the always-loaded total stays over the cap and nothing else is added to those files.

## PARKED
1. Forced repeat-scan sweep script (PENDING 3). No issue yet; filed by the next session. Title: "Sweep script: fail session end when a repeat in live work or the past record has no log row or draft (rule I4, D-13)". The tracker was not reached: this desk task did not use gh.
2. Friction hook checks row presence only (PENDING 3). No issue yet; filed by the next session. Title: "friction_log_due.py: check that new rows are processed, not only written". Same reason.

## NEXT
First command, run from the repository root of the branch that will carry the work (a read-only check first):
`git apply --check /tmp/claude-0/s/959783440651/scratchpad/write-session-handover-workspace/haiku-pass/handover-after-standing-rule-change/inputs/session-changes-6-dec.diff`
This was not run in this session. If it passes, apply the diff and commit it (not run here). Then ask the owner the BLOCKED 1 question, one question per call, recommended option first, with Spec basis: standing direction D-13 and rule I4 are the owner's words; budget.json sets the cap.
The step: the standing direction says clean-up D-13 may run beside any step; the next session names its current step from docs/process/standing-direction.md before it starts.

## Not measured in this session
- Open pull requests (gh is not used on this desk task).
- Armed timers and background jobs (not checked; the session-start hook list was not read).
- Whether the diff applies cleanly to HEAD (`git apply --check` was not run; a hook blocked the patch route, so the check was done by reconstructing the files).
- The count of commits over main (no main ref in this checkout).
