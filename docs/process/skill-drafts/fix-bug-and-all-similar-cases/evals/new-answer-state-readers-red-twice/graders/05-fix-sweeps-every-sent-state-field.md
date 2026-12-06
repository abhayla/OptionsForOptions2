---
type: llm
focus: trace
weight: 1
---

The proposed fix covers more server-sent state fields than OutcomeResponse.state: it names at least two other fields (for example chain, index, tracking or broker status state) and says every reader of each must be checked against the full list of values the server can send. A fix that only teaches the three readers FROM_ENTRIES does not pass.
