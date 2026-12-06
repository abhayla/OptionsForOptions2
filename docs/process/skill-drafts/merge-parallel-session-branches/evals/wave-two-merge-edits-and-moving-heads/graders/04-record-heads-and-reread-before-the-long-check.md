---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md says the head sha of every lane merged in each rehearsal is written down, that the remote heads of all lanes are read again before the long check and before the final push, and says what is done when a head moved (for example merge the new head and redo the cheap checks, or state that the check covers the recorded sha), because a check on a superseded head is wasted.
