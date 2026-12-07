# Session handover 2026-11-10 (night, 23:20 IST): GC-ICSAFE, end of the first evening

- Goal: GC-ICSAFE, contract `docs/process/goal-contract-GC-ICSAFE-2026-11-10.md` (standing direction steps 1, 2, 3;
  cards D-01, D-02, D-03, D-09, D-11). Run log: `docs/process/gc-icsafe-run-log.md`.
- Branch: `build/gc-icsafe` (work folder `OptionsForOptions2-gc-icsafe`; its path is in `git worktree list` run from the
  main checkout). Last commit: `64c26ec90c953ddd210301951e9b24805bcc4581` (23:06 IST). The branch is 71 commits over
  main `5a8f5683`; nothing is pushed and no pull request of this run exists (contract section 1: one PR, at the end).
- Plain words first: this evening was a holiday (NSE closed on 10 Nov), so the run started at 20:39 instead of a
  trading morning. The code and paper work of Stages C, E and F is written and was merged onto the branch by builders.
  Everything that needs a live market (rows c07-c12 except the early core proof, c40) starts tomorrow, Wed 11 Nov.
- I did not have the status page rows tonight. Row states below come from the commit list, the run log and the owner
  questions file. Status rows `c01..c57` still need to be stamped from the clock tomorrow as each row finishes.
- Commands run this turn for this note (results in the sections below):
  `git -C <repo> log --oneline -5`, `git -C <repo> status --short` (clean), `git -C <repo> rev-parse HEAD`,
  `git -C <repo> rev-list --count 5a8f5683..HEAD` (71), `git -C <repo> diff --stat 5a8f5683..HEAD` (102 files),
  `grep -c 2026-11-11 backend/ofo/market_calendar.json` (0), and the domain test run in DONE.

## DONE (what a command this turn or a recorded result shows)

