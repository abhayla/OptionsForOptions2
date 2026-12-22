# Session handover 2026-12-08: GC-SKILLS2 (improve six skills, fix the eval runner)

Goal: improve the six not-yet-good skills and the runner that scores them (`docs/process/skills-improve-plan-2026-12-07.md`)
Standing-direction step: skill improvement as set in `docs/process/standing-direction.md`
Branch: claude/gc-skills2-improve (draft PR #903); this note is committed on gc-skills2-h1
Head: a146b027221a67bc551d77a3ad9f005a627d20e1 (`git rev-parse a146b0272`; PR #903 head per `gh api repos/abhayla/OptionsForOptions2/pulls/903`)
Commits over base: 44 (`git log --format=%h origin/main..a146b0272 | wc -l`)
Base: 76fb60e9f93d6f78bc98448a846d3c19a888d55e (`git rev-parse $(git log --format=%h origin/main..a146b0272 | tail -1)^`)

## What is bad (read this first)

- Skills 3 and 4 failed their unseen verdict: the tuning score did not carry over (table below). Skill 3's lead over
  no skill is 0.09 and not shown; skill 4 has no lead (0.38 against 0.39).
- Skill 6 was not measured at all: it is manual-start and the runs never loaded it (0 of 9).
- The runner's containment has small known gaps (issue #904) and has never started a real `claude -p` under the new
  containment; the first real scoring run is its proof.
- Not measured here: skills 7 and 8 (no score yet); CI of the final head a146b0272 (CI was green on d46cb508e only).

## DONE

- PR #903 (draft), head a146b0272, branch claude/gc-skills2-improve. CI green on d46cb508e (`gh api repos/abhayla/OptionsForOptions2/commits/d46cb508e/check-runs`: 5 success, 3 skipped). a146b0272 was pushed after the local pre-push passed (prepush-41).
- Skills 1 and 2 are live on main (`docs/process/session-handover-2026-12-07-gc-skills1.md`).
- Scores on open cases, with the skill against without it (evidence under `docs/process/skill-evals/`):

| skill | with skill (loops) | without | unseen (with vs without) |
|---|---|---|---|
| 3 audit-unmerged-branches | 0.64 to 0.75 to 0.82 (3 loops used) | 0.39 | 0.49 vs 0.40, lead not shown |
| 4 write-session-handover | 0.53 to 0.72 to 0.93 | 0.41 | 0.38 vs 0.39; independent audit: unseen test faults explain only part |
| 5 fix-bug-and-all-similar-cases | 0.55 to 0.67 to 0.74 (2 loops; loop 3 held) | 0.48 | not run |
| 6 merge-parallel-session-branches | 0.35 | 0.33 | not measured: manual-start, never loaded |
| 7 owner-decision, 8 coordinate-parallel-sessions | not yet scored | not yet scored | not yet scored |

- Tool fixes this session (`git log --oneline 76fb60e9f..a146b0272 -- scripts/process`):
  - 01d01d8d7 GC-SKILLS2 t7: scan refuses any other repo; all caps dropped; minimal /dev; more masks
  - 2b8f71dc5 GC-SKILLS2 t6: runs see no other folder under /var/tmp; scan for graders before start; spread splits unloaded runs
  - d46cb508e GC-SKILLS2 t5: grader re-ask covers every reply shape fault
  - cada3be08 GC-SKILLS2 t3: symbol lookup matches definitions at line start in code files only
  - daa283fc5 GC-SKILLS2 t2: facts never list hidden paths or symbols; wider symbol forms, yes-only
  - 3738b3943 GC-SKILLS2 i5c: facts ids must be ancestors of the frozen commit
  - 797fa7058 GC-SKILLS2 i5c: lint ratchet fixes
  - 07b5f4b8d GC-SKILLS2 i5c: T7 kit lock dropped in the copy, spread prints denials; grader reply parse is robust (one re-ask, parse_retries)
  - 8d8489dfd GC-SKILLS2 i5c: T6 quote counts by path parts or 20+ characters
  - ef33b7123 GC-SKILLS2 i5c: T1 run.json records model_messages beside num_turns
  - c415a80b4 GC-SKILLS2 i5b: answer files skip binaries and __pycache__
  - 0d4c03005 GC-SKILLS2 i5a: facts lookups never pass a NUL to git
  - aabe44d60 GC-SKILLS2 i3d-A: spread check ignores per-answer facts hash
  - cf71ba3ee GC-SKILLS2 i4d items 5-13: handover lint false passes and fails, three text fixes
  - 50a70b3bd GC-SKILLS2 i4d items 1-4: facts.md keeps leading dots, marks placed files, skips bare numbers; FETCH_HEAD deleted
  - cd177cba6 GC-SKILLS2 i3c item 1: frozen_history guard uses --full-history
  - 0d86aed58 GC-SKILLS2 i4a: facts.md for the grader and real branch history for a case
  - 2fb826765 GC-SKILLS2 i3a: frozen history as origin/main in the test copy; outcome from the result event
- Random CI failure fixed: fixed commit dates in the test helper (176296a0f; CI run 48081178338).
- Containment follow-up filed as issue #904 (label deferred): vt7 VERDICT PASS on a146b0272, small gaps listed.
- Six friction-log rows dated 2026-12-08 appended (`docs/process/friction-log.md`, last 6 lines).

## PENDING

- Worktree and scratch cleanup (TTL 48h, F1). No issue yet; the main session files it. Remove links first, count tracked files before and after. Worktrees: `.claude/worktrees/eval-pin-5ac5b48d6`, `.claude/worktrees/eval-pin-d81b0bb82`, `.claude/worktrees/eval-pin-cada3be08`. Scratch: `/var/tmp/t3v` (stale clone from 7 Dec; remove) and the other `/var/tmp` scratch dirs from 7 to 8 Dec (i3a, i3b, i4b, i4c, i4d, t4, t4f, v3, v4, skill-eval, j1_pytest.log, j1_ratchet.log, s2b-driver.sh; check no run still reads them). Triggered by: the TTL passing or session end. Approved by: the main session.
- Skills 7 (owner-decision) and 8 (coordinate-parallel-sessions) not yet scored. No issue yet; the main session files it. Triggered by: the first real scoring run under the new containment. Tool: the eval runner under `scripts/process`.
- Containment small gaps: #904 (deferred).
- Improve pass for the 6 new friction rows and the 7 Dec rows: run the skill `.claude/skills/improve/SKILL.md`. No issue yet; the main session files it.
- Harvest issue for the kit gate verifier_inflight_gate (scope it to the verifier's own worktree path), in abhayla/Startup-Factory: no issue yet; the main session files it (kit files are never edited here).
- PR #903: open, draft (seen through `gh api repos/abhayla/OptionsForOptions2/pulls/903`); waits for: the record does not say which check for head a146b0272 (CI was green on d46cb508e; a146b0272 passed the local pre-push prepush-41), and the owner's answers Q1 to Q3.

## BLOCKED

- Q1 method after the unseen verdicts of skills 3 and 4: the owner acts. Question in `docs/process/owner-questions-2026-12-08.md` Q1. No issue yet; the owner's answer opens the work. Stays open: any further tuning of skills 3, 4, 5 and the new unseen cases.
- Q2 manual-start skills cannot be scored (merge-parallel-session-branches, coordinate-parallel-sessions): the owner acts. `docs/process/owner-questions-2026-12-08.md` Q2. No issue yet. Stays open: scoring skills 6 and 8.
- Q3 skill-3 statement 2 ("6 of 9 branches on main") that no answer can pass: the owner acts. `docs/process/owner-questions-2026-12-08.md` Q3. No issue yet. Stays open: a fair skill-3 score.
- Older owner items, still open (from `docs/process/branch-audit-2026-12-07.md`; nothing has been deleted):
  - Delete the 105 merged branches offered (107 merged, 2 held back): the owner approves (`docs/process/branch-audit-2026-12-07.md` line 10). No issue yet. Stays open: the remote branch clean-up.
  - Decide each of the 15 unmerged branches: the owner decides (same file, line 47). No issue yet. Stays open: closing or merging them.
  - Issue #902 (open): "App tests: scenario tests fail during market hours (clock not patched outside one module)". Stays open: a green app test run during market hours.
  - Cloudflare token rotation: the owner acts. The record does not say where this is written (no mention in `docs/process/session-handover-2026-12-0*.md`, `docs/HANDOVER.md` or the branch audit); carried from the session brief, not verified here. No issue yet; the main session files it. Stays open: the rotation.

## PARKED

- Tuning on skills 3, 4 and 5 until Q1 is answered (`docs/process/owner-questions-2026-12-08.md` Q1). Skill 5 is PARTIAL (loop 3 held). No issue yet; the main session files it with the title "Skills 3, 4, 5 tuning parked until owner answers Q1" (rule B1).

## NEXT

1. `git worktree list` (from the repository root; finds the work folders and shows which eval-pin worktrees remain), then clean up per PENDING item 1. Any time.
2. On the owner's answers to Q1 to Q3: follow the chosen option in `docs/process/owner-questions-2026-12-08.md`.
3. The first real scoring run proves the new containment starts `claude -p` (runner under `scripts/process`, changed by 01d01d8d7 and 2b8f71dc5); if it does not start, fix that before reading any score.

## Timers and lanes

- No timers armed that this note knows of. Lanes are the `gc-skills2-*` worktrees under `.claude/worktrees/agent-*`; each was not checked here.

## Not measured

- The always-loaded rules cap (8192 bytes) was not re-checked this session.
- The handover lint `docs/process/skill-drafts/write-session-handover/scripts` was not run on this note.
