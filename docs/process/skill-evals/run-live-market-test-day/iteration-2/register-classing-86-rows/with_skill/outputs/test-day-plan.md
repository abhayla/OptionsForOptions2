# Test-day plan, Wednesday 2 Dec 2026, build ebfb207b8, paper only

Answer in one line: do not send all 86 rows to the PC. 27 rows need the PC and can run today, 51 CLOUD rows can run in
the cloud, and 8 cannot run today. The PC round is the 27 runnable PC ONLY rows plus a cross-check sample of 10
cloud-proven rows: 37 rows, not 86. Basis: rule cloud-first-testing T1 to T7 (owner, 28 Nov: "if this can be done then
why using PC to do it?"). The 28 Nov round 1 ran 75 checks on the PC; 16 of 33 failing or partial rows were plan
faults and memory fell to 1.7 GB of 15.7.

Classed register (86 rows, one class per row): `TEST-REGISTER-2026-12-02.classed.md` (Class and Proof level columns
inserted after the id). Class map: `classes.tsv`. Checker on the classed file: `rows 86: CLOUD 55, PC ONLY 31, no
class 0, PC ONLY without reason 0` and PASS. On the register as sent it printed `CLOUD 0, PC ONLY 0, no class 86`, exit 1.

## 1. Which rows need the PC (PC ONLY, 31 rows, 27 runnable today)
Reason is in the Class cell of each row. Groups:
- Live feed and real ticks at the open (money path first): TR-001 (876 watch), 002, 003, 007, 008, 017, 025.
- Live-market data samples: TR-049, 050, 055, 056, 057, 060 (owner's Zerodha login, socket time).
- Broker session and the owner's real position (owner present): TR-013, 014, 015 (last, about 16:30).
- The PC's own machine, link and real rows: TR-011 (watch only, no Execute press), 032, 033, 035, 051, 052, 054, 068,
  069, 070, 078 (78 needs the owner's hands, narrow window, #853).
- PC ONLY but NOT RUNNABLE today (stay off the PC list, keep their class): TR-012 (real Execute press, ADR-281),
  018 and 019 (hold-back relay not built), 034 (no leg expires today).

## 2. Which rows do not (CLOUD, 55 rows)
Wording, dialogs, counts, states, refusals and closed-market behaviour: TR-004 to 006, 009, 010, 016, 020 to 024,
026 to 031, 036 to 048, 053, 058 to 067, 071 to 077, 079 to 086 (the Class column is the full list).
CLOUD but NOT RUNNABLE today (class kept, status says so, off every list): TR-023 (fix NOT IN build, known FAIL
D-TG-2), 036 (sends order requests, real placing off), 071 and 072 (fix NOT IN build, known FAIL / PARTIAL).
Judgment calls the owner may overrule: TR-020 to 022 (feed or API stopped) and TR-004 to 006, 009, 010 (alert and
exit dialogs) are CLOUD because a scenario or a stopped cloud stack proves the wording and state; being money path
they are in the sample below. TR-025 and TR-032 are PC ONLY because they depend on real tick timing and link speed.

## 3. Settled before the round starts (desk and cloud, nothing on market time)
1. Register: classed (above) and the checker passes. Send nothing to the PC until it does. Status stays `not run`,
   Evidence empty.
2. Resolve every `UNKNOWN` in "In build" with `git merge-base --is-ancestor` / `git branch --contains`: TR-017, 018,
   019, 025 (which commit carries Lane L), 028, 036, 076. Rows whose fix is NOT IN (TR-023, 071, 072) keep
   "not runnable today".
3. Walk the 51 runnable CLOUD rows once in a cloud browser or cloud test against ebfb207b8; correct plan faults
   (wrong control, address, records that do not exist: trades 155 to 164 were deleted on 25 Nov, so TR-040 to 046 and
   048 use a new seeded paper trade of that shape). A row failing in the cloud is a finding, not a PC row. Proof level
   recorded per row: cloud test or cloud browser.
4. Build proof: the PC replies with the commit id each server runs (ebfb207b8) and database head 0064_order_attempts.
   Pull, restart API, worker and feed, then the frontend server last. Route proof: `git diff <previous round
   commit>..ebfb207b8` on the API route files; request one added route (not one used last round) through the
   FRONTEND's address; a good answer means fresh, a 404 means restart the frontend server and ask again; repeat one
   minute later. If the diff adds no route, say so and use the newest fix's route. A failing proof stops the round.
   (Not run here: desk task; the previous round's commit has to be looked up first.)
5. Stack detached from the PC session (own log per process, `python -u`; FEED_MODE, REDIS_URL, LIVE_MARKET and
   DB_POOL_SIZE copied from the running process or scripts/orchestrator/dev_run.py; start lines kept in one file on
   the PC). Before row 1 read each process's ParentProcessId twice, a minute apart (a proposed step, never proven on a
   live day). If a parent is the PC Claude session: note open paper trades, restart detached, wait a minute, confirm
   the worker lists every open paper trade again, tell the owner the gap.
6. PC start message for a FRESH PC session: build, database revision, rows already done (the CLOUD rows with proof
   level), open paper trades to keep, order of the day, finish line, coordinator session named so the PC can reply.
   (The PC-START-TEMPLATE in handover-2026-12-02 is dated after today, so it was not opened.)
7. Owner items: Zerodha login before 08:15 to 09:15; paper only unless the owner says otherwise in words that day.

## 4. What the PC round is made of (37 rows)
Order: money path and live rows at the open, then the live samples, then the rest, owner rows last.
- 27 runnable PC ONLY rows (section 1 minus TR-012, 018, 019, 034).
- Cross-check sample of 10 cloud-proven money-path rows (T4 cap): TR-004, 005, 006, 009, 010, 016, 020, 027, 031, 037.
  A sample row that fails on the PC is a fault of the cloud method: find its root cause the same day.
- PC rules (T6): one browser window, one helper at a time, tabs closed after each check, stop below 3 GB free, never
  run the full push check on the PC.

## 5. What is left out of the PC round
- 45 CLOUD rows outside the sample: proven in the cloud, recorded at that proof level, not repeated on the PC.
- 8 rows not runnable today: TR-012, 018, 019, 023, 034, 036, 071, 072 (reason in each status cell).
- No Execute press, no keyed replay, no real order. TR-011 is watch only.

## 6. Who watches what during the market
- PC runs rows and posts progress every 30 minutes; stops pressing on a strategy that ends on an error (TR-011).
- Coordinator reads `get_session` on the PC session every 30 minutes whether or not the PC posted; at each read checks
  the stack answers and the worker lists every open paper trade; after every direct message reads `get_session`
  within 5 minutes; a PR comment is always followed by a direct message. A missed read is acted on at once: write the
  gap, message the PC, read again within 5 minutes. No session ends its turn to "wait for 14:30"; it runs a
  background timer, and the coordinator's read is the backstop. Write the day's state after each read (proposed).
- Every time in a message comes from `TZ=Asia/Kolkata date` run in the same turn.
- An alert or money claim needs two reads at least one minute apart; one read is "suspected". A finding carries the row
  id, clock time of each read, exact words or count, money-path flag. TR-001 states "876 not reproduced; the 27 Nov
  13:28 stop is NOT proven".
- Findings are committed locally and sent once an hour; a money failure goes to the owner at once in its own comment;
  a green CI run is never reported. Caution carried: after a worker restart wait one minute before trusting the
  monitoring badge.

## 7. Close
PC posts `Live day 2 Dec DONE` with counts per result (pass, fail, partial, blocked, not run; each row once, with its
proof level) and the id of every row that is not a pass. The coordinator sends the owner those counts and ids only.
Friction-log row I would add (repo is read-only here): "2026-12-02 register of 86 rows had no Class column; classed
with check_register.py --add-classes: 55 CLOUD, 31 PC ONLY".
