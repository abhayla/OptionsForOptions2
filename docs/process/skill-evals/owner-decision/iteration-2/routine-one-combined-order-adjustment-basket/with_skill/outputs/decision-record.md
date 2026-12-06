# Decision record: one combined order for the same contract, same side, in one adjustment basket

Settles issue 80 / Q1 of docs/process/owner-questions-2026-11-07.md. Owner answer: 7 Nov 2026 about 00:55 IST, question
tool: option A, "of course send one combined order". A product rule (it changes which real orders are sent and what they
cost), so it gets a decision row, written the same turn (spec-first R4).

Note on shape: in this checkout each decision is its own file spec/decisions/ADR-###.md (latest is ADR-273; no ADR-274
exists). The skill's script add_decision_row.py appends a numbered point to an existing ADR, which is not the shape used
here, so the file below is written by hand in ADR-272/273's shape. 274 is the next free number; the coordinator confirms
it (a lane never picks one).

## 1. Text that goes into the spec: new file spec/decisions/ADR-274.md

```
---
id: ADR-274
date: '2026-11-07'
title: 'An adjustment basket sends one combined order when it trades the same contract twice on the same side'
decision: >-
  Owner 2026-11-07 ~00:55 IST (question tool, answer to Q1 of docs/process/owner-questions-2026-11-07.md, issue 80):
  option A, "of course send one combined order". Extends ADR-007 Q42 (same contract and same action selected twice is
  combined into one row) from one selection to one adjustment basket; ADR-007 Q43 and REQ-030 AC-11 (opposite actions
  = two separate legs, no netting) are unchanged. (1) When one adjustment basket trades the same contract (same
  underlying, type, expiry and strike) on the same side more than once, for example a roll that buys 23150 PE once to
  close the old short and once to open the new long, the platform sends ONE order for the total quantity, for example
  "BUY 4 lots of 23150 PE". (2) The adjustment history still lists the close and the open as separate lines, each with
  its own quantity; only the order sent to Zerodha is combined. (3) A contract traded on opposite sides in the same
  basket stays two separate legs, never netted (Q43, AC-11). (4) The combined quantity is one order for every check:
  above the contract's freeze limit it is blocked on the review with the reason and the limit, never split (ADR-081,
  ADR-092), even where each part alone was under the limit. (5) The end position is the same either way.
status: accepted
questions: []
changes: 'extends ADR-007 Q42 to adjustment baskets; ADR-007 Q43 and REQ-030 AC-11 unchanged.'
provenance:
- 'Owner answer 2026-11-07 ~00:55 IST, question tool: option A, "of course send one combined order".'
- 'Measured 6-7 Nov 2026 test run, PATH-40, paper: an A-01 roll bought 23150 PE twice in one basket, once to close the
  old short and once to open the new long.'
source: 'docs/process/owner-questions-2026-11-07.md Q1; issue 80; ADR-007 Q42, Q43; spec/requirements/REQ-030.md AC-11'
consequences:
- 'Why (actor intent): a trader who rolls wants the position moved at the lowest cost: one order saves about Rs 20
  brokerage and one fill (served: one order instead of two).'
- 'Why (actor intent): the same trader reviews the history to see what each step did (served: the history keeps the
  close and the open as separate lines).'
- 'Real case: PATH-40, A-01 roll, 23150 PE bought twice in one basket; the end position is the same with one order.'
- 'Not chosen: B, keep two orders in the spirit of Q43 "no netting" (Rs 20 more and a second fill each time; Q43 is about
  opposite actions, so it does not require it).'
---

# ADR-274: one combined order for the same contract on the same side in an adjustment basket

Why: in the 6-7 Nov 2026 test run an A-01 roll sent two BUY orders for 23150 PE in one basket. The owner chose one
combined order. Q43 "no netting" stays for opposite actions.
```

Pending owner read: none (no new on-screen sentence; the history lines are the existing ones).
Spec digest: if views/spec-digest.md lists ADR titles, regenerate it with its tool, never by hand.

## 2. Write-back under Q1 in docs/process/owner-questions-2026-11-07.md (file not in this checkout; would be appended)

```
ANSWERED 2026-11-07 (question tool): "of course send one combined order" -> ADR-274
```
Settles for the work: releases the adjustment-basket order build that was on hold for issue 80 ("development is on
hold"). Leaves as it was: Q43 / AC-11 for opposite actions, the history lines, freeze-limit blocking.

## 3. The one line to the lane (the adjustments lane, branch feature/adjustments)

```
ADR-274: an adjustment basket sends one combined order for the same contract on the same side (issue 80). Build to the row on feature/adjustments@acef7664. Files: the adjustment basket builder and its order-review code (history lines unchanged).
```
(acef7664 is REPO HEAD; the real sha of the decision commit replaces it once that commit exists. The lane never edits the
ADR; it cites ADR-274. If send_message is refused, the same line goes in the handover.)

## 4. Commit and push queue (not done: nothing is committed for real)

- Stage spec/decisions/ADR-274.md and docs/process/owner-questions-2026-11-07.md, then (separate call) commit with
  message "ADR-274: adjustment basket sends one combined order for same contract, same side".
- Handover under PENDING: `ADR-274 committed <sha>, push queued` (one push per batch of decisions).
- Tell the owner only that the answer was recorded and where (ADR-274).
