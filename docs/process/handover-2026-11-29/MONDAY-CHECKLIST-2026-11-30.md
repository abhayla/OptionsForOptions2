# Monday 30 Nov 2026 checklist (build ebfb207b8, paper only)

Who: OWNER = you, PC = the PC session, COORD = the coordinator session. Record everything as PR 722 comments, with the time, the words seen and the counts.
Anything that needs a decision goes to the owner as one question at a time with a recommendation.

## 1. Before 09:15

1. OWNER: start the PC and log in to Zerodha. Nothing else is asked of you before the open.
2. PC: the app runs on ebfb207b8 (the wave 4 build, frontend only on top of e2ab69bc0). Check the commit shown, not the memory of it.
3. PC: the worker is up and monitoring (its monitoring list answers, not an empty list).
4. PC: the market feed is connected (a fresh tick, not an old one).
5. PC: the database is at 0064_order_attempts, one head. No migration, no downgrade.
6. PC: memory above 3 GB free (rule: stop below 3 GB). One browser window, one helper at a time, tabs closed after each check. Server disk was 89.9 percent on 29 Nov: read it once and say the number.
7. PC: the one tab caution for Positions stays ON unless the two Positions checks of the wave 4 pull passed. If they passed, say so in one comment and lift it. If not, keep it and tell COORD.
8. COORD: confirm by a direct message that the PC read this list. A comment alone is not delivery (loop rule of 29 Nov). Check the PC session state again at 09:00 and at 09:30.

## 2. From 09:15: the checks that need the live market

Everything below is PC ONLY or live market. Nothing here is a code change. A failure is recorded, not fixed on the day.

1. PC: the 12 second plan watch wait on the real link. Measure the plan watch for the running trades (nine on the last count) and say how long one answer takes and how many queries it made. B3's rig gave 10 queries in 1.76 s at 0.134 s a query, so a 12 s wait would be a fixed wait, not a query cost. Record both numbers.
2. PC: W-34, worker restart timing. Restart the worker once, then time how long until the badges read right. Record the start time, the time badges are right, and what the badges said in between. Do it after the first 15 minutes are quiet, never while an exit or a stop is being watched.
3. PC: rows marked not walkable because they need live ticks. Walk each once the feed is live and record pass, fail or still not possible:
   - W-30 Positions Plan watch, steps 3, 5 and 7.
   - I-131 and the silent index tick reading "not watched" (needs a silent feed; if the feed never goes silent, write "not seen").
   - The live half of W-35, if the plan still lists it.
   - I-182 Execute lock live stays not walkable while real order placing is off.
4. PC: issue 876, the stop alert that was missing on 27 Nov at 13:28 (strategy 207). It is NOT reproduced after six attempts, so the stop in that case is not proven. Tell the owner this in those words.
   - What to watch from 09:15 for the first 15 minutes, then once an hour: the worker's one line per cycle, which names the strategy id, the price source and the reason whenever a leg cannot be priced.
   - Also watch the monitoring list answer for that strategy: is it listed, is its plan watched, and does any leg show "not watched" with a reason.
   - If a stop should fire and no alert shows: copy the worker lines for that strategy for the 5 minutes around it, the monitoring list answer at that moment, the stored plan of that strategy (words and counts only, no secrets), and the time on screen when you noticed.
   - Record it as one PR 722 comment titled "876 watch", with: time, strategy id, log lines, list answer, alert seen or not, and what you did not check. Do not close the issue. Never write "Fixes" for it.
5. PC: the Execute door. A press that stores nothing and ends on an error can leave its attempt open and block that strategy (freeze review Major 1, accepted for Monday). If any Execute press ends on an error, record the strategy, the time and the next answer (590 or not) and stop pressing on that strategy.
6. COORD: read the PR 722 comments every 30 minutes until 15:30, wake the PC if it is idle with items left, and note anything that belongs on the after Monday list.
7. OWNER: only if the PC asks one question. Answer it in your own words. Nothing else is needed from you during the day.

## 3. Rules that hold all day

1. Paper only. No real order is placed by anyone.
2. Real order placing stays off under ADR-281 until the owner says otherwise in his own words. A relayed or implied yes does not count.
3. Real = paper is not in this build. Real rows run on the 27 Nov rule, ADR-330 (64).
4. No database change: no migration, no restore, no row edits, no downgrade. Stopping a process is not a database change, but never stop the database service.
5. No new code, no push to the build branch, no pull of a new build. A defect found is recorded with its evidence and goes to the after Monday list.
6. Report as PR 722 comments only (words, counts, times). No private links or keys in them.
7. If memory falls below 3 GB or the app stops, stop the checks, say so in one comment, and wait for COORD. Do not restart over open work.
8. A result is called done only at the level it was proven: cloud test, cloud browser, PC, or live market.

## Added 29 Nov 17:15 IST from PC round 3 (ebfb207b8)
* Caution (owner): after any worker restart, wait one minute before trusting the monitoring badge; for about 50 seconds planned trades read as if they had no plan.
* Caution (owner): many "Paper P&L paused - prices not live" lines on Positions mean the API is down; reload once it is back.
* Caution (owner): when moving a leg, set a new stop on the new leg yourself; the Review dialog still shows the older stop sentence (D-TG-2).
* From 09:15 (PC): triggers on a real position once Zerodha is connected (R3-T); after one accepted paper exit, Exit stays greyed with "Placed on paper. Loading the position again." until the list reloads, then is live on the new quantity (wave 4).
* From 09:15 (PC): W-34 re-measure reading the reason every 10 seconds after a worker stop.
* Caution (owner), open question Q1: pressing "Exit the position" from an alert marks the alert answered at once; if you then Cancel the Exit dialog the alert stays answered (gone from Active). Re-check Alerts after a cancelled exit.
* State (PC, 17:1x Sun): app up on ebfb207b8, database 0064, round 3 results in screen-checks-2026-11-29-r3.md on the PC (local commit cfa3ebfb).

## Corrections, 29 Nov 18:10 IST (these override the lines above)
* The 12 s plan watch wait and W-34 were MEASURED in PC round 3 on Sunday: plan watch 2.8 to 5.1 s per answer (PASS); W-34 PARTIAL (worker-down reason within 5 min 17 s, exact moment unknown; restart 56 s). Monday: only the W-34 re-measure reading the reason every 10 s, and the plan watch with live prices.
* One-tab caution on Positions: LIFTED. Round 3 two-tab check on ebfb207b8 passed (0 exit requests in either tab). The own-exit half ("Placed on paper. Loading the position again." until the list reloads) is checked at the first paper exit on Monday.
* Question names: "Q1" in this checklist is the PC's label (Cancel after "Exit the position" from an alert); in AFTER-MONDAY section (c) the numbering is that file's own.
