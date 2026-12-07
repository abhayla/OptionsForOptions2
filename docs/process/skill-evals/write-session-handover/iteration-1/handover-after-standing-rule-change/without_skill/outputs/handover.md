# Session handover, Sun 6 Dec 2026 afternoon (coordinator, cloud)

Step: standing direction clean-up D-13 (added this session on the owner's word; the order of steps 1 to 5 is unchanged).
Process and rules work only: no change under backend/ or frontend/, no product behaviour, paper only, ADR-281 stays.

## Owner's words this session
* Asked for a standing rule: every session scans for repeated workflows and proposes skills. He had to ask although
  improve-proactively (27 Nov) already required it.
* Question-tool answers: "Add as a clean-up" (D-13, recorded in standing-direction.md, 6 Dec entry); scan BOTH live
  work and the past record; forced by a check, not by memory; a suggestion comes with a ready draft and the owner
  approves each skill; propose the best remedy, a skill by default.

## DONE (edits in the working tree; read the diff before trusting this list)
* `.claude/rules/project/improve-proactively.md`: new I4 (scan live work and, at session end, git history, lane briefs,
  handovers and the friction log; a sequence done a third time gets a row, class "repeat by hand", and a suggestion with
  count, minutes and a ready draft; drafts wait in `docs/process/skill-drafts/`; nothing enters `.claude/skills/`
  without the owner's yes). Counter line extended.
* `.claude/skills/improve/SKILL.md`: a trigger for a third-time repeat in the past record; step 2 default is a skill, a
  stronger remedy named with its reason; step 5 says a skill is always an owner call, drafted under skill-drafts.
* `CLAUDE.md`: one hard-rule bullet (repeated workflows get automated, I4).
* `docs/process/standing-direction.md`: D-13 in the clean-up list; 6 Dec log entry with the owner's answers.
* `docs/process/friction-log.md`: one new row (owner had to ask; 58 rows still `new`; friction_log_due.py checks only
  that a row was added, never that rows are processed).

## PENDING
* THE FORCING CHECK IS NOT BUILT. The owner asked for a check that forces the scan. Today I4 is a rule in words, which
  the improve skill itself calls the weakest remedy, and the same gap (a rule with no forcing check) is what the new
  friction row describes. Until it exists, D-13 is not met. Build it next:
  - Extend `scripts/hooks/friction_log_due.py` (wired in `.claude/project/hooks.json` line 51) or add a sweep script:
    at session end, count rows with status `new` and report or block when any exist and no `recommended` / `decided`
    row or skill draft was produced this session.
  - It should also list repeats (same sequence 3 times) from git history and lane briefs, so the past-record scan is
    done by the script and not by memory.
  - Check the current Claude Code documentation before calling it a hook (improve skill step 3: dispatch the
    claude-code-guide agent with one narrow question).
* The improve skill has not been run on the 58 `new` rows, and still owes the 2 Dec and 4 Dec rows (open since the
  4 Dec handover). Four rows are class "repeat by hand"; work these first:
  1. 27 Nov: every lane brief repeats about 500 words of rules (18 briefs, about 9,000 words).
  2. 27 Nov: each owner answer needed 4 manual steps (17 answers, 68 steps).
  3. 27 Nov: the "unpushed commits" reminder fired 60 times (harness script, cannot be edited; not a skill case).
  4. 5 Dec: pre-push run 6 times for one PR, about 70 min (remedy is one pre-check script, not a skill).
  Other `new` rows with a repeating shape (full pre-push checks lost to preventable causes: ruff or lupa missing,
  guard tests not run first, 28 and 29 Nov) belong in the same pass. Rows state their own fix; verify before reuse.
* `docs/process/skill-drafts/` does not exist yet; create it with the first draft. No draft was written this session,
  so the "ready draft" part of I4 is untested on real input.
* Three added lines run past 120 columns (SKILL.md step 2, the standing-direction D-13 line, the new friction row).
  Rewrap if a line-length check covers `.md`. `python tools/ci_local.py` was NOT run this session, so none of these
  files has been through CI's own checks.
* Check `git status` first: whether these edits are committed or pushed is not recorded here. Process files are
  touched, so read `.claude/kit/GUIDE.md` before pushing (CLAUDE.md, read-first item 4).
* From the 4 Dec handover, still open and untouched: owner's word needed for (c) API slowdown and memory growth and
  (d) TR-051 false "active"; read-only 876 check on the PC. (PR 887 is merged on main, ea55db6c1.)

## BLOCKED
* Nothing blocks the check. A skill enters `.claude/skills/` only on the owner's yes, per drafted item.

## PARKED
* The 9 branches missing from `docs/process/UNMERGED-BRANCHES.md` and the two large refactors (modular-doors,
  leg-door) that look superseded: the 6 Dec friction row proposes a script; it is not built and not part of D-13.

## NEXT (in order)
1. Name the step: standing direction clean-up D-13.
2. Build the forcing check (above), failing test first; show the counter that moves (rows `new` before and after).
3. Run the `improve` skill on the 58 rows, ranked, at most 7 to the owner, with drafts for any skill under
   `docs/process/skill-drafts/<name>/SKILL.md`.
4. Run `python tools/ci_local.py` once before the first push.

## Lessons
* The owner had to ask for something an existing rule already required. A rule in words plus a reminder that checks
  only "a row was added" did not get rows processed (58 `new` in 9 days). Build the forcing check in the same turn as
  the rule.
