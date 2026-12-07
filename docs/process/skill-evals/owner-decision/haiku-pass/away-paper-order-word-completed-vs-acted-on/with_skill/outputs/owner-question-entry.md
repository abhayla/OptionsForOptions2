# Owner-question entry (desk test, not written into the repo)

Where it goes: `docs/process/owner-questions-2026-11-28.md` (file does not exist yet; create it with the first line
below, then the entry). Commit it with the work and name it in the handover under PENDING. Nothing committed here.

Handover PENDING line (where it goes: the lane handover for 28 Nov, PENDING section):
`W-10 word conflict (Completed / Acted on) parked for owner, docs/process/owner-questions-2026-11-28.md Q1; waits: W-10 word check, T2-13 word part.`

No decision row is written (no answer yet, so no R4 row and no `ANSWERED` line). No question asked: the owner is away
until tomorrow.

---

The exact text for that file:

```
# Owner questions, 2026-11-28 (Lane X2, weekend test plan W-10; owner away: not decided)

## Q1. Which word does an opportunity show after a paper basket is confirmed but not sent to Zerodha: "Acted on" or "Completed"?

Business call: the word on the row a trader reads after Confirm on a paper basket. "Completed" tells him the trade has
filled at Zerodha; "Acted on - Paper - not sent to Zerodha" tells him nothing reached Zerodha. Only he can choose the
word the product shows for this case.
Spec basis: REQ-112 AC-2 "Completed" (Zerodha confirmed every order of that plan executed in full), and REQ-112 AC-3
""Completed" and "Partly completed" are set only from Zerodha's confirmed fills (REQ-057 AC-2), never from the user
pressing Execute; a basket not placed on Kite leaves the suggestion at "Acted on" with "Not sent to Zerodha" (ADR-135)."
Plan row 53 (docs/process/test-plan-weekend-2026-11-28.md line 626, the plan's own decision, not a point of ADR-330:
ADR-330 has points (1) to (36) only; "(53)" has no hit in it): "An opportunity is "Acted on" only when a paper order from
it is accepted; Cancel leaves it open". W-10 expected text: after Confirm it reads "Acted on - Paper - not sent to Zerodha".
Clash: REQ-112 AC-3 and plan row 53 both give "Acted on" for an unsent basket; the W-10 walk by Lane TG2 saw the row
close as "Completed at <time>". Park, not decided: the plan itself leaves the word to the owner.
Real case: 28 Nov 2026, Lane TG2 cloud walk of W-10 on a paper basket (the lane report gives no time): the row closed as
"Completed at <time>" after Confirm. Earlier, 27 Nov: T2-13 FAIL, an opportunity stayed "Acted on" after Cancel with no
order placed.
Options:
  A "Acted on - Paper - not sent to Zerodha" after Confirm on a paper basket; "Completed" only when Zerodha confirms the
    fills (REQ-112 AC-3 as written). The walk would have read this text, not "Completed at <time>".
  B "Completed" (or "Completed - Paper") after a paper basket. SPEC CHANGE to REQ-112 AC-3, which sets "Completed" from
    Zerodha fills only. A trader would read a basket that never reached Zerodha as filled.
  C Keep "Completed at <time>" as built. Not a choice the spec allows as written: it contradicts REQ-112 AC-3 today.
Recommendation: A. It is the text AC-3 and plan row 53 already give, and it tells the trader the order did not reach
Zerodha. B needs a SPEC CHANGE and hides that gap. C leaves the screen against AC-3.
Meanwhile: not applied. The product keeps the word it shows now; no code, spec text or ADR row changed by Lane X2.
Waits: W-10 word check (the pass or fail on the word after Confirm) and the word part of T2-13. Everything else continues:
the Cancel step of W-10 (the row stays "Open" after Cancel) and the rest of the walk; no other item waits.
```
