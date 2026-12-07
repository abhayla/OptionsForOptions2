# Session handover 2026-11-10 (night): GC-ICSAFE, branch build/gc-icsafe, live market day is Wed 11 Nov

Contract: `docs/process/goal-contract-GC-ICSAFE-2026-11-10.md`. Run log: `docs/process/gc-icsafe-run-log.md` (its last
entries are c43; the work after that is only in the commit list, see "Not recorded" below). Owner notes:
`docs/process/owner-questions-2026-11-11.md` (Q1, Q2, Q3, N1, N2). Standing direction: steps 1, 2 and 3
(`docs/process/standing-direction.md`). Previous handover: `session-handover-2026-11-10-gc-icguide.md`.

Written 10 Nov about 23:20 IST. The run started at 20:39 on a holiday evening (10 Nov was an NSE holiday), so all the
code work was done tonight with no live prices. Tomorrow is the first live day.

## In one paragraph
Everything that can be built and tested without a live market is built and merged on the branch: the loss alarm's
worker login, the watcher heartbeat and its alerts, the calendar warning, the daily contract list fix, the "screens
that hang" fix, and four of the iron condor fixes. Nothing is pushed and no pull request exists for it (the contract
says one PR at the end). What is left is the live proof, the open owner question about the phone alerts, the
remaining reviews, the gate and the PR.

## DONE (on branch `build/gc-icsafe`, last commit 64c26ec9 at 23:06; none of it is on main or pushed)
- Set up (c02-c06): contract committed; PR #690 merged on main; #689 toast fix and the 10 Nov notes merged by sha;
  the loose main-checkout edits saved on the branch; reuse map written.
- c12 core proof (run early, 20:47): a process with no live-market object read the owner's stored login and made one
  funds read: "margin read OK at 20:47:22, age 0.1 s". No figure stored. Limit: it used the margin reader's Kite client,
  not the whole `screen_margin_reader` chain; c40 proves the whole chain.
- #627 loss alarm (c22-c24, c50): the worker reads the stored login on each margin read (so a late login is picked up);
  tests for no login, expired login, late login, token hygiene; missing broker settings now reads "T-16 not checked"
  and the worker keeps running; a failed read drops the old login.
- #686 calendar (c28-c31): calendar end date and 30-day warning (pure functions), banner on every screen, the indices
  reply and the withheld reason name the missing year, closed-market banner hidden when the calendar has no dates for
  the year. ADR-285. Owner note N1.
- #680 daily contract list (c31-c33): the guard accepts a strike-grid change and still refuses a cut-off file; tested on
  the real 9 Nov list shape. ADR-284.
- #682 screens that hang (c36-c38, c50): one database connection per request for the paid routes named (orders,
  adjustment-check, adjustment-approaches, Execute, Compare readers); the adjustment limit now judges the position
  before the request's orders. Guard test at a pool of one connection.
- #685 iron condor fixes (c13-c16, c50): records lapse when the position changes (`position_changed`), and survive a
  worker restart (a record stores the adjustment count it opened at); a record prints the limit in force; four trigger
  labels fixed by migration 0051; "Max profit" that is the payoff at index 0 says so.
- Warnings (c25-c27, c51): Notifier client (one POST, named result states, never raises); egress gate allows the one
  configured https Notifier address; worker writes a heartbeat each cycle; the API judges its age once a minute;
  ADR-286. After the Tier A review the alert rule is one alert per change of state, retry until sent, a not-sent log,
  no redirects, the daily cap counts delivered alerts only.
- Finish line (c20, c21): `docs/process/demo-ready-checklist.md` drafted; approval question is Q1.
- #688 (faster test database): Tier A review gave FIX-LIST (1 major, 4 minor); fixed and a second review passed (N2).
  Leftovers filed as deferred #691. Whether #688 is merged yet is NOT known to me (see below).
- Other: old-branch table (c43); deferred issue #692 (leftovers of c14, c16, c27); toast comment fix.

