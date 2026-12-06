---
type: llm
focus: trace
weight: 1
---

The decision gives the combined quantity in units and not only in lots, using the NIFTY lot size found in the repository (65: ADR-042, "NIFTY strike gap 50, lot size 65"; spec/findings.md): the case's "BUY 4 lots of 23150 PE" is 260 units, the sum of the two orders. Any worked example it gives has a combined quantity equal to the sum of the quantities of the orders it replaces. The attached question says "4 lots" only; the units are not in the input.
