# Wave 1 decision, Saturday 28 Nov 2026, 23:25 IST (coordinator)

Basis: wave1-check-result.md (about 23:23: 3 failures, all B3 against RA2 wording: a duplicate template under code 589,
the Return-door sentence, and opposite choices on the "The market is closed." prefix in the entries sentences); master
plan sections 2, 3, 4 and log entries 22:43 and 23:02; skill steps "Every sweep" 7 and 8 and lessons 10, 14, 15. REPO
holds none of the lane branches, so wave-1 content is quoted from the plan log, not re-read from the branches.

## 1. Decision on wave 1

Wave 1 as merged (7ee93381) is NOT pushed. It stays local. It is re-cut and re-checked, and pushed once, only after the
new check passes. Nothing has been pushed, so CI on pull 881 still shows wave 0 only; nothing is lost, and no red build
costs 1.5 hours of CI.

Steps, in order:
a. Leave out B3 (ecf8e8f99) from wave 1. The record does not say which wording is right, so I choose by the cost of leaving out:
   - RA2 (dc1aeebd8) is closed and cannot be told anything; migration 0063_basket_facts_spot_at is in it and
     0064_order_attempts (B2) is chained after it (log 23:02). Taking RA2 out would break the chain and force a second renumber.
   - B3 is alive. Its wave-1 content is the first plan-watch cut (219 to 136 statements). The MUST target (10 queries or
     fewer, W-02) is due for wave 2 at 01:45 anyway, so B3 loses no due date by joining wave 2.
b. Z3 re-cuts: the same list minus B3 (RA2 dc1aeebd8 only, B2 b2e8e29c3, FJ2 d93fce449, F2 4e8074a07, F3 505542d80,
   T 5342dcb2c). New combined check, same command as before (955 s with --jobs 4 in wave 0; allow 20 to 30 minutes).
   Result expected about 23:55 to 00:10 if it starts by 23:35. `alembic heads` must show one head (0064_order_attempts)
   and up/down/up must pass, as in the 23:02 entry.
c. Push once, only on TOTAL PASS of the new check. CI on pull 881 answers about 1.5 h after the push (about 01:40 to 01:50),
   the same time as wave 2 (01:45). A newer push cancels the older run, so at the push I decide and tell the owner plainly:
   either wave 2 waits until wave 1's CI is read, or the two are read together.
d. If the re-cut check still fails: two rounds is the limit. The failing lane is also left out and wave 1 is pushed
   without it; no third round.
