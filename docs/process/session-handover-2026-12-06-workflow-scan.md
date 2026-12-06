# Session handover 2026-12-06: workflow scan rule

## DONE
- Five word changes, no code: `CLAUDE.md` (Hard rules bullet), `.claude/rules/project/improve-proactively.md` (I4,
  heading, Counter), `.claude/skills/improve/SKILL.md` (row trigger, step 2, step 5), `docs/process/standing-direction.md`
  (clean-up D-13 and change-log entry), `docs/process/friction-log.md` (one new row).
- (a) Forcing check built (owner: "Go ahead with all 10 recommendations"), after two verifier rounds and the pre-push
  findings: `scripts/process/workflow_scan.py` (log sweep; commit shapes that work on a shallow clone and say `partial`;
  file-name shapes under `docs/process/`; `--summary`, `--json`, `--check-drafts`; shapes listed in
  `docs/process/workflow-scan-reviewed.md` are left out); `scripts/hooks/workflow_scan_start.py` (SessionStart: prints the
  summary while anything is unprocessed or an unreviewed shape or draft exists, prints `CHECK DID NOT RUN` on a failure,
  records unprocessed and total row counts in `<git-common-dir>/ofo-friction/<session>.start`);
  `scripts/hooks/friction_log_due.py` (Stop, session over 60 minutes: due by (A) no row dated today written in the
  session, or (B) rows older than 7 days or a draft awaiting, while the unprocessed count has not fallen below the
  baseline, or rows vanished; only `recommended`, `decided: do`, `decided: not now`, `done`, `mitigated` count as
  processed, `new` means exactly `new`; any other status is `unknown status` and unprocessed; failures are written to
  `last-error` in the git common dir, else `.git/ofo-friction/`, else the temp dir, and also for a missing transcript,
  no timestamp, a bad FRICTION_NOW). Draft checker needs 3 cases of 8+ words and 3 `Expected with this skill:` lines,
  whole-word risky words incl. the description. Wired in `.claude/project/hooks.json`, settings regenerated; tests
  `tests/hooks/test_workflow_scan.py`, `tests/hooks/test_friction_log_due.py` (marked `repo_scan`, no wall-clock asserts);
  words cut to fit the always-loaded cap in `CLAUDE.md` and rule I4, full method in the improve skill.
- Owner answers 2026-12-06 (question tool): add as a clean-up (D-13); scan both live work and the past record, forced by
  a check rather than memory; a suggestion comes with a ready draft and the owner approves each skill; the best remedy
  is proposed, a skill by default.

## PENDING
- (b) Any friction-log rows still unprocessed need an `/improve` pass (`python scripts/process/workflow_scan.py`).
- Recommendation 10: file a harvest issue in abhayla/Startup-Factory for the scan-sort-draft-approve loop after two weeks of real use, due 2026-12-20 (this session's GitHub access does not cover that repository)
- Verifier notes NOT fixed: re-dating old `new` rows, or hand-editing the `<session>.start` baseline file, can still
  silence the reminder; the two commit shapes the sweep still lists ("regenerate spec digest and coverage after",
  "coverage: stage the deferred issues filed") look like real repeated sequences and are left unreviewed on purpose;
  the always-loaded text is 9637 bytes against the 8192 cap (it was 9252 before today; the owner-dictated I4 and
  CLAUDE.md lines add 385).
- (c) The review page named at the top of standing-direction.md does not yet show D-13.

## BLOCKED
- Nothing.

## PARKED
- Nothing.

## NEXT
- Run (b).