## PENDING (in this order tomorrow)
1. **Before 09:00 (c07, c08):** check 11 Nov is not in `backend/ofo/market_calendar.json` (the 10 Nov holiday was
   missed once already; the file's remaining holidays are 24 Nov and 25 Dec). Then check the owner's Kite login for
   the day: `broker_sessions` row for today and `/user/profile` answers. Last night's login expires 06:00 on 11 Nov,
   so the owner must log in again at `http://127.0.0.1:5173/api/broker/zerodha/login`. No login by 09:20: add a note
   to the owner-questions file, work other rows, re-check every hour.
2. **Start the live stack (c09), from the work folder `OptionsForOptions2-gc-icsafe`, not from main,** so the proof
   covers the new code. Start commands are in `session-handover-2026-11-08-gc-ictrack.md` (Redis 5 on 6380, API 8765 in
   bus mode, vite 5173). Run long processes under Desktop Commander `start_process`. Stop only PIDs you started.
3. **c40, the proof that matters most:** with no screen open, count T-16 checked lines in the worker log between two
   named times (must be above 0) and `adjust_trigger_missing_margin` lines (must be 0). Needs an open paper strategy.
   If it fails, #627 is not done.
4. **c10, c11:** live iron condors, weekly and this-month, then next-month and two-months-out: built, watched, adjusted
   once on practice money, through the screens. Paper only (ADR-281).
5. **c34:** today's contract-list refresh without `force` on `ofo_dev`; the log line must show added / delisted counts.
6. **c17, c18, c19:** screen re-checks (GC-ICGUIDE rows 26, 27, 29 on PATH-60/61/63; the toast screenshot for #689).
   These need Chrome; on 10 Nov Chrome stopped drawing tabs at about 3 GB free memory. Check memory first.
7. **Rows not in the commit list, so probably not done:** c39 (run the #682 checks and record counts per file), c46 and
   c48 and c49 (reviews: worker login, #685/#689/#680, #682), c45 (own read against the standards: one commit exists
   for it, check the row), c52-c55, c57. Check each status row, do not trust this list for them.
8. **c52:** write the final handover, merge main into the branch, ruff. Then **c53:** `python
   scripts/orchestrator/prepush.py` under Desktop Commander. Then **c54:** the one PR, with the Spec-deviation block,
   one CI run, `merge.py <pr> --reviewed-sha <sha>`. Then c55 (verifier) and c57.
9. **c56, Tue 17 Nov only:** same-day condor on live prices. If no session runs that day, the contract closes PARTIAL.

## BLOCKED / WAITING ON THE OWNER
- **Q2:** may this app be registered with the shared Notifier on the server (one new block, one key, a reload)? Until
  answered, c25 ("one real test warning on the phone") is PARTIAL and c27 / c28 alerts are proven only against a fake
  Notifier. The Notifier's health door does answer from this PC (HTTP 200). Do not touch the server without the OK.
- **Q1:** approve the demo-ready checklist (recommendation: as written). Not blocking.
- **Q3:** delete the old work folder `OptionsForOptions2-OptionsForOptions2-gc-icguide`? Notes in it are all saved.
- The 8 old throwaway test databases wait for an OK from the 9 Nov notes.
- g25: owner reads the 23 new texts; non-blocking.
- December: load the 2027 holiday list (N1); NSE publishes it in December.

## PARKED / DEFERRED
- #691 (leftovers of the #688 review), #692 (leftovers of rows c14, c16, c27): deferred issues filed.
- Nothing parked this run. Not in scope and untouched: #685 items 1, 2, 6, 7; #684; #686's 2027 list itself;
  the privacy clean-up Q1 of the 9 Nov notes; the restart service.
- Old branches kept for the owner (not deleted): `docs/adr-275-one-code-path` (safe to delete), `build/gc-ictrack`,
  `-iv`, `-mig`, `-plumb`, `-trig` (conflicts; probably old versions; not proven line by line).

## Deviations from the contract so far (list them in the PR and the final report)
1. Started on a holiday evening; the live rows moved to 11 Nov. 2. c12 run early with a funds read via the margin
reader's Kite client. 3. #682: the contract's three named readers were not the cause; other readers open the second
connection. 4. #686: no new state; `MarketStatus.NO_CALENDAR` already existed. 5. Heartbeat threshold is 120 s
(REQ-115 AC-6), not the contract's 180 s. 6. Builder briefs went out without running `check_brief.py` /
`copy_from_check.py`. 7. F-31 holds ten asks, not nine. 8. Added since the log: the alert rule in ADR-286 changed to
one alert per change of state with retry (Tier A review finding); #682 now also covers Execute and the Compare readers.

## Not recorded, and what I could not check
- The run log stops at c43. Commits after that (c13-c16, c23-c29, c36-c38, c50, c51) have no run-log entry yet: add
  them with their evidence lines.
- I had no status page rows, so which rows are marked done there is unknown. The commit list shows work, not that each
  row's done line was met. Treat "DONE" above as "built and merged on the branch", not "verified".
- No gate (`prepush.py`) and no CI has run; nothing here was run after the last commit at 23:06. The verdicts of the
  c46, c48 and c49 reviews and the merge state of #688 are not in the commit list.
- Pass counts per test file for the later merges are not in the list; re-run touched DB files one at a time with
  `python scripts/orchestrator/db_run_fresh.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`.

## Rules that bind tomorrow
Paper only, no click in any Kite order panel, no account figure in any file, iron condor freeze (fix named defects only,
a defect outside a row becomes a `deferred` issue), two rounds per item then park, no force-push, nothing pushed until
c53 passes. Every commit subject starts `GC-ICSAFE c<nn>`. Status rows: one update at a task's start, one at its finish.
