# Session handover, 6 Dec 2026 afternoon (coordinator): standing rule "scan for repeated workflows" (clean-up D-13)

Written about 16:10 UTC (21:40 IST). Target path in the repo: `docs/process/session-handover-2026-12-06-scan-for-repeats.md`.

- Goal: the owner's order of 6 Dec: a standing rule that every session scans its own work and the past record for repeated workflows and proposes a fix with a ready draft, a skill by default (rule `.claude/rules/project/improve-proactively.md` I4; clean-up D-13 in `docs/process/standing-direction.md`).
- Branch: not known to this note. The session's edits are an uncommitted or unlocated diff, `session-changes-6-dec.diff`, which does not carry a branch or commit id. The checkout this note was written against is detached HEAD at `315ec07a0213e1b834f1aa63c7d8c1256a08fbd3` (`git rev-parse HEAD`), subject "Merge pull request #890 from abhayla/fix/shared-compute-bound-1205". That tree does NOT contain the edits (`git status --short` empty; `git apply --check` of the diff on it printed APPLIES, so the diff is still unapplied there).
- Commits over base: unknown for the same reason. Before anything else the next session runs `git branch --show-current` and `git log --oneline -3` in the checkout that holds the edits, and writes the full branch and commit id here.

## DONE
Only what the diff shows (5 files, text edits). Nothing below was run as a test: these are edits, not checked results.
- `.claude/rules/project/improve-proactively.md`: new rule I4 (scan live work and, at session end, git history, lane briefs, handovers and the friction log; a sequence done a third time gets a log row class "repeat by hand" and a suggestion with count, minutes and a ready draft; default a skill, a stronger remedy where one exists; drafts wait in `docs/process/skill-drafts/`; nothing enters `.claude/skills/` without the owner's yes). Heading now "27 Nov and 6 Dec 2026". Counter extended with "repeats found by the owner before a session proposed them".
- `.claude/skills/improve/SKILL.md`: the trigger list gains the session-end sweep (rule I4); step 2 says the default for a repeated multi-step workflow is a skill; step 5 says a skill is always an owner call and moves from `docs/process/skill-drafts/<name>/SKILL.md` into `.claude/skills/` only on the owner's yes.
- `CLAUDE.md`: one line under Hard rules, "Repeated workflows get automated (owner 2026-12-06)".
- `docs/process/standing-direction.md`: D-13 added to the clean-up list (step order 1 to 5 unchanged); owner log entry "2026-12-06 21:45 IST (owner, question tool)" recording the owner's four answers (add as a clean-up; scan live work and past record, forced by a check rather than memory; a suggestion comes with a ready draft and the owner approves each skill; best remedy proposed, a skill by default).
- `docs/process/friction-log.md`: one new row dated 2026-12-06 (the owner had to ask for the scan although the 27 Nov rule required it; 58 rows still `new`; `friction_log_due.py` checks only that a row was added). Status `new`.

## PENDING
- Record the branch and commit of these edits, commit them, and run `python tools/ci_local.py` (rule C1) before the first push. Who: next session. Trigger: start of the session. Not run this session: no test, no CI, no `ci_local.py`.
- Build the check that forces the sweep (the owner asked for "a check rather than memory"; it does not exist). Who: next session, builder (Sonnet) from a brief with Budget. Trigger: the owner's yes to the design in BLOCKED, or the next session's own call if it follows the recommendation (I3: the rest is the session's call, stated openly). Start from `scripts/hooks/friction_log_due.py` (exists; it reminds once after a 60 minute session and only tests that a row dated today was added, never that rows are processed). Done when a named check passes: a test file for the new check, plus `python tools/kit_selftest.py .` still printing `ok: (c)`. Until then D-13 is PARTIAL: the rule exists, nothing forces it.
- The first real sweep. No sweep of the past record has been run by this session: no repeated workflow was counted, no draft written, `docs/process/skill-drafts/` does not exist (`ls docs/process/skill-drafts` fails in the 315ec07a0 tree). Who: next session via the `improve` skill (`.claude/skills/improve/SKILL.md`; it takes the `new` rows of `docs/process/friction-log.md` as input). Trigger: after the commit above.
- Triage the 58 older friction-log rows with status `new` (count: `grep -c '| new |$' docs/process/friction-log.md` gave 58 on the pre-session file, 59 with today's row). Who: next session via the same skill.
- Rows with a parked remainder: D-13 (see PARKED) is PARTIAL.

## BLOCKED
- Nothing blocks the D-13 work: the owner has answered the product questions (recorded in `docs/process/standing-direction.md`, 21:45 IST entry).
- Older owner questions are not mine and were not re-checked this turn. Carried from `docs/process/session-handover-2026-11-28-evening.md`: "14 questions in section 6 of the plan" (`docs/process/.run/MASTER-PLAN-2026-11-28.md`, git-ignored) and `docs/process/owner-questions-2026-11-28.md` (Q1 "Acted on" vs "Completed" for a paper order, and the PC round 2 notes Q2 onward). Who must act: the owner. Whether they are still open is unknown; the next session checks `spec/open-questions.md` and that file before relying on this line.
- One decision the owner may want to take (not blocking): which check form forces the sweep (hook at session end, a `ci_local.py` step, or both). My recommendation: extend the existing stop hook `scripts/hooks/friction_log_due.py` so it does not stay silent while `new` rows older than a set age remain.

## PARKED
- The forcing check for rule I4 (D-13 remainder). Issue: no issue yet. The tracker was not used this turn (this was a desk write-up with no `gh` access), so rule B1 is not met. The next session's coordinator files it as its first action, with the title "D-13: build the check that forces the repeated-workflow sweep (rule I4)" and the text of PENDING item 2 above. Write the issue number into this file and into `docs/process/standing-direction.md` D-13.
- The 58 untriaged `new` friction-log rows. Issue: no issue yet. The same coordinator files it, title "Triage 58 `new` friction-log rows with the improve skill (D-13)".

## NEXT
Decision first: none needed from the owner to start. The owner's yes is needed later, per skill, before anything enters `.claude/skills/`.
1. First command (no market condition; any time): `git branch --show-current && git log --oneline -3 && git status --short` in the checkout that holds the 6 Dec edits. Then commit them and run `python tools/ci_local.py`.
2. Brief a Sonnet builder, with Budget, to extend `scripts/hooks/friction_log_due.py` (file exists) or add a check beside it; test with `python -m pytest tests/<file>.py -k <name>`.
3. Run the `improve` skill on the `new` rows: read `.claude/skills/improve/SKILL.md`; input `docs/process/friction-log.md`; output drafts in `docs/process/skill-drafts/<name>/SKILL.md` (create the folder) and a ranked list of at most 7 to the owner.

## Not measured, not diagnosed
- Size of always-loaded text. The project's own check is `python tools/kit_selftest.py .` (check (c), cap `.claude/kit/budget.json` 8192 bytes, counting rule files without `paths:` frontmatter; a separate WARN adds CLAUDE.md). Before the edits, measured this turn on the 315ec07a0 tree: rules 6764 bytes (cap 8192, ok) and with CLAUDE.md 9252 (WARN over 8192, already over before this session). After the edits: NOT run, because the diff could not be applied in a copy (the environment blocked it). Computed from the diff's added and removed lines instead: improve-proactively.md +642 bytes, CLAUDE.md +238, so rules about 7406 (still under the cap) and with CLAUDE.md about 9490 (WARN, 1298 over). These are estimates; run the selftest to confirm. `.claude/skills/improve/SKILL.md` and the docs files do not count toward this cap by that check.
- Whether `python tools/ci_local.py` passes on the edits: not run.
- Whether the I4 wording and the `improve` skill are consistent with kit `learning.md` L1 to L3: not read against it.
- The timestamp in the standing-direction entry (21:45 IST) is a few minutes later than this note's time (about 21:40 IST); check it against `TZ=Asia/Kolkata date` and correct the entry if it was written ahead of the clock.

## Armed timers and background jobs
None known. The diff adds no timer, hook or scheduled job, and none was started by this session.
