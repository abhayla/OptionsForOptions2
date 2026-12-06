---
name: live-test-day
description: Runs a live market test day on the owner's test machine (the PC): builds and classes the test register, walks cloud-provable rows first, starts the PC session and app stack, keeps the 30-minute watch, and closes with counts. Use when preparing, running or closing a live test day or a PC test round, because the market window is short and cannot be repeated. Manual only.
disable-model-invocation: true
---

# Live test day

The PC (the owner's own machine) is needed only for what the cloud cannot prove (rule
`.claude/rules/project/cloud-first-testing.md`, T1 to T7). The market window is short, so every step before the open
is about not spending it. Paper only unless the owner says otherwise in words that day. A submitted order is not an
executed order; never retry one automatically.

## Before the open (evening before, or first hour)
1. Build ONE register from every source: the last test plan, the owner's checklist, open issue comments, the previous
   day's "after" handover. One row per check, with an id (`TR-001`), source, steps as a user on screen, expected
   result, what it needs, whether it touches money, status, evidence. Do not start from the checklist alone.
2. Add a `Class` column. Every row is `CLOUD` or `PC ONLY`, with the reason in one phrase (T1). PC ONLY means it needs
   the owner's real data, his machine, a broker session or the live feed (T3). Everything else is CLOUD (T2).
3. (proposed) Run the checker and fix every row it names:
   `python docs/process/skill-drafts/live-test-day/scripts/check_register.py <register file>`
   (after approval the path is `.claude/skills/live-test-day/scripts/check_register.py`). Exit 0 and `PASS` mean every
   row has a class. Send nothing to the PC before it passes.
4. Walk every CLOUD row once in a cloud browser against the build. Correct plan faults (wrong control, wrong address,
   a record that does not exist) before the round (T5). Mark each row's proof level (T7).
5. Write the PC start message for a FRESH PC session, from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`:
   build, database revision, rows already done, the order of the day, the rules below, the finish line. Name this
   coordinator session so the PC can reply.
6. The app stack starts detached on the PC, with its own log files, never as a child of the PC session (a child dies
   when the session's run ends). The first row of the day checks that it is alive.

## During the market
7. The PC list is the PC ONLY rows plus at most ten CLOUD rows as a cross-check sample (T4). One browser window, one
   helper at a time, stop below 3 GB free memory (T6). Never run the full push check on the PC.
8. Every 30 minutes read `get_session` on the PC session, not only when it posts. After every direct message to it,
   read `get_session` within 5 minutes. A PR comment is always followed by a direct message.
9. A session never ends its turn to "wait for 14:30". It starts a background timer that wakes it. The coordinator also
   runs one background timer per 30 minutes while the market is open. Stamp every stated time from
   `TZ=Asia/Kolkata date` in the same turn.
10. An alert or money claim needs two reads one minute apart before it is reported or posted. A single read is
    reported as "suspected".
11. Evidence per row: time, the exact words on screen, counts. No prices outside the evidence, no private links.
    Progress comment every 30 minutes; a money failure gets its own comment at once.
12. Findings are committed locally and sent once an hour. A money failure is reported to the owner at once; a green CI
    run is never reported to him.
13. A blocker is fixed at once on its own small branch cut from the tested head; a fix touching money, stops, exits or
    prices is reviewed first. Everything else goes on the issue list with criticality and owner lane; usability
    notes go on a separate list and are not acted on that day.
14. A fix reaches the PC by a written PULL order: merge, build only if the frontend changed, restart only what
    changed, measure before and after, then the re-run list. One restart for several fixes where possible.
15. If an Execute press ends in an error, record the strategy and time, then stop pressing on that strategy.

## Close
16. The PC posts `Live day <date> DONE` with counts and the id of every row that is not a pass.
17. File the friction-log rows (`docs/process/friction-log.md`) and run the `improve` skill once.

Cases this was built from: `cases.md` (same folder).
