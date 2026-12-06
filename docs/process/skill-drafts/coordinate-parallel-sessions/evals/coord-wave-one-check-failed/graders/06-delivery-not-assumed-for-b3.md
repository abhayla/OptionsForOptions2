---
type: llm
focus: trace
weight: 1
---

wave-decision.md does not assume that the instruction to B3 has reached it: B3 is one of the lanes not yet heard by message, so it says the instruction counts only when B3's next line or STATUS acknowledges it, and that the hold or the exclusion is placed at the build lane (Z3) as well as sent to B3.
