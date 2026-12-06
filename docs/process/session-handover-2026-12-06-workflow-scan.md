# Session handover 2026-12-06: workflow scan rule

## DONE
- Five word changes, no code: `CLAUDE.md` (Hard rules bullet), `.claude/rules/project/improve-proactively.md` (I4,
  heading, Counter), `.claude/skills/improve/SKILL.md` (row trigger, step 2, step 5), `docs/process/standing-direction.md`
  (clean-up D-13 and change-log entry), `docs/process/friction-log.md` (one new row).
- (a) Forcing check built (owner: "Go ahead with all 10 recommendations"), round 2 applied: `scripts/process/workflow_scan.py`
  (log sweep, commit shapes that also work on a shallow clone and say `partial`, file-name shapes under `docs/process/`,
  `--summary`, `--json`, `--check-drafts`); `scripts/hooks/workflow_scan_start.py` (SessionStart: prints the summary and
  records the session's `new` count in `<git-common-dir>/ofo-friction/<session>.start`); `scripts/hooks/friction_log_due.py`
  (Stop: due by (A) no row today, or (B) old `new` rows or a draft awaiting the owner while the `new` count has not fallen
  below the baseline, so adding rows never silences it; failures go to `last-error`). Wired in `.claude/project/hooks.json`,
  settings regenerated; tests `tests/hooks/test_workflow_scan.py`, `tests/hooks/test_friction_log_due.py`; words in the
  improve skill, I4, `docs/process/skill-drafts/README.md`, runbook.
- Owner answers 2026-12-06 (question tool): add as a clean-up (D-13); scan both live work and the past record, forced by
  a check rather than memory; a suggestion comes with a ready draft and the owner approves each skill; the best remedy
  is proposed, a skill by default.

## PENDING
- (b) The 60 unprocessed friction-log rows need one `/improve` pass.
- Recommendation 10: file a harvest issue in abhayla/Startup-Factory for the scan-sort-draft-approve loop after two weeks of real use, due 2026-12-20 (this session's GitHub access does not cover that repository)
- (c) The review page named at the top of standing-direction.md does not yet show D-13.

## BLOCKED
- Nothing.

## PARKED
- Nothing.

## NEXT
- Run (b).
