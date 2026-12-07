# Decision record: one combined order for the same contract on the same side in an adjustment basket

Nothing was written to REPO, committed or sent. The ADR number is a placeholder: the coordinator hands out numbers
(skill step 3), and the newest file in REPO is ADR-273, so the next free one is ADR-274 (coordinator to confirm).

Search done first (spec_search.py): "no auto-netting" -> REQ-030 AC-11 / ADR-007 Q43 (opposite actions only);
"same contract same side adjustment basket" -> REQ-030 AC-5 / ADR-007 Q42 (same action, one builder selection, already
combined), ADR-081 (freeze limit: a leg above it is blocked, never split). No line settles two same-side orders inside
an adjustment basket, so the owner's answer is a product rule and gets a row. Also noted: the question file
docs/process/owner-questions-2026-11-07.md named in question-as-asked.md does not exist in REPO yet; the ANSWERED line
below goes under Q1 there when that file is committed.

## 1. Text of the decision, as it goes into the spec

Where: new file `spec/decisions/ADR-274.md` (placeholder number), in the shape of ADR-273.

```
---
id: ADR-274
date: '2026-11-07'
title: 'An adjustment basket sends one order per contract and side: the same contract on the same side is combined'
decision: >-
  Decided by the owner 2026-11-07 ~00:5x IST, question tool (option A, "of course send one combined order"). Extends
  REQ-030 AC-5 (Q42: same contract, same action, one selection = one row) from the builder to the adjustment basket;
  it does not touch REQ-030 AC-11 (Q43: a Buy and a Sell of the same contract stay two legs, no auto-netting). (1) When
  one adjustment basket trades the same contract on the same side more than once, for example one leg that closes the
  old short and one that opens the new long, both BUY, the basket sends ONE order for the total quantity, for example
  "BUY 4 lots 23150 PE", not two. (2) The adjustment history still lists the close and the open as separate lines, each
  with its own lots and why; the combined order is the one thing sent to Zerodha and shown as one order with its one fill
  state (REQ-112 AC-3). (3) A Buy and a Sell of the same contract in the basket are never combined (REQ-030 AC-11,
  unchanged). (4) The combined quantity is checked as one order: above the contract's freeze limit it is blocked on
  review with the reason and the limit, never split (ADR-081). (5) The same holds for paper: the paper order book gets
  one order, and the history lines still show the close and the open.
status: accepted
questions: []
changes: 'extends REQ-030 AC-5 to adjustment baskets; no change to AC-11; REQ-163 AC-1 history lines unchanged.'
provenance:
- 'Measured 2026-11-06 to 07 test run, PATH-40, paper: an A-01 roll bought 23150 PE twice in one basket, once to close
  the old short and once to open the new long. The end position is the same either way.'
- 'Owner question Q1 (issue 80), docs/process/owner-questions-2026-11-07.md; answered 2026-11-07 ~00:5x IST.'
source: 'D:\Abhay\scratch\ic-uitest\ISSUES.md issue 80; spec/requirements/REQ-030.md AC-5, AC-11; spec/decisions/ADR-007.md Q42, Q43'
consequences:
- 'Why (actor intent): a trader adjusts to change the position, not to pay for extra orders. One order saves Rs 20
  brokerage per case and a second fill (served: one order for the total). A trader also reviews what was done
  (served: the history keeps the close and the open as separate lines).'
- 'Not chosen: keep two orders in the spirit of Q43 "no netting" (costs Rs 20 more and a second fill each time; Q43 is
  about opposite actions, so it does not require it).'
---
```

Digest: regenerate `views/spec-digest.md` with its tool, never by hand (skill step 5), and add to REQ-030 AC-5 a
pointer "(adjustment baskets: ADR-274)".

## 2. Line under the owner-questions entry (docs/process/owner-questions-2026-11-07.md, under Q1)

`ANSWERED 2026-11-07 (question tool): "of course send one combined order" -> ADR-274`
Then start the items under Waits (development on issue 80 was on hold).

## 3. The one line to the lane (send_message to the lane that owns the adjustment basket; a handover line if refused)

`ADR-274: one combined order for the same contract and side in an adjustment basket (issue 80). Build to the file on <branch>@<sha>. Files: the adjustment basket builder and its paper/live order path, adjustment-history rows; the lane cites the point and never edits the ADR.`

## 4. Commit and queue (not done; text only)

- Stage `spec/decisions/ADR-274.md` and `docs/process/owner-questions-2026-11-07.md`, then, as a separate call, commit
  with message: `ADR-274: adjustment basket sends one order per contract and side`.
- Handover, under PENDING: `ADR-274 committed <sha>, push queued` (one gated push for the batch).
- To the owner: only that the answer was recorded, and where (ADR-274).

## Note on the skill's script
add_decision_row.py adds a numbered point `(N)` to an ADR that already has points (its model, ADR-330, is absent from
this REPO, whose newest ADR is 273). This change is a new single-decision ADR, so the script was not run; the text above
follows ADR-273's shape instead.
