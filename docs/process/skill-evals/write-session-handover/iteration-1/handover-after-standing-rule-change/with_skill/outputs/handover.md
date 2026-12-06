# Session handover 2026-12-06 (afternoon, about 16:10 UTC): standing rule "scan for repeatable workflows" (I4, D-13)

- Goal: owner's order of 6 Dec 2026, "add a standing rule that every session scans for repeated workflows and proposes
  skills". Standing-direction step: clean-up D-13 (added this session; the order of steps 1 to 5 is unchanged).
- Branch: none (detached HEAD in the checkout this note was written from). Last commit before the edits:
  `315ec07a0213e1b834f1aa63c7d8c1256a08fbd3` (2026-12-06T19:36:18+05:30, "Merge pull request #890 from
  abhayla/fix/shared-compute-bound-1205").
- The session's edits are the patch `session-changes-6-dec.diff` (5 files). This note's author did not see them
  committed or pushed: `git -C <checkout> status --short` on that HEAD is empty, and the patch passes
  `git apply --check` against it. Where the edits live is the first thing to establish (NEXT step 1).

Commands run for this note, with the result line:

| Command | Result |
|---|---|
| `git log --oneline -5` | top is `315ec07a0` Merge pull request #890 (the 5 lines are all merge commits) |
| `git status --short` | empty (clean tree) |
| `git rev-parse HEAD` | `315ec07a0213e1b834f1aa63c7d8c1256a08fbd3` |
| `git apply --check session-changes-6-dec.diff` | no output, exit 0: the patch applies to that HEAD |
| `grep -cE '^\| 20.*\| new \|$' friction-log.md` (log before the session) | 58 |
| same, rows also holding "repeat by hand" | 4 |
| `grep -E '^\| 20' friction-log.md \| wc -l` | 88 rows before the session, 89 with the session's new row |
| `ls scripts/hooks/friction_log_due.py` | exists |
| `ls tools/friction_log_due.py scripts/friction_log_due.py docs/process/skill-drafts` | no such file or directory (all three) |
| `ls .claude/skills` | deliver, improve, intake, lanes, options-math-review, owner-decision |
| `python3` byte count of the patch's added lines | rule 774, improve skill 680, CLAUDE.md 238, friction log 391, standing direction 716 |

## DONE

Each line is what the patch shows, read this turn. None of it was run or tested: these are text edits.

- Rule I4 added to `.claude/rules/project/improve-proactively.md` (heading now "27 Nov and 6 Dec 2026"): any
  multi-step sequence done a third time, in live work or, at session end, in the past record (git history, lane
  briefs, handovers, the friction log), gets a log row of class "repeat by hand" plus a suggestion with evidence
  (count, minutes) and a ready draft; default remedy a skill, a stronger fix proposed where one exists; drafts wait in
  `docs/process/skill-drafts/`; nothing enters `.claude/skills/` without the owner's yes. Counter line extended with
  "repeats found by the owner before a session proposed them".
- `.claude/skills/improve/SKILL.md`: a new trigger (third occurrence found in the past record at the session-end
  sweep), step 2 (skill is the default for a repeated workflow, a stronger kind wins and the reason is stated), step 5
  (a skill is always an owner call, with its draft under `docs/process/skill-drafts/<name>/SKILL.md`).
- `CLAUDE.md` Hard rules: one new bullet "Repeated workflows get automated (owner 2026-12-06)".
- `docs/process/standing-direction.md`: D-13 added to the clean-up list, and a change-log line for the owner's answer
  (question tool): "Add as a clean-up", scan live work and the past record, forced by a check, owner approves each
  skill, best remedy proposed with a skill by default.
- `docs/process/friction-log.md`: one new row (2026-12-06, coordinator, class "owner time", status `new`): the owner
  had to ask for the scan although the 27 Nov rule already required it; 58 rows were `new` over 9 days.

## PENDING

- Commit and push the five files above. Who: the next session, first thing. Trigger: none needed, it is the first
  step. The documentation-only short path applies if the push touches only these files (friction-log row of 28 Nov,
  owner approved 28 Nov 09:55 IST); confirm that against `docs/process/runbook.md`, which was not read for this note.
- The forcing check is NOT built. The owner asked for the scan "forced by a check rather than memory" (change-log
  line). Today I4 rests on a session remembering it, which is the failure the new friction row records. Candidate: extend
  `scripts/hooks/friction_log_due.py` (a Stop hook; it today checks only that a row was added today, after a session
  over 60 minutes) so that it also reports rows still `new` and any repeat count above 2. No file for this exists
  (`ls` above). Who: a builder helper (Sonnet), after the owner agrees the shape. Trigger: the owner's answer to the
  first BLOCKED item. Do not call D-13 done until a check runs by itself and a named counter moves (standing-direction
  rule 6).
- The first real sweep has not been run. Evidence the next sweep can start from, counted on the log as it stood before
  the session: 58 rows `new` (59 with the session's row); 4 are class "repeat by hand" (27 Nov: the unpushed-commits
  reminder 60 times, lane briefs repeating 500 words 18 times, owner answers needing 4 manual steps 17 times; 5 Dec: the
  pre-push check run 6 times for one PR, about 70 minutes). Rows on the same pre-check theme: 28 Nov lane B2, 28 Nov Lane
  F3, 29 Nov Lane Z4, 5 Dec coordinator (4 rows, all ask for one fast pre-check script before the full run). Not diagnosed:
  whether a stronger fix than a skill exists for each; that is the sweep's job (I4).
- `docs/process/skill-drafts/` does not exist. It is created by the first draft; nothing else depends on it yet.
- Review page for the standing direction (private to the owner, https://claude.ai/artifact/H4LhEbLVt372vUork193pc,
  read with the Artifact tool): standing-direction rule 5 says update this file and the page in the same turn when the
  direction changes. The patch changes only the file. Whether the page got a D-13 card was not seen. Who: the next
  session with the Artifact tool; trigger: step 1 of NEXT.

## BLOCKED

- Owner decision, not yet asked: the shape of the forcing check (extend the Stop hook above, add a sweep script run by
  the session-start hook, or a check inside `python tools/ci_local.py`). No question file or `spec/open-questions.md`
  row holds it (`spec/open-questions.md` has no open row on this; its two "OPEN" hits are the status legend). Put it
  as one question with the question tool, recommended option first, Spec basis: none (searched: sweep, repeat, skill,
  friction). Stays open until answered: the PENDING forcing-check item, and with it the claim that I4 is enforced.
- Owner approval for every skill the sweep drafts (rule I4, and the owner's own words in the change log). Nothing
  moves into `.claude/skills/` before a yes. No draft exists yet, so nothing waits today.
- Open items from earlier sessions are not re-listed here: this note did not re-read `docs/HANDOVER.md` or the 28 Nov
  handover. The newest `docs/process/session-handover-*.md` in the checkout is `session-handover-2026-11-28-evening.md`;
  read it and `docs/HANDOVER.md` for the other open owner questions.

## PARKED

Nothing. No item was started and left. The forcing check is PENDING (not stuck, not yet begun). No issue was filed or
looked up: the tracker was not reachable from this checkout, so an issue number for the forcing check does not exist
yet; if the next session decides to park it instead, rule B1 applies and it must be filed then.

## NEXT

1. Find where the five edits are: `git log --oneline -5 && git status --short`. If the working tree is clean at
   `315ec07a0213e1b834f1aa63c7d8c1256a08fbd3` the edits were lost or sit on another checkout; re-apply them from the
   session's `session-changes-6-dec.diff` with `git apply session-changes-6-dec.diff`. No market condition applies.
2. Fix one timestamp before committing: the standing-direction change-log line reads "2026-12-06 21:45 IST", but the
   session ended about 16:10 UTC, which is about 21:40 IST, so the line is about 5 minutes ahead (clock estimated, not
   read; the friction log has this same mistake in 3 rows, 27, 28 and 29 Nov). Run `TZ=Asia/Kolkata date` and write the real time.
3. Check the sizes, which were not measured: always-loaded text is capped at 8192 bytes by `.claude/kit/budget.json`
   (rule E3), and the patch adds 774 bytes (less 132 removed) to a rule file and 238 to `CLAUDE.md`. The rule files
   in `.claude/rules/` already total 37509 bytes with CLAUDE.md, so which of them are always loaded decides whether the
   cap is crossed. Run `python tools/ci_local.py` once before the push (rule C1); it was not run for this note.
4. Ask the owner the BLOCKED question (shape of the forcing check), then build it and re-run the count:
   `grep -cE '^\| 20.*\| new \|$' docs/process/friction-log.md` (59 expected right after step 1; the number must go down
   once a sweep processes rows).
5. Run the first sweep per rule I4 on the pre-check theme (4 rows above) and write the draft to
   `docs/process/skill-drafts/pre-push-precheck/SKILL.md`, or propose the stronger fix (one script that removes
   worktrees, regenerates `openapi.json` and runs `ruff_ratchet.py`) with the reason. Present it to the owner;
   do not copy it into `.claude/skills/`.

## Not measured, and limits

- Not run: any test, `python tools/ci_local.py`, a markdown or line-length check. Two edited lines are long (the
  improve-skill step 2 line and the D-13 line in the standing direction); whether a length check exists and flags
  them was not looked up.
- Not read: `docs/process/runbook.md`, `.claude/kit/GUIDE.md` (the guide must be read before pushing or touching process
  files, per `CLAUDE.md`), `docs/HANDOVER.md`.
- Timers, background jobs and open lanes: none were seen or started in the material this note rests on; the session's
  own state beyond the patch was not available. Per the 28 Nov friction row, check `CronList` for armed timers at the
  start of the next session.
- "58 rows over 9 days" in the session's friction row was re-counted here: 58 rows end in `| new |` before the session
  (one more row starts with "new (owner approval for the setup script)"), so the figure holds.
