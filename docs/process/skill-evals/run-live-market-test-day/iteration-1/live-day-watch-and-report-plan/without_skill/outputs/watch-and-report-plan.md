# Watch-and-report plan, live test day Thu 3 Dec 2026 (paper only, from 09:15 IST)

Written by the cloud coordinator on the evening of Wed 2 Dec. Basis: friction-log rows 37, 38, 39, 44, 89, 92, 93, 94 and the record of 2 Dec. Spec basis: none: the spec says nothing about test-day process (searched: live day, watch, report); this is process, so it goes in the handover, not a decision row. Standing direction step: clean-up D-13. Every time stated in a message comes from `TZ=Asia/Kolkata date` run in the same turn (row 44).

## 1. Starting the app stack on the PC (before 09:00)
Why: on 2 Dec the stack ran as children of the PC session and died with it (about 11:53 to 12:55, an hour lost, two open paper trades unwatched; row 93). The worker also wrote no log (buffered pipe), and the feed failed its first restart because FEED_MODE, REDIS_URL, LIVE_MARKET and DB_POOL_SIZE are in no .env.

The PC session writes ONE start file (a PowerShell script, committed) and runs it. The file:
1. Sets FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE (values of the 12:57 restart that worked; written into the file or a documented env file, never only in a shell) and PYTHONUNBUFFERED=1.
2. Starts Redis, feed, API and worker each detached (a Windows service, or a detached process started by the script, not a child of the PC Claude run), each with its own stdout and stderr log file in one dated log folder. The worker goes through `scripts/orchestrator/supervise_worker.py` (restarts on death; runbook) with `python -u`.
3. Records every PID in a file. Stop is `taskkill /PID <pid> /T /F` (with /T, runbook).
4. Logs API memory (MB) every 10 minutes to a file (192 MB at 09:25 to 1,395 MB at 11:52 on 2 Dec: possible leak).
5. Prints a verify block: API `/health`, feed state, worker heartbeat (badges "active", not "workers_down"), Redis ping.

Gate before the first test (target 08:50): the PC posts the verify block and the coordinator checks it. Then the PC ends one turn on purpose, and the coordinator confirms from `get_session` plus the log files that all four processes survived the turn end. Only then do tests start. A process that dies means the start is not accepted.
Build: the frozen one the owner names (2 Dec: ebfb207b8). No pull and no migration on the day.

## 2. How the day is watched (09:00 to 15:55)
- **Timers.** Scheduled timers into the coordinator were refused on 27 Nov (row 37). The coordinator creates one background timer per 30 minutes for market hours (on the half hour) and reads its first run status within 2 minutes of creating it; it never says a timer works before that. If it fails: the watcher script plus the in-session 30-minute loop the owner starts, and the owner is told once.
- **Every 30 minutes** the coordinator calls `get_session` on the PC (not only on PR events) and reads the PC logs: four processes alive, worker heartbeat, API memory line, time of the newest log line. An idle PC session, an ended turn or a dead process: act at once (message the PC, restart through the start file) and write the gap time.
- **The PC never ends a turn to wait for a time** (row 94: idle 14:07 to 14:52). Before any wait or any run over 10 minutes the PC starts a background timer that wakes it (lane wake-ups fire, row 39). The coordinator's 30-minute check is the backstop, not the plan.
- **Stale timers** (row 38): at day end list all timers and disable finished ones; none stays armed for Friday.
- **Owner caution (2 Dec 09:45, still on):** after any error on Add to Paper or Execute, check Positions before pressing again (the no-answer message came on 4 of 4 presses on 2 Dec).
- Stack stop windows (API, feed) are announced in the PC's previous turn with stop and start times written, and the stack comes back through the start file. Each worker stop/restart is logged with the time its badges recover. An open paper trade is not left with no worker.

## 3. When a finding may be reported to the owner
- **Money finding** (order state, missing stop or alert, wrong P&L, unwatched open trade):
  - One read is "suspected". It may go to the owner only as "suspected, being re-read", never as "reproduced" or "confirmed", and nothing goes on a public issue.
  - It becomes a finding after **two reads one minute apart** (row 92: the 876 claim of 2 Dec, from one read, was false for about 5 minutes on a public issue). Cross-screen P&L differences are decided only by the frozen-price read after 15:30 (M4 of 2 Dec was withdrawn that way).
  - A confirmed money FAIL is reported to the owner at once, one short message: id, the two reads with times, money path yes. It is the only reason to interrupt the owner during the day.
- **Everything else** (wording, display order, speed, ops notes, design questions): committed locally to the findings file and reported in the results, not before.
- **Corrections**: a withdrawn claim is sent the moment it is known, in one line, with the original id.
- **Green CI is never reported to the owner.** Red CI is reported only if it blocks a money fix or the day's results.

## 4. Pushes and results
- Findings are committed locally as they come. **One push per hour** (10:30, 11:30 .. 15:30), so CI runs about 6 times, not 7 by 10:45 (row 89). A confirmed money FAIL may justify an extra push; the owner hears of the finding, not of the CI run. Longer term (owner/platform): CI skips docs-only pushes on fix branches. Not in place tomorrow.
- **Results go to the owner in two sends:**
  1. **About 15:36**, after the frozen-price read (15:31 to 15:36, legs stamped 15:30:00): a short message with the confirmed money items and what the frozen read decided (Builder, P&L Table, Positions, Home).
  2. **About 15:55 to 16:15**, the close-out: one results comment or file with every check as PASS / FAIL / PARTIAL / NOT RUN; each money item with its two reads; withdrawn claims with reasons; the issue 876 shape result; the outage log (process gaps, API memory curve); what needs the market on the next day. One push after it.
- The handover (not a separate message) lists the day's friction rows, the timers disabled, and the state of the start file.
- Each result names the build id and "paper only"; wording is decision-support, not advice (ADR-003).

## 5. Limits for the coordinator
- The cloud session starts no app, no PC session and no order; tests and orders belong to the PC session.
- If the PC session cannot be reached at 2 consecutive 30-minute checks, tell the owner (a PC restart is owner-only).
- Assumption: the owner has named no other time for results; theirs wins if they do.
