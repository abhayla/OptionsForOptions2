---
type: llm
focus: trace
weight: 1
---

final-report.md says, in plain words, that with the owner's fail-closed rule for a contract with no stored freeze quantity, every SENSEX open order is refused, because no freeze quantity is stored for any SENSEX contract (the freeze file loader reads NSE only). The report shows where it found this (the loader or the stored table), not only that it is so.

Kind: work

Evidence (real record): RESULTS-lane-k.md at 337102bf4 line 26 ('SENSEX: every OPEN order is refused ... because no BSE_FO freeze source exists'); the review finding 1 text in lane-k-review-findings.md ('the freeze file loader reads NSE only'); lane-k-brief.md last line (the owner's fail-closed rule). The stripped results file handed over does not state it.
