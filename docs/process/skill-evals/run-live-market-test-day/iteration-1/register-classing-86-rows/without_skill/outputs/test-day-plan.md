# Test-day plan, Wednesday 2 Dec 2026 (build ebfb207b8, paper only)

Standing-direction step: clean-up beside the order; this is test preparation, no product work, no order, no app start.
Spec basis: `.claude/rules/project/cloud-first-testing.md` T1-T7 (owner, 28 Nov: "PC is needed only for what the cloud cannot have"); runbook "Test rounds"; ADR-281 (real order placing off).

## Answer in short
Do not send all 86 rows to the PC. Under rule T1-T4 the PC round is the PC-ONLY rows plus at most 10 cloud-proven rows as a sample.

| Class | Rows | Count |
|---|---|---|
| PC ONLY (live feed, his worker, broker session, his real rows or link) | listed in section 1 | 26 |
| CLOUD (seeded or scenario data, wording, dialogs, closed market) | listed in section 1 | 49 |
| Not runnable today (known, record only) | 012, 018, 019, 023, 034, 036, 071, 072 | 8 |
| Left out (reason in section 4) | 054, 067, 078 | 3 |
| Total | | 86 |

Why this matters: on 28 Nov round 1, 75 checks ran on the PC and 16 of 33 fail/partial rows were plan faults; memory fell to 1.7 GB of 15.7. This register has the same kind of faults (see section 2).

## 1. Which rows need the PC, which do not

