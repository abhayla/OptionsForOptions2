# Round 1 record, PC test round of Sat 28 Nov 2026 (extract)

Extract made for this task from `docs/process/test-plan-weekend-2026-11-28.md`; every piece below is copied word for word and its source line is given. In the table only the first two columns of the plan are kept; its third column (what the plan then changed) is left out.

## Result (plan line 377)

Round 1 (PC, commit `5fc6b102`, 28 Nov, PR #722) closed at 13:58 IST with **PASS 15, FAIL 8, PARTIAL 41, BLOCKED 11 of 75 checks** (the 12:20 detail, 55 checks so far, had 11 PASS, 7 FAIL, 26 PARTIAL, 11 BLOCKED; SW-6 moved from FAIL to PASS at 13:58: draft #220, feed stopped, "Held at my broker" unticked, Confirm pressed once: the dialog showed "The market is closed. Orders can be placed once it opens.", the request `POST /paper/strategies/220/orders` answered 409, paper order rows 965 before and after).. The coordinator's reading: **16 of the 33 FAIL or PARTIAL rows were faults of the plan or the set-up, not of the product.** This version fixes the plan; the rows are in section 1A. The ten changes the coordinator asked for:

## What the PC saw about the screen server (plan line 379, the part in brackets only)

(round 1's route fault: vite reads the API route list once at start, so `/api/plan-watch`, `/api/monitoring-state` and `/api/market/exit-state` lost their `/api` prefix and answered 404 until it was restarted at 11:37)

## Memory (plan line 508, the part in brackets only)

(PC round 1, 13:37: free memory fell to 1.7 GB and the API, worker and feed had to be stopped)

## What round 1 found, row by row (plan lines 402 to 428)

| Row (round 1 result) | Cause |
|---|---|
| W-26 FAIL | **plan/set-up fault:** written on the stale screen server (void), raise-lots step skipped |
| W-01 FAIL | **plan fault:** Reset keeps typed levels by design; #209's plan block prints no stop or target figure (O-R-09) |
| W-02 FAIL | product (24 s for 9 trades; "the poll waited ... for the database gate"); may be inflated by load |
| W-03 PARTIAL | unclear (same cause as W-02; builder #209: "The page could not get an answer from the server.", "The expiry list could not be read. Try again in a moment.") |
| W-13 FAIL | product: the page gives up on "Answered alerts" before the server answers (about 6 s) |
| W-32 FAIL | **plan fault:** used the "Change expiry" select |
| W-34 FAIL | product (a real worker defect) |
| W-04 PARTIAL | **plan fault:** strategy 155 does not exist |
| W-05, W-35, W-28, TC-2, W-07, T2-06, T3-01, T3-12, T3-17 | known D-1 (no stored Zerodha session: no stored close reaches the screens) |
| W-06 PARTIAL | unclear: steps 2 to 5 not run (the two totals matched: "Includes 17 closed strategies." and "9 strategies left out: their prices are not live.") |
| W-14 PARTIAL | plan fault (likely): the Target and Target (Rs) boxes are linked, so "show different values" cannot be reached by typing |
| W-15 PARTIAL | plan fault: the sentence orders the two legs by leg number ("one Buy and one Sell"); the same-side variant was skipped (the side badge did not flip) |
| W-20 PARTIAL | **plan fault:** B-N1 changed shape; the sentence exists on #209 |
| W-21 PARTIAL | **plan fault:** the table `actionable_alerts` does not exist |
| W-29 PARTIAL | **plan fault:** fixtures absent (real row, SENSEX trade, bought call) |
| TC-5 PARTIAL | **plan fault:** wrong address |
| W-31 PARTIAL | **plan/set-up fault:** stale tabs polluted the count |
| W-25 PARTIAL | parts B, D, E not run (they need the feed or API stopped) |
| T1-16 PARTIAL | **plan fault:** needs exactly one unpriced trade; the PC has 9 |
| T2-17 PARTIAL | **plan fault:** wrong address (Completed screen) |
| T3-09 PARTIAL | **plan fault:** the dismissed row had no reason chosen |
| T3-13, T3-15, T4-01 PARTIAL | unclear: steps not run (no user playbook; single delete then Undo; Live card leg table) |
| T4-03 PARTIAL | **plan fault:** the long-name fixtures C5 to C9 do not exist |
| W-30, W-33, W-09, W-10, W-11, W-17, W-19, T1-14, T2-19, T2-21, T4-04 BLOCKED | no monthly Iron Condor trade / "R2 test" playbook (cannot be created with the market closed); known D-1; needs owner approval; no alert with an opportunity row; throttle and window resize not possible in that browser; Monday only; no plan on a draft; saving a stop would change a running trade |
| PASS (11): W-12, TC-1, W-16, W-18, TC-3, W-22, W-24, TC-4, EXTRA-2028 (the year reads 2026-12-01), T1-18, T2-09 |  |

## Set-up facts (plan line 430)

**Round 1 set-up facts that matter for round 2 (PC, 10:20 IST):** the database tunnel was down at 09:51 and restarted hidden at 09:53; migration 0059 applied 09:59; the DB test file `test_migration_0059_last_close.py` showed 9 passed and 4 failed (a test defect: a time sent as text, error 22000 against the expected 23514: for Lane N); `db_run.py` ran an old test copy at revision 0030; **the seed refused 15 of 17 rows because the snapshot's `name` column holds the trading symbol; the PC fixed it with a renamed-key copy and "written 17" followed, a rerun "unchanged 17"** (set-up step 5b of this plan now says so); API log "paper settlement: no broker session" (known D-1). Data pulls: for strategy 207, 0 suggestion rows 13:14 to 13:36 and 4 later, all lapsed; the 2028 date: no stored expiry of 1 Dec 2028.
