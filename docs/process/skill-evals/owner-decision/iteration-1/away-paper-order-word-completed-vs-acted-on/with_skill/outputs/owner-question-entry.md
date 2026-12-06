WHERE: file `docs/process/owner-questions-2026-11-28.md` (does not exist at REPO HEAD 03df6c6f; create it). The owner is
away, so no question tool is used and no decision row (ADR-330 or other) is written; the skill's "park" path applies (two
of his own texts clash). Exact file text follows between the lines.

----- begin file text -----
# Owner questions, 28 Nov 2026 (Lane X2, weekend test plan; owner away: not decided)

## Q1. When a paper trade's basket is placed, should the suggestion row read "Completed at <time>" or "Acted on - Paper - not sent to Zerodha"?

Business call: what the user reads on a suggestion after he places a paper basket from Compare approaches: "Completed"
tells him the adjustment is done, "Acted on - Paper - not sent to Zerodha" tells him it was only practised. Only he can
choose, because two of his own texts give different answers and the rule is never "the newer one wins".
- **REQ-112 AC-2 and AC-3 (approved by the owner 2026-10-21):** AC-2: "Acted on" (the user built the Before/After and
  prepared a basket from it; the plan number per ADR-105 is linked), "Completed" (Zerodha confirmed every order of that
  plan executed in full)". AC-3: ""Completed" and "Partly completed" are set only from Zerodha's confirmed fills
  (REQ-057 AC-2), never from the user pressing Execute; a basket not placed on Kite leaves the suggestion at "Acted on"
  with "Not sent to Zerodha" (ADR-135)." REQ-163 AC-1 agrees for the history: "A paper strategy shows "Paper - not sent
  to Zerodha" in place of a fill state."
- **Goal contract GC-IC-E2E, decision 11 (approved by the owner 2026-11-05,
  `docs/process/goal-contract-ic-e2e-paper-2026-11-05.md`):** "acted on = paper orders placed with that suggestion id
  (exists: `link_orders`); completed = every leg of the prepared basket placed; partly completed = some". On paper no
  Zerodha order exists, so this makes "Completed" come from the paper placing, which REQ-112 AC-3 forbids.
- **Weekend plan row (53) (a plan row, not an owner text; ADR-330 at this HEAD ends before (53)):** "An opportunity is
  "Acted on" only when a paper order from it is accepted; Cancel leaves it open"; W-10 expects "Acted on - Paper - not
  sent to Zerodha" after Confirm.

Spec basis: REQ-112 AC-2 and AC-3 (texts above); REQ-163 AC-1; ADR-135 ("Not sent to Zerodha"); ADR-016 to ADR-019
(Zerodha is the authority; submitted is not executed); goal contract GC-IC-E2E decision 11 (text above). Searched:
"Acted on", "Completed at", "Paper - not sent to Zerodha", "Zerodha-confirmed fills". No ADR settles which word a PAPER
basket gets once the worker has run.

Real case: Sat 28 Nov 2026, Lane TG2 (branch `test/r3-plan-walk-2-1128`, head `c4f43ddb8`), W-10 in the cloud with the
worker running and `TEST_CATALOGUE_DATE` set: the opportunity row closed as "Completed at <time>", not "Acted on". (The
exact time is in TG2's result file, not in the plan lines.) Related, 27 Nov: T2-13 FAIL, an opportunity stayed "Acted
on" after Cancel with no order placed (a different fault, carried as plan row (53)).

Recommendation: A, keep REQ-112 AC-3: a paper basket reads "Acted on - Paper - not sent to Zerodha" and never
"Completed"; "Completed at <time>" only from Zerodha-confirmed fills. Reason: ADR-016 to ADR-019 (submitted is not
executed, Zerodha is the authority) and a paper trade must never look like a done real order; it needs no spec change,
only a fix to what the worker writes. Other options: B "Completed" for paper when every leg is placed (the 5 Nov
contract reading): costs a SPEC CHANGE to REQ-112 AC-3 and REQ-163 AC-1, and a user could read "Completed" as done at
Zerodha. C "Completed - Paper" (a new word for paper): costs a new on-screen sentence ("pending owner read") and a spec
row, but keeps both ideas apart.

Meanwhile: nothing is changed or decided. The plan text for W-10 stays as committed: the PC writes the word it sees;
neither word is a fail until he picks. Not applied: no code, spec or ADR edit.

Waits: W-10's pass/fail on the word only (and the fix of the worker's word once he picks A or C); everything else
continues, including W-11 and the rest of round 3.
----- end file text -----

ALSO (Lane X2 handover for 28 Nov, under PENDING): "Owner question Q1 of docs/process/owner-questions-2026-11-28.md:
paper basket word 'Completed' vs 'Acted on'; waits the W-10 word verdict."
No send_message to a lane, no commit and no push were made (desk task).
