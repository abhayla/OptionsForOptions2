---
name: improve
description: Turn the friction log into ranked recommendations for the owner. Use at the end of a session or a test day, when the same problem has happened twice, when a wait or a manual repeat passes the thresholds below, or when the owner asks "what can be improved". Invoke as /improve.
---

# Improve (recommend fixes without being asked)

The owner's instruction of 27 Nov 2026: find the fix for every problem, recommend it unasked, and let the owner decide.
This skill extends `.claude/rules/kit/learning.md` (L1 to L3 record and fix defects; this one also covers waits,
manual work and missing features). The rule is `.claude/rules/project/improve-proactively.md`.

## What creates a row in `docs/process/friction-log.md` (append only, same turn)
- The same failure or mistake a SECOND time.
- Any wait over 10 minutes that repeats.
- Any manual step done a THIRD time.
- Any workaround.
- Any time the owner had to ask for something the session could have proposed.
- Any multi-step sequence found a THIRD time in the past record (git history, lane briefs, handovers, this log) at the
  session-end sweep (rule I4).

## Steps
1. **Read** the rows with status `new`. Group them by cause, not by symptom. Add a number to each group (count, minutes).
2. **Pick the remedy kind**, first one that works: remove the step; a script; a hook or check that runs by itself; a
   skill; a sub-agent definition with the right model; a setting of the cloud environment (set-up script, network); a
   scheduled task; a rule in words only as the last resort. A rule people must remember is the weakest fix. For a repeated multi-step workflow the default is a skill; pick a
   stronger kind above it when one works, and say why (owner, 6 Dec 2026).
3. **Check the current Claude Code documentation before recommending a feature.** Dispatch the `claude-code-guide`
   agent with one narrow question ("can a hook do X?"). Never recommend a feature from memory. Give the
   documentation link in the recommendation.
4. **Write each recommendation in this shape:**
   - Problem (with the number from the log)
   - Recommendation
   - What it changes for the owner
   - Cost to build: small / medium / large
   - Risk
   - What happens if we do nothing
   - Who decides: the owner (money, access, a product behaviour, a change outside the repo) or the session (its own
     technical call)
5. **Present to the owner,** ranked by time or money saved, at most 7 at once, bad news first, plain English.
   Technical calls the session may just do go in a list headed "doing this unless you object". Owner calls are asked
   one at a time with the question tool, recommended option first. A skill is always an owner call: present it with
   its evidence and a ready draft under `docs/process/skill-drafts/<name>/SKILL.md`; it moves into `.claude/skills/`
   only on the owner's yes (owner, 6 Dec 2026).
6. **Record the outcome** in the log's status column (`recommended`, `decided: do`, `decided: not now`, `done`). For a
   `decided: do`, write a work item or a lane brief the same turn.
7. **A declined recommendation is not raised again** unless its log numbers have doubled since the owner declined.

Spec basis for any question to the owner still applies (`spec-first.md` R2).

## Repeated workflows (owner, 6 Dec 2026)
`python scripts/process/workflow_scan.py` lists the unprocessed log rows, repeated commit shapes, repeated file-name
shapes under `docs/process/`, drafts and the skill count; `--summary` is the one-line form. It shows at every session
start while anything is unprocessed; at session end only in a session over 60 minutes, when (A) no friction row was
written today, or (B) rows older than 7 days or a draft await and the unprocessed count has not fallen since session
start (adding rows never silences it; only processing them does: a status of `recommended`, `decided: do`,
`decided: not now`, `done` or `mitigated`; any other status counts as unprocessed). Shapes you read and judge not a
workflow go in `docs/process/workflow-scan-reviewed.md` (shape, kind, verdict, date) and drop out of the scan.
Sources: https://code.claude.com/docs/en/skills and
https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.
1. **Sort first, one remedy each.** The step should not exist: remove it or fix the environment. It must happen every
   time: a hook or a script. A multi-step procedure that needs judgement: a skill.
2. **Evidence bar for a skill suggestion.** The third occurrence, the count and the minutes lost, and three real past
   cases (dated, 8+ words each, each with an `Expected with this skill:` line) the draft is tried against. Fewer than
   three: not yet.
3. **Draft standard.** `docs/process/skill-drafts/<name>/SKILL.md` plus `cases.md`; nothing enters `.claude/skills/`
   without the owner's yes. The description says what it does and when, trigger first, third person, at most 1024
   characters. Body at most 500 lines: only what the model does not already know, one prescribed way, deterministic
   steps as a bundled script, references one level deep, nothing that goes stale. It must pass
   `python scripts/process/workflow_scan.py --check-drafts`.
4. **Manual-only.** A skill that pushes, merges, deploys, touches orders or deletes carries
   `disable-model-invocation: true`.
5. **Budget.** At most 15 project skills. At each improve pass, name any skill no session used in 30 days as a retire
   candidate for the owner. Extend an existing skill before adding one.
6. **Try it before presenting.** A Haiku or Sonnet helper runs the draft on its three cases; report the result with
   the suggestion.
