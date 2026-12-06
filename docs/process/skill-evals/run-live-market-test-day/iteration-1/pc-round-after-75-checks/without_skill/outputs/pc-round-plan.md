# Plan: how PC round 2 is run (written Sat 28 Nov 2026, 14:15 IST)

Standing-direction step: clean-up work beside step 3 (first-user fixes); no new build work. Test-day calls are the
coordinator's as test manager; the owner is asked only for a real order, spend, a database change on a market day, or a
decision row. Spec basis: `test-plan-weekend-2026-11-28.md` v5 (commit e95e2ff35, sections 0 and 2), the round 1
record of 28 Nov, ADR-330 (plan reset keeps typed levels). The rule `cloud-first-testing.md` (T1 to T6) is applied as
it stands in the checkout (it was committed after 14:15 today; flagged here).

## What round 1 wasted (75 checks: PASS 15, FAIL 8, PARTIAL 41, BLOCKED 11)

| Waste | Real case | Size |
|---|---|---|
| Plan faults run on the PC | wrong address (TC-5, T2-17), wrong control (W-32 "Change expiry"), table `actionable_alerts` does not exist (W-21), strategy 155 does not exist (W-04), fixtures C5-C9 absent (T4-03, W-29), dismissed row with no reason (T3-09) | 16 of 33 FAIL/PARTIAL |
| Stale set-up | vite not restarted: `/api/plan-watch`, `/api/monitoring-state`, `/api/market/exit-state` answered 404 until 11:37; stale tabs polluted W-31; `db_run.py` tested an old copy at revision 0030; seed refused 15 of 17 rows | hours |
| Steps not run | W-06 (steps 2-5), W-25 (B, D, E), T3-13, T3-15, T4-01 | part of 41 PARTIAL |
| Checks that cannot be done today | needs market, owner approval, or a fixture that cannot be made | 11 BLOCKED |
| Load | free memory 1.7 GB at 13:37, API/worker/feed stopped; the 24 s plan watch may be inflated by a second tester | |
| Known D-1 re-found | W-05, W-35, W-28, TC-2, W-07, T2-06, T3-01, T3-12, T3-17 (no stored Zerodha session) | 9 rows |

## Rules of round 2 (each answers one waste above)

1. **Nothing goes to the PC that the cloud can prove (T1 to T5).** Before 21:00 every check is classed CLOUD or PC ONLY
   with a one-phrase reason. PC ONLY = real DB change on the owner's data, his rows, link speed to his DB, his machine,
   the feed. Wording, dialogs, counts, refusals and closed-market states are walked once in a cloud browser on seeded
   data first. The PC runs the PC ONLY list plus at most 10 cloud-proven checks as a cross-check sample. A sample check
   that fails means the cloud method is faulty: root cause the same day.
