# Session handover 2026-11-10 (night, 23:20 IST): GC-ICSAFE, live market day Wed 11 Nov next

Goal: GC-ICSAFE, contract `docs/process/goal-contract-GC-ICSAFE-2026-11-10.md`, run log `docs/process/gc-icsafe-run-log.md`
(it stops at c43; rows c13..c51 are in the commit list only). Owner questions: `docs/process/owner-questions-2026-11-11.md`.
Previous handover: `docs/process/session-handover-2026-11-10-gc-icguide.md` (its live-price tasks 35-36 are now rows c10, c11).

- Branch: `build/gc-icsafe`, work folder `OptionsForOptions2-gc-icsafe` (created by `wt-new.ps1`, TTL 48h from 10 Nov 20:41).
- Head: `64c26ec90c953ddd210301951e9b24805bcc4581` (c50 merge, 23:06). Nothing is pushed; no PR of this run exists yet (contract section 1: one PR at the end).
- Base: main `5a8f568351c5c2aecc3c97b03a79cafe02e26d06`. Commits over it: 71 (`git rev-list --count 5a8f5683..HEAD`, run this turn).
  The contract commit is `d9735310e3392c2b94c32bd071b99fbdc5e7d0b2`. The work tree was clean (`git status --short`: no output).
- Not measured tonight: the branch tip was not re-tested after the 23:06 merge by me; no pass counts below are from this
  turn. They come from commit subjects and the run log, and are said so.

## DONE
Each line is what the commits and the run log show. "Gate: not re-run" means the row's test was run by its builder or the
orchestrator earlier and I did not re-run it tonight.

- c01-c06, set-up (run log, 10 Nov 20:40-20:56): PR #690 merged (main `fec23bbe`); `853dffe2` (#689 toast) and
  `724fbe7e` (10 Nov notes, PATH-63 chain) merged by sha (`28c9e386`, `0fac11d3`); loose main edits on the branch (`2f4c112d`);
  reuse map in the run log. c12 core proof (run log 20:47:22): the stored login was read by a process with no live-market
  object and one funds read worked, "margin read OK ... age 0.1 s". Limit: it used the margin reader's Kite client, not the
  whole `screen_margin_reader` chain with a strategy basket.
- c20, c21: `docs/process/demo-ready-checklist.md` (draft, not approved) and question Q1 (`42bf4981`). F-31 holds ten asks, not nine.
- #680 daily contract list (c31-c33): `3d12c1cd` accepts a strike-grid change and still refuses a cut-off file; run log: 99 passed
  in `tests/instruments`; ADR-284 in `c1632e93`. The live no-force refresh (c34) is NOT done, see PENDING.
- #686 calendar (c28, c29, c30): end-date warning and the no-calendar state in the backend (`bd78b819`, merge of `26db4385`), banner on
  every screen (`3e4ef1ca`), ADR-285, owner note N1. The Notifier alert half is under PENDING (reworked after the review).
- #627 worker login (c22-c24, c50): worker reads the stored login (`86e2b670`, merge of `1603f29d`); worker keeps running without
  broker settings, and an old login is dropped on a failed read (`ee7f8af3`, merge of `1ac2ea24`; `tests_app/test_background_stored_login.py`
  +24 lines). Gate: not re-run tonight.
- #685 items 4, 5 (c15, c16): limit in force on the record, Rs format, four trigger labels with migration
  `backend/ofo_app/alembic/versions/0051_trigger_label_words.py` (`3d985731`), "max profit at index 0" says so (`ee05152c`).
- #689 (c19 code part): toast comments say "Issue 689" (`18adcc04`) after the token check read "#689" as a colour and failed
  `common-components.test.js`. The on-screen confirmation (page keeps updating while the toast is up) is not recorded: PENDING.
- c43 old branches: table in the run log; `build/gc-ictrack-pr-cap` deleted (it was `44863868`, ancestor of main); five others kept and listed.
- c44 Q3, c42 note N2, c25 Q2: written in `owner-questions-2026-11-11.md`.

## PENDING
Rows whose code a later commit touched after their check ran go here, with the commit to re-run on. Everything below is
for the Wed 11 Nov session unless it names another day, and the session does it unless "owner" is named.

