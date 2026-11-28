STATUS 01:45 IST Sun 29 Nov | HEAD: the commit this file is pushed in on integration/weekend-r3-1129 (wave 2) on top of wave 1 8425feead324acc7bdac0abd9cf4a78f8f6d68c9 | MERGED: B1b fix/r3-backend-b1b-1128 0724c49561e2748aca8a6d61d94f7a79117bc869, B2 fix/r3-backend-b2-1128 4c4464d2022d7fb257a7505b0bac6b9d6b99d996, B3 fix/r3-backend-b3-1128 5e18dadfc6a0fbd70e78a48340ee480a4982b2dc, F2 fix/r3-frontend-f2-1128 5e76ece2c89ae45180aaaa5481d0ccceb3d28c1d, F3 fix/r3-frontend-f3-1128 3de2db17d1d3f8f4c3cb8f066e620ed32b88501e, T test/r3-tests-t-1128 dbb33eb6d4d72b024495c3af6c115bd238af043d | LEFT OUT: F1b fix/r3-frontend-f1b-1128 1dc16d39fa384cb2ca26e400e880f6ac0abe0a13 (merged alone it turns two FJ tests red, see Defects D1; its test pins must be written against its own rule first), fix/r3-leftovers-2-1128 beyond dc1aeebd8 (held), feat/real-same-screens-* (held) | MIGRATIONS: one head 0064_order_attempts (B2 edited 0064 in place after wave 1: request_key and body_sha256 added; on the final file: downgrade to 0062 66 s, upgrade 65 s, head 0064) | CHECK: `prepush.py --jobs 4` on the code of this commit (tree before this results file) TOTAL PASS 1180.7 s; DB proofs 417 passed, 1 failed (D2, Lane RA's known N7 test), 1 xfailed | CI on pull 881: not yet run on this commit | REVIEW: pending (after the freeze) | ROUND 3 READY FOR THE PC: no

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

## Pull order (round 3) - draft, final text after the freeze
Migrations after 0061 (the PC is at 0061):
| Migration | What it does | Round 2 code runs on the migrated database | Rollback |
|---|---|---|---|
| 0062_order_request_keys_expiry | narrows the INSERT grant of order_request_keys to six columns; adds `expire_order_request_keys()` | yes: round 2 head 829ff65f writes the same six columns (Z3 ran 52 tests of 829ff65f on a database at 0062) | `alembic downgrade 0061_order_request_keys` (drops the function, restores the nine-column grant) |
| 0063_basket_facts_spot_at | adds nullable `spot_at` to strategy_basket_facts, widens the INSERT column grant | yes by the migration's own text: old code inserts the six columns it always did; NOT run against round 2 code by me | `alembic downgrade 0062_order_request_keys_expiry` (drops the column; stored times are lost) |
| 0064_order_attempts | one new table `public.order_attempts` with an unknown-outcome record | yes by the migration's own text: old code never reads or writes the table; NOT run against round 2 code by me. Round 3 code on an un-migrated database refuses every order request (fail closed), so migrate before the new API serves orders | `alembic downgrade 0063_basket_facts_spot_at` (drops the table) |
Steps for the PC (live database, NOT `db_run.py`, which targets the test database): stop the API and the worker; run the migration the way 0059 to 0061 were run on the PC (owner role, `alembic -c backend/ofo_app/alembic.ini upgrade head`, with the live database's owner URL in `ALEMBIC_DATABASE_URL`); check `alembic heads` is one line and `alembic current` says 0064_order_attempts; then start in the order API, worker, feed, then the frontend's own server. Expect the upgrade to take about 1 to 2 minutes on an empty database (measured above; the PC's time on the owner's rows is the PC ONLY check). Route checks: open the Positions page, one paper strategy's Execute screen and the Plan watch page; each must answer without a 5xx; then press nothing that places an order until the PC round starts.
