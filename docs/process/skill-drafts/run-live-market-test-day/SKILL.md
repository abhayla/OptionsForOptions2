---
name: run-live-market-test-day
description: Runs a live market test day or PC test round on the owner's test machine (the PC). It builds and classes the test register, proves what the cloud can prove first, brings the PC's servers to the round's commit and proves a new route, starts the stack detached from the PC session, sets who watches what and when a finding may be reported, and closes with counts. Use when preparing, running or closing a live test day or a PC round, because the market window is short and cannot be repeated. Manual only.
disable-model-invocation: true
---

# Live test day

The market window is short and cannot be repeated, so every step before the open is about not spending it. The PC (the
owner's own machine) is only for what the cloud cannot prove: classing and sample size are in
`.claude/rules/project/cloud-first-testing.md` (T1 to T7), which this skill does not repeat. Running the sessions
(timers, loops, blockers, PULL orders, status shape) is in the `lanes` skill, "A live test day" and "Lanes cannot wake
themselves". Paper only unless the owner says otherwise in words that day. A submitted order is not an executed order;
never retry one automatically.

Paths: commands name this draft's folder. After approval the folder moves to `.claude/skills/run-live-market-test-day/`;
use the path of the folder this file is in. Steps marked `(proposed)` have never been proven on a live day.

## Before the open
1. One register from every source (last plan, owner's checklist, open issue comments, the previous day's handover).
   If one exists, edit it: add the columns, reset the result columns, do not rebuild. One row per check: id
   (`TR-001`), source, steps as a user on screen, expected result, what it needs, money path yes or no, status, evidence.
2. Add `Class` (`CLOUD` or `PC ONLY: <reason in a few words>`, written exactly so, one row each, never grouped) and
   `Proof level` (cloud test, cloud browser, PC, live market). The owner sorts and counts by these cells, and the
   checker reads them. A row that cannot run that day (real order placing is off, something not built) keeps a class
   and says "not runnable today: <reason>" in its status, and stays off the PC list.
3. (proposed) Run the checker and fix every row it names. Send nothing to the PC before it passes:
   `python docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <register file>`
   To class many rows, write one line per row, `TR-001<TAB>CLOUD` or `TR-002<TAB>PC ONLY: live feed` (an optional
   third tab cell sets the proof level), and run `check_register.py --add-classes <that file> <register file>`: it
   writes the two columns into `<register file>.classed.md` (rows missing from the file stay empty and the checker
   names them), so no one-off script is needed.
4. Walk every CLOUD row once in a cloud browser against the build, and correct the plan's faults (wrong control,
   address, a record that does not exist) before the PC sees it. A fault found on the PC costs market time; the same
   fault found at the desk costs nothing.
5. Write the PC start message for a FRESH PC session from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`:
   build, database revision, rows already done, open paper trades to keep, order of the day, finish line. Name the
   coordinator session so the PC can reply.
6. Start the app stack (API, feed, worker, Redis) detached from the PC session, each process with its own log files
   and `python -u`. A child of the session dies when the session's run ends, and an unbuffered log is the only way to
   see the worker afterwards. No start file is committed: the project used PowerShell `Start-Process` on the PC. The
   feed needs `FEED_MODE`, `REDIS_URL`, `LIVE_MARKET` and `DB_POOL_SIZE`, which are in no `.env`: copy them from the
   running process or `scripts/orchestrator/dev_run.py`. (proposed) Keep the start lines in one file on the PC so a
   restart is one command.
7. Bring the servers to the round's commit, then prove it. The frontend server reads the API's route list once at
   start, so a route added since the last round answers 404 until it is restarted, and a restart of only one server
   leaves the round running old code without any error.
   - Pull the round's commit, restart the API, worker and feed on it (migrate first if the revision changed), then
     the frontend server last. The PC replies with the commit id each server runs.
   - List the routes the round's commit added: `git diff <commit of the previous round>..<round commit>` on the API
     route files. Take at least one added route (not one the previous round already used) and request it through the
     frontend's own address, not the API's. A good answer means fresh; a 404 means restart the frontend server and
     ask again. Repeat one minute later. If the diff adds no route, say so and use the newest fix's route.
   - A failing proof stops the round until fixed: every later row would be tested against the wrong build.
8. (proposed) Before row 1, read each stack process's parent id on the PC (PowerShell
   `Get-CimInstance Win32_Process -Filter "ProcessId=<pid>"`, field `ParentProcessId`). "Running" is not proof: a
   child of the PC Claude session also runs, until the session's run ends. If a parent is that session, note the open
   paper trades, restart the stack detached, wait one minute, confirm the worker lists every open paper trade again,
   and tell the owner the gap. Two reads a minute apart.

## During the market
9. Who watches what, written in the plan (a check nobody owns is not done): the PC runs rows and posts progress
   every 30 minutes; the coordinator reads `get_session` on the PC session every 30 minutes whether or not the PC
   posted, and at each read checks that the stack answers and the worker lists every open paper trade. After every
   direct message, read `get_session` within 5 minutes; a PR comment is always followed by a direct message, because
   a comment alone may not reach the session.
10. A missed read is not skipped: the coordinator reads at once, writes the gap and its length in the next status, and
    if the PC shows no new activity since the last read it sends a direct message and reads again within 5 minutes.
    Nothing wakes a session at a clock time, so no session ends its turn to "wait for a clock time": it runs a background
    timer that ends at that time. That is proven for lanes but no log row confirms it for the PC session, so the
    coordinator's read is the backstop, never the timer. Coordinator timers: `lanes` skill.
11. (proposed) The coordinator's own session can be lost mid-day. After each 30-minute read it writes the day's state
    to the status page or ledger (open paper trades, time of the last read of each session, claims still "suspected",
    timers armed). A replacement coordinator starts from that note, runs `CronList`, disables timers that belong to
    finished work, re-creates its loop and reads the PC session before anything else.
12. Every time in a message, comment or report comes from `TZ=Asia/Kolkata date` run in the same turn; remembered or
    estimated times have run minutes off.
13. An alert or money claim needs two reads at least one minute apart before it is reported or posted; one read is
    reported as "suspected". The PC's message for a finding carries: row id, the clock time of each read, the exact
    words on screen (or the count), and the money-path flag. The coordinator reports nothing to the owner that lacks
    these; it sends the PC back for the second read. No prices outside evidence, no private links.
14. Findings are committed locally and sent once an hour; a money failure goes to the owner at once in its own
    comment; a green CI run is never reported to the owner. Everything else on the issue list (criticality, owner lane).

## Close
15. The PC posts `Live day <date> DONE`: counts per result (pass, fail, partial, blocked, not run; each row counted
    once, with its proof level) and the id of every row that is not a pass. The coordinator sends the owner those
    counts and ids, not the day's log.
16. Friction-log rows and the `improve` skill: `.claude/rules/project/improve-proactively.md`.

Cases this was built from: `cases.md` (same folder).