1. **Re-run on `64c26ec90c953ddd210301951e9b24805bcc4581`, one DB file at a time** (`python scripts/orchestrator/db_run_fresh.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`;
   the database host also serves production). These rows were called done earlier and then changed by the 22:38-23:06 fix rounds
   (c50, c51 after the Tier A reviews), so they are not DONE until the named file passes on this commit:
   - c27/c28 alert rework (`2ab56687`, `88737a6f`): `tests_app/test_notifier.py`, `tests_app/test_worker_watch.py`, `tests_app/test_worker_heartbeat.py`.
   - c14/c13 lapse, now restart-safe with the stored adjustment count (`311d449b`): `tests_app/test_background_cycle.py`,
     `tests_app/test_background_db_gate.py`, `tests_app/test_record_limit_in_force.py`.
   - c36-c39 #682 one connection per request, the limit check changed in `5a4dfa2c`: `tests_app/test_one_connection_per_request.py`
     (must answer both routes at pool size 1, under 5 s), `tests_app/test_paper_adjustment_limit.py`.
   - c23/c24 worker login after `1ac2ea24`: `tests_app/test_background_stored_login.py`, `tests_app/test_background_day_open_margin.py`.
   - Also `tests_app/test_reply_inventory.py` and `tests_app/test_migration_0051_trigger_labels.py`, plus the domain tests `tests/strategy/test_templates.py`
     and the ruff ratchet (a "ruff ratchet back to baseline" fix was needed at `999244e2`).
2. **Live rows, Wed 11 Nov from the open:** c07-c09 (calendar, login, live stack), c10 (weekly and this-month condors, watched and
   adjusted once on paper), c11 (next-month and two-months-out), c34 (today's contract refresh with no hand-push, on ofo_dev, log
   line with added / delisted counts). `backend/ofo/market_calendar.json` lists 10 Nov, 24 Nov and 25 Dec as holidays and not
   11 Nov (checked this turn with `grep`).
3. **c40, the loss alarm with no screen open** (live day, run from the work folder): count of checked T-16 lines > 0 and count of
   `adjust_trigger_missing_margin` = 0 in the worker log between two named times. This is the proof for #627; nothing says it holds until it runs.
4. **ofo_dev database is at migration 0050** (previous handover). Branch adds 0051; apply it to ofo_dev before the live stack starts
   (unmeasured whether done). Command is the alembic one in `backend/ofo_app/alembic.ini`; read `.claude/rules/project/alembic-migrations.md` first.
