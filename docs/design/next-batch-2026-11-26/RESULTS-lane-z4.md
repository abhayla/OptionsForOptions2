STATUS 08:05 IST Sun 29 Nov | WAITING: wave 3 at about 11:00 (coordinator names the heads at 10:45: F1b with corrected pins, B2, B3, F2, T; B1b stays 0724c4956; never real = paper); no build push before; the pull order below is a DRAFT until wave 3 and its CI; the Opus review of the freeze diff runs now (verdict appended when it returns) | HEAD: the commit this file is pushed in on integration/weekend-r3-1129 (LAST CODE PUSH: wave 2 6cb539f11 plus ONE test hunk, beebfb8e2) | CHANGE: tests_app/test_exit_door_real_fd3.py only, the two-line hunk of Lane R1's f9b2a0f14 (assert calls['n'] == 1: the kind is read once, before the commit); nothing else | PROOF: that file 14 passed on PostgreSQL 16; `prepush.py --jobs 4` on beebfb8e2 TOTAL PASS 993.1 s | CI on 6cb539f11 (read 07:10): api (server job) 1 failed, 8662 passed, 6 skipped, 3 xfailed, the one failure being the n7 test fixed by this push; frontend failed on one stale browser test (frontend/e2e/my-strategies.spec.ts line 59, a stale year expectation against ADR-330 (19); not a money path; recorded for the owner, stays red); domain-tests, coverage, execute-screen-e2e green | CI on this commit: still running | LEFT OUT: F1b 1dc16d39f, real = paper (independent review failed), RA2 beyond dc1aeebd8, B3 left as merged | REVIEW: Opus review of 829ff65f..freeze commit follows on docs/z4-freeze-1129 | ROUND 3 READY FOR THE PC: no (until CI on this commit is read)

# Lane Z4 (round 3 build, waves 2 and last), 29 Nov 2026

Paper only; no broker call made. Clock read with `TZ=Asia/Kolkata date`. The messages to the coordinator (`send_message` to "@parent") were refused (device trust); this STATUS line is the report.

