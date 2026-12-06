---
name: run-live-market-test-day
description: Runs a live market test day on the owner's test machine (the PC): builds and classes the test register, walks cloud-provable rows first, starts the PC session and a detached app stack, keeps the 30-minute watch, and closes with counts. Use when preparing, running or closing a live test day or a PC test round, because the market window is short and cannot be repeated. Manual only.
disable-model-invocation: true
---

# Live test day

The PC (the owner's own machine) is needed only for what the cloud cannot prove (rule
`.claude/rules/project/cloud-first-testing.md`, T1 to T7). The market window is short, so every step before the open
is about not spending it. Paper only unless the owner says otherwise in words that day. A submitted order is not an
executed order; never retry one automatically.

Paths: commands name this draft's folder. After approval the folder moves to
`.claude/skills/run-live-market-test-day/`; use the path of the folder this file is in.

## Before the open (evening before, or first hour)
1. If a register for this day already exists, edit it (add the columns below, reset the result columns); do not
   rebuild it. Otherwise build ONE register from every source: the last test plan, the owner's checklist, open issue
   comments, the previous day's "after" handover. One row per check: id (`TR-001`), source, steps as a user on
   screen, expected result, what it needs, money path yes or no, status, evidence.
   Model: `docs/process/handover-2026-11-29/TEST-REGISTER-2026-12-02.md`.
2. Add a `Class` column and a `Proof level` column. Class is `CLOUD`, or `PC ONLY: <reason in one phrase>` (T1). PC
   ONLY means it needs the owner's real data, his machine, a broker session or the live feed (T3); everything else
   is CLOUD (T2). Proof level is the highest level a row has reached, one of: cloud test, cloud browser, PC, live
   market (T7). Nothing is called done above its level.
3. (proposed) Run the checker and fix every row it names:
   `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <register file>`
   Exit 0 and `PASS` mean every row has a class and every PC ONLY row has a reason. Send nothing to the PC before it passes.
4. Walk every CLOUD row once in a cloud browser against the build. Correct plan faults (wrong control, wrong
   address, a record that does not exist) before the round (T5). Set each row's proof level.
5. Write the PC start message for a FRESH PC session from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`:
   build, database revision, rows already done, open paper trades to keep, the order of the day, the rules below, the
   finish line. Name this coordinator session so the PC can reply.
6. The app stack (API, feed, worker, Redis) must run detached from the PC session, with its own log files and
   `python -u` (2 Dec decision: PC-START-TEMPLATE, COORDINATOR-START-2026-12-02-evening lesson 2). No start file is
   committed; the project did it with PowerShell's `Start-Process` on the PC. The feed needs `FEED_MODE`,
   `REDIS_URL`, `LIVE_MARKET` and `DB_POOL_SIZE`, which are in no `.env`: copy them from the running process or
   the dev runner `scripts/orchestrator/dev_run.py`. (proposed) Keep the start lines in one file on the PC so a
   restart is one command.
7. Check before row 1: (proposed) read each stack process's parent id on the PC (PowerShell
   `Get-CimInstance Win32_Process -Filter "ProcessId=<pid>"`, field `ParentProcessId`). If a parent is the PC
   Claude session, the stack is a child and dies when the session's run ends. Then: note the open paper trades,
   restart the stack detached (what the coordinator decided on 2 Dec at 12:57), wait one minute, confirm the worker
   lists every open paper trade again, and tell the owner the gap. Two reads a minute apart prove it is alive.

## During the market
8. The PC list is the PC ONLY rows plus at most ten CLOUD rows as a cross-check sample (T4). One browser window, one
   helper at a time, stop below 3 GB free memory (T6). Never run the full push check on the PC.
9. Every 30 minutes the coordinator reads `get_session` on the PC session, not only when it posts. After every direct
   message to it, read `get_session` within 5 minutes. A PR comment is always followed by a direct message.
10. Nothing wakes a session at a clock time, so a session never ends its turn to "wait for 14:30". The rule of 2 Dec:
    each session runs its own background timer (a background command that ends at that time and wakes the session). It is
    proven for lanes (wake-ups fired on 28 Nov at 00:01 and 00:02 IST); no log row confirms it for the PC session.
    Timers aimed at the coordinator were refused on 27 and 28 Nov, so the coordinator keeps an in-session
    30-minute loop, starts every wake with `CronList` and re-creates the job (lanes skill, "Lanes cannot wake
    themselves"). Fallback the project used: the coordinator's `get_session` read, then one direct message.
    Stamp every stated time from `TZ=Asia/Kolkata date` in the same turn.
11. An alert or money claim needs two reads one minute apart before it is reported or posted. A single read is
    reported as "suspected".
12. Evidence per row: time, the exact words on screen, counts. No prices outside the evidence, no private links.
    Progress comment every 30 minutes; a money failure gets its own comment at once.
13. Findings are committed locally and sent once an hour. A money failure is reported to the owner at once; a green CI
    run is never reported to him.
14. A blocker is fixed at once on its own small branch cut from the tested head; a fix touching money, stops, exits or
    prices is reviewed first. Everything else goes on the issue list with criticality and owner lane; usability
    notes go on a separate list and are not acted on that day.
15. A fix reaches the PC by a written PULL order: merge, build only if the frontend changed, restart only what
    changed, measure before and after, then the re-run list. One restart for several fixes where possible.
16. If an Execute press ends in an error, record the strategy and time, then stop pressing on that strategy.

## Close
17. The PC posts `Live day <date> DONE` with counts and the id of every row that is not a pass.
18. File the friction-log rows (`docs/process/friction-log.md`) and run the `improve` skill once.

Cases this was built from: `cases.md` (same folder).
