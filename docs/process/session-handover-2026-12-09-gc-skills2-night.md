# Session handover 2026-12-09 (night): GC-SKILLS2 (unseen verdicts for skills 3 to 8, tool work)

Goal: improve the six not-yet-good skills and the runner that scores them (`docs/process/skills-improve-plan-2026-12-07.md`)
Standing-direction step: skill improvement as set in `docs/process/standing-direction.md`
Branch: claude/gc-skills2-improve (draft PR #903); this note is committed on gc-skills2-h2 and again on gc-skills2-h3 (not pushed)
Head: c0d29fb344cacae4034d4606f8abe03b037c4d20 (`git rev-parse c0d29fb34`; PR #903 head; the handover commit sits on top of it; CI green on it, as reported by the main session)
PR #903: open, draft (gh pr view 903); waits for: the owner's answers in docs/process/owner-questions-2026-12-09.md; CI green on c0d29fb34 (api, domain-tests, coverage, changes, close-keywords)
Commits since the first handover: 17 (`git log --oneline 0f906f052..c0d29fb34`)
Earlier handover: `docs/process/session-handover-2026-12-08-gc-skills2.md`; questions: `docs/process/owner-questions-2026-12-09.md`

## What is bad (read this first)

- Tuning did not carry over. Across six skills (3 to 8) the gains on the open tuning cases did not hold on new real cases:
  skill 3 0.82 open, 0.69 unseen-v2; skill 4 0.70 open, 0.73 unseen-v2 against 0.82 with no skill; skill 5 0.74 open,
  0.41 unseen; skill 6 0.81 open, 0.44 unseen; skill 8 0.59 open, 0.45 unseen (worse than no skill). Only skill 7 beat
  both the live skill and no skill on unseen cases, and even it missed the written rule (0.79 under 0.80; away lead
  +0.14 under 0.20).
- Skill 4 is worse than no skill on unseen-v2 (0.73 against 0.82). Its audit (`/tmp/claude-0/s/959783440651/scratchpad/ua4b-audit.md`) says 3 statements lose 9
  points (no slot for "local only", a strict DONE rule, merges listed apart) and 4 of 19 statements test faults.
- A project hook refused the first handover write in 30 of 30 skill-4 unseen runs, in both configs (with and without
  the skill), so that score carries a shared fault.
- Skill 8's unseen result (worse than no skill) is not a clean verdict: the Fable review says the comparison was unfair
  (the draft was injected while the live text stayed on disk; the helper case measured the wrong skill).
- Skills 3, 5 and 6 show no lead over no skill on unseen cases (3: 0.69 against 0.67; 5: 0.41 against 0.38; 6: 0.44
  against 0.38). The 8 Dec owner answer "skills 3 and 5 go live into the loop" rests on tuning scores that did not hold.
- Not measured here: the always-loaded rules cap (8192 bytes); the handover lint on this note; CI beyond the head
  c0d29fb34; the feedback loop has never run on a real failure.

## DONE

- PR #903 (draft), head c0d29fb34, CI green on it. Nothing went live and nothing was merged tonight.
- Skills 1 and 2 are live on main (unchanged by the commits in `0f906f052..c0d29fb34`).
- Scores (commit c0d29fb34), recounted from the grading files. open = tuning cases; unseen = new cases written by an independent auditor
  from real sessions. Columns: with the skill / live skill (or old) / without.

| skill | open (with / live-old / without) | unseen (with / live-old / without) | reading |
|---|---|---|---|
| 3 audit-unmerged-branches | 0.82 / - / 0.39 | unseen-v2 0.69 / - / 0.67 | lead not shown; unseen cases fixed in a235cb9e3 |
| 4 write-session-handover | 0.70 / - / 0.58 (5 cases) | unseen-v2 0.73 / - / 0.82 | worse than no skill; 30 of 30 first writes refused by a hook |
| 5 fix-bug-and-all-similar-cases | 0.74 / - / 0.48 | unseen-v1 (5 cases) 0.41 / - / 0.38 | lead not shown; new cases in df96700d9 |
| 6 merge-parallel-session-branches | 0.81 / - / 0.39 (manual-start, injected) | unseen-v1 0.44 / - / 0.38 | lead not shown; 1 of 2 cases shown |
| 7 owner-decision (draft) | 0.77 / 0.51 live / 0.47 | unseen-v1 0.79 / 0.74 live / 0.70 | lead over none +0.08 (+-0.036) shown; better than live on 3 of 4 cases; rule not met (0.79 < 0.80; away lead +0.14 < 0.20) |
| 8 coordinate-parallel-sessions | 0.59 / 0.44 live lanes / 0.38 | unseen-v1 0.45 / 0.47 / 0.55 | worse than no skill; comparison unfair (Fable review); runner fix 1b604989e |

- Tool work tonight (`git log --oneline 0f906f052..c0d29fb34`; 17 commits):
  - 30eacd270 GC-SKILLS2 t8: contained runs get the proxy CA and login files they need (the containment login fix)
  - 18757f180 skill_eval_run: start manual-start skills by name (/<skill> prompt)
  - 247a11aea owner-questions 2026-12-08: record the four night answers
  - c0e9a103a audit-unmerged-branches eval: reword statement 2 (Q3 A), rename file
  - beb3429c1 GC-SKILLS2 n2: gated skill feedback loop (capture, gate, draft skill, run method) (`scripts/process/skill_feedback.py` plus the draft skill)
  - 97e72b94d GC-SKILLS2 n4: skill 4 keeps every fact; format orders, never drops
  - 0b6eed131 GC-SKILLS2 n5: skill 6 changes both reviews mark general
  - 447285301 GC-SKILLS2 t9: by-name runs are loaded only on proof in the stream
  - b9c6b3b2d GC-SKILLS2 t9: feedback gate fails on any drop of an old case and refuses unproven input
  - 43ed5e931 GC-SKILLS2 t9: capture refuses unseen folders by resolved path, case variants and links
  - bbd1ba16a GC-SKILLS2 t9: handover skill: fact check becomes step 14, steps renumbered
  - 3694e6832 GC-SKILLS2 t9: lint fixes (extract skill_loaded_of, line lengths, scan-mark safe test)
  - a235cb9e3 GC-SKILLS2 ac1: unseen cases of skills 3 and 4 fixed and moved to open (audit; `docs/process/skill-evals/AUDIT-2026-12-08.md`)
  - df96700d9 GC-SKILLS2 ac1: new unseen cases for skills 3, 4, 5 from real sessions (9 new cases)
  - c6caeed76 GC-SKILLS2 t10: manual-start skills injected as the slash command would; metadata compares the case prompt
  - 1b604989e GC-SKILLS2 t11: loaded only when the skill under test itself was injected (loaded-proof)
  - c0d29fb34 GC-SKILLS2 n7: skill 7 changes both reviews mark general
- Skill changes applied tonight (only changes both reviews mark general):
  - skill 4 write-session-handover: gather and sweep steps (97e72b94d, bbd1ba16a).
  - skill 6 merge-parallel-session-branches: six changes (`/tmp/claude-0/s/959783440651/scratchpad/review/merge-parallel-session-branches-APPLIED.md`).
  - skill 7 owner-decision (draft): six changes (`/tmp/claude-0/s/959783440651/scratchpad/review/owner-decision-APPLIED.md`; c0d29fb34).
  - skill 8: none applied (only one weak shared item).
- Owner answers of 8 Dec recorded (247a11aea): Q1 to Q4 in `docs/process/owner-questions-2026-12-08.md`.

## PENDING

- Owner answers Q1 to Q9 in `docs/process/owner-questions-2026-12-09.md`. Triggered by: the owner reading it. Approved by: the owner. No issue yet; the main session files it.
- Worktree and scratch cleanup (TTL 48h, F1), carried from the 8 Dec handover: the `gc-skills2-*` worktrees under `.claude/worktrees/` and `eval-pin-*`; scratch under `/var/tmp`. Remove links first; count tracked files before and after. No issue yet; the main session files it.
- Friction rows of 8 and 9 Dec for the `improve` skill pass. No issue yet; the main session files it.
- Harvest issue for the kit gate verifier_inflight_gate in abhayla/Startup-Factory (carried; kit files are never edited here).
- Containment small gaps: issue #904 (deferred).

## BLOCKED

- Everything that would make a skill live or merge PR #903: the owner (Q1 to Q4 of `docs/process/owner-questions-2026-12-09.md`). stays open: every skill go-live and the PR #903 merge until the owner answers. No issue yet; the main session files it.
- Skill 4 audit fixes (Q9) and any new skill 3, 4, 5 tuning: wait for the owner and for new unseen cases. stays open: skill 4 fixes and skill 3, 4, 5 tuning until Q9 is answered and new unseen cases exist. No issue yet; the main session files it.
- Older owner items, still open (no new question): delete the 105 merged branches offered (`docs/process/branch-audit-2026-12-07.md`); decide the 15 unmerged branches; issue #902 (scenario tests fail during market hours); Cloudflare token rotation (no record found where this is written). stays open: each of these until the owner decides it.

## PARKED

- Tuning of skills 3, 4, 5, 6 and 8 until Q1, Q3, Q4 and Q8 are answered (rule B1). Skill 5 stays PARTIAL. no issue yet, the main session files it, title Skills 3 to 8 tuning parked until owner answers 9 Dec questions.

## NEXT

1. Read `docs/process/owner-questions-2026-12-09.md`; follow the owner's answers (record each product answer as a decision row per spec-first R4).
2. If Q2 is yes: replace the live owner-decision skill with the draft (one commit, then the pre-push check; the live-skills pin test `tests/hooks/test_workflow_scan.py` may need a look).
3. If Q4 is yes: fix the skill-8 test side (lane case run with the lanes skill; fair baseline; one fact per statement), then re-measure.
4. Run the handover lint and the 8192-byte rules check on this branch before the push.

## Timers and lanes

- No timers armed that this note knows of. Lanes are the `gc-skills2-*` worktrees under `.claude/worktrees/`; none was checked here.

## Not measured

- Handover lint (`docs/process/skill-drafts/write-session-handover/scripts`) was not run on this note.
- The 8192-byte always-loaded rules cap was not re-checked.
- CI of this branch (docs only; not pushed).
