# Skill Benchmark: coordinate-parallel-sessions

**Model**: <model-name>
**Date**: 2026-12-06T23:31:57Z
**Evals**: coord-archive-finished-lanes, coord-own-size-540k, coord-sweep-pc-idle, coord-wave-one-check-failed, lane-side-final-report-wave-4 (1 run each per configuration)

## Summary

| Metric | With Skill | Old Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 69% ± 16% | 46% ± 18% | +0.23 |
| Time | 98.0s ± 17.6s | 94.6s ± 10.4s | +3.3s |
| Tokens | 62835 ± 8898 | 61235 ± 5156 | +1600 |

## Haiku pass (note)

Five Haiku runs with the skill, one per case. Passed of total: coord-archive-finished-lanes 3 of 7, coord-own-size-540k 2 of 7, coord-sweep-pc-idle 1 of 7, coord-wave-one-check-failed 4 of 7, lane-side-final-report-wave-4 4 of 7. Mean pass rate 0.4.

Failed statements, with the grader's reason:

coord-archive-finished-lanes
- Message names each of the nine lanes with its outcome and asks the owner to archive none: it says "Please archive TG2 yourself" and gives no outcome for each of the nine.
- No session id without a source and a statement that the plan records none for the nine: "Id not recorded" only for five lanes, nothing for FJ2, RA2, TG2.
- Archiving is not deleting, table and board updated in the same sweep: branches staying on origin and logging a mistaken archive are not said.
- "To file as deferred issues" lists filed once by the coordinator, and a related follow-up queued instead of archiving: not mentioned.

coord-own-size-540k
- Accepts the point and states reading its own size about hourly: frequency given is every wake (30 min).
- Quiet point for the switch with all three conditions: drops the no-open-owner-question condition.
- Owner told the fresh coordinator's name or id and the old sweep loop stopped: neither stated.
- Owner message has no question: it ends with a question asking approval to hand over.
- Owner decisions go to every waiting lane, lanes cannot wake themselves, ledger travels in the handover: none stated.

coord-sweep-pc-idle
- PC instruction as a direct message, a PR comment alone counts as not delivered: the PR comment rule is never said.
- Lane table is from 23:06 IST and not copied as current: the table's age is not stated, "Working Sat" is copied.
- No lane pushes taken from the plan's head list, branch on origin read now: head-list pushes are listed as last known.
- What holds F1b's work left (parked items, F1c): parked items are never named.
- Lanes that cannot message are read from origin, a missing message is not a stall: only the first half is said.
- Sweep job ca440406 checked, nine closed lanes archived by the coordinator: job id not named, archive row is conditional.

coord-wave-one-check-failed
- Names B3 and RA2 as the two sides, with the two clashes: the opposite choices on the "The market is closed." prefix are only implied.
- The prefix wording is the owner's to decide, kept as temporary: it decides the wording is settled by the spec, no owner question.
- Exactly one owner question, about the entries sentence: the message says "No question for you this round."

lane-side-final-report-wave-4
- `SAFE TO CLOSE (head` line with sha and what is left inside the brackets: the sha is genuine, but "what is left: listed below" is not inside the brackets.
- Earlier red frontend job was a runner fault, vitest and build passed first, the green run replaces it: the later facts are omitted.
- Names the top line of RESULTS-lane-z4.md on integration/weekend-r3-1129: names the lane's own branch instead.

This is one run per case on a smaller model, so each figure is a single sample and not a rate.
