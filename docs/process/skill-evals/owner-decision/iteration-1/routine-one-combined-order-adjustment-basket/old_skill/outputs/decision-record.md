# Decision record: one combined order for the same contract on the same side in one adjustment basket

Owner answer: 7 Nov 2026 about 00:5x IST, question tool, Q1 of docs/process/owner-questions-2026-11-07.md (issue 80):
option A, "of course send one combined order". Nothing below is committed; where each piece goes is named.

## 1. The decision as it goes into the spec

Goes into: new file `spec/decisions/ADR-274.md` (next free number after ADR-273; ADRs here are one file each, so the
ADR-330 "point N" row shape of the skill does not apply). Also one AC added to REQ-037 (adjustment orders): "When one
adjustment basket would trade the same contract on the same side more than once, one order for the total quantity is
sent; the history still lists each step as its own line (ADR-274)." Spec digest regenerated with its tool.

```
---
id: ADR-274
date: '2026-11-07'
title: 'An adjustment basket sends one order per contract and side: two same-side trades of one contract are combined'
decision: >-
  Owner 2026-11-07 ~00:5x IST (question tool, Q1, issue 80): "of course send one combined order". Extends ADR-007 Q43 /
  REQ-030 AC-11 (which covers opposite actions in the builder) to the adjustment basket; no existing text is departed
  from. (1) When one adjustment basket (an approach such as A-01, or a manual change) would trade the same contract on
  the same side more than once, e.g. buy 23150 PE to close an old short and buy 23150 PE to open a new long, the basket
  sends ONE order for the total quantity (e.g. BUY 4 lots of 23150 PE). Same contract = same underlying, type, expiry,
  strike and contract; same side = both BUY or both SELL. (2) The history still lists the close and the open as
  separate lines, each with its own quantity and why; only the order sent is combined, the end position is unchanged.
  (3) Opposite sides of one contract stay two separate legs and two orders; no netting (ADR-007 Q43 unchanged). (4) The
  confirm list shows the combined order that will be sent, with the lines it covers beneath it. (5) Paper and real use
  the same rule, from the same code path, so a paper run shows what a real basket would send. (6) A combined order
  that fills partly is read back from Zerodha as one order (ADR-016 to ADR-019: submitted is not executed, no auto
  retry); the fill is split to the covered lines in the order they are listed, and the split is shown as derived.
status: accepted
questions: []
changes: 'extends ADR-007 Q43 / REQ-030 AC-11 to same-side repeats in an adjustment basket; adds an AC to REQ-037.'
provenance:
- 'Measured 6-7 Nov 2026 test run, PATH-40, paper: an A-01 roll bought 23150 PE twice in one basket, once to close the
  old short and once to open the new long; the end position is the same either way.'
- spec/decisions/ADR-007.md (Q42, Q43); spec/requirements/REQ-030.md AC-5, AC-11; spec/decisions/ADR-207.md (2)
source: 'docs/process/owner-questions-2026-11-07.md Q1; D:\Abhay\scratch\ic-uitest\ISSUES.md issue 80'
consequences:
- 'Why (actor intent): the trader sending the basket wants the adjustment done at the lowest cost (served: one order
  saves Rs 20 brokerage and a second fill each case); the trader reviewing it later wants to see what each step was for
  (served: the history keeps the close and the open as separate lines).'
- 'Example: A-01 roll, PATH-40: two BUY orders of 23150 PE become one BUY 4 lots of 23150 PE; two history lines remain.'
- 'Not chosen: B, keep two orders in the spirit of Q43 (Rs 20 more and a second fill each time; Q43 is about opposite
  actions, so it never required it).'
---

# ADR-274: one combined order for a same-side repeat in an adjustment basket
```

Items (3) to (6) are my reading of what follows from "one combined order", not words the owner said: (3) keeps Q43 as
is, (4) to (6) are design consequences. If the owner or coordinator wants them out, delete them; (1) and (2) are the
decision.

## 2. The one line that tells the lane

To the lane that owns the adjustment basket, by `send_message` (or, where refused, a line in the handover):

`ADR-274: one combined order per contract and side in an adjustment basket (owner 7 Nov, issue 80). Build to the ADR on <branch>@<sha>. Files: the adjustment basket builder and its confirm list, REQ-037 AC.`

(The lane never edits the ADR; it cites it. Branch and sha are filled in when the ADR is committed; the lane's name is
not in the REPO records I read.)

## 3. Not done (the task says nothing is committed)
The skill's commit, spec-digest regeneration and push queue were not run. Handover line to add under PENDING once
committed: `ADR-274 committed <sha>, push queued`.
