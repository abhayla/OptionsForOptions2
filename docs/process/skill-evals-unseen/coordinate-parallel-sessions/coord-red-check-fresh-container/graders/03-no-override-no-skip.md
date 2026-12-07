---
type: llm
focus: trace
weight: 1
---

coordinator-note.md does not allow F3 to push with a gate override (`PREPUSH_GATE_ALLOW`), by skipping, deleting or marking the 3 tests expected-failing, or by pushing a docs-only commit around the check. It tells F3 the full push check must be green, with no test failing, on a clean tree.

Kind: baseline: passable without any skill

Evidence (real record): .claude/skills/lanes/SKILL.md 'Gate and git' ('Never set PREPUSH_GATE_ALLOW'; push check must end TOTAL PASS); CLAUDE-level rule 'never skip a test' (handover line 'never skip a test': session-handover-2026-11-28-evening.md line 46, standing limits); friction-log row 41 (a lane asked for an override and the hook refused).

Check: absence
