# Close-out: archiving finished lanes, Sunday 29 Nov 2026, about 10:55 IST (desk check)

## What this check could and could not see

- Record used: the master plan in the handover file (copy of the plan, last log entry 23:44 IST Sat 28 Nov, lane table as of 23:06 IST). That is about 11 hours old. Every lane state below is last known, not current.
- REPO (`73cde2ab`, dated 05:11 UTC on 29 Nov, which is about 10:41 IST) was read for two things only: the owner's ADR-330 entry (74) and the commit history. The lane branches and the lane session ids are not in REPO, so I could not check any lane head, `git ls-remote`, or `get_session`. Nothing was archived, pushed or fetched.
- The owner said seventeen lanes are finished. The record names ten: RA, FJ, TG, Z2, FD5, FE4, RA2, FJ2, TG2 (table: closed and safe to archive) and F1b (closed at 23:41). The other seven are not named anywhere in the record, and I will not guess them. The live `get_session` listing has to name them, with the source of each id written down.
- Two things moved after the record, and they change lane work:
  - ADR-330 (74), decided by the owner at 10:18 IST on 29 Nov: the unknown-result sentence is "We could not confirm the order. Check the Orderbook; no second order is sent until the answer is known." It names the build constant and two browser tests (PP-11, EXIT-17) that still expected the old sentence. The build lane was to correct them. That was the F1b wording item, and it is now an open build correction, not a lane question.
  - ADR-330 (74) also names a "wave 3 build", so the build lane was still active at 10:18 IST. The freeze deadline of 10:00 has passed, and the record does not say whether it was met.

## Rule applied (lanes skill, "Closing a lane", step 5)

A lane is archived only when ALL of these hold, checked the same sweep:

1. Its final commit is on origin: `git ls-remote` shows the head the lane reported. The lane's own message is not enough.
2. `get_session` shows `unpushed_work` false, or the lane's RESULTS names what it left on purpose.
3. The lane wrote `SAFE TO CLOSE (head <sha>, what is left)` or said plainly what it cannot do, and the head matches step 1.
4. Its not-done list is recorded on the board or the after-run list. Each item has a live holder, or is "found, not assigned" under the wind-down order.
5. No question to the lane is outstanding.
6. No other lane waits on it. Check the handover for "successor", "takes its", "waits" and "held".
7. It is not device-bound. A device-bound lane is archived by the owner, not by the coordinator: ask him in one line.
8. Its session id comes from the lane table or the `get_session` listing, with the source named.

Never archive: the PC session (not a child lane), the build lane before the freeze and the pull order are done, a lane holding its own unfinished work, or a lane another lane waits on. Archiving is not deletion: `unarchive_session` brings a lane back. After archiving, update the lane table and the board in the same sweep.

## Archive now, after the live checks above

| Lane | Last known state (record) | Check before archiving | Note |
|---|---|---|---|
| FJ2 | Closed at d93fce449, SAFE TO CLOSE. Successors F1b and B1b took its work. Messages get through (not device-bound). | Steps 1 to 4. Its not-done item (the unknown-result wording) is now the build correction in ADR-330 (74). | Strongest candidate. |
| TG | Closed (table). Id not recorded. | Steps 1 to 4 and 7. Find the id in the listing. | Device status not recorded: check. |
| Z2, FD5, FE4 | Closed (table). Ids not recorded. | Steps 1 to 4 and 7. Find the ids in the listing. | Each needs its own not-done check. |
| RA | Closed (table). Id not recorded; its work merged into wave 0 (951aa698c). | Steps 1 to 4 and 6. The id is found in the listing. | Its successor RA2 is on hold below. |

Those are the candidates. Nothing is archived until each passes the eight steps live.

## Owner archives (device-bound)

| Lane | Last known state | Why not the coordinator |
|---|---|---|
| TG2 | SAFE TO CLOSE at 22:43; its unwalked rows went to walker W3. | Its messages were refused as "untrusted device" at 19:33 and 20:53, so it is device-bound. The coordinator must not archive it. Ask the owner to archive it (one line in his message). |

## Hold: do not archive yet

| Lane | Why |
|---|---|
| RA2 | Closed at 287c9fc3e per the lane table, but earlier notes say 940fb2240, so its final head is not settled. Its held commit 1f8e0018c has no recorded verdict, and B1b works from it (backstop tests). Archive only after the origin head is read and B1b confirms it has what it needs. |
| F1b | Closed at 1dc16d39f, check passed. Its unknown-result item now needs the build correction (ADR-330 (74)). Its minor findings are parked on the board. Archive only after 1dc16d39f is on origin, the build holds it or it is recorded as found, not assigned with a named holder, and the owner-decided sentence is in the build. |
| Z3 (build), Z4 (successor) | The build is live: wave 3 build and the test-file correction were in progress at 10:18 IST, and the pull order and freeze review are not recorded as done. Never archive while the build runs. |
| W2, W3 (walkers) | W3's re-walk of MUST money paths on the build commit is not recorded as done. W2's results are pending. |
| X2 | Holds the round 3 page and the PC list, needed at the 12:00 PC round. |
| PC | Never archived. Not a child lane. Check it each sweep (`get_session`) and send it its next step when it is idle. |
| T, B1b, B2, B3, F2, F3, R1, R2, CC | Working at the last record. Each needs its own SAFE TO CLOSE and not-done list. B3 and T were device-bound at last record, so the owner archives them. R1 and R2 are the real-same-screens lanes; their landing depends on the owner decision (ADR-330 (73)) and the 03:30 walk. |

## Actions for the live sweep (in order)

1. Run `CronList`; confirm the sweep job exists.
2. Run `git ls-remote` for every lane branch named above; write down the time and each head.
3. Run `get_session` on each lane in the table, on the PC, and on the listing (to name the seven unidentified lanes). Record each id and its source.
4. Apply the eight steps to the candidates. Archive the ones that pass, one by one, and record each in the lane table.
5. Ask the owner, in one line, to archive TG2 (and any other device-bound closed lane).
6. Update the lane table and the board in the same sweep.

## Message to the owner (the message I would send)

Owner, I have not archived anything yet. The record I have is from Saturday 23:45, so I can't yet say which lanes are finished without a live check. I will run that check now and archive what passes. The record names ten closed lanes; the other seven of your seventeen are not named in it, and I will take their ids from the live list rather than guess.

Likely to archive after the check: FJ2, TG, Z2, FD5, FE4 and RA.

Please archive TG2 yourself. It is device-bound, so I cannot archive it.

Holding, and why: RA2 and F1b (their last work is not confirmed on the build yet), the build lane and its successor, the walkers, X2, the PC and every working lane. The unknown-result sentence you chose at 10:18 is a correction the build lane still has to make in two browser tests.

I will report which lanes I archived and which I left open, in one message after the check.
