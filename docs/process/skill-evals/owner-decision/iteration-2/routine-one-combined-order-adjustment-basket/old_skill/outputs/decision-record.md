# Decision record: one combined order for the same contract and side in an adjustment basket

## 1. Spec text (new file spec/decisions/ADR-274.md; next free number, ADR-273 is the last in REPO)

```
---
id: ADR-274
date: '2026-11-07'
title: 'An adjustment basket sends one combined order when it trades the same contract on the same side twice'
decision: >-
  Owner answer 2026-11-07 ~00:5x IST, question tool, option A ("of course send one combined order"). Extends ADR-007
  Q43 / REQ-030 AC-11, which cover opposite actions only. (1) When an adjustment basket holds two or more legs on the
  same contract (same underlying, type, expiry, strike) and the same side, the order sent to Zerodha is ONE order for
  the total quantity, e.g. "BUY 4 lots of 23150 PE" for a close of 2 lots and an open of 2 lots. (2) The adjustment
  history and the basket review still list each leg as its own line (the close and the open), with their own reasons;
  only the order sent is combined. (3) Opposite sides of the same contract are never combined (Q43 stands). (4) The
  combined quantity is checked as one order against the freeze limit (ADR-081, ADR-092): above the limit it is blocked
  with the reason and the limit, never split.
status: accepted
questions: []
changes: 'extends ADR-007 Q43 and REQ-030 AC-11 from the builder to same-side orders in an adjustment basket; refines ADR-081 "each leg is one basket order" to "each contract and side is one order".'
provenance:
- 'Measured 2026-11-06/07 on the paper test run (PATH-40): an A-01 roll bought 23150 PE twice in one basket, once to
  close the old short and once to open the new long. The end position is the same either way.'
- 'Question Q1 (issue 80), docs/process/owner-questions-2026-11-07.md; owner answer 2026-11-07 ~00:5x IST.'
source: 'D:\Abhay\scratch\ic-uitest\ISSUES.md issue 80; spec/decisions/ADR-007.md Q43; spec/requirements/REQ-030.md AC-11'
consequences:
- 'Why (actor intent): a trader rolling a position wants the end position at the lowest cost and fewest fills, and
  still wants to read the history as a close plus an open. One order serves the cost (Rs 20 brokerage saved per case,
  one fill instead of two); separate history lines serve the review.'
- 'Example: close 2 lots and open 2 lots of 23150 PE, both BUY: one order "BUY 4 lots 23150 PE"; history shows two lines.'
- 'Not chosen: B, two orders in the spirit of Q43 "no netting" (Rs 20 more and a second fill every time; Q43 is about
  opposite actions, which stay separate).'
---

# ADR-274: one combined order for the same contract and side in an adjustment basket

Why: the 6-7 Nov 2026 paper test (PATH-40) sent two BUY orders for 23150 PE in one roll. The owner chose one combined
order.
```

Note for the coordinator (not spec text): REQ-030 AC-11 and ADR-081 may need a one-line pointer to ADR-274, and the spec
digest is regenerated with its tool. How a fill is split back to the two history lines is a build detail for the lane
(my reading: pro rata by leg quantity), not a product decision.

## 2. The one line for the lane (send_message to the lane that owns the adjustment basket; handover line if refused)

ADR-274: one combined order for the same contract and side in an adjustment basket. Build to the file on <branch>@<sha>. Files: the adjustment basket builder and order-send path (the code that turns an A-01 roll into orders). The lane never edits the ADR; it cites ADR-274 (1) to (4).

## 3. Other steps of the skill (not done, text only)

- Commit (add and commit as separate calls), message: `ADR-274: adjustment basket sends one order per contract and side`
- Handover PENDING line: `ADR-274 committed <sha>, push queued`
- Tell the owner only: answer recorded in ADR-274.