5. **Reviews: verdicts not in any record I have.** c41 (#688, Tier A) is in the run log: FIX-LIST, 1 major, 4 minor; N2 says
   a second review passed. For c46 and c47 (Tier A, worker login and warnings) the commit `c8fd98de` says "Tier A review finding", and
   c48/c49 (Tier B) are not recorded. After the c50/c51 fixes, the touched areas (alerts, lapse, #682 limit check) need a fresh review
   or a recorded "nothing to fix" before the PR (rows c50, c51 stay open until then). Session does this, by Tier A/B rules in contract rows 46-49.
6. **Rows with no commit or record tonight:** c17, c18 (re-screens on test data, PATH-60/61/63; Chrome stopped drawing tabs on 10 Nov),
   c19 on-screen proof, c45 (diff read against run rule 12), c55 verifier pass, c56 (Tue 17 Nov, same-day condor), c57.
7. **#688 merge** (c42): the commit list holds no merge of it; N2 says it merges on green. Do it with `scripts/orchestrator/merge.py` after
   checking its checks are green; the 8 old throwaway test databases are not dropped (wait for the owner's OK from 9 Nov).
8. **Row c52/c53/c54:** this note, then merge main into the branch (`git merge` of current main; contract row 52) and ruff; then
   `python scripts/orchestrator/prepush.py` once under Desktop Commander (TOTAL PASS plus a marker for HEAD); then the one PR. Not started; no prepush marker exists for any commit.
9. **Deviations list** in the run log has seven entries; add: c50/c51 fix rounds after the reviews; the heartbeat threshold is 120 s
   (REQ-115 AC-6) not the contract's 180 s (already entry 5). The run log is not updated past c43: update it.

## BLOCKED
- **Owner, Q1** (`docs/process/owner-questions-2026-11-11.md`): approve the demo-ready checklist. Until then `docs/process/demo-ready-checklist.md` decides nothing.
- **Owner, Q2** (same file): OK to register this app with the shared Notifier on the production server (new project block, new key,
  `pm2 reload notifier`). Until answered, c25 ("one real test warning on the phone") stays PARTIAL; the heartbeat and calendar
  alerts are proven only against a fake Notifier.
- **Owner, Q3** (same file): OK to delete the old work folder `OptionsForOptions2-OptionsForOptions2-gc-icguide` (10 lines of notes already on the branch). It stays.
- **Owner, from 9 Nov:** read the 23 new texts (`gc-icguide-new-texts-2026-11-09.md`, task g25), OK to drop the 8 old throwaway test
  databases (`db_run_fresh.py --sweep`), and Q1 of `owner-questions-2026-11-09.md` (privacy clean-up; contract says not touched).
- **Owner, December:** load the 2027 holiday list (N1; nothing to answer now). Until then, from 1 Jan 2027 every day reads "no calendar".
- N2 is information only, no answer needed.

## PARKED
No issue number below was checked in the tracker tonight (I had no tracker access); the numbers come from commit subjects and run log.
- #691: three small leftovers of the #688 review (run log 21:03, `83001ed6`; N2). Deferred issue.
- #692: leftovers of rows c14, c16, c27 (`44eb0e80`, 21:50). Deferred issue.
- #686: 2027 holiday list itself (owner/maintainer step in December); warning and no-calendar state are built, row c30 recorded the changed design. Issue stays parked (previous handover).
- #685 items 1, 2, 6, 7 (test-data only, and a separate Completed tab): untouched by design, stay in #685. Item 3 and 5 remainders: see #692.
- c25 remainder (one real Notifier message to the phone; waits on Q2): no issue yet; the next session files it as "GC-ICSAFE c25: register this app with the shared Notifier, send one test message" with `scripts/orchestrator/gh_issue.py` (the contract's row stays PARTIAL until then).
- Old branches `build/gc-ictrack`, `build/gc-ictrack-iv`, `build/gc-ictrack-mig`, `build/gc-ictrack-plumb`, `build/gc-ictrack-trig`, `docs/adr-275-one-code-path`: kept, listed in the run log; deletion is the owner's call. No issue yet; the next session files one "old branch list" issue if the owner does not answer.

## NEXT
Owner decision first: none blocks the live day (Q1-Q3 can wait).
1. 08:45 IST Wed 11 Nov, before the open: `git log --oneline -1 build/gc-icsafe` in the work folder (expect `64c26ec9`, or this note's commit on top of it), then
   `grep -n "2026-11-11" backend/ofo/market_calendar.json` (expect no output: a trading day).
2. Apply migration 0051 to ofo_dev, then start the live stack from the MAIN checkout (not the work folder) with the commands in
   `docs/process/session-handover-2026-11-08-gc-ictrack.md` lines 53-56 (feed with `FEED_MODE=bus`, Redis 6380, API 8765, vite 5173), under Desktop Commander `start_process`.
   Those are Windows `set` commands; they live in that file, not in a script.
3. The owner logs in at `http://127.0.0.1:5173/api/broker/zerodha/login`; then c10, c11, c34.
4. Between live rows, the DB re-runs of PENDING item 1, one file at a time: `python scripts/orchestrator/db_run_fresh.py . python -m pytest -c pytest-app.ini tests_app/test_one_connection_per_request.py` first.
5. After the close, `python scripts/orchestrator/prepush.py` only once the PENDING reviews and c40 are done.

## Notes and what I did not check
- Always-loaded rule budget (cap 8192 bytes, `.claude/kit/budget.json`): this branch changes only `CLAUDE.md` (+2 lines, the standing-direction pointer
  from PR #690) and no rule file (`git diff --stat 5a8f5683 HEAD -- .claude`: none). `python tools/kit_selftest.py` this turn: "ok: (c) within context budget", "all checks passed". The byte figure itself is not printed by that check.
- Status page rows c01..c57 (not available to me): the next session must make them match this note before stamping any row done.
- The input list shows one commit out of time order (`2ecf0d4d`, 21:16, listed after 21:34) and repeats the last five commits as short ids; no information was dropped.
- Timers, background jobs, open lanes: none recorded in the commit list or run log. Whether the 10 Nov live stack or test-data stack (API 8766, page 5174) is still running is not recorded: check before starting the live stack (the two cannot run together, role `ofo_app` limit 10).
- Worktrees: this run's `OptionsForOptions2-gc-icsafe` (TTL 48h, expires 12 Nov 20:41 IST: remove only after the PR merges, never before), `OptionsForOptions2-OptionsForOptions2-gc-icguide` (Q3).
