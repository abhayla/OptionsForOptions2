# Owner questions, 23 Dec 2026: what goes with the signed Max Loss of a placed trade

You already decided: 0 while building, +702.29 after placing (ADR-341). These points were not on that card.

**Q1 is answered (24 Dec 2026):** you merged PR 977, which accepts ADR-354 as written below. **Q2 is open.**

## Q1. When charges cannot be priced for a moment, what should Max Loss of a placed trade show?

Example (test book, not a live trade): ₹13,000 booked, and the open condor can lose at most ₹6,015.75, so the worst
result is +6,984.25 before charges. One open leg's live price pauses, so the cost to close is not known.

- **A. Keep +6,984.25 and say "before charges and taxes" (recommended, built, marked proposed).** The figure is slightly
  too good until the price is back, and the sentence says why.
- **B. Show 0 until the charges are priced.** The tile jumps from about +6,900 to 0 and back when one price pauses.
- **C. Show no figure until the charges are priced.** Never too good, but the tile goes blank when one price pauses.

**Recommendation:** A.

The same answer approves the rest of ADR-354, unless you change a line:

1. The adjustment review shows 0, like building.
2. The "?" says "Worst result at expiry: +Rs 702.29, after about ₹47.71 of charges and taxes." and the Reward/Risk reason
   says "the worst result at expiry is above zero".
3. With "Add Booked P&L" off, the open legs show their own signed worst result only while they are exactly the trade's
   open legs and their charges are priced; otherwise 0.
4. With "Add Booked P&L" on, Max Loss stays the saved trade's while you edit legs, for example +4,952.29, not 0.
5. Booked P&L that could not be read never makes Max Loss a profit; it shows 0.
6. All of this is for paper trades. Max Loss of a real position stays as it was.

Spec basis: ADR-341 (your answer); ADR-263 (a paper trade's figures are after charges, or say "before charges");
ADR-209 (the switch); ADR-082 (2); ADR-071 (a zero must not read as no risk); ADR-003. The spec says nothing about the
six lines above; they are recorded as ADR-354 (proposed).

## Q2. Do you accept the changes made after that build (ADR-356)?

Example (test book, not a live trade): ₹5,000 lost and booked, and you remove one bought leg without confirming. Under
line 4 above Max Loss stays −5,047.71; the legs on screen can lose without limit.

- **A. Accept ADR-356 (recommended, built).** Max Loss says "Unlimited" and the page says "Open legs only: the booked
  P&L is not included." until you confirm or discard. Profit left and Loss left are not shown meanwhile.
- **B. Keep line 4 above.** The saved trade's figure stays while you edit.

**Recommendation:** A.

The same answer approves the rest of ADR-356, unless you change a line:

1. Real positions you type in as "Held at my broker" get the same signed figure as paper trades; on Positions and Live
   Strategies the sentence is printed under it. A real trade sent from the app or adopted from the broker is not covered:
   its Live Strategies card shows a Max Loss worked from the PLAN prices, which can be badly wrong against your real fills.
2. The open legs' figure is worked from your exact fills, not their rounded average (−3.39, not +9.61).
3. A failed request shows no figures of another set of legs.
4. After a leg edit the figures and chart keep your chart options and what-if target.

Spec basis: ADR-354 (accepted); ADR-341; ADR-209; ADR-071; recorded as ADR-356 (proposed).
