# Wave 1 decision, Sat 28 Nov 2026, 23:25 IST (coordinator)

Basis: skill coordinate-parallel-sessions, "Every sweep" step 7 (proposed): when a wave's combined check fails on a clash
between two lanes' edits of the same thing, push the wave WITHOUT the lane whose change clashes, tell that lane to drop its
duplicate and join the next wave, and put the wording question to the owner as one business question. The build lane
neither deletes another lane's tests nor chooses between two wordings. Also autonomy boundary (item 22): the wording of
what the product says is the owner's call; running the wave is mine.

## Facts (from the attached files; I did not re-run the check)
- Wave 1 merged locally at 7ee93381 (RA2 dc1aeebd8 only, B2 b2e8e29c3, B3 ecf8e8f99, FJ2 d93fce449, F2 4e8074a07,
  F3 505542d80, T 5342dcb2c). Combined check: 3 failures, all B3 against RA2 wording: (a) a duplicate template, both lanes wrote
  the Return-door sentence under code 589; (b) opposite choices on the "The market is closed." prefix in the entries sentences.
- The check result is the build lane's report, i.e. a claim: Z3's next message must name the 3 failing tests and the head they ran on.
- The checkout (HEAD 02079282) holds only the existing gate sentence `gate_market_closed`, code 102, in
  backend/ofo/errors/templates.py:354 ("The market is closed. Orders can be placed once it opens."). The two clashing
  wordings live on the lane branches, not here, so I could not quote them myself.

## Decision on wave 1
Do NOT push 7ee93381 as it stands, and do not wait for the owner. Z3 re-forms wave 1 without the lane whose change clashes
and pushes once:
- Held out: RA2 dc1aeebd8. Reason: RA2 is closed and its leftovers go to B1b anyway (plan section 4); B3's batch carries the
  MUST plan-watch speed fix (W-02, 16 to 19 s on the real link). The duplicate 589 Return-door template is RA2's to drop (B1b does it).
- In: B2 b2e8e29c3, B3 ecf8e8f99, FJ2 d93fce449, F2 4e8074a07, F3 505542d80, T 5342dcb2c (6 of 7 heads).
- Cost to check before the re-run: RA2's migration 0063_basket_facts_spot_at is out, and B2's 0064_order_attempts was chained on
  it. Z3 re-parents B2's migration on 0062 (or keeps 0063 as a migration-only commit), confirms `alembic heads` shows one head and
  runs up, down to 0062, up. If that cannot be done cleanly in about 30 minutes, fall back: hold B3 out instead and keep RA2.
  Z3 says which it chose.
- One combined check, one push (a newer push cancels the older CI run on pull 881; the server job takes about 80 minutes).
  Z3 does not delete anyone's tests and does not pick a wording.

## Each lane
- Z3 (budget ends about 00:40): the above; acknowledge on its next line (a message arrives only when its turn ends); report one
  line `head | gate | re-test` at the push; start Z4 at the push (brief-Z4.md).
- RA2: closed, not woken. Its 589 Return-door template is the duplicate.
- B1b: drop the duplicate 589 template and the prefix variant from RA2's work; join wave 2 (01:45) with the wording the owner chooses.
- B3: stays in wave 1; nothing to redo except, once the owner answers, the sentence in question.
- B2: told its migration is re-parented if needed. F2, F3, T: unchanged, told the new head after the push. FJ2 closed.
- W2, W3: walk the pushed head, not 7ee93381.
- Z4: starts at the push.
- Draft PR 881: one push, then CI; a red job goes the same sweep to the lane that owns the failing file.

## Burn-down (leads every report)
MUST 31 open, 8 proven on the build (21:33), net 0 since the last report. All items about 77 open, 10 proven. Added: 1 (the
wording clash, owner question 15). Wave 1 is not on origin at 23:25.

## Question to the owner (one, alone, ahead of the other 14)
After a refused order with the market closed, should the entries sentence begin with "The market is closed." or not?

## Message to the owner (23:25 IST)
Bad news first: wave 1's combined check failed on 3 tests. All 3 are two of our lanes writing the same screen sentence
differently; nothing is wrong with money paths. I am not waiting for you: I push the other lanes now so the CI run on pull 881
starts, and one lane's change joins the next wave (01:45). Nothing was skipped or deleted. MUST: 31 open, 8 proven, no change.
One question, please: when the market is closed and an order is refused, should the sentence start with "The market is closed."
or not? Both versions will be pasted side by side from the build lane's check output. Until you answer, the wording already in
the product stays.