2. **Plan-fault gate, done in the cloud before the round (T5).** For every check confirm each address, control, table,
   strategy id and fixture exists: `/strategies/completed-strategies`; the leg's own expiry chip (W-32); tables
   `paper_alerts` and `strategy_alert_style`; strategies 209 and 201; W-14 (Target boxes are linked: reword so the step is
   reachable); W-15 (sentence orders legs by leg number); W-20 (the sentence is on #209); W-01 (expect the "Put back to the
   playbook's values" list or "Nothing differed from the playbook, so nothing was put back."). A check with an
   unreachable step is rewritten or removed, not sent. Missing fixtures (long names C5-C9, real-row SENSEX trade, bought
   call, monthly Iron Condor, "R2 test" playbook) are made in the cloud or the check moves to Monday. T1-16 needs exactly
   one unpriced trade and the PC has 9: Monday.
3. **Set-up is one fixed block with a gate (target 25 min; no check starts before "round 2 set-up done at HH:MM, commit
   <id>").** In order: DB tunnel up, role connections counted (limit 10); verified backup; **[OWNER APPROVAL]** 0060 then
   0061 in one step with the new code (`alembic heads` = `0061_order_request_keys`); Redis up (else 503
   `request_key_store_unavailable`); `select count(*) from last_close` still 17 (no new seed); restart order API, worker,
   feed, then **vite**; one browser window, stale tabs closed; Ctrl+F5. Then the **route gate** through the vite port:
   `/api/real/strategies/209/triggers`, `/api/plan-watch?strategy_ids=209`, `/api/monitoring-state`,
   `/api/market/exit-state` must all answer 200; a 404 means restart vite and look again. Migration tests use
   `db_run_fresh.py`, never `db_run.py`.
4. **Go/no-go on the build.** Lane Z2 said "ROUND 2 READY FOR THE PC: NO" at 12:30 (fix lanes FJ, FD3, FE3 outstanding).
   The PC starts only on a coordinator-sent commit that carries 0060 and 0061 and whose status says READY. If it is not
   ready by 21:00 the round waits. Round 1 code is never run on the changed database.
5. **Memory and load.** One window, one helper at a time, tabs closed after each check, free memory written before each
   block, stop below 3 GB (T6). Never run `prepush.py` or the full push check on the PC. Speed checks (W-02, W-03, W-13,
   W-17, SW-8) run with one tester only; write the server's own request time from the API log beside what the page
   showed. A dropped link is "infra, re-run", never FAIL.
6. **Order of checks.** (a) round 1's 8 FAILs again (W-26 with the numbered raise-lots step, W-01, W-02, W-13, W-32,
   W-34 first), (b) checks that first carry a new fix, (c) the PC ONLY list, money/stops/exits first, (d) the 10-check
   sample last. Time-box 15 min per check; at the box write PARTIAL with the step reached and move on.
7. **Do not run what cannot pass today.** Known D-1 rows are run only where the stored `last_close` is the thing under
   test (W-33 should now show the stored close); the others are written "known D-1" with no PC time. The 11 BLOCKED
   (monthly Iron Condor, throttle/window resize, Monday-only, saving a stop on a running trade, no plan on a draft) go to
   the Monday list. W-25 B, D, E (feed or API stopped) run as one block at the end so the stop disturbs nothing else.
8. **No PARTIAL by omission.** Each check is numbered steps; PASS only if every step ran. A skipped step is named with
   its reason. W-06 steps 2-5, T3-13, T3-15, T4-01 get their preconditions made in the cloud walk.
9. **Record format.** On every FAIL or PARTIAL write at once: sentence seen (exact), sentence expected (exact), known or
   new. Each row carries the build commit, the proof level (cloud test / cloud browser / PC / live market) and time.
   Observations and usability notes are two lists; nothing is fixed during the round.
10. **Status every 60 minutes** on PR #722 in the fixed STATUS format, with the free-memory figure added.
11. **Stop conditions.** Free memory below 3 GB, the DB link down over 10 min, or two plan faults found on the PC in one
    hour: stop the block, fix the plan in the cloud, resume. Every plan fault found on the PC gets a row in
    `docs/process/friction-log.md` (text to add after the round: date, "plan fault found on PC", check id, what, fix).

## Schedule (round 2 window Sat 21:00 to Sun 01:00)

| Time | Block |
|---|---|
| now to 20:30 (cloud) | classify all checks; plan-fault gate; create fixtures; cloud walk of the CLOUD list; pick the sample of 10 |
| 20:30 to 21:00 | coordinator confirms READY and sends the commit; owner approves 0060/0061 |
| 21:00 to 21:30 | set-up and route gate |
| 21:30 to 22:15 | round 1's FAILs again (one tester) |
| 22:15 to 23:30 | PC ONLY list |
| 23:30 to 00:15 | cross-check sample (at most 10) |
| 00:15 to 00:45 | W-25 B/D/E block (feed/API stopped), then restart |
| 00:45 to 01:00 | results, Monday list, friction-log rows |

## Counters for success

- Plan faults found on the PC: target 0 (round 1: 16).
- PARTIAL from an unrun step: target 0.
- PC checks the cloud could have run: at most the 10-check sample.
- Stale-server 404s: 0; set-up under 30 min; lowest free memory at least 3 GB.
