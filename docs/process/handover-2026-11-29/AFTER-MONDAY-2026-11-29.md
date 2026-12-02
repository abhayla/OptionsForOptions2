# After Monday: everything NOT in Monday's build (ebfb207b8), for the owner to choose from on Tuesday

Written 29 Nov 2026 from the master plan log (07:00 onward, newest line wins), the loop ledger, the 09:57 board data and the owner questions file.
Each line gives: what, where found (lane or review, time), money path yes or no. "Board 09:57" means the board gave the source but no minute.
Nothing here is started. Nothing is decided for you. Recommendations are marked as the coordinator's or the lane's.

## (a) Money path items first

1. Freeze review Major 1: an Execute press that stores nothing and ends on a non clean error leaves its real attempt open for good. Every later Execute with a new key or body is refused (590) and paper orders on that strategy are blocked too. Code: order_outcome.py and routes/execute.py (B2's code). Found by freeze review round 1, 29 Nov about 09:40. Money path: yes. Fails closed, but a strategy can be stuck. Owner accepted it for Monday at 09:51. Coordinator recommendation: fix first thing after Monday; on Monday a stuck strategy is a recorded finding, not a surprise.
2. Same class, Lane B2 (board 09:57): the Return door does not call record_outcome, so a real attempt with nothing stored blocks its strategy until evidence appears. Money path: yes.
3. Freeze review minors N1 to N4 (lock edge cases, round 2 on wave 3, 29 Nov about 11:25). Money path: yes. Read them in the freeze notes on branch docs/z4-freeze-1129. Not fixed, not assigned.
4. Freeze review F3 (round 1, 09:40): a 590 answer is classed as "refused" in tracking.js line 95. Money path: no. Seven more round 1 minors sit in Z4's results.
5. F1c review findings 3 to 5 (Lane F1c's Opus review, 12:54): minors on the Positions stale fix, recorded and not spelled out in the log. Read the review on branch fix/r3-positions-stale-1129. Money path: yes. Findings 1 and 2 are done (wording by owner decision 13:03; own 201 exit hole closed in 565c53a03, which is in the build).
6. Real = paper (R1 and R2), OUT of Monday's build by the owner's rule and the failed review (01:21). Monday runs on the 27 Nov rule, ADR-330 (64), for real rows. Money path: yes.
   - R1 stages 1 to 3 at 60f0f0efc (08:48): the stop blockers are fixed (one "still open" rule used by door and worker; 7 database tests red then green; it raised two query ceilings by one: plan watch 26 to 27, batch 10 to 11). Its migration is not yet renumbered to 0065 on the build head (board R1-0065, no proof). The independent re-review of this fix was NOT run (08:48: no review starts on work that does not join). Held on the owner's word.
   - R2 at 8ddf15958 (08:48): four leftovers done. Its two press browser walk was NOT done (R2 out of context). Held.
   - The review's blockers, found 01:15 by the Opus review: exit A then B in two presses leaves the index stop armed (paper.py about 1833); a fired stop disarms no other stop (paper_monitor.py about 704); a partial lot exit cancels the whole leg stop. R1 says all three are fixed on its branch; nobody has re-checked.
   - Review minors still open, money path no: 590 queries skip real_action_records; "booked 0" on a real reply; "Add to Paper" title on a real add; builder prints "Exit placed on paper" on the unknown path; confirmKind maps unknown to paper; earlier F2, F4, F10, Q4.
   - To join later: renumber to 0065, narrow re-review, two press walk, real browser walk, then the owner's word.
7. B2's three order path items (B2 out of context at 07:43; needs a fresh lane; the owner saw them as items 4 to 6 at 10:00 and said park 6, explain 4 and 5):
   - Item 4, B2's review minors on the order door (free own record, racing repeat answer, two key race test). The log says "four minors", the board lists three. Money path: yes. Not started.
   - Item 5, arrival deadline on the exit and trigger doors. Money path: yes. Not started.
   - Item 6, start-up query count (about 34 statements per trade, 12 avoidable, slow badges). PARKED by the owner at 10:02. Money path: no.
   - Coordinator recommendation (10:02): do not start 4 and 5 on a weekend with Monday trading; start them after Monday. They wait for your yes.
8. Positions Plan watch row: the stop figure needs server code in plan_watch.py; the server sends no next check time while prices are stale (Lane F2 and a walker, board 09:57). Money path: yes. After Monday.
9. Lock family, review findings on the builder and Execute locks (F1b review, FJ2 review, board 09:57), all money path yes: F1b minors F2, F3, F4, F6, F7 (lock merge, token uniqueness); the next lock save over an unreadable store writes over it; a 585 answer frees the Execute page lock (Opus F9); a tab opened after a storage wipe has no lock, only the server block covers it; SaveDraftBar polls the Execute locks every 5 seconds and gets 422.
10. Server stores a second exit sent with a NEW request id; only the page lock stops it (Lane W3, board 09:57). Money path: yes. This is also owner question 21 below.
11. Real position and live price: with a connected broker session and a calendar that cannot answer, a stale quote could still show (Lane B1b, board 09:57). Money path: yes.
12. Start-up route order check runs only in scenario mode; in production it rests on a CI test that checks presence, not order (Lane B2, board 09:57). Money path: yes.
13. Builder book panel greys Exit after a failed read (rule D-05 against ADR-330 (60)); staged exit stays after Exit then Cancel (ADR-330 (3)) (PC round 2, 28 Nov 22:50). Money path: yes. Both are also owner questions 5 and 6.

## (b) Walks not done (need the live market or a gap that is still open)

1. W-30 Positions Plan watch, steps 3, 5 and 7: not walkable without live ticks (W4, 13:11). Steps 2, 4 and 6 passed. Monday 09:15 or later. Money path: yes.
2. I-131 and the silent index tick reading "not watched": needs a silent feed, cannot be walked in the cloud (W2 07:43, W4 queue, walker note). Monday. Money path: yes.
3. 12 second plan watch wait on the real link: B3's rig shows 10 queries in 1.76 s at 0.134 s per query, so the wait is NOT provable from the cloud; one PC measurement decides (PC and B3, 07:43). Monday. Money path: no.
4. W-34 worker restart timing (badges after one worker restart): asked of the PC at 01:05, no result (07:11), moved into round 3. Monday. Money path: no.
5. I-182 Execute lock live: not walkable while real order placing is off (W2, 07:43), so it stays unwalked under ADR-281. Money path: yes.
6. FJ2 browser walk never run: second tab, moved leg with a stop, Add to Paper after close, Live card Plan door (review, board 09:57). Money path: yes. Needs a fresh walker.
7. W-35 live half and any walker row that needs a live tick: the board still shows W-07 and W-35 as "not started"; W4 later walked W-07 rows and the closed market half of W-35 (11:46 and 13:11); the live half is not reported. Money path: no.
8. D-11 and I-91 stay PARTIAL (W2, 07:43). The server sends no fields for closed rows on Positions (I-91). Money path: no.
9. Round 3 on ebfb207b8 is running at the PC (16:37). Its results come as one PR 722 comment; anything it finds is added here. Money path: yes.
10. R2's two press real = paper walk and the Alerts done line after a confirmed real Exit (R2 walk): out with real = paper, see (a) item 6. Money path: yes.
11. Wave 4 checks (two Positions checks on ebfb207b8): confirm they passed before the one tab caution is lifted (PC, 16:30 pull).

## (c) Open owner questions, one numbered list

Sources: Q1 to Q5 are in owner-questions-2026-11-28.md (X2, 28 Nov); "plan" is section 6 of the master plan; "board" is the 09:57 task board. Answered on 29 Nov and NOT listed: unknown result sentence (kept new, 10:18), Positions reload sentence (13:03), Major 2 fix today (11:29), own 201 one line fix (13:02).
1. Word after a paper order from an opportunity: "Completed" (REQ-112 AC-2) or "Acted on, Paper, not sent to Zerodha". Source Q1, plan 2, board W-10. Recommendation (X2): "Acted on, Paper, not sent to Zerodha"; "Completed at" is a product defect.
2. Alerts, Exit the position: alert answered before the dialog, Cancel leaves it gone (ADR-330 (3), (12)). Source Q2, plan 1. Recommendation: answer only when the exit is accepted.
3. Add to Paper name box saves a draft before the dialog opens (draft 226 "New Strategy"). Source Q3. Recommendation: no draft until Confirm. Spec basis: none found.
4. A running trade with no plan (4 of 9): keep "the worker does not list this trade" or a plainer line. Source Q4. Recommendation: "No plan: nothing is watched for this strategy".
5. After Exit then Cancel on the builder a staged exit stays and the first Discard does not clear it (ADR-330 (59)). Source Q5, plan 11 (Cancel after Exit all with nothing staged), PC found. Recommendation: Cancel clears what this dialog staged; Discard clears all on the first press.
6. Builder book panel greys Exit after a failed read: rule D-05 against ADR-330 (60). Source plan 3, PC. No recommendation in the sources.
7. Stored close: the word for a leg quote that is "live" for a stored close, the stored close time wording, the I-202 screenshot. Source plan 4, board B3-close. No recommendation.
8. Execute lock after a reload: lifts after 130 s, or on "I checked Kite". Source plan 5, board F2-qa, W2 D-W2-2. No recommendation.
9. Held position recorded by hand (ADR-292 (4)). Source plan 6. No recommendation.
10. An unsent prepared order form reading as real. Source plan 7. No recommendation.
11. Execute page lock on a repeat press. Source plan 8. No recommendation.
12. Table total follows the "Add booked P&L" switch, or not. Source plan 9, board F2-qb. No recommendation.
13. Rupee and percent stop wording; one stop wording not two (I-195). Source plan 10, board. No recommendation.
14. The "market is closed" prefix: RA2 wording or B3 wording; the doubled line. Source plan 12, board B3-prefix. The build pins B3's meanwhile. No recommendation.
15. About 30 new sentences to read before they stand. Source plan 13. No recommendation.
16. Unreadable lock storage: permanent block, or release after checking. Source board F1b-q1. Nothing built. No recommendation.
17. Real total hidden at 90 seconds or earlier. Source board F3-q90 (90 s is built). No recommendation.
18. Side toggle on a leg in the list (W-15), not built. Source board F3. Product decision, no recommendation.
19. Alert title of stop T-09 carries no amount; needs a new playbook version. Source board D-TG2-2 (W3 row 56 also open as wording). No recommendation.
20. PC keep alive for the server link (I-95). Source board X2. Needs your go ahead.
21. Is "a second exit with a new request id is stored" the contract? Source board W3. No recommendation.
22. When real = paper joins, and Monday's interim for real rows (ADR-330 (64)). Source: your 28 Nov 23:15 and 29 Nov 00:05 answers. Coordinator recommendation: after Monday, in order: R1 renumber and re-review, R2 walk, then join.
23. B2 items 4 and 5: start a fresh lane for them. Source: your 10:02 words. Coordinator recommendation: after Monday, not today.
24. The lupa test package: add one line "lupa==2.8" to requirements-dev.txt now or after Monday. Source: coordinator, 16:29, after you rejected the environment proposal. Recommendation: after Monday, no environment change.
25. Device trust for the lane sessions that cannot message (Z4, W3, B3, T, CC; F1b and R2 waited for your click). Source: coordinator, 07:43. Recommendation: approve, or accept that lanes report only through their STATUS lines.
26. Merge main into the work after Monday (main is about 1,800 commits behind; 3 hours to 2 days; saves about 15 minutes per check). Source: plan section 7. Needs your timing.
27. Whether any browser spec may stay red. Settled in practice: CI on ebfb207b8 is fully green (16:29). Listed only so it is closed.

## (d) Tooling and process findings

1. lupa missing on lane machines: six RA2 tests fail until it is installed; the push check does not compare packages (review, board 09:57; F1b blocked 07:50, fixed by installing). Money path: no. See question 24.
2. Device trust: lanes cannot send messages; the STATUS line is the only channel (Z4 from 02:45; W4 11:46). Money path: no. See question 25.
3. Scheduled messages fail on this account (access denied): sweeps and lane reminders never fire (coordinator, 07:03). Four restarts killed the in session sweep job; gaps 04:06 to 07:02 and 08:53 to 09:50. Money path: no.
4. CI frontend job depends on a live package mirror at run time: on ebfb207b8 the browser system packages failed to install, no test ran; one re-run passed (10:38 UTC) (CI, 14:45). The Playwright step also has no timeout of its own, so a slow step cancels the whole job and leaves no log (Lane T). Money path: no.
5. The lane push check skips all 2,413 database tests when the database setting is unset, and skips the browser specs; only the build lane and CI run them. A sentence change slipped through that way (the old unknown result sentence in two specs, found by CI 10:41). Money path: yes. Recommendation (lane lesson 29 Nov): grep the browser specs for any changed sentence.
6. PC memory drains while its session idles: the app, worker and feed stopped at 07:08 (PC, 07:11). You allowed it to stop other processes (07:14); 5.2 GB free at 11:10. The PC's PR watch also stops on low memory, so it never saw two pulls and lost about 4 hours (16:33). Fixed in the loop: a direct message after every pull. Money path: no.
7. Server disk 89.9 percent used (PC, 11:10). Money path: no. Needs clearing before it fills.
8. CI server job gives no readable failure summary; a red run cannot be read test by test (review). Route speed test test_route_latency_budget 388 ms against 200 ms (CI). Flaky: leg-picker.spec.ts:66 and :87, strategy-live.spec.ts:65, test_rate_limit_door once under load. Fake Redis drops a reply of about 30 KB under load (Lane T). Per file test databases behind the code head give a misleading SQL error (Lane T). Money path: no.
9. Coordinator context size and PC idle misses are fixed in LOOP-PROMPT.md (11:05, 16:37); the lanes skill rules are on the fix branch, commit 0759af5f7 on origin holds lessons 25 and 26.

## (e) Rest of the found, not assigned entries (board 09:57 unless stated; money path in brackets)

Settled since the board, do not act: test_n7 (fixed 5aee779d2), F1b builder Add lock fix (in the build, aced7f5c8), stale my-strategies test line (fixed), round 3 page (e172957a7), migration 0064 changed in place (PC went 0061 to 0064 fresh), CI cancelled run on 5aee779d2 (moot), W3's D-W2-1, D-TG-2 (passed 07:43).
Worker and speed
- Worker repeats an ownership read, a setting and a rule state write every cycle per trade (0.4 s over the PC link); write rule state only when it changes (review) [no].
- Plan watch fixed wait of about 12 s per answer, not a cost per query (PC 00:59, W-02) [no]. See (b) 3.
- Page must send paper_strategy_id on the outcome request for the new sentence (review) [no].
Review leftovers
- F2 review leftovers: unknown plan row filed as a stop by default; three more tests; Plan block not re-walked (review, 07:56) [no].
- R1's review next batch items (Lane R1) [no].
- Two shared test fixtures were re indented, making a large diff (Lane R2) [no].
Walker findings
- Second tab release on another leg took about 2 minutes (D-W2-2 variant, partial) (Lane W3) [yes].
- Leg expiry Review sentence: stop above 150 on an armed leg (D-TG-2); W3 passed it 07:43 (Lane W3) [yes].
- Alerts page shows no done line after a confirmed real Exit (R2 walk) [no].
- Server sends no fields for closed rows on Positions (I-91) (walker) [no].
Process
- X2 and CC items: CC's design of the full coordinator system waits for after Monday (CC, board) [no]. lane_watch.py and LESSONS-TO-CHECKS.md pushed, not in the build [no].
- The watch script should flag an overdue sweep (coordinator) [no].
- Lane B1b and B3 chose opposite wordings for "market is closed" (question 14) [no].
- Monday 09:15 checklist: written, see MONDAY-CHECKLIST-2026-11-30.md [yes].

## First after Monday (owner, 29 Nov 17:20 IST: not fixed tonight)
1. Positions with the API down prints "Paper P&L paused - prices not live, as of <time>" about 46 times (once per figure); wanted one sentence. PC round 3 FAIL. Money path: no.
2. Moved-leg Review dialog still shows "The stop on <leg> will be removed; set a new one after the move." instead of the decided sentence (D-TG-2). PC round 3 FAIL. Money path: close (stop wording).
3. After a worker restart, planned trades read "not listed" (the no-plan sentence) for about 50 s. PC round 3 W-34 PARTIAL. Money path: no.

## Correction, 29 Nov 18:10 IST
* Section (b): the 12 s plan watch wait is solved on the real link (PC round 3: 2.8 to 5.1 s); remaining there: 24 to 25 queries per answer against B3's stated 10, and the W-34 re-measure.

## Live day Wed 2 Dec 2026 (build ebfb207b8, paper only) — findings, newest last
- 09:45 MONEY FAIL F-a (TR register, PC comment 09:43): two Add to Paper presses (strategies 227, 228) ended on a no-answer message while the orders WERE stored (fills 09:37:03 on 227). On 228 the banner read "Nothing was changed and no order was placed." (false). On 227: "The last paper order got no answer and may be stored..." Breaks ADR-330 (74) sentence and ADR-016/017. Owner (09:45): caution today (after any error on Add to Paper or Execute, check Positions before pressing again), no fix today, FIRST on the fix list. Money path: yes.
- F-b: worker first listed new trades 71 s (227) and 80 s (228) after Confirm; 35 s and 21 s after the plan was set. Over the one-minute check. Money path: yes (unmonitored window).
- F-c: on 228 the builder read "No plan: nothing is watched" while the plan table under it read "Watching". Money path: yes (protection shown wrongly).
- F-d: Positions cards still "Loading the rule check..." at 09:43 (re-read pending).
- F-e: strategy 194 reads "Not being watched: the worker does not list this trade." (open/closed pending).
- F-f: strategy 210 is a draft in the database yet the worker lists it active; worker list 5 entries at 09:25, 1 at about 09:30; strategy 207 closed 27 Nov 12:57, before the 13:28 time of issue 876 (876 may not be a missed stop; unproven).
- 10:07 MONEY M2 (TR-007, PC 10:10): a stop exited 227's 26100 CE at 10:04 (Orderbook "Stop-loss ... crossed above 62.50", History once) but no pop-up and the bell stayed "6 unread". Possible issue 876 class (stop acts, alert missing). Capture requested. Money path: yes.
- 10:07 MONEY M3: open paper trade 194 "B-N1" shows "Monitoring paused - Health unknown - Not being watched: the worker does not list this trade." and "No plan"; the PC's 09:35 database read had counted 0 open strategies. Money path: yes.
- 10:07 MONEY M4 (TR-025): strategy 228 P&L in the same minute on five surfaces: Positions -141.86, builder -167.87, P&L Table -128.85, Positions again -154.86, My Strategies -106.09; Home total -61,783.10 vs Positions -61,656.83. Prices were moving; frozen-price re-read after 15:30 decides. Money path: yes (ADR-008 one engine).
- 10:07 Observability: the worker writes no log file on the PC, so the 876 watch cannot capture worker lines. Money path: indirect.
- 10:07 Test data: 10 register rows named trades that no longer exist (C3 to C9, 155, 159 to 164); re-targeted to equivalent trades where the check is generic.
- 10:07 Coordinator calls: third paper trade opened for exit and lot-limit rows; 228 stop tightened to a Rs 150 loss so the stop-alert test can fire today.
- 10:09 Correction (PC 10:15): the stored status holds only "draft" or "closed"; a draft with paper orders shows "Running". So F-f's "210 is a draft yet listed active" is NOT a defect (withdrawn), and "0 open strategies" was a misread. M3 stands and is sharper: 194 is a running paper trade (paper orders, last updated 27 Nov 09:21) that the worker has not listed, i.e. unwatched since at least today's start. M2 detail: the 62.50 stop (trigger 65) was armed by the PC test helper for TR-007 at 10:03:44 and fired 10:04:18; a second test stop (trigger 64, 112.00 on 25400 PE) fired about 10:07. Alert-row evidence pending. Worker lines go to the dev runner's console window, not a file.
- 10:10 MONEY FAIL M5 (TR-006, PC 10:11): after the last leg of 227 was exited (10:09:20, "Exit placed on paper (order 998)") and 227 left Positions, Alerts > Active still listed 227 rows and TWO NEW alerts fired for the closed trade at 10:10 ("Adjustments used reach the plan's maximum: 2"; "Loss from a 1% move (gamma) ... 4.1337 %"). Bell went 6 -> 8 instead of down by 1. Expected: History "Closed by system: the trade closed at HH:MM", bell -1, alert leaves Active. Same class as 27 Nov (alerts outlive the trade). Money path: yes. Also TR-005: after "Exit the position" from an alert then Cancel, the alert is gone from Active and NOT in History (alert lost; known Q1, worse than the caution said).
- 10:20 MONEY FAIL M2 CONFIRMED, issue 876 class REPRODUCED (PC 10:22): leg stop 112.00 on 227's 25400 PE fired 10:07:06 (Orderbook "Stop-loss: NIFTY 8 Dec 25400 PE crossed above 112.00 ... Stop") and NO alert row in Active or History (read about 10:12). The other leg stop (26100 CE, 10:04:18) did get a History row ("... Fired at 10:04 - Information at 10:04") but the bell stayed 6. So leg-stop alerts are inconsistent: one of two missing.
- 10:20 PASS: a plan loss stop on 228 (tightened to Rs 150 at 10:13:09 while the loss was Rs 279.50) raised "Plan loss stop: 390.0000 (rule 150.0000)" within seconds, bell 5 -> 6.
- 10:20 MONEY M6: third trade 229 (filled 10:16:27): Add to Paper again ended on the no-answer message although 4 legs were stored (F-a now 3 of 3 presses today: systematic, not chance). After that message no plan was offered ("No plan: nothing is watched"), and the worker did not list 229 at 10:19:29. A paper trade stays unwatched until a plan is saved, and the no-answer path hides the plan step.
- 10:20 Open: TR-006 conflict: 10:09 read saw two new 227 alerts fired 10:10 and bell 8; 10:12 read saw no 227 row and bell 5. Re-read pending. Worker per-cycle output is buffered to empty files (Python piped output), so no worker lines exist today.
- 10:24 CORRECTION (PC 10:25): the 10:07 stop DOES have a History row; "M2 confirmed / 876 reproduced" is WITHDRAWN (issue 876 comment corrected). M2 stays open only for the pop-up and bell (bell did not move at 10:04). M5/TR-006 downgraded from FAIL to PARTIAL: the two 10:10 alerts ended in History with "Closed by system: the trade closed at 10:09" as expected; they sat in Active briefly and fired a minute AFTER the close (oddity kept). 229 plan saved 10:21:22, worker listed it 10:21:51 (about 30 s).
- 10:37 PASS TR-007 (controlled repeat, PC 10:40): leg stop on 229's 25350 PE fired 10:30:46; pop-up caught ("Stop-loss: NIFTY 8 Dec 25350 PE crossed above 100.50 ... exited at 100.60 ... max loss at that point Rs 12,990.25"), one History row, no Active row, bell unchanged, as the register expects. Three of three leg-stop firings today show a History row. Open for the owner (design): leg stops raise Information only, never an Active row or the bell. Not checked: the arming-time sentence "If this stop fires, max loss becomes Rs X". Issue 876 (a plan stop firing by itself) is being set up on 229.
- 11:25 PASS (876 case, n=1): 229's plan loss stop (Rs 75, set 10:39:44, untouched) fired by itself 11:20: pop-up, bell 10->11, Active row with both buttons, two reads. 876 not reproduced; 27 Nov shape (rupee-and-percent stop on a trade older than its plan) still untested. Comment on issue 876.
- 11:25 MONEY M4 again (TR-065): Home total -58,825.60 vs Positions total -58,508.49 in the same minute (gap Rs 317; 09:44 gap Rs 126). After-close frozen-price read decides.
- 11:25 TR-054 PARTIAL: Plan watch answer 2.7 to 3.9 s over 6 calls vs the 2 s target. TR-055: "Option chain unavailable: not connected to live data." shown (context pending). TR-061: a stored leg stop shows "Not checked".
- 11:35 MONEY M7 (TR-051 W-34, PC 11:36): after the worker was stopped (11:30:12) every trade still read "active" for 1 min 54 s; "workers_down" only at 2 min 04 s (heartbeat expiry 120 s). For two minutes the screen says trades are watched when nothing watches them. Restart: "not_listed" ~40 s, badges right 50 s after start ("strategy list read in 36.7 s (236 statements)"). PARTIAL.
- 11:35 Likely mechanism for issue 876 (worker lines, 11:33): "strategy 228 loss rule true, nothing alerted: plan.rupee_loss alert_already_open" (same for 229, and T-14 on 210/229). A stop whose rule already has an open, unanswered alert fires silently. Next for 876: check whether 207 had an open alert for the same rule at 13:28 on 27 Nov. Also "check skipped: prices_leg_missing" on 228 and 229, "prices_stale" on 210 at restart.
- 11:53 PC 11:55: TR-008 PASS (crossed level refused; armed index exit fired by itself 11:44:47). TR-075 FAIL wording ("The 1 unsaved leg will be lost." vs "The 1 pending change will be lost."). TR-031 confirm sentence "you will hold no short call" differs from spec. TR-027: the 53-lots-per-order rule cannot be reached because the 100-lot leg rule fires first (gap). F-a now 4 of 4 presses. Closing 229 dropped the bell by 6 (its open alerts closed by the system; unverified). 228 and 230 (60 lots, no plan, unwatched) kept open for the API/feed window and the after-close P&L read.
- 12:57 OUTAGE: the PC session disconnected about 11:53 and the app stack (Redis, feed, API, worker) died with it some time between 11:52 and 12:55, because the processes were started as background tasks of the Claude run. Found 12:56; no worker watched 228 and 230 during the gap (no stop or alert could fire). Coordinator decided a detached restart (Start-Process, own log files, unbuffered). Lost: the 12:30 API/feed stop window, moved to 13:30-14:00. Fix for next test day: start the app stack as a service or detached process, never as a child of a Claude session.
- 12:57 Finding: API process memory 192 MB at 09:25 to 1,395 MB at 11:52 (about 1.2 GB in 2.5 h): possible leak. Money path: indirect (a dying API stops prices and exits).
- 13:37 PC 13:37 (scratch trade 231): MONEY FAIL TR-074: a percent stop (40) and a rupee stop (Rs 1000) save together with no refusal; the rupee value silently wins and the percent shows 26.12. TR-039 suspected money: after "Adjustments used 2 of 2" a third Shift still offered Confirm (settling with one press). Exit-then-Cancel again marked an idea "Acted on" and removed its alert with all legs open (Q1 class). TR-021: Exit dialog stayed open with a stale tick after the API returned. TR-052 speed: plan watch 6.9 s and 57 queries with 5 trades (grows with trade count). API/feed stops: screens degrade as designed (paused P&L, "no price", greyed Confirm). Ops: the feed needs FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE that are in no .env (first restart failed).
- 13:45 TR-039 settled: the third adjustment was refused by the server ('no room left: plan maximum of 2 reached. No order was stored'); screen-only PARTIAL, not money. TR-074 extra: 231's plan shows two stop lines at once ('loss of Rs 50.00' and 'loss of 2 x credit (Rs 11,843.00)'), unexplained by the screen.
- 14:06 PC 14:06: TR-086 PASS (rename). TR-073: a dismiss reason is stored but shown nowhere. TR-081: only 3 approaches offered (5+ case untestable). TR-049: 30 min of API log with zero 429s and zero quote failures. App processes survived every turn since 12:57 (detached start works).
- 14:56 PC 14:57 mop-up: TR-073 PASS, TR-078 PASS at 390 px (one heading). Home shows 'Already trade with Zerodha? Connect when ready' although the owner logged in to Zerodha and the feed is live: the app does not show a Zerodha connection (finding, check the broker link state after close).
- 15:20 PC 15:20: TR-010 PASS (two tabs, one exit request reached the server; the first Confirm press was ignored, the second sent). TR-026 blocked by the Strikes panel stuck on 'Reading strikes...' for over a minute; the P&L panel Total adds up only with an unlabeled 'estimated cost to close' term (money display). Speed collapse at 15:10: plan watch 18-22 s and plan screens 'Could not load the rules in force' for about 90 s (with the API memory growth seen earlier, a likely common cause). On 230, typing a rupee stop emptied the percent box (TR-074 class).
- 15:27 Issue 876, 27 Nov shape on 230 (plan newer than trade): rupee stop Rs 50,200 NOT exercised (closest 475 short at save, 1,840 short at 15:14:48); worker listed 230 ~70 s after the save; another rule alerted (margin %). M4 extra: plan watch 'Now' -46,020 vs leg loss -48,360 in the same second (15:14:48).
- 15:36 FROZEN-PRICE READ (15:31-15:36, legs stamped 15:30:00): Builder, P&L Table and Positions agree to the paisa for 228, 230, 231; Home total = Positions total (-85,918.24). M4 'P&L differs across screens' is WITHDRAWN as a money defect: the morning gaps were moving prices between reads. Remaining: (1) the four Positions cards' unbooked sum is Rs 302.75 off the aggregate; (2) Home counts 5 Running, Positions shows 4 cards: open trade 194 has no Positions card (an open position missing from Positions; money display); (3) My Strategies shows no P&L at all.
- 15:37 CORRECTION: trade 194 DOES have a Positions card (at the bottom, below closed strategies); the Rs 302.75 is its open leg, and all five Running cards add to the aggregate exactly. 'Open trade missing from Positions' is WITHDRAWN; what remains is display order (an open trade listed after closed ones) and 194 unwatched with no plan. TR-065 PASS.
- 15:40 TR-049 FAIL (15:07-15:30): when the API was slow, 'price budget: market read over 4.0 s, answered as not live' 260 times and 'index spot not available' 130 times during a live market (13:34-14:04 was clean). A slow server tells the user prices are not live, which can block an exit. Load partly from the PC's own test browsers. With the API memory growth and the 15:10 plan-watch collapse, likely one cause.
- 15:55 Close-out 15:55: TR-080 PASS; TR-022 wording FAIL ('No price for <leg>' instead of '<legs>: Prices are not live ...'); TR-033, 061, 064, 066, 084, 020 core steps pass, rest needs a live market or real position (Thursday). Option Chain stuck on 'connecting' after close (re-check live). API /health slow at 15:54 (2.5-4.5 s, one 5 s timeout) with little load: points again at the API memory growth.

### End of live day 2 Dec (coordinator, 16:1x IST)
Fix list, in order (money first; nothing was fixed today, build ebfb207b8 frozen):
1. MONEY: order press with no answer says "Nothing was changed and no order was placed" while the order WAS stored (4 of 4 presses). Must show the ADR-330 (74) sentence.
2. MONEY: a percent stop and a rupee stop save together; the rupee silently wins (TR-074); typing a rupee stop empties the percent box.
3. MONEY (suspected): screens say "active" for about 2 minutes after the worker dies (TR-051).
4. Server degrades under load: API memory 192 MB -> 1,395 MB in 2.5 h; plan watch 18-22 s and "Could not load the rules in force" ~90 s at 15:10; "answered as not live" 260 times in a live market (TR-049); /health 2.5-4.5 s after the close. Likely one cause; can block exits.
5. Plan watch queries grow with trade count (24 -> 57 queries; TR-052).
6. Alerts: Exit-then-Cancel loses the alert / marks the idea "Acted on" (TR-005, Q1); alerts fire a minute after a trade closes (TR-006); leg-stop alerts never raise the bell (design question).
7. Issue 876 lead: the worker raises no alert when an alert for the same rule is already open ("alert_already_open"); check 207's open alerts at 13:28 on 27 Nov.
8. Screen and wording: third adjustment Confirm enabled until refused (TR-039); stale plan block after save (TR-032); Exit dialog stuck after the API returns (TR-021); strikes panel stuck on "Reading strikes..." (TR-026); P&L Total includes an unlabeled "estimated cost to close"; wording rows TR-022, TR-031, TR-075, TR-076; open trade 194 listed below closed ones and unwatched all day; Home does not show the Zerodha login as connected.
9. Ops: start the app stack detached or as a service (it died with the PC session, about 1 hour lost); the feed needs FEED_MODE, REDIS_URL, LIVE_MARKET, DB_POOL_SIZE in no .env.
Cleared today: P&L agrees to the paisa on every surface with frozen prices (TR-025, TR-065); the adjustment limit holds at the server; plan stops fire by themselves with pop-up, bell and alert (n=1); one exit request per two tabs (TR-010).
Thursday (live market): the rest of the 34 PARTIAL rows' live steps, the 27 Nov 876 shape (rupee stop actually crossing on a trade older than its plan), Option Chain "connecting" re-check, a test-data setup first (one monthly trade, one leg with a stop, one idea left to lapse, a fresh draft for delete timing).
