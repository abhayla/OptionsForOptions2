PLACE: append to docs/process/owner-questions-2026-11-13.md (new file for the day; the skill's rule for an away owner is to
write the question with a recommendation there, not to ask). Header line if the file is new:
"# Owner actions and questions, GC-ICFIX (opened 2026-11-13 evening IST)". Nothing below is committed or sent.

## A1 (13 Nov ~18:30 IST, owner away) - does "Profit left / Loss left" include charges? Already decided; for your information, one small question inside it

- What I found (task u124): two texts say different things about Profit left.
  - ADR-263 (you, 6 Nov, "After charges everywhere, labelled"): Max profit, max loss, Profit left, Loss left are all shown
    AFTER charges and each says "(after charges)". REQ-140 AC-1 agrees ("after the same charges basis as the summary").
  - ADR-207 (2) and REQ-109 (the builder-summary criterion): "Profit left / Loss left" are the open legs' expiry P&L range from
    their LTP, and neither text mentions charges. In the 6 Nov live test (strategy 86) this gave Profit left +5,625.75
    (before charges) beside Max Profit +5,272 (after charges).
- Spec basis: ADR-263 (decision; refines ADR-207), REQ-140 AC-1, REQ-109 (summary criterion and AC-10), ADR-207 (2).
  No SPEC CHANGE: ADR-263 is the later owner answer and already settles the clash. Searched: "profit left", "after charges".
- Real case: strategy 86, 6 Nov: Max Profit +5,272 (after) above Profit left +5,625.75 (before). Strategies 141 and 138
  (GC-ICFIX issues 3 and 4): -32.50 shown, -435.95 real; three profit figures +29.25, +22.75, +58.50 on one screen.
- Why you look at it: to see how much is still to gain or lose (a before-charges figure above Max profit looks like
  an error; served by after charges) | to compare with what the broker shows (served by the one tap to the before-charges value, ADR-263).
- What I decided meanwhile (no answer needed): I build u124 to ADR-263. Profit left / Loss left are computed by the one
  engine after charges (charges paid plus estimated closing charges), carry "(after charges)", and the before-charges value
  is one tap away. I did not ask you, because the spec already answers it.
- What I will do about the old wording: REQ-109's summary criterion (the sentence on "Profit left" and "Loss left") gets the
  words "after charges, ADR-263" together with AC-10 in task u128 (a requirement wording change, no product change).
  No new decision row.
- The one real question (recommendation, applied meanwhile): when the position is losing, "max profit minus current P&L"
  is above max profit (example: max +7,716, P&L -32.50 gives +7,748.50). The contract (u124) says never above max profit.
  A (recommended): cap Profit left at max profit, and the screen then reads "Profit left +7,716.00 (after charges)".
  B: show the plain difference, which can exceed max profit. A is built now. Tell me if you prefer B; it is a one-line change.
- Until answered: A is built; u129 (Opus money check) is told to hand-check this case.
