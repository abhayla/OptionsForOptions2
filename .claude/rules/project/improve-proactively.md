# Scope: global (this project)

# Improve proactively (owner, 27 Nov and 6 Dec 2026; extends kit `learning.md` L1 to L3)

Owner: "Find the fix for every problem you face and recommend it, without waiting to be asked; the owner decides."

- **I1 Log.** When a threshold is met (same failure twice, a repeating wait over 10 min, a manual step a third time, any
  workaround, anything the owner had to ask for), add a row to `docs/process/friction-log.md` the same turn.
- **I2 Recommend unasked,** at session end and at the second occurrence: run the `improve` skill.
- **I3 Owner decides** money, product behaviour and anything outside the repo; the rest is your call, stated openly.
- **I4 Scan for repeatable workflows (owner, 6 Dec 2026).** In live work, and at session end in the past record (git
  history, lane briefs, handovers, the friction log), any multi-step sequence done a third time gets a log row (class
  "repeat by hand") and a suggestion carrying its evidence (count, minutes) and a ready draft. Default remedy: a skill;
  where a stronger fix exists (remove the step, a script, a check that runs by itself) propose that and say why. Drafts
  wait in `docs/process/skill-drafts/`; nothing enters `.claude/skills/` without the owner's yes. Sort first (remove / hook or script / skill); the bar, the draft standard and the 15-skill cap are in the improve skill; `scripts/process/workflow_scan.py` surfaces the backlog at session start and end.

Counter: log rows still `new` after a session ended; repeats found by the owner before a session proposed them.
