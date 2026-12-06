# live-test-day: cases

Each case is a real past event. Every step of SKILL.md comes from a fix recorded for these cases or from the rule
named in the step; step 3 (the checker script as a gate) is the log's own proposal and is marked `(proposed)` there.

- 2026-12-02 The register sent all 86 rows to the PC with no CLOUD or PC ONLY class, so wording, dialog and
  closed-market checks used PC time and memory on a market day. Source: friction-log row 2026-12-02 "the 2 Dec register
  sent all 86 rows"; register `docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md` (the script run on it
  today prints `rows 86: CLOUD 0, PC ONLY 0, no class 86`). Expected with this skill: step 3 fails the register
  until all 86 rows carry a class, and step 4 walks the CLOUD rows in the cloud first.
- 2026-12-02 The live-day list was first built from the checklist alone; the owner had to ask for test-manager planning
  at 09:30, about 20 minutes of the open without a full plan. Source: friction-log row 2026-12-02 "the live-day test
  list was first built from the checklist alone". Expected with this skill: step 1 builds one register from every
  source the evening before, so the plan exists before the open.
- 2026-12-02 The PC session sat blocked on an owner-only question while the pre-market message waited; found at 09:18,
  about 10 minutes of the open. Source: friction-log row 2026-12-02 "the PC session sat blocked". Expected with this
  skill: step 5 starts a fresh PC session from the written start message and step 8 reads `get_session` within 5
  minutes of each direct message.
- 2026-12-02 The app stack ran as background children of the PC session and died when the run ended (about 11:53 to
  12:55); nothing watched two open paper trades for an hour of live market. Source: friction-log row 2026-12-02 "the
  PC's app stack"; commit 061fa351 (`git show --stat 061fa351`). Expected with this skill: step 6 starts the stack
  detached with its own logs, and step 8's 30-minute `get_session` read finds a dead session in at most 30 minutes.
- 2026-12-02 The PC ended its turn at 14:07 to "wait for 14:30" and sat idle 45 minutes; the coordinator found it at
  14:52. Source: friction-log row 2026-12-02 "the PC session ended its turn at 14:07". Expected with this skill: step 9
  forbids ending a turn to wait for a time and runs a background timer.
- 2026-12-02 The coordinator told the owner "issue 876 reproduced" from one read of Alerts; a re-read 8 minutes later
  found the row and the claim was withdrawn (commit 8ad80208). Source: friction-log row 2026-12-02 "reported issue 876
  reproduced". Expected with this skill: step 10 needs two reads one minute apart before any alert or money claim.
- 2026-12-02 About 7 findings were pushed one by one by 10:45, each running full CI on PR 722 and waking the
  coordinator, which reported each result to the owner. Source: friction-log row 2026-12-02 "on the live day the
  coordinator pushed each finding at once". Expected with this skill: step 12 commits locally and sends once an hour.
- 2026-11-28 Round 1 ran 75 checks on the PC; 16 of 33 failing or partial rows were plan faults, and memory fell to
  1.7 GB of 15.7 GB. Source: friction-log row 2026-11-28 "Round 1 ran cloud-provable checks on the owner's PC";
  `.claude/rules/project/cloud-first-testing.md` (real case line). Expected with this skill: steps 2 to 4 class the
  rows and walk the plan in the cloud first, and step 7 caps the PC cross-check sample at ten.
- 2026-11-04 Live day GC-IC1 step 9: three live fixes were pulled into the test machine during the day, and the speed
  fix was proven by measuring before and after (4.6 s, 34.0 s stall, 1.4 s before; 1.6 s, 1.3 s, 1.6 s after).
  Source: `docs/process/session-handover-2026-11-04-gcic1-liveday.md` (table rows "Live fix 1" to "D3");
  `.claude/skills/lanes/SKILL.md` section "A live test day". Expected with this skill: step 14 makes that
  measure-before-and-after PULL order the standard shape.

Not read: the 2026-11-27 hotfix day (Lane U, commit f61f7935): only its file list (`git show --stat`) was read.
