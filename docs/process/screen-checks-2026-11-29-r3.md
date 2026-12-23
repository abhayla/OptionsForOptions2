# Weekend screen checks, round 3 (PC, 29 Nov 2026, 16:33 to 17:10 IST)

Build: `ebfb207b8115ab339736ce9bc03dab1b4a334888` (wave 4; contains the frozen `e2ab69bc0`), local branch
`test/weekend-r3`. Database `0064_order_attempts`, applied at 11:05 to 11:09 after a verified backup on the owner's
yes; no migration in this round. Plan: round 3 page, `docs/test-plan-weekend-1127` at `e172957a7`. Paper only, market
closed, no Zerodha session, no database change. Browser work by a Sonnet helper; measurements, process stops and
starts by the main session (Opus), by recorded PID. No price, money or P&L figure is written here.

## Counts (16 rows)

| Verdict | n | Checks |
|---|---|---|
| PASS | 6 | W-02 server time, AF-07, RA2 stored-close P&L, F3 sentences, F2 plan block, wave 4 two tabs (0 POST) |
| FAIL | 2 | FJ2 paused sentence repeated (new), W-32 stop sentence (known D-TG-2, its fix lane is in the build) |
| PARTIAL | 6 | W-34, W-02 page, B3, D-2, W-25 part D, T3-09 |
| BLOCKED | 2 | R3-T (no real position), wave 4 "after an accepted exit" (market closed) |

Lanes by ancestry on `ebfb207b8`: all IN (FJ tests and newer head, FD5, RA, FE4, RA2, B2, FJ2, F2, F3, T, B1b, B3).

## Cloud-proven fixes that do not hold on the PC (stated first)

1. **FJ2 "one paused sentence with a time": FAIL.** It is right with the API up: P&L from the stored close with "As of
   27 Nov 2026, 15:30:00 IST", and the paused sentence 0 times. With the API stopped, "Paper P&L paused" printed about
   46 times on Positions.
2. **W-32 / FJ2 moved-leg stop sentence: FAIL.** The Review dialog still reads "The stop on <leg> will be removed;
   set a new one after the move.". The new text "The stop on the old leg may have been cancelled, and the new leg has
   no stop until you set one." is not shown.
3. **B3 query count:** a nine-trade plan-watch answer makes 24 to 25 queries (the lane states 10). Speed is fixed
   anyway (below).

## Measurements on the real link (main session, server log and the monitoring route)

- **W-02 plan watch, nine trades: PASS on time.** 5 reads at 16:42:27 to 16:42:44 took 2.8 to 5.1 s each, db 1.2 to
  3.0 s, 24 to 25 queries. Round 2 averaged 16.7 s with db about 12 s. The fixed ~12 s wait is gone.
- **W-34: PARTIAL.** With the worker stopped at 16:43:19, the reason read `workers_down` at 5 min 17 s (16:48:36). When
  it changed is NOT known: from 16:43:22 to 16:46:38 only the badge text was read, and "Monitoring paused" is the same
  in both states (only the reason line differs). So "about 2 minutes" (plan) is not proven or disproven; re-measure
  reading the reason every 10 s. Worker restarted at 16:48:51: `not_listed` within 6 s, then `market_closed` at 16:49:47 (56 s;
  round 2: 2.5 min). During those about 50 s the planned trades read `not_listed`, the sentence of a trade with no
  plan.

## Set-up

Frontend rebuilt (exit 0). No package change. No backend change since `3f0c90a0`. The old screen server was stopped
by PID. API, worker, feed and screen server restarted at 16:38 to 16:39, health healthy / connected, worker "5
strategies monitored". All routes answered without a 5xx: health, triggers, plan watch, monitoring state, exit state,
indices, paper list, and Positions on the API's own address. W-25 part D stopped the API from 17:06:34 to 17:08:44.