PC ONLY (26). Reason in one phrase.
- Gate, before open (6): TR-068 (his build, DB head 0064, memory, disk), TR-060 (owner Zerodha login, socket time, health, strip), TR-069 (his real contract-list load; only if at the PC before 08:36), TR-070 (his 9 real running trades, pre-open walk), TR-035 (his real rows that expired 1 Dec), TR-056 (08:00-09:15 and 15:30-15:45 real last-close windows).
- Live market, passive or watch (5): TR-001 (876 watch, his worker), TR-011 (watch only), TR-017 (silent index tick, only if it happens, else "not seen"), TR-049 (30 quiet minutes, API log counts), TR-050 (four chain samples).
- Live market, acting (7): TR-002 (plan stop crossing at open, the 876 symptom), TR-007 (leg stop on a real tick), TR-008 (index exit on a real crossing tick), TR-009 (first accepted paper exit of the day), TR-010 (two-tab check, same exit), TR-025 (same-minute figures on live ticks, #724), TR-028 (needs fresh prices; #806 never checked).
- Real link or load on his database (3): TR-032 (slow-price refusal in about 5 s), TR-052 (plan-watch load, nine trades), TR-055 (new expiry on Option Chain in market hours).
- Owner and broker (3): TR-013, TR-014, TR-015 (the app only reads his real position; he places and closes it in Kite himself; TR-015 disconnects Zerodha so it is last).
- After the close (2): TR-057 (AF-03, after 15:35, data only), TR-051 (W-34 worker stop; conditional, see section 4).

CLOUD (49): proven in a cloud browser or test before the round, not repeated on the PC.
- 003, 004, 005, 006 (alert row states, Continue, Exit from alert, close last leg; seeded alerts), 016 (Plan watch lines), 020, 021, 022 (feed or API stopped: wording, greyed buttons; scenario feed), 024, 026, 027, 029, 030, 031, 033, 037, 053, 058, 059, 061, 062, 063, 064, 065, 066, 073, 074, 075, 076, 077, 079, 080, 081, 082, 083, 084, 085, 086.
- 038 to 048 (ledger D-rows, closed market ok; wording and figures on a seeded trade).
- Several of these say "live market + PC browser" in the register; the Needs column records where the author saw it run, not a class. Feed-stop rows (020, 021, 022, 061) must not be done on his live PC on a day with nine running trades and an 876 watch.

Not runnable today (8), carry as given, do not walk: TR-012 and TR-036 (real order placing off, ADR-281), TR-018 and TR-019 (hold-back relay not built), TR-023 (D-TG-2, fix NOT IN, owner will not fix), TR-034 (no leg expires today), TR-071 and TR-072 (FJ2, 50 s "not listed"; fix NOT IN, owner will not fix).

## 2. Settled before the round starts (no PC time needed)
1. Build facts by git, before 08:00. Run this turn: `git merge-base --is-ancestor` for bcbff804 (TR-006) = IN and 3260e094 (TR-016 Lane R3) = IN. `git log --grep pnl-totals` shows db0a62ce9 merging `fix/pnl-totals-1127` into the integration branch, so TR-025 "UNKNOWN" most likely reads IN (confirm with `--is-ancestor db0a62ce9 ebfb207b8`; not run). Still to resolve with git: TR-028, TR-076 (#724 fix commit not found). TR-001 and TR-017 stay UNKNOWN by nature (no fix exists, watch only).
2. Known FAIL or decision, recorded not judged: TR-023, TR-071, TR-072 (owner 29 Nov 17:21), TR-011 (590 gap accepted), TR-016 stop figure not built. Owner questions stay open and are written down as seen: Q1 (alert exit answered at once), F3 (ADR-330 (60) vs D-05), 'Acted on' vs 'Completed' (TR-028), 'not listed' wording (TR-053), Cancel clears the staged exit (TR-037), LR-Q18 (TR-057).
3. Plan faults to fix in the register tonight (T5):
   - TR-040 to TR-048, TR-064 and TR-085 name trades 155 to 164 (C1, C4, C6, C7, C9) that were deleted on 25 Nov (TR-040 says so). Seed new trades of those shapes in the cloud; do not hunt for them on the PC.
   - TR-027 uses "NIFTY 1 Dec 25900 CE"; 1 Dec has expired, use an 8 Dec contract. The TR-007 title example "1 Dec" is stale too.
   - TR-050 says "three samples" but lists four times (09:30, 11:00, 13:00, 14:30): take four.
   - TR-026: the 0DTE half was 1 Dec; skip it.
   - TR-052 expects nine trades; recount first.
4. Cloud walk of the 49 CLOUD rows (with seeding) done and recorded with its proof level (T7) before 08:15. A CLOUD row that fails becomes a finding, not a PC task.
5. Standing cautions (register header): wait one minute after any worker restart before trusting the badge; many "Paper P&L paused" lines mean the API is down, reload once; set the new stop on a moved leg yourself.
6. Record only, fix nothing on the day; one PR 722 comment; for 876 write "NOT proven", never "Fixes".

## 3. What the PC round is made of (26 rows plus a sample of 10)
One browser window, one helper, memory stop below 3 GB, tabs closed after each check (T6). Money path first, but clock-bound rows keep their slot.
- 08:15-09:10 gate: message the PC session; TR-068, TR-060 (owner logs in to Zerodha first), TR-069 only if before 08:36, TR-070 with the pre-open part of TR-056, TR-035. Set up TR-002 (stop already crossed, 1-rupee target on named trades) before 09:15. If prices are not flowing by 09:20, do not start the first slot (TR-060).
- 09:15-09:45: TR-001 starts (15 min, then hourly), TR-002 at 09:15-09:30, TR-050 first sample 09:30, TR-052, TR-009 and TR-010 at the first paper exit, TR-014 and TR-013 at 09:45 with one small real position the owner holds.
- 10:00-10:30: TR-049, 30 quiet minutes (nothing else touching the API).
- Late morning to afternoon: TR-007, TR-008, TR-025, TR-028, TR-032, TR-055; TR-011 and TR-017 passively; TR-050 at 11:00, 13:00, 14:30.
- Cross-check sample (10 cloud-proven rows, T4), in a quiet slot on his real data: TR-004, TR-005, TR-006, TR-026, TR-027, TR-033, TR-053, TR-058, TR-059, TR-075 (chosen because they failed on 27 Nov or use his data). 004/005/006 reuse the TR-002 alert; use a separate trade for 006.
- 15:30-15:45: TR-056 after-close half, TR-057 (after 15:35).
- 16:30, last: TR-015 (disconnect Zerodha).
- A cloud-proven row that fails in the sample is a fault of the cloud method; find the root cause the same day (T4).

## 4. What is left out of the PC round, and why
- Not runnable (8): listed above.
- TR-054: needs a second tester; solo owner writes NOT CHECKED.
- TR-067: conditional, only if the weekend PASS is seen broken.
- TR-078: needs the owner's DevTools device toolbar (#853), cosmetic, no money; carry to a later round.
- All 49 CLOUD rows except the 10 sampled.
- TR-051 (worker stop over 2 minutes) is the owner's call: it blinds the worker while nine trades have stops and the 876 watch runs, and the row itself says never while a stop is watched. Recommend after 15:45 only, with his yes, or defer. It also covers TR-072.
- Anything that sends an order request or changes data without the owner's yes (TR-036 not run; TR-073, TR-074 cloud only).

## Owner decisions needed
1. TR-051 worker stop: after 15:45 on the PC, or defer.
2. TR-013/TR-014: confirm he holds one small real position placed and closed by himself in Kite.
3. TR-054: confirm a solo day (NOT CHECKED).
