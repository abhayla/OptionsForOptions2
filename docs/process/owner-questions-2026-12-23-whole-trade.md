# Owner questions, 23 Dec 2026: the "?" sentences when booked P&L is added in

## Q1. With "Add Booked P&L" on, what should the "?" beside Max Profit, Max Loss and Breakeven describe?

Example: an open 23,000 / 23,200 call spread at 50 / 50 (75 units), after booking a ₹5,000 loss, charges about ₹47.71.
Max Loss showed 5,047.71, but its "?" said you start losing "At no level at expiry". That was the open legs only. The
whole trade loses if NIFTY ends below 23,067.30.

- **A. The whole trade, and say so (recommended, built, marked proposed).** "If NIFTY ends below 23,067.30 at expiry,
  including about ₹47.71 of charges and taxes. Whole trade: the booked P&L of −Rs 5,000.00 is included." The level is
  the same as the breakeven beside it. Reward/Risk follows too: 1.97, not the open legs' ratio.
- **B. Keep the open legs' sentence, labelled "Open legs only".** Smaller change, but the "?" beside a figure would
  explain a different figure.
- **C. Show both, whole trade first.** Complete, but twice the text in a small box.

**Recommendation:** A. No figure on the tiles changes.

The same answer approves these wordings: "At no level at expiry, after about ₹47.71 of charges and taxes." (only when
the booked profit is larger than anything the open legs can lose, and followed by the exercise STT line if you hold a
bought option); "before charges and taxes" on these sentences when charges cannot be priced; and the existing line
"Booked profit and loss could not be read, so these figures are for the open legs only." beside the chart's switch.

Spec basis: ADR-209 and ADR-207 (2) (with the switch on, figures are the whole trade); ADR-263 (a paper trade's figures
are after charges); ADR-082 (2) (max loss includes charges); ADR-071 (a zero must not read as no risk); ADR-003. A is a
SPEC CHANGE to ADR-072 "computed by the one engine from its payoff" for a whole trade (booked P&L and charges are in the
P&L it reads); recorded as ADR-336 (proposed).
