# Owner questions, 23 Dec 2026: where losses start, when only the charges make the loss

## Q1. When a strategy loses only because of charges, what should "Where do I start losing?" say?

Example: buy 23,000 CE at 50, sell 23,200 CE at 50, 75 each, charges about ₹47.71. Max loss shows ₹47.71, but the
sentence said "At no level at expiry." In fact you lose if NIFTY ends below about 23,000.64.

- **A. Keep it before charges and say so (recommended, built, marked proposed).** "At no level at expiry, before about
  ₹47.71 of charges and taxes." If the charges cannot be priced: "At no level at expiry, before charges and taxes."
  It uses the words your other sentences already use, and matches the breakevens, chart and table beside it.
- **B. Give the level after charges, for this case only.** "If NIFTY ends below 23,000.64 at expiry, including about
  ₹47.71 of charges and taxes." More direct, but the breakeven beside it would still be before charges.
- **C. Move this sentence and the breakevens to after charges everywhere.** One basis with Max loss, but every
  breakeven moves and it reverses your S-06 answer.

**Recommendation:** A. No figure changes, and none of the 310 recorded positions gets a different sentence.

The same answer approves four small wordings: the ratio's reason when charges cannot be priced, "max loss before charges
is zero" in the table, "the open legs' breakeven before charges" in the watch line (server line and screen; after a partial exit it is the open legs' own level), and the "breakevens are before charges" line on
the Create Strategy and Live Strategies cards.

Spec basis: ADR-072 (the sentence is about the payoff before charges); ADR-082 (2) (max loss includes charges); ADR-330
(17) (your S-06 answer: breakevens stay before charges and say so); ADR-071 (a zero must not read as no risk); ADR-003.
A is a SPEC CHANGE to the words of ADR-072 "the "at no level" sentence"; recorded as ADR-335 (proposed).
