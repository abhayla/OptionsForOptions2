# Skill drafts

Drafts of project skills wait here, one directory each: `<name>/SKILL.md` plus `<name>/cases.md` (at least three dated
real cases, lines starting `- 20`). Nothing here is active; Claude Code loads only `.claude/skills/`.

- Check every draft: `python scripts/process/workflow_scan.py --check-drafts` (one PASS or FAIL line each, exit 1 on a FAIL).
- A draft folder named like a live skill under `.claude/skills/` is a working copy: it is held to the live skill's loading setting (a missing `disable-model-invocation` key prints a `NOTE` line, not a FAIL; dropping a key the live skill has is a FAIL); the owner decides that setting.
- The owner approves each draft; a draft is never moved on a session's own say-so.
- An approved draft moves to `.claude/skills/<name>/` (cap: 15 project skills). The standard is in
  `.claude/skills/improve/SKILL.md`, section "Repeated workflows".
- The backlog line shown at session start and end: `python scripts/process/workflow_scan.py --summary`.