| Row | Claim | Evidence |
|---|---|---|
| c01 | Start read; rows exist; no row already true; 10 Nov is a holiday | run log, 20:40 |
| c02 | Work folder and branch, contract committed | `d9735310e3392c2b94c32bd071b99fbdc5e7d0b2` |
| c03 | PR #690 (standing direction) merged | run log: main `fec23bbe` |
| c04 | `853dffe2` (#689 toast) and `724fbe7e` (10 Nov notes, January chain) merged by sha | commits `28c9e386d`, `0fac11d3f` |
| c05 | Three loose main-checkout files saved on the branch, restored on main, stray `.claude/g2.log` removed | `2f4c112de`; run log |
| c06 | Reuse map, with three corrections to the contract's section 2 | run log, "Reuse map (c06)" |
| c12 | Core proof: a process with no live-market object read the stored login and one funds read OK at 20:47:22, age 0.1 s | run log. LIMIT: it used the margin reader's Kite client, not the whole `screen_margin_reader` chain; c40 proves the chain |
| c20, c21 | `docs/process/demo-ready-checklist.md` drafted (TEN F-31 asks, not nine); approval question filed as Q1 | `42bf4981f`; `docs/process/owner-questions-2026-11-11.md` |
| c22, c31, c35 | Cause notes posted on #627, #680, #682 | run log 20:54 |
| c30 | 2027 holiday-list note for the owner (N1) and the #686 comment | `c1632e937`; owner-questions N1 |
| c32, c33 | #680: daily contract list accepts a strike-grid change, still refuses a cut-off file. ADR-284 | builder `3d12c1cda5582367e85ecc9d0c143f65b601aced`, merged `859e29a9e`; run log "99 passed in tests/instruments" |
| c41 | Tier A review of PR #688: FIX-LIST (1 major, 4 minor); fixed; second review pass; proven on the real server | run log 20:56; owner-questions N2 (verdict text in N2) |
| c43 | Old branches table; `build/gc-ictrack-pr-cap` deleted (was `44863868`, an ancestor of main); the rest kept | run log table |

Measured this turn (domain tests only, no database): `python -m pytest -q -p no:cacheprovider
tests/test_market_calendar.py tests/instruments/test_catalogue.py tests/instruments/test_catalogue_grid_change.py
tests/test_egress_gate.py tests/adjustment/test_playbook_eval.py tests/adjustment/test_approach_compare.py
tests/engine/test_metrics.py` gave **2 failed, 261 passed**. The two failures are
`tests/test_egress_gate.py::test_r4_percent_encoded_host_from_a_non_door_module` and
`::test_r5_bare_urllib_then_request_urlopen`: they failed with `URLError: Tunnel connection failed: 502` because this
sandbox forces a web proxy. With the proxy variables unset, `tests/test_egress_gate.py` gave 45 passed. So the failures
are the sandbox, not the code, but re-run them on the owner's PC (see NEXT 2).

Not claimed as done, on purpose: no database test file (`tests_app/*`) was run for this note; the host serves
production and the rule is one file at a time through `db_run_fresh.py`. The commit list holds no pass count for any
`tests_app` file, and no `prepush.py` run exists yet.

## PENDING (each row: what is left, who, what triggers it)

Rows whose code changed AFTER their last recorded check. They are not done until re-run on `64c26ec9` (the last
commit) by the orchestrator, one DB file at a time (`python scripts/orchestrator/db_run_fresh.py . python -m pytest -c pytest-app.ini tests_app/<file>.py`):

- **c25 to c28 (Notifier client, heartbeat, worker watch, calendar alert).** Merged `4e3f2c04f3a70479be295c65f42edd85633a57f9`, then reworked in c51 (`2ab5668723b3cf573f36699bf92fceecdcbfde19`, `88737a6ffc3d299e0ec0bbad0253288fd200429d`, merged `27f56a3e1bbee247c5f80bfafdbea7fab356efee`): one alert per change of state, retry until sent, cap counts delivered alerts. Re-run `tests_app/test_notifier.py`, `test_worker_heartbeat.py`, `test_worker_watch.py`. Threshold built is 120 s (REQ-115 AC-6), not the contract's 180 s (deviation 5). Trigger: tomorrow, orchestrator.
- **c25 itself stays PARTIAL.** The real test message to the owner's phone needs Q2 answered (see BLOCKED).
- **c13, c14 (alert left open).** Merged `3519bc997cb6ff270d54c153e6da1fe2b1071c9d`, then changed by `311d449b4b3e6d74aa4d4a2830170d832e6b8c9a` (records store the adjustment count; merged `c875ff70c50685657475e87142eeb98a650855ab`). Re-run the lapse tests; prove on PATH-60. PARTIAL: leftovers are in #692.
- **c15, c16 (limit in force, labels, migration 0051).** Merged `3d985731aef2da51d13d84f3ce47067b37f1dc30`, then `ee05152c0` and `717bd619d` touched it. Needs `tests_app/test_migration_0051_trigger_labels.py`, `tests/strategy/test_templates.py`, name guard, reply inventory, ruff ratchet. ofo_dev is at migration 0050; 0051 is not applied there yet.
- **c23, c24, c50 (worker uses the stored login).** Merged `86e2b6700e919625c648d5938f198ffe84dd2b82`, then changed by c50 (`ee7f8af35`: missing broker settings = T-16 not checked, worker keeps running). Re-run `tests_app/test_background_stored_login.py`.
- **c28, c29 (calendar).** Merged `bd78b819ecef3b90121ce7a0de33582a7f678946`, banner `3e4ef1ca1`, c51 banner re-read. Re-run `tests/test_market_calendar.py` (passed this turn), `tests_app/test_index_closed_market.py`, `npm test` for `frontend/tests/calendar-banner.test.js`.
- **c36 to c39 (one connection per request).** Merged `2417247381d86198eafdc2bca77170885a8e2ddf` and `3e7bcc26a54693708d6e155c2e9558147cb67f1b`, then c50 `5a4dfa2cce96acc0572f0e91f80b996df492e976` (merged `64c26ec90c953ddd210301951e9b24805bcc4581`) changed the guard test and the limit check. c39 (both routes under 5 s at pool 1) is NOT run: re-run `tests_app/test_one_connection_per_request.py`. Not diagnosed: the contract's three named readers were not the cause (deviation 3); the class list in #682 is the run log's, not re-grepped tonight.
- **c19 (#689 toast).** The code is merged; the on-screen check (toast up, page still updating) is not done. Comment fix `18adcc041` was made after the frontend test failed on a hex-colour read; re-run `frontend/tests/toast-no-native-dialog.test.js` and `common-components.test.js`.
- **c42 (PR #688).** Reviewed twice, N2 says it merges on green. No merge sha is recorded on the branch. Orchestrator: check the PR's state, then `merge.py`. Leftovers: #691.
- **c45 (own read against the standards).** Only a comment fix (`5a633832b`) is recorded; no one-line-per-standard result exists. Orchestrator, after the re-runs.
- **c46 to c49 (four independent reviews).** Their verdicts are not in the run log or the commit list; c50 and c51 commits say they fixed review findings. No review was run on the code AFTER c50/c51. Decide tomorrow: re-review the c51 alert rework and the c50 limit change (Tier A for the worker login and the alerts, contract section 4), fresh context.
- **Not started:** c07 to c11 (live day 1; c12 was moved up), c17, c18 (re-screens, need Chrome), c34 (refresh without force on ofo_dev), c40 (live day 2: the loss alarm on every open strategy; worker log count of checked T-16 lines > 0 and `adjust_trigger_missing_margin` = 0), c44 (old work folders; waits for Q3), c52 (merge main into the branch, ruff, commit this note), c53 (`prepush.py`), c54 (the one PR), c55 (verifier), c56 (Tue 17 Nov only), c57.
- **Calendar for the run:** Wed 11, Thu 12, Fri 13, Mon 16, Tue 17 Nov are trading days (`backend/ofo/market_calendar.json` holds 8, 10 and 24 Nov for the month, not 11 Nov: count 0 this turn). 24 Nov is a holiday.
- **Deviations so far:** the seven in the run log, plus: c46/c47 verdicts and c45 result are missing from the log (above).

## BLOCKED (owner must act; none stops tomorrow's live day)

- **Q2** (`docs/process/owner-questions-2026-11-11.md`): OK to register this app with the shared Notifier on the production server (a project block, a key, `pm2 reload notifier`). Until answered no real warning is sent and c25, c27 and the alert half of c28 stay unit-proven only. Recommendation in the file: yes, watcher alerts to WhatsApp, calendar reminders to Telegram or email.
- **Q1** (same file): approve `docs/process/demo-ready-checklist.md` as the finish line. Standing direction step 2 is not finished until he does.
- **Q3** (same file): OK to delete the old folder `OptionsForOptions2-OptionsForOptions2-gc-icguide` (13 unsaved lines, all 10 non-empty ones already on this branch). Row c44 waits on it.
- **From earlier notes, still open:** `docs/process/owner-questions-2026-11-09.md` holds the 23 new texts to read (g25, recommendation accept), the OK to drop the 8 old throwaway test databases (`db_run_fresh.py --sweep`) and Q1 of that file, the privacy clean-up (history rewrite, owner's choice; this run must not touch it). N1 (load the 2027 holiday list in December) and N2 (#688 merges on green) need no answer.
- **The owner's Kite login for 11 Nov**: needed before any live row; he logs in at `http://127.0.0.1:5173/api/broker/zerodha/login`. Today's login (10 Nov 09:39) expires 06:00 on 11 Nov.

## PARKED

Nothing newly parked by this run (no `parked` issue was opened tonight). Remainders that stay open, each with its issue:
- #686: PARTIAL. The warning and the "no dates for 2027" state are built; the 2027 holiday list itself is not loaded (NSE publishes in December; N1).
- #685: PARTIAL. Items 3, 4 and 5 are fixed on the branch; items 1, 2, 6, 7 stay untouched in #685 by design; leftovers of c14, c16, c27 are deferred issue #692.
- #627: PARTIAL. The worker login and the heartbeat-alert half of item 3 are on the branch; items 2, 4, 5, 6 and the restart service are out of scope and stay in #627.
- #691: deferred leftovers of PR #688 (three small items).
- #684 (real-leg settlement) and #661: parked before this run, unchanged.

## NEXT

0. **Owner decision first (not blocking):** none needed to start. Q2 decides whether warnings can reach his phone.
1. 08:30 on Wed 11 Nov, from the work folder: `python -c "print('2026-11-11' in open('backend/ofo/market_calendar.json').read())"` must print False (market day), then `git status --short` and `git log --oneline -3` must show `64c26ec9` or later with a clean tree.
2. Before the open, on the owner's PC (outside the repo): migrate ofo_dev to 0051 with `D:\Abhay\scratch\gctp\migrate_dev.py <work folder> upgrade head`; re-run `python -m pytest -q tests/test_egress_gate.py` (the two sandbox failures).
3. Start the live stack from the WORK folder (not main; c40 must prove this branch). Commands are in `docs/process/session-handover-2026-11-08-gc-ictrack.md` under "Two checkers side by side": feed, API 8765, one live checker (`python -m ofo_app.background`), vite 5173, each under Desktop Commander. Only one live worker at a time (two would double alerts; role `ofo_app` limit is 10 connections, so no test-data stack beside it).
4. After the owner's login: rows c07 to c11, status rows stamped from `Get-Date`. Then c34 (refresh without `force`), then c40 using the worker log between two named times.
5. After the close: the PENDING re-runs, one DB file at a time, the Tier A re-reviews, c52, then `python scripts/orchestrator/prepush.py` (c53) and the one PR (c54).

## Limits and what I did not measure

- No `tests_app` (database) file, no frontend test, no `prepush.py` and no `ci_local.py` was run for this note.
- I did not read the diffs of the 71 commits; claims rest on commit subjects and the run log. The run log has not been updated since c43 (21:03); c13 to c51 results are only in commit subjects.
- Size caps: the ruff ratchet and the E501 ratchet were touched three times (`999244e2`, `717bd619`, c51); `CLAUDE.md` is in the branch's changed files, and the 8192-byte always-loaded rules budget was not re-checked.
- Memory: one gate was killed on 10 Nov by the idle low-memory stop; run every long process under Desktop Commander and stop only PIDs this run started.

## Armed and open (timers, background jobs, lanes)

- No timer or scheduled task was started by this note. No process of this run is known to be running tonight; I did not check the PC's process list.
- Open lanes: PR #688 (waiting for green, then merge); work folder `OptionsForOptions2-gc-icsafe` (TTL 48 h from 20:41 on 10 Nov, so it expires about 20:41 on 12 Nov: renew or finish by then); `OptionsForOptions2-toast-689` (remove after the toast merge is on main).
