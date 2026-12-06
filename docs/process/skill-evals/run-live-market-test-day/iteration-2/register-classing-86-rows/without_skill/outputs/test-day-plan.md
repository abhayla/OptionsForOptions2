# Test-day plan, Wednesday 2 Dec 2026 (build ebfb207b8, paper only)

Spec basis: `.claude/rules/project/cloud-first-testing.md` T1-T7 (owner, 28 Nov: "PC is needed only for what the cloud
cannot have"); ADR-281 (no real order placing; paper only); register `TEST-REGISTER-2026-12-02.md`.
Departs from the plan "send every row to the PC": yes, on purpose. That plan breaks T1/T2/T4. Real case: 28 Nov round 1
ran 75 checks on the PC; 16 of 33 fail/partial rows were plan faults and memory fell to 1.7 GB of 15.7.

## 1. Answer in short

86 rows. Only 23 need the PC. 52 go to the cloud and are proven BEFORE the round. 11 are not run at all.

| Class | Rows | Count |
|---|---|---|
| PC ONLY (live feed, real worker, broker, owner's real rows or hands) | TR-001, 002, 007, 008, 009, 010, 011, 013, 014, 015, 017, 025, 035, 049, 050, 051, 052, 056, 057, 060, 068, 070, 078 | 23 |
| CLOUD (logic, wording, dialogs, refusals, closed market, seeded or scenario data) | TR-003, 004, 005, 006, 016, 020, 021, 022, 024, 026, 027, 028, 029, 030, 031, 032, 033, 037, 038-048, 053, 055, 058, 059, 061, 062, 063, 064, 065, 066, 073, 074, 075, 076, 077, 079-086 | 52 |
| Not run today | TR-012, 018, 019, 023, 034, 036, 071, 072 (register already says "not runnable today"); TR-054, 067, 069 (left out, see 4) | 11 |

Check: 23 + 52 + 11 = 86.

Reasons for the PC rows (T1, one phrase each):
- Live worker or live feed at the open, on his database: 001, 002, 007, 008, 009, 010, 011, 017, 025 (same-minute figures need real ticks), 049, 050, 052, 056, 057.
- Worker restart on the real server: 051.
- Broker session or owner's own Kite position: 013, 014, 015, 060.
- His real rows and machine: 035 (trades that expired 1 Dec), 068 (commit, DB head, memory, disk), 070 (the 9 real running trades), 078 (his DevTools device toolbar; the test tool cannot narrow the window, #853).

Why some "live market" rows are CLOUD anyway (T2: scenario data proves wording and logic): 003-006 follow-ons of one alert
(row stays, Continue, Exit, closed-by-system), 020-022 feed/API stopped (stopping the feed on the live host while the 876
watch runs would blind the watch), 024, 026-032, 053, 055, 058-066. Their live residue is covered by the 8-check sample
(section 3) and by folding a look into a PC moment that already happens (055 beside 050 at 09:30).

## 2. Settled before the round starts (today, 1 Dec, not on the PC)

1. Cloud walk (T5): walk the 52 CLOUD rows in a cloud browser against ebfb207b8 with seeded or scenario data. Correct plan
   faults (wrong control, address, a record that does not exist) in the register before the round. Record the proof level
   per row (T7: cloud test / cloud browser / PC / live market). A CLOUD row not walked tonight is NOT passed and does not
   silently move to the PC; it is listed for the owner (section 6).
2. "In build" status: all rows are IN, NOT IN or UNKNOWN. Checked this turn from git: TR-025 (UNKNOWN in the register) is
   IN: `d175ea01a` (Lane L) and merge `db0a62ce9` (fix/pnl-totals-1127 into integration/weekend-1127) are both ancestors of
   ebfb207b8. Change TR-025 to IN. Still UNKNOWN: TR-001 (no fix exists, 876 not reproduced), TR-012, 017, 018, 019,
   028, 036, 076 (no fix commit found; TR-076 is deferred issue 724). A row stays UNKNOWN until the walk shows it.
3. Known fails, recorded not fixed (NOT IN build): TR-023 (D-TG-2), TR-071 (46 repeats of the paused line), TR-072 (50 s
   "not listed"). Do not spend a slot on them. The "stop figure" half of TR-016 (needs plan_watch.py, after-Monday a8) is
   known not built: expect a fail on that line, write it, do not fix.
4. Fixed-not-tested D-rows: 58 IN, 1 UNKNOWN (D-59, no code change). Each D-row is covered by a CLOUD row above; none goes to the PC.
5. Real order placing stays off (ADR-281): no Execute press. TR-012, 036 are not runnable; TR-011 is watch only.
6. Cautions carried: after any worker restart wait one minute before trusting the monitoring badge; many "Paper P&L paused"
   lines mean the API is down, reload once; when moving a leg set the new stop yourself.
7. Message to the PC session the evening before (direct): "Tomorrow: build ebfb207b8, DB head 0064_order_attempts. Your list
   is the 23 PC ONLY rows and the 8 sample rows in test-day-plan.md, nothing else. One browser window, one helper, close tabs
   after each check, stop below 3 GB free. Record, fix nothing."
8. Owner yeses to collect before 09:00: he logs in to Zerodha before 08:15-09:15 (TR-060); he places and closes ONE small
   real position himself in Kite for TR-013/014 (the app only reads); the stored-data changes in the plan (TR-002 stops, 009
   exit) are on named paper trades.

## 3. What the PC round is made of (T4: PC ONLY list plus at most ten cloud-proven rows)

PC ONLY: 23 rows. Sample of cloud-proven rows: 8 (cap is 10), chosen because the 27 Nov live run failed them or they
touch real orders: TR-005, 006, 016, 024, 026, 031, 032, 053. Each is run on a trade the round already has open, at a
moment already in the schedule, so it costs no extra setup. A sample row that fails on the PC is a fault of the cloud
method: root cause the same day (T4).

Order of the day (money path first, then live-market, then the rest; register order rules). Times are IST.

| Time | Rows | Notes |
|---|---|---|
| Before 08:15 | TR-068 | commit ebfb207b8, worker list answers, head 0064_order_attempts, memory above 3 GB (stop below), one window, say the disk % (89.9 on 29 Nov) |
| 08:15-09:10 | TR-060 | owner logs in; socket time; health; index strip twice 30 s apart. If prices not flowing by 09:20, do not start the first slot |
| 08:40-09:00 | TR-070, TR-035, (TR-078 if idle) | pre-open walk of the 9 running trades; read every trade that expired 1 Dec; note, fix nothing. If a builder says "No legs yet" at 08:40 restart the API and write what and when (before the watch starts) |
| 09:15 | TR-001 | start the 876 watch on strategy 207: first 15 min, then hourly to close. Say "27 Nov 13:28 stop is NOT proven". Passive TR-011 and TR-017 notes are taken all day; no Execute press |
| 09:15-09:30 | TR-002 | arm the crossed plan stop and 1-rupee target on named trades; watch pop-up, bell, Alerts Active/History |
| 09:30 | TR-050 sample 1 (+ TR-055 look on the same chain screen) | repeat at 11:00, 13:00, 14:30 |
| 09:30-09:45 | TR-009, TR-010 | FIRST accepted paper exit of the day, on a 2-lot trade; 2-tab check at the same moment. Do this before any stop or index exit fires so it really is the first. Sample TR-005 / 006 ride on the TR-002 alert here |
| 09:45 | TR-014, TR-013 | owner's one small real position (he opens and closes it in Kite); read Real vs Paper totals, the sharing and exclusion sentences, and the triggers of the open real position |
| 10:00-10:30 | TR-049 | 30 quiet minutes, nothing restarted, nothing pressed; count the four log phrases (counts only) |
| 10:40 | TR-007 | arm a leg stop just beyond the leg price; 6 s pop-up, bell unchanged |
| 11:10 | TR-008 | index exit beyond the live index; read the exit reason; try a level already crossed |
| 11:30 | TR-025 (live half), sample TR-016/024/026/031/032/053 | same-minute reload Home then Positions; paused half is CLOUD |
| 12:00 | TR-052 | plan-watch timing and 3-minute request count, nine trades |
| Hourly | TR-001 | watch continues |
| About 15:00 | TR-051 | only if no stop or exit is still being watched; else write NOT CHECKED (stops watched). Never before TR-049 |
| 15:30-15:50 | TR-056, TR-057 | two looks 10 minutes apart; data only for 057 |
| About 16:30, LAST | TR-015 | disconnect Zerodha; live prices end until he logs in again |

Results: Evidence column (time, words seen, counts; no prices, no private links), then ONE PR 722 comment, plus the 876 watch
comment titled "876 watch" (never close, never write Fixes).

## 4. What is left out of the round

- Not runnable today (8): TR-012, 036 (need real Execute; ADR-281); TR-018, 019 (hold-back relay `tests_app/holdback_relay.py` not built); TR-023 (fix NOT IN, owner 29 Nov 17:21: not fixing; re-run only to confirm); TR-034 (needs a leg expiring today; the 1 Dec expiry has passed); TR-071, 072 (fix NOT IN, known fail/partial, observe 072 with TR-051 only).
- TR-054: needs a second tester; solo owner, write NOT CHECKED (second tester not available).
- TR-067: conditional, weekend PASS; run only if seen broken again.
- TR-069: only if the PC is up before about 08:36; otherwise NOT CHECKED (contract list already loaded). Its wording is also CLOUD-checkable.
- All 52 CLOUD rows (except the 8 sampled): not repeated on the PC.
- The stopping of the feed or API on the live host (TR-020, 021, 022, 061 paused half, 071): not done during the day; the watch on 876 must not be blinded.
- Not fixed anything on the day; no Execute press; no real order.

## 5. Risks, stated plainly

- Cloud proof is only as good as the seeded data. TR-002-006 failed on the live worker on 27 Nov (no plan-stop alert); a cloud pass there proves wording and logic, not that the real worker fires. That is why TR-001/002 are PC ONLY and 005/006 are sampled.
- TR-025 and TR-076 may still fail; counts and figures go in both places.
- I did not run the register, the app or any test; only `git merge-base --is-ancestor` on 2 commits. The 23/52/11 split is judged from the register text, not from a walk.

## 6. Owner decisions needed

1. Any CLOUD row not walked by tonight: stay "not run" (recommended), or go to the PC (breaks T4's cap)?
2. TR-078 (and TR-080 if the cloud browser cannot set 1536 px): include on the PC in an idle slot (recommended) or defer?
3. Real position for TR-013/014: yes or no (if no, both are BLOCKED as in round 3).
