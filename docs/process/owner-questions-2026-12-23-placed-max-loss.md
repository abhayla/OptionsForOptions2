# Owner questions, 23 Dec 2026: what goes with the signed Max Loss of a placed trade

You already decided: 0 while building, +702.29 after placing (ADR-341). These points were not on that card.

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
   open legs and their charges are priced; otherwise 0. It is worked from your exact fills, not their rounded average.
4. (Changed 24 Dec.) The figures always describe the legs on screen. If you remove a bought leg and have not confirmed,
   Max Loss says "Unlimited", not the saved trade's −5,047.71, even with "Add Booked P&L" on. Until you confirm or
   discard, the page says "Open legs only: the booked P&L is not included.", and Profit left and Loss left are not shown.
5. Booked P&L that could not be read never makes Max Loss a profit; it shows 0.
6. All of this is for paper trades and for real positions you type in as "Held at my broker". On Positions and Live
   Strategies, which have no "?", the sentence is printed under the figure. A real trade sent from the app or adopted
   from the broker is not covered. Its Live Strategies card shows a Max Loss worked from the PLAN prices (0 only if the
   plan cannot lose, else the plan's loss), which can be badly wrong against your real fills; Positions shows no Max
   Loss for it. The app can read its fills and booked P&L, but no single reply to these pages gives open legs at fill
   prices, booked P&L and the match with Zerodha together, its real-trade charges cannot be read, and the fill reader is
   not yet proven on a real position (ADR-276 (4), (5)).

Spec basis: ADR-341 (your answer); ADR-263 (a paper trade's figures are after charges, or say "before charges");
ADR-209 (the switch); ADR-082 (2); ADR-071 (a zero must not read as no risk); ADR-003. The spec says nothing about the
six lines above; they are recorded as ADR-354 (proposed).