e. Z3 does not delete or edit any lane's tests to get green, does not choose between the two wordings, and keeps the
   wording the build has (RA2's), named temporary in its status line, until the owner answers.
f. Z4 starts at wave 1's push. Z3's budget ends about 00:40, which covers the re-cut and the push. If the re-check runs past
   00:40, I start Z4 at the re-cut head and hand it the hold in (e).

## 2. Each lane

| Lane | Now | Next |
|---|---|---|
| Z3 (build) | Holds the decision (the hold is placed here first, as a message to a lane arrives only when its turn ends). | Steps a to e. Reply with: new head, check result line, and the three failing test names with the exact sentences copied from the test files with path and line (lesson 10), so the owner question can quote both. |
| B3 | Left out of wave 1. | Drop its duplicate Return-door template under code 589 (RA2's stays); do not pick a prefix wording before the owner answers. After the wave 1 push, merge (not rebase) the build head and run the 3 failing tests before its next push. Plan-watch work (10 queries or fewer, per-query delay rig) stays due for the 01:45 wave. It must acknowledge on its next line or STATUS; B3 cannot message me, so I read its STATUS and branch head on origin. |
| RA2 | Closed; nothing to send. | dc1aeebd8 stays in wave 1; its wording is the build's temporary wording. |
| B1b (RA2's successor) | Unaffected. | One line: do not change the Return-door sentence or the "market is closed" prefix on its branch before the owner answers. |
| B2, F2, F3, T (FJ2 closed) | Unaffected; their heads stay in wave 1. | Keep their queues. Before wave 2 each greps its own new sentences against the entries sentences. |
| W2, W3 (walkers) | 7ee93381 will not be the build. | Do not walk or quote 7ee93381 as the build head; the re-cut head follows from Z3. |
| R1, R2 | Held, unchanged (04:30 conditions, section 4). | No change. |
| F1b | Silent; plan said replace at 23:15 if nothing on origin. | Outside this decision; I read origin now and replace it if there is still nothing, as already decided. |
| PC, X2 | Unaffected. | Nothing. |

## 3. What I ask the owner

One business question, alone in its own message, sent as soon as Z3 returns the exact quotes (target 23:40): which of the
two wordings stays on the entries sentences. It is the same subject as item 12 of his waiting list ("The doubled 'market is
closed' line"), so I add the clash to that item and do not ask it twice. The message quotes both wordings from the test
files and asks nothing else. Not asked: which lane to leave out, how to re-cut, push order (technical calls, mine; autonomy
boundary, lesson 22). Device trust for F1b, R1, R2, F2, F3, T, B3 stays a pending item for the next report, as its own message.

Fail-closed default meanwhile: the wording the build already has (RA2's), named temporary.

## 4. Message to the owner (send now; phone length)

Bad news: the first combined check of wave 1 failed at 23:23. It is not pushed, and nothing red went anywhere.

Three tests failed, all with one cause: two lanes wrote the same sentences differently (a duplicate "return" sentence, and
two opposite ways of starting with "The market is closed."). No money path is affected.

What I did: I left out the one lane whose change clashes (plan-watch speed, B3), and the build lane is re-cutting wave 1 and
re-checking it. It is pushed once, only if the new check passes, about 00:10 at the earliest. CI answers about 1.5 hours
after that. B3 loses no due time: its main work was due for the 01:45 wave anyway.

Burn-down (as of 23:02, nothing proven since): MUST 31 open, 8 proven, net 0 since the last report; all items about 77 open,
10 proven; added 0.

I will send you one question in the next few minutes: which of the two wordings you want. Until you answer, the screens keep
the wording the build already has.

## 5. Messages to send (text only; nothing sent, nothing written to the repo)

To Z3 (session_01QaT8YGJntZzKU9jAqYfTot): "Wave 1 check failed (3 tests, B3 vs RA2 wording). Do not push 7ee93381. Re-cut
without B3's ecf8e8f99; keep RA2 dc1aeebd8, B2, FJ2, F2, F3, T. One new combined check; push once, only on TOTAL PASS; two
rounds at most, then leave out the failing lane. Do not edit or delete any lane's tests and do not choose between wordings:
keep the build's wording, named temporary. Check `alembic heads` is one head. Reply with new head, result line, and the exact
sentences of the three failing tests with file and line. Start Z4 at the push. Acknowledge in your next line."

To B3 (session_01QaT8YHcJsYhiQ9MTSpCUp3): "Your ecf8e8f99 is left out of wave 1 (wording clash with RA2: duplicate template under
code 589 and the 'The market is closed.' prefix). Drop your duplicate template, keep RA2's; do not choose a prefix wording
before the owner answers. After the wave 1 push, merge the build head into your branch and run the 3 failing tests before
your next push. Your plan-watch work stays due for the 01:45 wave. Acknowledge on your next line or STATUS."

To B1b (session_01QaT8YLAkp9eG2HKG2ZpPGw): "Do not touch the Return-door sentence or the 'market is closed' prefix before the owner answers."

To W2 (session_01QaT8YHvwJDJkiBcmcrVHUY) and W3 (session_01QaT8YH4kLB6y4RxFdVSfX8): "7ee93381 is not the build. The re-cut head follows from Z3."

Plan log line (for the top rewrite, by whoever owns the plan file): "23:25 IST: wave 1 combined check failed 3 tests (B3 vs RA2
wording); 7ee93381 not pushed; B3 left out; Z3 re-cuts; owner wording question follows (item 12)."
