# s40 moves: text moved, not dropped

Rows 1: the removed clauses were already carried by the improve skill (read only). Row 2: enforced by scripts/orchestrator/pr_close_check.py (KEYWORD line 21, WHOLE_LINE line 26, exit 1 line 11; `python -m pytest tests/test_pr_close_check.py -q`: 39 passed); the one-line statement already stood in the runbook, nothing added. Rows 3: runbook line 95 added (domain test line was absent; ci_local and db_run were present at lines 143 and 190, now joined by line 95). No clause was kept in the rule for want of a home.

| cut | removed text | removed from | new home file:line | grep key phrase |
|---|---|---|---|---|
| 1 | same failure twice | improve-proactively.md | .claude/skills/improve/SKILL.md:13 | SECOND time |
| 1 | a repeating wait over 10 min | improve-proactively.md | .claude/skills/improve/SKILL.md:14 | wait over 10 minutes |
| 1 | a manual step a third time | improve-proactively.md | .claude/skills/improve/SKILL.md:15 | manual step done a THIRD time |
| 1 | any workaround | improve-proactively.md | .claude/skills/improve/SKILL.md:16 | Any workaround |
| 1 | anything the owner had to ask for | improve-proactively.md | .claude/skills/improve/SKILL.md:17 | owner had to ask |
| 1 | live or in the past record | improve-proactively.md | .claude/skills/improve/SKILL.md:18 | in the past record |
| 1 | a skill by default, a stronger remedy when one exists | improve-proactively.md | .claude/skills/improve/SKILL.md:26 | stronger kind above it |
| 1 | The owner approves each skill. | improve-proactively.md | .claude/skills/improve/SKILL.md:43 | only on the owner's yes |
| 2 | No fix/close/resolve before `#N` in a PR or commit unless the whole issue is done (`Fixes #N` line). | CLAUDE.md | docs/process/runbook.md:176 | Never put fix/close/resolve before `#N` |
| 3 | Pre-push: `python tools/ci_local.py`. | CLAUDE.md | docs/process/runbook.md:95 | pre-push `python tools/ci_local.py` |
| 3 | Domain test: `python -m pytest tests/<file>.py -k <name>`. | CLAUDE.md | docs/process/runbook.md:95 | tests/<file>.py -k <name> |
| 3 | DB test, one file only (host serves prod): `python scripts/orchestrator/db_run.py ...tests_app/<file>.py` | CLAUDE.md | docs/process/runbook.md:95 | one DB test file only, because the host also serves prod |

## grep hits

- `grep -n -F "SECOND time" .claude/skills/improve/SKILL.md` -> 13:- The same failure or mistake a SECOND time.
- `grep -n -F "wait over 10 minutes" .claude/skills/improve/SKILL.md` -> 14:- Any wait over 10 minutes that repeats.
- `grep -n -F "manual step done a THIRD time" .claude/skills/improve/SKILL.md` -> 15:- Any manual step done a THIRD time.
- `grep -n -F "Any workaround" .claude/skills/improve/SKILL.md` -> 16:- Any workaround.
- `grep -n -F "owner had to ask" .claude/skills/improve/SKILL.md` -> 17:- Any time the owner had to ask for something the session could have proposed.
- `grep -n -F "in the past record" .claude/skills/improve/SKILL.md` -> 18:- Any multi-step sequence found a THIRD time in the past record (git history, lane briefs, handovers, this log) at the
- `grep -n -F "stronger kind above it" .claude/skills/improve/SKILL.md` -> 26:   stronger kind above it when one works, and say why (owner, 6 Dec 2026).
- `grep -n -F "only on the owner's yes" .claude/skills/improve/SKILL.md` -> 43:   only on the owner's yes (owner, 6 Dec 2026).
- `grep -n -F "Never put fix/close/resolve before `#N`" docs/process/runbook.md` -> 176:- PR body: the Spec-deviation block (`Class: none` is valid). Never put fix/close/resolve before `#N` except a whole
- `grep -n -F "pre-push `python tools/ci_local.py`" docs/process/runbook.md` -> 95:Commands (moved from CLAUDE.md): pre-push `python tools/ci_local.py`; one domain test `python -m pytest tests/<file>.py -k <name>`; one DB test file only, because the host also serves prod: `python
- `grep -n -F "tests/<file>.py -k <name>" docs/process/runbook.md` -> 95:Commands (moved from CLAUDE.md): pre-push `python tools/ci_local.py`; one domain test `python -m pytest tests/<file>.py -k <name>`; one DB test file only, because the host also serves prod: `python
- `grep -n -F "one DB test file only, because the host also serves prod" docs/process/runbook.md` -> 95:Commands (moved from CLAUDE.md): pre-push `python tools/ci_local.py`; one domain test `python -m pytest tests/<file>.py -k <name>`; one DB test file only, because the host also serves prod: `python

## BUDGET lines
- before: WARN: BUDGET: always-loaded text 9637 bytes (CLAUDE.md 2603 + rules 7034) over the 8192 cap
- after: WARN: BUDGET: always-loaded text 9029 bytes (CLAUDE.md 2224 + rules 6805) over the 8192 cap (still over by 837; not under the cap)

## Bytes (wc -c)
- CLAUDE.md: 2603 -> 2224 (cut 2 and 3: -379)
- improve-proactively.md: 997 -> 768 (cut 1: -229)
