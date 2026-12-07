# Where this goes
File: docs/process/owner-questions-2026-11-13.md in the project (new file; if it already exists, append only the "## Q1" block below, numbered after the last entry).
Also: one line under PENDING in the session handover: "Owner question Q1 (2026-11-13, Profit left basis) in docs/process/owner-questions-2026-11-13.md; waits: u124 only". No decision row, no ADR edit, no spec edit (his two texts differ, only his word settles it). No question tool (owner away).

# Text of the file

# Owner questions, 2026-11-13 (GC-ICFIX; owner away: not decided)

## Q1. Should "Profit left" and "Loss left" count only the open legs, or the whole strategy (max profit minus the P&L so far, booked P&L included)?

Business call: the number a user sees as "Profit left" on a tracked or paper strategy that has had a leg exited. Two of his own texts give two different numbers for the same label, so only he can say which one the user should read. (After charges is already settled by ADR-263; this question is only about which P&L it is measured from.)

Spec basis:
- ADR-263 (2026-11-06): "Max profit, max loss, profit left, loss left, payoff graph and payoff table values ... are shown AFTER charges ... and each carries the words '(after charges)'".
- REQ-140 AC-1 (approved 2026-10-22): "Profit left = max profit at expiry minus the current P&L, and Loss left = max loss at expiry minus the current P&L (both after the same charges basis as the summary) ... Example: max profit +7,716, max loss -5,285, current P&L +3,081 gives Profit left +4,635 and Loss left -8,366."
- ADR-209 (2026-10-29, owner ~18:30 IST): "Same basis as Max Profit / Max Loss (ADR-207 (2)); Profit left / Loss left stay open legs only."
- REQ-109 summary text (F-65, F-66): 'The summary shows "Profit left" and "Loss left" (the open legs' expiry P&L range from their LTP) first, with the original Max Profit / Max Loss below'.
- Q246 (owner 2026-09-29): "profit left = max profit - booked losses".
The clash: REQ-140 AC-1 takes the whole strategy's current P&L (REQ-140 AC-3 reads it from tracked P&L or Zerodha fills); ADR-209 and REQ-109 say open legs only, valued from LTP. The two agree only when nothing has been booked. Neither text says which wins, and a newer or more specific text does not settle it.
Also: AC-1 as written gives a Profit left above Max profit whenever the current P&L is negative, which contradicts task u124 ("never above max profit").

Real case: 2026-11-06, strategy 86 (ic-test-issues-snapshot row 4): Max Profit +5,272 (after charges) sat above Profit left +5,625.75 (gross 5,570.50 + 55.25), which is what ADR-263 set out to fix. Same file, another strategy: P&L -812.50 gives profit left 5,921.50 + 812.50 = 6,734.00, so Profit left is above the 5,921.50 maximum, as AC-1 computes it. Today's cases 138 (+29.25, +22.75, +58.50) and 141 (-32.50 shown, -435.95 real) have no booked exit in the contract, so they do not separate the two readings; I found no real case in the records where a leg was exited and Profit left was shown (no real case in 7 days with booked P&L).
Each option on the REQ-140 example (max profit +7,716, P&L +3,081): A gives +4,635; B gives the open legs' remaining range from their prices, which differs from +4,635 by the amount already booked.

Recommendation: A, open legs only (ADR-209 and REQ-109 reading), after charges, "(after charges)" beside it, never above Max profit. Reason: it is the only reading that cannot exceed Max profit, matches Sensibull's own "existing trade" summary (study screens 126, 274-279 as cited by REQ-140), and agrees with the ADR-209 line that booked P&L is shown on its own "includes ... booked" line. B, whole strategy (REQ-140 AC-1 as written): the user sees booked profit counted into "left", and Profit left can exceed Max profit when P&L is negative, so the two figures contradict each other on screen (the 2026-11-06 complaint again). If A is chosen, REQ-140 AC-1 and its example need rewording to match (a spec change for the next session, not done here).

Meanwhile: not applied. Task u124 is not started on its Profit left / Loss left formula. Nothing in the spec files was edited.

Waits: only the formula part of u124 ("Profit left / Loss left" from the live figure, cap at max profit). Continues: u121, u122 (tests for 138 and 141, 143), u123, u125, u126, u127, u128 (REQ-109 AC-10 wording is a different line), and the after-charges and live-figure parts of u124 that ADR-263 already settles; u129 checks u124 last.
