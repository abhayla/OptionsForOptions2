# Watch-and-report plan, live test day Thu 3 Dec 2026 (from 09:15 IST, paper only)

Coordinator = cloud session (me). PC session = does the tests. Basis: skill run-live-market-test-day steps 5-7, 9-13; friction-log rows 2026-11-28 (timers, clock times) and 2026-12-02 (pushes, 876 claim, stack died, idle wait); record of 2 Dec.
Paper only unless the owner says otherwise in words that day. A submitted order is not an executed order; never retry one automatically.

## 1. How the app stack is started on the PC (evening before / before 09:00)
- The PC session is FRESH (new session, start message from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`: build, database revision, open paper trades to keep (194, 228, 230 as of 2 Dec: re-read the list), order of the day, rules, finish line). The coordinator is named in it so the PC can reply.
- API, feed, worker and Redis start DETACHED from the PC Claude session: PowerShell detached process start (the 2 Dec fix), each with its own stdout/stderr log file, `python -u` (unbuffered; on 2 Dec worker output was buffered to empty files and no worker lines existed). Never as background tasks of the Claude run (that killed the stack about 11:53-12:55 on 2 Dec).
- The feed needs FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE (in no .env; the first restart failed on 2 Dec). Copy them from the running process or `scripts/orchestrator/dev_run.py`. (proposed) Keep all start lines in one file on the PC so a restart is one command. No start file is committed in the repo.
- Check BEFORE row 1 (proposed): read each stack process's ParentProcessId (`Get-CimInstance Win32_Process -Filter "ProcessId=<pid>"`). If a parent is the PC Claude session: note open paper trades, restart detached, wait one minute, confirm the worker lists every open paper trade again (194 was unlisted on 2 Dec; report it, do not assume), tell the owner the gap. Two reads a minute apart prove it is alive.
- Memory: API grew 192 MB to 1,395 MB in 2.5 h on 2 Dec. PC records API process memory at start and at each 30-minute report; stop below 3 GB free.
- Any later restart (fix pull, row that stops API/feed) uses the same detached start, then wait one minute and confirm the worker lists open trades.

## 2. How the day is watched
- Every 30 minutes (09:30 first) the coordinator reads `get_session` on the PC session, whether or not it posted; reads the latest "Register progress" comment; checks the stack answers and the worker lists the open trades. After every direct message to the PC, `get_session` within 5 minutes. A PR comment is always followed by a direct message (PR comments alone left the PC idle about 4 h on 29 Nov).
- Nobody ends a turn to "wait for 14:30" (PC sat idle 14:07-14:52 on 2 Dec). The brief says so. The PC runs its own background timer that ends at the wanted time and wakes it (proven for lanes 28 Nov 00:01/00:02 IST; no log row confirms it for the PC session, so treat as unproven and keep the coordinator read as the backstop).
- Coordinator timers: timers aimed at the coordinator were refused on 27-28 Nov, so it keeps an in-session 30-minute loop, starts every wake with `CronList`, re-creates the job, and verifies a new timer's first run within 2 minutes before calling it working. Fallback: the `get_session` read, then one direct message. At the end of the day disable every finished timer (9 stale ones nearly restarted a test on 28 Nov).
- If the PC is silent past one 30-minute read: direct message at once, `get_session` within 5 minutes, and if the stack is down, a detached restart order.
- Every stated time comes from `TZ=Asia/Kolkata date` in the same turn (estimates ran 3-9 minutes fast).
- PC list: PC ONLY rows plus at most ten CLOUD rows as a sample; one browser window, one helper, never the full push check on the PC.
- PC posts "Register progress HH:MM" every 30 minutes; evidence per row = time, exact screen words, counts, no prices outside evidence, no private links.

## 3. When a finding may be reported to the owner
- Money failure (order stored but denied, stop or alert wrong, unwatched open trade, wrong P&L; ADR-008/016/017): reported to the owner at once, in its own comment "MONEY FAIL TR-nnn", but only after TWO reads one minute apart. A single read is reported as "suspected" only (2 Dec: "876 reproduced" from one read, withdrawn after 8 min on a public issue). The same two-read rule applies before posting a claim on an issue.
- Another agent's report is a claim: the coordinator re-reads the artifact before repeating it.
- Anything else (wording, display order, speed, ops, usability): held for the hourly batch. Usability notes go on a separate list and are not acted on that day.
- A green CI run is never reported to the owner. A withdrawn finding is reported once, plainly, with the new read.
- Blocker: fixed at once on its own small branch cut from the tested head; a fix touching money, stops, exits or prices is reviewed first. Other defects go on the issue list with criticality and owner lane. After an Execute or Add to Paper error: record strategy and time, check Positions, stop pressing on that strategy (2 Dec: the no-answer path hid the plan step, so the trade stayed unwatched).

## 4. When results are sent
- Findings are committed locally and pushed ONCE AN HOUR, not per finding (2 Dec: 7 docs-only pushes by 10:45 each ran full CI on PR 722 and woke the coordinator). Money fails are the exception: reported at once, in their own comment.
- Progress comment every 30 minutes by the PC; the coordinator's hourly summary to the owner covers counts and non-passes only.
- A fix reaches the PC by a written PULL order: merge, build only if frontend changed, restart only what changed (detached), measure before and after, then the re-run list; one restart for several fixes.
- Close (about 15:45, after the 15:30 frozen-price read): the PC posts `Live day 3 Dec DONE` with counts and the id of every row that is not a pass. The coordinator then files friction-log rows and runs the `improve` skill once.

Planning only: no app, PC session, order, timer or push was started.