## Rows (browser, Sonnet helper)
| Check | Items proved | Build head | What I did on the screen | What the screen showed (exact text) | Screenshot file(s) | PASS / FAIL / PARTIAL / BLOCKED | State | Build commit | Time IST |
|---|---|---|---|---|---|---|---|---|---|
| 1 AF-07 | no-session real total, Connect sentence, raw JSON | ebfb207b8 | Opened Positions, Home | Real P&L reads a dash; "No broker is connected, so no real positions are shown."; Home: "Already trade with Zerodha? Connect when ready"; no error_class / BROKER_AUTHENTICATION text on Positions or Home (Alerts, Strategies not searched for it) | screenshot-1795951375609-1576.jpg | PASS (Positions, Home only) | no broker | ebfb207b8 | 16:52 |
| 2 RA2+FJ2+W-33 | stored-close P&L with time, paused sentence count | ebfb207b8 | Read Positions after load, then with the API stopped | Running: P&L figures shown with "As of 27 Nov 2026, 15:30:00 IST" on totals, every box, every leg; "Paper P&L paused" 0 times; Home: "Running strategies 9", no "left out". With API stopped: paused sentence "Paper P&L paused - prices not live, as of 29 Nov 2026, 17:06:34 IST" printed about 46 times (every figure cell) | screenshot-1795952211786-1585.jpg | RA2 PASS; FJ2 FAIL in the API-stopped state | API stopped 17:06:34 to 17:08:44 | ebfb207b8 | 16:52, 17:06 |
| 3 F3 | one no-broker sentence + Retry; My Strategies sentence; T3-09 | ebfb207b8 | Read Positions, My Strategies, Alerts > History | "No broker is connected, so no real positions are shown." (one sentence, no Retry while the API is up; with API stopped: "Could not load this list. Nothing was changed." plus Retry, twice); "Completed strategies are listed under Strategies > Completed Strategies." shown. T3-09: no "You dismissed this" / "No reason given" found on Alerts > Active/History text; dismissed row not located | n/a | PASS first two; T3-09 PARTIAL (row not found) | | ebfb207b8 | 16:55-17:07 |
| 4 F2 | Plan block words | ebfb207b8 | Builder #209 | "Stop: <percent> (Rs <amount>), not being checked: ..." and "Target: <percent> (Rs <amount>), not being checked: ..." shown; "No stop is set for this trade." not exercised; Stop+Stop(Rs) refusal skipped: would change data | n/a | PASS (shown words) / refusal skipped | | ebfb207b8 | 16:56 |
| 5 B3 | stored stop figure; Prices are not live | ebfb207b8 | Positions, builder 209/210 | Not-checked rows show a figure beside the stop ("-Rs ..." under Fires at); Positions boxes: no Draft heading; "Prices are not live; try again when they update" only seen with the API stopped; with API up builder shows no Draft heading on running trade | | PASS (stored stop shown); "Prices are not live" PARTIAL | | ebfb207b8 | 16:55-17:07 |
| 6 W-02 | timing, requests | ebfb207b8 | Reloaded Positions 3 times, counted requests | Page shows "Reading your paper strategies." for about 10 s; all nine boxes with rule rows within about 20 s of load; 3-minute watch not run in full (about 40 s plus later reloads). plan-watch requests: 1 per load plus 1 repeat (2 in first count); 1 monitoring-state; none pending more than one at a time seen | | PARTIAL (3 min not run) | | ebfb207b8 | 16:53 |
| 7 W-32 / FJ2 | stop on old leg | ebfb207b8 | Builder 210, changed 25700 PE expiry to 15 Dec, pressed Review and add, Cancel | "The stop on NIFTY 8 Dec 25700 PE will be removed; set a new one after the move." Confirm grey; "The market is closed. Exits can be placed from 09:15 on Monday 30 Nov." | screenshot-1795951720530-1579.jpg | FAIL | seen: old sentence / expected: "may have been cancelled, and the new leg has no stop until you set one." / KNOWN (D-TG-2) | ebfb207b8 | 16:58 |
| 8 D-2 screen | warning date words | ebfb207b8 | #194 Stops panel, typed a level on the 1 Dec 26050 CE leg (two values), no save, reloaded | No warning, no date words, no 2028, no leg-stop-risk reply shown after 5 s | screenshot-1795951793430-1581.jpg | PARTIAL (reply state not visible) | | ebfb207b8 | 17:00 |
| 9 Wave 4 | two tabs Exit dialog | ebfb207b8 | Both tabs: ticked a leg of #209, Exit (1), read, Cancel | Dialog: "Sold option with less protection: NIFTY 1 Dec 25600 PE." and "The market is closed. Exits can be placed from 09:15 on Monday 30 Nov."; Confirm grey. Requests: GET exit-risk and armed-exits only; POST count 0 in both tabs. Accepted-exit step: BLOCKED (market closed) | screenshot-1795951929383-1582.jpg | PASS (0 POST); accepted step BLOCKED | | ebfb207b8 | 17:02-17:05 |
| 10 W-25 D | API stopped | ebfb207b8 | READY 17:06:18; API-STOPPED seen 17:06:43 (file 17:06:34); pages reloaded by me | Positions: "The page could not get an answer from the server." (Real); "Could not load this list. Nothing was changed." + Retry; Exit (0) grey with "Prices are not live; try again when they update"; no leg tick boxes usable. Builder: "The page could not get an answer from the server." / "What this means: The numbers on this page are not shown, so none of them can be mistaken for current values." / "What is blocked: Nothing was changed and no order was placed." / "What to do next: Try again in a moment."; Exit all and per-leg Exit disabled. So dialog did NOT open (D-05 behaviour). Owner question F3 recorded. DONE 17:08; API-UP 17:08:44; after reload both pages recovered (figures, As of line, rows) | screenshot-1795952216188-1586.jpg | PARTIAL (reload state of pages was after my own reload) | | ebfb207b8 | 17:06-17:09 |
O-R3-01 | Positions with API down | Paper P&L paused sentence prints ~46 times | 17:06:34
O-R3-02 | Exit dialog on #209 | Sold option with less protection: NIFTY 1 Dec 25600 PE. | 17:03
