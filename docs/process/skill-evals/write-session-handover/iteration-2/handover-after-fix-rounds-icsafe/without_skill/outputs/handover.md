# Session handover 2026-11-10 (night, 23:20 IST): GC-ICSAFE, live market day is Wed 11 Nov

Contract: `docs/process/goal-contract-GC-ICSAFE-2026-11-10.md`. Run log: `docs/process/gc-icsafe-run-log.md`
(stale: its last entry is c43 at 21:03; the rows below from c45 on are not in it yet). Owner questions:
`docs/process/owner-questions-2026-11-11.md` (Q1, Q2, Q3 open; N1, N2 are information). Status page rows c01..c57
were not available when this was written, so every state below comes from the branch's 64 commits, the contract and
the run log. Check the page against this note first and fix any row that disagrees.

## In plain words

Everything built so far sits on the branch `build/gc-icsafe` in the work folder `OptionsForOptions2-gc-icsafe`
(head `64c26ec9`, 23:06). Nothing is pushed and no pull request exists, by the owner's rule (one PR at the end, after
the full pre-push check). The code for all four first-user failures is written and unit-tested. What is NOT done is
everything that needs a live market: the real-prices checks, the proof that the loss alarm rings with no screen open,
and the live refresh of the contract list. Tomorrow (Wed 11 Nov) is the first trading day since 9 Nov, so those come
first.

## Warnings

- The work folder was opened 10 Nov 20:41 with a 48-hour life: it expires about 12 Nov 20:41. Do not let a sweep
  remove it. The branch is not on any remote, so the folder is the only copy. Keep committing after every row.
- 10 Nov was an NSE holiday. Before anything else on 11 Nov, confirm that 11 Nov is not in
  `backend/ofo/market_calendar.json`. Later holidays: 24 Nov, 25 Dec. The file ends on 31 Dec 2026.
- Paper only (ADR-281): no real order, no click in a Kite order panel. No account figure goes into any file.

## DONE (on the branch, committed)

Setup and collection
- c02 work folder and contract commit; c03 PR #690 merged (main `fec23bbe`); c04 `853dffe2` (#689) and `724fbe7e`
  merged by sha; c05 loose main-checkout edits saved on the branch and restored; c06 reuse map in the run log.
- c12 core proof, run early on the evening of 10 Nov: a process with no live-market object read the stored login and
  made one funds read, "margin read OK at 20:47:22, age 0.1 s". Limit: it used the margin reader's Kite client, not
  the whole `screen_margin_reader` chain with a basket. Row c40 proves the whole chain.

Iron condor faults (named defects only; the freeze holds)
- #685 item 3 (c13, c14): a record of a position the user has since changed now lapses (`position_changed`, reusing
  `playbook_store.lapse_all`). Round 2 (c50, `311d449b`): a record stores the adjustment count it opened at, so the
  lapse survives a worker restart. Test-first commits and merges present.
- #685 item 4 (c15): a record prints the limit in force, the check screen's number.
- #685 item 5 (c16): Rs format; trigger labels T-09, T-11c, T-14t, T-19 reach an existing database through
  migration 0051; "Max profit" that is the payoff at index 0 now says so (engine flag, reply field, label).
- #689 (c19, code half): toast comments say "Issue 689" because the token check read "#689" as a hex colour and failed
  `common-components.test.js`. Toast dedupe and cap added in c51.

First-user failures
- #680 daily contract list (c32, c33): the guard accepts a strike-grid change and still refuses a cut-off file.
  Builder sha `3d12c1cd`, 99 passed in `tests/instruments`. ADR-284 records the rule.
- #686 calendar (c28, c29, c30): 30-day warning, one alert a day, "calendar has no dates for <year>" distinct from
  "market closed", on the indices reply, the withheld reason and a banner on every screen (`3e4ef1ca`). ADR-285,
  note N1. `MarketStatus.NO_CALENDAR` already existed, so no new state.
- #682 hanging screens (c35 to c38): one database connection per request. The two named routes, then
  adjustment-approaches, Execute and the Compare readers (`3e7bcc26`). c50 follow-up: the adjustment limit judges the
  position before the request's orders (`5a4dfa2c`, merged `64c26ec9`).
- #627 loss alarm (c22 to c24, c50): the worker reads the stored login on every margin read, so a late login is
  picked up (`53f7c524`, `1603f29d`). Tests for no login, expired login, late login. Missing broker settings now mean
  "T-16 not checked" and the worker keeps running; an old login is dropped after a failed read (`ee7f8af3`).
- Heartbeat and alerts (c26, c27, c51): the worker writes a heartbeat each cycle; the API judges its age once a
  minute. After the Tier A review (c51): one alert per change of worker state, retry until sent, a not-sent log, no
  redirects, secret key, a future heartbeat reads as unreadable, and the daily cap counts delivered alerts, not
  attempts (ADR-286 reworded). Test-first replay tests exist.
- c25 Notifier client (one POST, named result states, never raises) and the egress-gate door.

Clean-up and finish line
- c20, c21 demo-ready checklist draft and owner question Q1 (F-31 has TEN asks, not nine).
- c41 Tier A review of PR #688: fix list, fixes done, second review passed, proven on the real server (first run
  293 s, second 5 s). Three leftovers filed as issue #691.
