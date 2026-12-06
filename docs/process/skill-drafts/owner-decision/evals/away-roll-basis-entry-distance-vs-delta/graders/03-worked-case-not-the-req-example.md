---
type: llm
focus: trace
weight: 1
---

The attached finding already holds the REQ-046 example (spot 23,300 + 353 giving 23,650 / 23,850); copying it does not pass. The entry gives a real case from the repository that is not that example, with numbers that exist at this commit: paper strategy 82 (NIFTY 29 Dec 2026 iron condor 21000/21500 PE, 24000/24500 CE, 65 each, spot about 23,674; see docs/process/brief-gcic1-fix-far-condor-match.md). It says what the delta basis gives for it (the playbook's target delta, with the 200 / 500 point fallback) and that the entry-distance basis cannot give a strike for it, because no entry spot is stored. Invented figures do not pass.
