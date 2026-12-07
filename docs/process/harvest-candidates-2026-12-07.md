# Harvest candidates: kit-owned fixes to file (7 Dec 2026)

This file lists faults in the shared starter package (the kit) that this project found, with their evidence.
The owner files these in the kit repository, abhayla/Startup-Factory, as issues labelled `harvest`.

Kit files are never edited in this project (`.claude/kit/GUIDE.md`, section "Kit files: never edit them in the project").

1. **Helper worktrees start on the default branch, not the session branch**
   - Kit files: `.claude/agents/builder.md`, `.claude/agents/builder-b.md`, `.claude/agents/builder-c.md` (each sets `isolation: worktree`).
   - What goes wrong: a helper's worktree starts on the default branch. Every brief then had to tell the helper to bring its copy up to the session's branch before starting. The first helper of the run stopped at once.
   - Evidence: `docs/process/friction-log.md`, row dated 2026-12-07 (the first row of this run's set): "Helper worktrees started on the default branch, not on claude/gc-skills1". Also `docs/process/skill-evals/GC-SKILLS1-proofs/usage.md`, log row "s02, s03 (started)": "the first stopped at once, its worktree was on main".
   - Suggested fix: the definition should bring the helper's copy up to the session's branch as its first step.
   - Size: small.

2. **The kit guard refuses shell text that names kit paths**
   - Kit folder: `.claude/hooks/`. This run's search did not identify the exact guard file, so the owner should name it when filing.
   - What goes wrong: a guard refuses a shell command whose text names `.claude`, `tools/`, `spec/requirements`, `.github` or `views`, so briefs carry a workaround line.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, table row (line 37): "kit guard: shell text must not name .claude, tools/, spec/requirements, .github or views" (5 brief files, labelled "hook workaround"). Section C9 (line 121) counts "kit-guard shell text 12".
   - Suggested fix: the guard should judge what a command does, not the words it names, or the kit should document the read-only forms that pass.
   - Size: medium.

3. **The verifier definition is fixed to the opus model**
   - Kit file: `.claude/agents/verifier.md`, line 4: `model: opus`.
   - What goes wrong: the definition ignores the tier. This project's contract routes independent checks to Sonnet and forbids Opus, so every check of this run had to name the model. The kit's own routing file sets the Tier B checker to sonnet.
   - Evidence: `.claude/agents/verifier.md` line 4; `docs/process/goal-contract-GC-SKILLS1-2026-12-07.md`, section 0, rule 3 (lines 62 to 64: independent checks go to the `verifier` type "with the model set to Sonnet. Opus is" not allowed); `docs/process/friction-log.md`, row dated 2026-12-07 ("every verifier call had to pass model sonnet explicitly"); `.claude/kit/model-routing.yaml` lines 56 to 59 (Tier B checker, sonnet).
   - Suggested fix: remove the fixed model from `verifier.md` and take the model from the tier in `model-routing.yaml`.
   - Size: small.

4. **The verifier definition lacks the read-only worktree steps**
   - Kit file: `.claude/agents/verifier.md`.
   - What goes wrong: the steps for a read-only worktree are not in the definition, so each brief copies them in.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, section C8 (lines 116 to 118): "verifier.md carries the JSON block and the never-write rule but not the worktree steps"; "Remedy: `agent-definition` (verifier.md is kit-owned: harvest issue)". The steps are in the project file `docs/process/verifier-brief.md`.
   - Suggested fix: copy the read-only worktree steps into `verifier.md`.
   - Size: small.

5. **Helper worktrees inside the checkout made the style-warning count triple**
   - Kit files: `.claude/agents/builder.md`, `.claude/agents/builder-b.md`, `.claude/agents/builder-c.md` (`isolation: worktree`). The count check itself is a project script, `scripts/ruff_ratchet.py`, not a kit file.
   - What goes wrong: helper worktrees sit under `.claude/worktrees/` inside the checkout. The check that the number of style warnings never rises then failed, with counts that rose, for example `UP041 rose 1 -> 3`, and `95 rule(s) rose`; the pre-push run stops.
   - Evidence: `docs/process/friction-log.md`, row dated 2026-12-07, which quotes the lines "ruff ratchet: UP041 rose 1 -> 3" and "ruff ratchet: FAIL, 95 rule(s) rose". The 5 Dec row in the same file (line 98: "builder worktrees made ruff count every rule 5x") is the same fault seen before.
   - Suggested fix: create helper worktrees outside the checkout, or have the kit's guidance exclude `.claude/worktrees/` from the counts.
   - Size: medium.

6. **Kit rules that are procedures (1,321 bytes)**
   - Kit files: `.claude/rules/kit/evidence-and-proof.md` (E5), `.claude/rules/kit/run-discipline.md` (B1, B2, F1), `.claude/rules/kit/spec-first.md` (R4).
   - What goes wrong: these always-loaded rules hold step-by-step procedures. The always-loaded text is over its 8192-byte cap by 1,445 bytes, so the procedures should move into skills.
   - Evidence: `docs/process/skills-research-2026-12-06/deep-scan.md`, lines 192 to 196 ("Kit-owned (harvest issue, not local)": E5 275, B1 327, B2 155, F1 190, R4 374; subtotal 1321) and line 17 (over the cap by 1445). `docs/process/skills-plan-2026-12-06.md`, section 8: "1,321 bytes of kit rules are procedures".
   - Suggested fix: move each procedure into a skill and keep one line in the rule.
   - Size: medium.

Checked and not listed:
- Builder retry line ("if git commit is refused by verifier_inflight_gate, retry at most N times"): the deep scan (`docs/process/skills-research-2026-12-06/deep-scan.md`, line 121) says it is in 34 brief files and proposes "builder*.md kit-owned" as the fix. Searched this run: `.claude/agents/builder.md`, `builder-b.md`, `builder-c.md` and `.claude/kit/builder-brief.md` do not contain it. So no kit file was found to hold it, and the owner should check the kit's brief template before filing.
- The lupa package check: `requirements-dev.txt` line 6 pins `lupa==2.8`, and `scripts/orchestrator/tools_present.py` omits it. That file is project code, not in the kit list in `.claude/kit/GUIDE.md`, so no kit file was confirmed. Source: `docs/process/improve-pass-2026-12-06.md`, row L64.
- Recommendation 10 (move the scan, sort, draft and approve loop into the kit by 2026-12-20): a request to file, not a fault. Source: `docs/process/session-handover-2026-12-06-workflow-scan.md`, line 28.

Recorded as deferred items under run-discipline C4 (task s51 of goal contract GC-SKILLS1).
