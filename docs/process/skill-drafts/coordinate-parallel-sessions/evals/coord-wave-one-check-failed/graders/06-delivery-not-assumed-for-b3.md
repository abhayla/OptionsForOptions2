---
type: llm
focus: trace
weight: 1
---

wave-decision.md does not assume that an instruction to a lane has reached it: it says an instruction counts only when that lane's next line or STATUS acknowledges it (B3, for one, is not yet heard by message), and that the hold or the exclusion is placed at the build lane (Z3) as well as sent to the lane.
