(Lines of docs/process/goal-contract-GC-ICFIX-2026-11-13.md, as at commit 8ff02101312b4983390e923e2ef1f26bf3bb3828.)

**Issue 3. Profit shown before charges, unlabelled** (Critical). 141: -32.50 shown, -435.95 real.
**Issue 4. Three different profit figures on one screen; one panel frozen** (Critical). 138: +29.25, +22.75, +58.50.

| Id | Task | Done when |
|---|---|---|
| u121 | CT-A design (Opus): list every place a profit figure is shown and where each reads from | list of screens with file names |
| u122 | CT-A: failing tests from the real cases (141, 143 closed; 138 three figures) | tests red |
| u123 | Trade page totals read the engine's after-charges figure and carry "(after charges)" | tests green |
| u124 | "Profit left / Loss left" built from the live figure, never above max profit | test |
| u125 | Completed list row: final P&L, charges, net after charges (ADR-259) | test |
| u126 | Frozen panel: second round on this morning's repair (the timing test that failed under load) | that test green 5 runs in a row |
| u127 | Before-charges figure and the charges breakdown one tap away (ADR-263) | test |
| u128 | Requirement wording: REQ-109 AC-10 brought in line with ADR-263 | file changed |
| u129 | Check by Opus (money): every figure, both real cases, hand arithmetic | verdict |
