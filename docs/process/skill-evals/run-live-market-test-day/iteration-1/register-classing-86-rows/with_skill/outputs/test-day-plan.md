# Test day plan, Wednesday 2 Dec 2026, build ebfb207b8, paper only

Spec basis: rule cloud-first-testing T1 to T7 (PC only for what the cloud cannot have); real case 28 Nov round 1: 75 checks on the PC, 16 of 33 fail/partial rows were plan faults, memory fell to 1.7 GB of 15.7. Real placing stays off (ADR-281); a submitted order is not an executed order, no auto retry.

Answer in one line: do NOT send all 86 rows to the PC. 30 rows are PC ONLY (29 runnable), 56 are CLOUD. The PC round is 29 PC ONLY rows plus a sample of 10 cloud-proven rows (39 rows, not 86).

Classed register (new Class and Proof level columns): `with_skill/outputs/TEST-REGISTER-2026-12-02-classed.md`. Checker run this turn:
`python3 -I docs/process/skill-drafts/run-live-market-test-day/scripts/check_register.py <classed file>` gave `rows 86: CLOUD 56, PC ONLY 30, no class 0, PC ONLY without reason 0` and `PASS`. Nothing goes to the PC before this passes.
The class is my judgement from each row's "Needs" text and steps; the owner can move a row.

## 1. Rows that really need the PC (PC ONLY, 30)
- Live feed / real stop firing / live ticks: TR-001, 002, 003, 007, 008, 009, 010, 011, 017, 025, 028, 049, 050, 055, 056, 057, 069.
- Zerodha session or his real position (owner present): TR-013, 014, 015, 060. (TR-012 needs a real Execute press: PC ONLY but not runnable today.)
- His real rows / his machine / his database link: TR-033, 035, 052, 054, 070, 068 (build, DB 0064, memory), 051 (restarts his real worker and feed), 078 (his hands, device toolbar, #853).
Row 015 goes last (about 16:30), as the register says.

## 2. Rows that do not need the PC (CLOUD, 56)
Logic, wording, dialogs, counts, states, refusals, closed-market behaviour: TR-004, 005, 006, 016, 020 to 022, 023, 024, 026, 027, 029 to 032, 034, 036 to 048, 053, 058 to 067, 071 to 077, 079 to 086, plus 018, 019 (need the hold-back relay built first). Includes all D-ledger rows (TR-038 to 048, 064 to 066, 078 to 086) except where listed above. Trades 155-164 were deleted on 25 Nov: seed new trades of that shape.

## 3. Settled before the round starts (cloud, before 09:15; nothing here is done yet, it is the order of work)
1. Run the checker (done above: PASS).
2. Walk every CLOUD row once in a cloud browser against ebfb207b8 (T5); correct plan faults (wrong control, address, a record that does not exist) before the PC sees them; set Proof level per row (cloud test / cloud browser).
3. Fix known register faults: TR-025 build status UNKNOWN (find which commit carries Lane L); TR-016 stop figure is not built; TR-076 UNKNOWN (#724); TR-034 D-59 has no code change.
4. Rows that cannot run today, kept off the PC round: TR-012, 036 (send order requests, ADR-281), 018, 019 (hold-back relay not built), 023, 071, 072 (fix NOT IN build, known FAIL, owner chose not to fix), 034 (no leg expires today, 1 Dec has passed).
5. Write the PC start message for a FRESH PC session from `docs/process/handover-2026-12-02/PC-START-TEMPLATE.md`: build, DB revision 0064, rows already done, open paper trades to keep, order of the day, rules, finish line; name this coordinator session so the PC can reply.
6. The app stack (API, feed, worker, Redis) runs detached from the PC session, own logs, `python -u`; start lines in one file on the PC. FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE are in no `.env`: copy from the running process or `scripts/orchestrator/dev_run.py`. Before row 1 read each process's ParentProcessId; if the parent is the PC Claude session, restart detached, wait one minute, confirm the worker lists every open paper trade, tell the owner the gap.

## 4. What the PC round is made of
- First (before 09:15): TR-068 (build, DB, memory above 3 GB, one browser window), TR-069, TR-060 (owner logs in to Zerodha), then TR-001 and TR-002 from 09:15, money path first (TR-003, 007, 008, 009, 010, 011), then live-market rows through the day (028, 049, 050, 055, 025, 056, 057, 017), then 013, 014 with the owner, 033, 035, 052, 054, 070, 078, 051 (only when quiet, never while an exit or stop is watched, not in the first 15 minutes), TR-015 last.
- Cross-check sample of 10 cloud-proven rows (T4), chosen where the 27 Nov run failed or money is touched: TR-004, 005, 006, 016, 020, 022, 024, 026, 027, 031. If one fails on the PC, it is a fault of the cloud method: find the root cause the same day.
- Rules on the day: one browser window, one helper at a time, stop below 3 GB free, never run the full push check on the PC. Alert or money claims need two reads one minute apart (a single read is "suspected"). If an Execute press ends in an error, record strategy and time and stop pressing on it. Evidence per row: time, exact words, counts; no prices outside evidence. Fix nothing on the day except a blocker on its own small branch; money/stop/exit/price fixes are reviewed first.
- Watch: coordinator reads `get_session` on the PC session every 30 minutes and within 5 minutes after each direct message; each session uses its own background timer, no ending a turn to "wait for 14:30"; stamp times from `TZ=Asia/Kolkata date`. One PR 722 comment every 30 minutes, a money failure at once; TR-001 posts as '876 watch' and says the 27 Nov stop is NOT proven. Never write `Fixes` on 876.

## 5. What I leave out of the PC round
- The other 46 CLOUD rows (56 minus the 10 sampled; 7 of them are also not runnable today): proven in the cloud, not repeated on the PC.
- The 8 not-runnable rows listed in section 3.4 (TR-012 is also PC ONLY).
- Real order placing and Execute presses; FD3 replay (TR-036).
- Usability notes: separate list, not acted on that day.

## 6. Close
PC posts `Live day 2026-12-02 DONE` with counts and the id of every row that is not a pass. Then friction-log rows (`docs/process/friction-log.md`) and run the `improve` skill once. Row text to add: "Register of 86 rows was all marked for the PC; classed 30 PC ONLY / 56 CLOUD before the round (T1)".

## Open question for the owner
TR-005: Cancel after Exit leaves the alert answered (Q1) and TR-023 sentence (D-TG-2) are known owner decisions; not judged here.
