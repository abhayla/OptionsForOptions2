# Wave 1 decision, Saturday 28 Nov 2026, 23:25 IST (coordinator)

Times are the task's clock (IST). The machine clock reads a later date and was not used.
Last-known figures are from the master plan's top at 23:02 IST and were not re-read from any origin in this run.

Bad news first: wave 1's combined check failed with 3 test failures, all from one clash between Lane B3 and Lane RA2.
Nothing from wave 1 goes to origin as it was merged. Wave 1 is re-cut without B3's batch 1 and checked once; it is
pushed only on a pass (expected about 00:00 IST). CI on draft pull 881 then reads about 01:30.

## 1. Wave 1 (merged locally as 7ee93381)

Spec basis: the wave rules in `coordinate-parallel-sessions`, "Every sweep", step 7 (a) to (c), and the lesson "a message
reaches a lane only when its turn ends". Settled by the skill; no spec row is changed.

- Not pushed as merged. The local merge 7ee93381 is not pushed.
- Left out: B3 ecf8e8f99. Reason: the check result puts all three failures on B3 against RA2's wording, so the record
  points at B3. B3's plan-watch speed change is not lost; it stays on B3's branch and goes into wave 2 (see section 3).
- Re-cut wave 1 holds: RA2 dc1aeebd8, B2 b2e8e29c3, FJ2 d93fce449, F2 4e8074a07, F3 505542d80, T 5342dcb2c.
- Migration chain unchanged: 0062, 0063_basket_facts_spot_at, 0064_order_attempts, one head (`alembic heads` checked
  before the push).
- One combined check on the re-cut. Push once, and only on a pass. A newer push cancels a running CI run, so nothing else
  is pushed to the build branch until the wave-1 CI result is read.
- Contingency: if the re-cut check still fails, read the failure. If it is on RA2's side, leave out RA2 dc1aeebd8 instead
  and write the reason here. If it fails anywhere else, do not push; the coordinator reports it to the owner in the same
  form as this message.

## 2. Wording: settled by the spec, no new owner question

- Duplicate template (the Return-door sentence under code 589, written by both lanes): one copy only. The build keeps
  RA2's copy, named temporary. B3's copy goes in its re-cut. Nobody edits or deletes another lane's tests to get green.
- "The market is closed." prefix. Spec basis: ADR-330 (60) puts "The market is closed. Exits can be placed from 09:15 on
  <next trading day>." on the Exit dialog, and ADR-142 (2) puts "The market is closed. This position stays open
  overnight; nothing can be placed before 09:15 on <next day>." on a closed-market close. Both open with the prefix. The
  spec therefore settles the prefix; a sentence without it departs from the spec and is fixed by the lane that wrote it.
  No owner question is needed for the prefix.
- Caveat: the check result does not quote the two wordings, and REPO's HEAD (02079282) predates the lane commits, so I could
  not read them. The build lane checks which copy carries the prefix before the re-cut push. If RA2's copy lacks it, the
  build keeps it, named temporary, and the fix goes to the owning lane in its next batch. The owner is not asked.
- The doubled "market is closed" line is already owner question 12 in the open list. It is not asked again.
- Spec basis for the wording rule: none beyond the two ADR rows above. Searched terms: "market is closed",
  "The market is closed", "589", "Return door". No row covers the Return-door sentence itself.

## 3. Lane by lane

| Lane | State now | Next step | Due (IST) | Acknowledged when |
|---|---|---|---|---|
| Z3 (build) | wave 1 merged locally, check failed | Stop the push as merged. Re-cut without ecf8e8f99; one combined check; push once on pass. Place the hold here: B3 is in no wave until its re-cut is on origin | Check result about 23:55; push about 00:00; budget ends about 00:40 | Its next line |
| Z4 (successor, brief Z4) | not started | Starts at the wave-1 push, as briefed. If the push is not made by 00:30, Z4 takes the re-cut from Z3 | Start at push | Its first line |
| B3 | batch 1 on origin (ecf8e8f99); left out of wave 1 | Re-cut its branch: drop its copy of the code-589 template; use the spec prefix; keep the plan-watch change; do not edit RA2's tests; full check passed on its branch; push | Push by 01:10; if missed, joins the 05:30 wave | Its STATUS line on its branch (it cannot message the coordinator) |
| RA2 | closed | None. Its dc1aeebd8 stays in the re-cut | none | none |
| B2, F2, F3, T | batch 1 in the wave | None beyond the re-cut. Each lane's STATUS line confirms it has the re-cut head | at push | STATUS line |
| FJ2 | closed | None | none | none |
| W2 (walker) | walking lanes' branches | Walk B3's re-cut on its branch before wave 2. A branch walk is "walked on a lane branch", not proven | before 01:15 | Its message or results file |
| W3 (walker) | started 22:44 | After the wave-1 push, re-walk every MUST money path on the build commit (proof column two) | after the push | Its results line |
| B1b, F1b, R1, R2, X2, PC | unchanged | No change to their briefs or dates | per master plan | per master plan |

Standing dates, unchanged: wave 2 combined check starts 01:15 (with B3's re-cut if on origin) and is pushed about 01:45;
last code wave 05:30; freeze = last commit with green CI on pull 881, by 10:00.

## 4. Burn-down (last known, 23:02 IST)

- MUST: 31 open, 8 proven on the build.
- All items: 77 open, 10 proven.
- Since the last report: no new proof from this decision.
- Added: 3 test failures from the wave-1 check. Their class is not yet set by the build lane, so they are shown as added and
  not folded into the total.

## 5. Message to the owner (to send)

Wave 1's combined check failed with three test failures, all from one clash between B3's and RA2's wording. Nothing from
wave 1 is pushed as merged. Wave 1 is re-cut without B3's batch and checked once; it goes out about 00:00 if the check
passes, and CI on the draft pull request reads about 01:30. B3 joins wave 2 at about 01:45 with its duplicate sentence
removed. The freeze stays at 10:00 Sunday and the last code wave at 05:30.

Burn-down, last known at 23:02: MUST 31 open, 8 proven on the build; all items 77 open, 10 proven. Added since then: the
3 check failures, class not yet set.

No question for you this round. The "market is closed" sentence is settled by your ADR-330 (60) and ADR-142 (2); the
doubled line stays as your question 12.

Still needed from you: device trust for B3, F1b, R1, R2, F2, F3 and T. They cannot message me, so I read their pushed
STATUS lines until you approve.

Not done in this run: the independent check of these facts against origin (lesson 20). REPO is the only copy I could read
here, and fetching is not allowed, so the reviewer must run it before this message goes to the owner.