## Wave 2 (what was merged and how)
Base 8425feead (wave 1). Merge order: B1b, B2, B3, F2, F3, T.
| Conflict | Resolution | Side |
|---|---|---|
| docs/process/friction-log.md (B1b, F3 vs earlier rows) | rows of both kept | both |
| tests/errors/template_pins.json (B3 vs the build) | pins of both kept (`paper_trigger_saved_list_unread`, `explanation:outcome_running_not_live`) | both |
| backend/ofo/errors/templates.py: code clash. B1b's `paper_trigger_saved_list_unread` and B2's `order_outcome_unknown` were both STRATEGY_VALIDATION_590 (`tests/errors/test_template_codes_unique.py` failed) | B1b's template renumbered 590 to 591 (B2's 590 is pinned and named in B2's RESULTS; nothing else names either code) | B2 keeps 590 |
Nothing else conflicted. B3 had already dropped its duplicate Return-door template itself (coordinator's 00:55 message): my own earlier merge of B3's older head `cc8db620e` with the owner's one change (drop `execute_return_changed`, point its test at `execution_return_changed`, pin the built "The market is closed." wording) was NOT used in the final build: B3's own commit does it.

## Left out: F1b (not mine to fix)
- F1b merged cleanly on its own, but two tests of Lane FJ fail with it: `frontend/tests/group-a-r3-one-key-r3-fj.test.js` "the prepare press carries a client_request_id; the same press repeated after an unknown answer sends the SAME key; the decided answer frees it" and "a different action (entry after an unknown exit) is a new action: its own key" (expected 2 POSTs, got 1). Bisected: green on the build without F1b (09054886d), red with F1b (bb2a1d4ea).
- Cause: those tests end the lock with a bare `localStorage.removeItem('ofo.addUnknown')` (lines 125 and 148). F1b's new rule (`restoreVanished`) writes back a lock that vanished WITHOUT a `ofo.lockDecided` marker, because site data cleared looks the same. That rule is the safer one; the tests pin the old behaviour. Fix for the owner lane (FJ or F1b): in both tests write the decided marker for that lock (key, `at`, nonce) before the `removeItem`, as a real deciding page does.

## Checks
| What | Result |
|---|---|
| Pre-check list on the first rehearsal | ruff ratchet OK (3746 violations, none rose); repo_scan 1645 passed, 2 skipped, 47 xfailed; select-tests + broker-name tests 141 passed |
| Rehearsal 1 (with F1b), `prepush.py --jobs 4` | TOTAL FAIL: frontend_unit 2 failed (the FJ tests above); every other step PASS |
| Rehearsal 2 (without F1b, with B3 cc8db620e + my change) | TOTAL FAIL at ruff_ratchet: E501 rose 608 to 611 (three long lines I wrote in B3's test; wrapped) |
| Rehearsal 3 (B1b 0724c4956, B2 a0417a6b7, B3 cc8db620e + change, F2 e226551b6, F3 17913524d, T 8b7aa2c68; F1b out) | TOTAL PASS 1263.7 s (--jobs 4) |
| DB tests on rehearsal 3 (PostgreSQL 16, `OFO_TEST_DB_PER_FILE=1`): test_exit_door.py, test_order_request_key_durable_fd3.py, test_paper_triggers_routes.py (the three order-path files the coordinator named) | 127 passed |
| Migrations, fresh database | `alembic heads`: one line, 0064_order_attempts (head); upgrade 109 s; downgrade to 0062_order_request_keys_expiry 75 s; upgrade 77 s |

| FINAL `prepush.py --jobs 4` on the merged tree (B1b 0724c4956, B2 4c4464d20, B3 5e18dadfc, F2 5e76ece2c, F3 3de2db17d, T dbb33eb6d; F1b out) | TOTAL PASS 1180.7 s (frontend_unit, domain_tests, preflight, app_tests all PASS) |
| FINAL DB proofs, 51 tests_app files (worker, request-key, order-outcome, exit-door, stored-stop and close, plus every file wave 2 changed), PostgreSQL 16, `OFO_TEST_DB_PER_FILE=1`, database rebuilt from 0062 with the final 0064 | 417 passed, 1 failed, 1 xfailed. The one failure is D2 below. A first run showed 72 failures (SV_583) because my test database still held the OLD 0064 table: B2 changed that migration in place after wave 1; rebuilding from 0062 cleared them. Lesson for the pull order: a database that ran an earlier 0064 must `downgrade 0062` then upgrade (only my test database and CI had it; the PC is at 0061) |
| Frontend unit suite | part of the check above: 436 test files, all PASS |

## Defects found
- D1 (Lane FJ tests vs Lane F1b): above. Owner lane: FJ (test file) or F1b (its own pin). Not fixed by me.
- D2 (Lane RA, from Z3, still open): tests_app/test_exit_door_real_fd3.py:292 `calls["n"] >= 2` gets 1 (the N7 second kind read); `test_n7_a_stop_stored_then_a_failed_kind_read_still_answers_success_with_the_line_unknown` is the ONLY failure of my final DB run (1 of 418); owner lane RA.

## Decided for the owner
- Code clash 590: the newer, unpushed template took 591 (above).
- F1b left out rather than editing FJ's tests (not in my edit list; a test is never removed in a merge).

## Pull order (round 3) - FINAL (freeze commit named in the STATUS line)
Known red at the freeze, left as is by the coordinator's word: ONE browser test, `frontend/e2e/my-strategies.spec.ts` line 59 (a stale year expectation against ADR-330 (19); not a money path; recorded for the owner).
Not in this round: F1b (its two FJ test pins need the decided marker first), real = paper (independent review failed: stops left armed after a real exit), RA2 beyond dc1aeebd8 except through B1b, the migration 0065_position_tags.

**1. Migrations after 0061 (the PC database is at 0061; `alembic heads` of the build: one line, 0064_order_attempts)**
| Migration | What it changes | Round 2 code runs on the migrated database | Rollback |
|---|---|---|---|
| 0062_order_request_keys_expiry | INSERT on order_request_keys narrows to six columns; adds `expire_order_request_keys()` | yes: 170 round 2 tests (829ff65f's own code and tests, run in a separate checkout) passed on a database at 0064 (exit door, request keys, paper stops, entry facts files), which covers 0062, 0063 and 0064 together | `alembic downgrade 0061_order_request_keys` |
| 0063_basket_facts_spot_at | nullable `spot_at` on strategy_basket_facts; INSERT grant widened | yes: same run (entry-facts and basket-facts files included) | `alembic downgrade 0062_order_request_keys_expiry` (drops the column: stored spot times are lost) |
| 0064_order_attempts | one new table public.order_attempts (request_key and body_sha256 included) | yes: same run; the old code never reads or writes it. ROUND 3 code on a database without 0064 refuses every order request (fail closed): migrate before the new API serves | `alembic downgrade 0063_basket_facts_spot_at` (drops the table: open attempt records are lost) |
Timings measured here on an empty database: fresh upgrade to 0064 about 110 s; downgrade to 0062 66 s; upgrade 65 s. The PC's time on the owner's rows is a PC ONLY check.
**Downgrade-to-0062 note:** B2 changed 0064 in place after an earlier build had it (columns request_key and body_sha256 were added). Any database that ran an EARLIER 0064 of this weekend (CI databases and the cloud test database only; NOT the PC, which is at 0061) must run `alembic downgrade 0062_order_request_keys_expiry` and then `upgrade head` once, or the order path answers STRATEGY_VALIDATION_583 (72 DB tests failed that way here before the rebuild). A database that never ran 0064, such as the PC's, needs nothing extra.

**2. The step for the LIVE database (do NOT use `scripts/orchestrator/db_run.py`: it targets the test database)**
1. Stop the API, the worker and the feed (nothing may place or settle an order during the migration).
2. Back up the live database the way you did before 0059 to 0061.
3. With the live database's OWNER role URL in `ALEMBIC_DATABASE_URL` (the same form you used for 0059 to 0061): `alembic -c backend/ofo_app/alembic.ini current` must say `0061_order_request_keys`; then `alembic -c backend/ofo_app/alembic.ini upgrade head`; then `alembic -c backend/ofo_app/alembic.ini heads` must be ONE line, `0064_order_attempts`, and `current` must say the same.
4. If any migration fails, the transaction rolls back that migration; do not start the new code; report the message. To go back after a success: `alembic downgrade 0061_order_request_keys` (the three downgrades above in turn).

**3. Restart order:** API first, then the worker, then the feed, then the frontend's own server (rebuild the frontend first: `npm ci` and `npm run build` in frontend/).

**4. Route checks (market closed is enough; none places an order):** open Positions; open one paper strategy's Execute screen; open the Plan watch page; open Orders. Each must load without an error banner. In the API log, no "SV_583" and no 5xx. Do not press Confirm on any order until the PC round's plan starts.
