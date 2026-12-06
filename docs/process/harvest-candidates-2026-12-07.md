# Harvest candidates: kit-owned fixes to file (7 Dec 2026)

This file lists faults in the shared starter package (the kit) that this project found, with their evidence.
The owner files these in the kit repository, abhayla/Startup-Factory, as issues labelled `harvest`.

Kit files are never edited in this project (`.claude/kit/GUIDE.md`, section "Kit files: never edit them in the project").

1. **Helper definitions start their worktree on the default branch**
   - Kit file: `.claude/agents/builder.md`, `.claude/agents/builder-b.md`, `.claude/agents/builder-c.md` (each sets `isolation: worktree`).
   - What goes wrong: a helper's worktree starts on the default branch, not on the session's branch. The first helper of this run stopped at once, so every brief must now tell the helper to fast-forward first.
   - Evidence: `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md`, log row "s02, s03 (started)": "the first stopped at once, its worktree was on main and a hook refused the reset the brief named". Also `docs/process/GC-SKILLS1-ledger.md` (run of 7 Dec 2026, helper runs of s02 and s03).
   - Suggested fix: the definition should fast-forward the helper's worktree to the session branch as its first step.
   - Size: small.

2. **Helper definitions restate lines the brief generator already holds**
   - Kit files: `.claude/agents/builder.md`, `.claude/agents/builder-b.md`, `.claude/agents/builder-c.md`; the shared brief rules are in `.claude/kit/builder-brief.md`.
   - What goes wrong: the same workaround lines are copied into many briefs and definitions, so they drift and must be kept by hand.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, section C9 (line 121): "inflight-gate retry line in 34 files (not in make_brief)". Its table row (line 27) reads: "if git commit is refused by verifier_inflight_gate, retry at most N times". Section C9 is titled "builder agent: gate-retry and quality-bar lines".
   - Suggested fix: move the retry line into `.claude/kit/builder-brief.md` and have the definitions point to it.
   - Size: small.

3. **The kit guard refuses shell text that names kit paths**
   - Kit folder: `.claude/hooks/`. This run's search did not find the exact guard file, so the owner should name it when filing.
   - What goes wrong: the guard refuses a shell command when its text names `.claude`, `tools/`, `spec/requirements`, `.github` or `views`, even when the command only reads. Briefs then carry a workaround line.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, table row (line 37): "kit guard: shell text must not name .claude, tools/, spec/requirements, .github or views" (5 files, "hook workaround"). Section C9 (line 121): "kit-guard shell text 12".
   - Suggested fix: the guard should check what a command does, not the words it names, or the kit should document the allowed read-only forms.
   - Size: medium.

4. **The verifier definition is fixed to the opus model**
   - Kit file: `.claude/agents/verifier.md`, line 4: `model: opus`.
   - What goes wrong: the definition ignores the tier. The kit's own routing file sets the Tier B checker to sonnet, but this project routes checks to Sonnet, so every brief must override the model.
   - Evidence: `.claude/agents/verifier.md` line 4 (`model: opus`); `.claude/kit/model-routing.yaml` lines 56 to 59 (Tier B checker, sonnet) and lines 87 to 90 (Tier A checker, the one Opus verifier). `docs/process/GC-SKILLS1-ledger.md`, rows s01 to s05: "verifier helper (Sonnet)".
   - Suggested fix: remove the fixed model from `verifier.md` and take the model from the tier in `model-routing.yaml`.
   - Size: small.

5. **The verifier definition lacks the read-only worktree steps**
   - Kit file: `.claude/agents/verifier.md`.
   - What goes wrong: the steps for a read-only worktree live in a project file, so each brief copies them again.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, section C8 (lines 116 to 118): "verifier.md carries the JSON block and the never-write rule but not the worktree steps"; "Remedy: `agent-definition` (verifier.md is kit-owned: harvest issue)". The steps are in `docs/process/verifier-brief.md`.
   - Suggested fix: copy the read-only worktree steps into `verifier.md`.
   - Size: small.

6. **Helper worktrees are created inside the checkout and break the lint ratchet**
   - Kit files: `.claude/agents/builder.md`, `.claude/agents/builder-b.md`, `.claude/agents/builder-c.md` (`isolation: worktree`). The ratchet that counts the files is a project script, `scripts/ruff_ratchet.py`, not a kit file.
   - What goes wrong: helper worktrees sit under `.claude/worktrees/` inside the checkout, so the ratchet counts every file more than once. The push check then fails, so the check had to run from a separate worktree outside the checkout.
   - Evidence: `docs/process/friction-log.md`, row dated 2026-12-05 (line 98): "builder worktrees made ruff count every rule 5x". The run of 7 Dec reported the count "rose 1 -> 3" in this run's brief; a search of `docs/process/GC-SKILLS1-ledger.md` and `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md` did not find that line.
   - Suggested fix: create helper worktrees outside the checkout, or have the kit's guidance exclude `.claude/worktrees/` from counts.
   - Size: medium.

7. **Kit rules that are procedures (1,321 bytes)**
   - Kit files: `.claude/rules/kit/evidence-and-proof.md` (E5), `.claude/rules/kit/run-discipline.md` (B1, B2, F1), `.claude/rules/kit/spec-first.md` (R4).
   - What goes wrong: these always-loaded rules hold step-by-step procedures. The always-loaded text is over its 8192-byte cap by 1,445 bytes, so the procedures should move into skills.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, lines 192 to 196 ("Kit-owned (harvest issue, not local)": E5 275, B1 327, B2 155, F1 190, R4 374; subtotal 1321) and line 17 (over the cap by 1445). `docs/process/skills-plan-2026-12-06.md`, section 8: "1,321 bytes of kit rules are procedures; that is a harvest issue".
   - Suggested fix: move each procedure into a skill and keep one line in the rule.
   - Size: medium.

Checked and not listed:
- The lupa package check: `requirements-dev.txt` line 6 pins `lupa==2.8`, and `scripts/orchestrator/tools_present.py` omits it. That file is project code, not in the kit list in `.claude/kit/GUIDE.md`, so no kit file was confirmed. Source: `docs/process/improve-pass-2026-12-06.md`, row L64. Owner to confirm whether the kit ships this check.
- Recommendation 10 (move the scan, sort, draft and approve loop into the kit by 2026-12-20): a request to file, not a fault. Source: `docs/process/session-handover-2026-12-06-workflow-scan.md`, line 28.

Recorded as deferred items under run-discipline C4 (task s51 of goal contract GC-SKILLS1).
