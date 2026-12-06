# Session handover 2026-12-06: workflow scan rule

## DONE
- Five word changes, no code: `CLAUDE.md` (Hard rules bullet), `.claude/rules/project/improve-proactively.md` (I4,
  heading, Counter), `.claude/skills/improve/SKILL.md` (row trigger, step 2, step 5), `docs/process/standing-direction.md`
  (clean-up D-13 and change-log entry), `docs/process/friction-log.md` (one new row).
- Owner answers 2026-12-06 (question tool): add as a clean-up (D-13); scan both live work and the past record, forced by
  a check rather than memory; a suggestion comes with a ready draft and the owner approves each skill; the best remedy
  is proposed, a skill by default.

## PENDING
- (a) The forcing check is not built: a deterministic sweep script (not under `tools/`, which is kit-owned) listing
  friction-log rows of class repeat-by-hand still `new` plus sequences repeated 3+ times in git history and lane briefs,
  surfaced at session start and at session end beside `scripts/hooks/friction_log_due.py`, wired through
  `.claude/project/hooks.json`.
- (b) The 58 unprocessed friction-log rows need one `/improve` pass.
- (c) The review page named at the top of standing-direction.md does not yet show D-13.

## BLOCKED
- Nothing. (a) waits for the owner's go.

## PARKED
- Nothing.

## NEXT
- Build (a) with a Sonnet builder after the owner says go; run (b).