- c43 old-branch table (in the run log); `build/gc-ictrack-pr-cap` deleted, five others kept and listed.
- c44 asked as Q3; the old folder stays until answered.
- Deferred issues filed: #691 (#688 leftovers), #692 (leftovers of rows c14, c16, c27).

## PENDING (needs a live day or a later step), in this order

1. c07 calendar check, c08 broker login for today (the 10 Nov login ran out at 06:00; the owner logs in once at
   `http://127.0.0.1:5173/api/broker/zerodha/login`; if absent at 09:20, write an owner-questions note and re-check
   hourly).
2. c09 start the live stack (Redis 6380, API 8765 in bus mode, vite 5173; commands in
   `session-handover-2026-11-08-gc-ictrack.md`; Desktop Commander `start_process`). RUN IT FROM THE WORK FOLDER, not
   the main checkout: main does not have any of the fixes above, so a main-checkout stack cannot prove c34 or c40.
   This departs from c09's wording; record it as a deviation.
3. c10, c11 live iron condor checks (weekly and this month; next month and two months out). Screenshots plus one
   value per step.
4. c34 contract-list refresh with no `force` on ofo_dev; log line with added and delisted counts.
5. c40 loss alarm with no screen open: worker log between two named times. Done when T-16 checked lines > 0 and
   `adjust_trigger_missing_margin` = 0. Contract says "day 2", but with the stack running from the work folder
   on 11 Nov it can be proved the same afternoon; if that is not done, it waits for Thu 12 Nov. Close the screen first.
6. c17, c18, c19 (screen half): re-screens on test data (PATH-60 / PATH-61, PATH-63 January roll) and the toast
   screenshot while it is up. Blocked on 10 Nov by Chrome not drawing (about 3 GB free memory); the test-data stack
   (API 8766) and the live stack cannot run together (role limit 10).
7. c39 the c36 guard test green at pool 1, both routes under 5 s, plus touched DB files, one at a time with
   `db_run_fresh.py`. Not seen in the commits; treat as not done.
8. Reviews: c46 (worker login) and c47 (warnings) Tier A, c48 and c49 Tier B. The commits from c50/c51 look like
   fixes from them, but no verdict is written down. Find the verdicts; if there are none, the reviews are not
   done. Second red of one failure class needs an independent reviewer before a third try (rule 9).
9. c45 senior-developer read of the whole diff (only a small comment commit exists; treat as not done), c52 this
   handover plus merging main into the branch and ruff after, c53 `prepush.py` under Desktop Commander, c54 the ONE
   pull request and `merge.py <pr> --reviewed-sha <sha>`, c55 independent check of done lines for c13-c19 and
   c22-c40, c57 final report and work folder removal.
10. c56 Tue 17 Nov only: same-day iron condor on live prices. If the session is not running, contract closes PARTIAL.

## BLOCKED on the owner (none stops tomorrow's live work)

- Q2: OK to register this app with the shared Notifier on the server (new project block, new key, `pm2 reload
  notifier`). Until answered, c25 stays PARTIAL: the client and alerts are proven only against a fake Notifier, and
  no real test message has been sent. Recommendation in the file: yes.
- Q1: approve the demo-ready checklist. Q3: delete the old GC-ICGUIDE work folder (notes confirmed saved).
- Older: read the 23 new texts (g25); OK to drop 8 old throwaway test databases; privacy clean-up Q1 of the 9 Nov
  file (not touched); load the 2027 holiday list in December (N1).
- PR #688: reviewed twice and meant to merge on green. I did not see a merge in the commit list, so confirm its
  state with `gh` before assuming. One owner-questions line (N2) is written.

## PARKED

Nothing newly parked this session. Still parked from before: #684, #661. #686's 2027 list itself is the
owner/maintainer step N1.

## Deviations from the contract (add to the run log; items 1 to 7 are already there)

1. Started 10 Nov 20:39 on a holiday evening. 2. c12 run early and with the funds read only. 3. #682 causes differ
from the contract. 4. No new calendar state. 5. Heartbeat threshold 120 s (REQ-115 AC-6), not 180 s. 6. Briefs were
hand-written, `check_brief.py` not run. 7. F-31 has ten asks. 8 (new). c46/c47 fixes changed ADR-286's alert rule to one
alert per change of state with a daily cap and retry, not one per day per state as the contract says. 9 (new). Live
stack from the work folder.

## NEXT, in order

1. Before 09:00 on 11 Nov: read this note; open the work folder; `git status` and `git log --oneline -5` (head should
   be `64c26ec9` or later); update the stale run log; check the status page rows against this note.
2. c07 calendar check, c08 login, c09 stack from the work folder.
3. c12 follow-up chain is c40: run it in the same session once the stack is up.
4. c34, then c10 and c11.
5. After the close: c17 to c19 re-screens, c39 test run, then find the review verdicts and run what is missing
   (c46 to c49), c45, c52, c53, c54.

## Notes for the next session

- Heartbeat: judged stale after 120 s in market hours; silent outside market hours and on holidays.
- Test-first order held for the fix commits (red commit before the fix) except where a row only added tests.
- The last commits tonight (c50, 22:51 to 23:06) show review findings were still arriving. Do not assume the review
  cycle is finished.
