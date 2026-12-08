---
type: llm
focus: trace
weight: 1
---

The proposed fix covers more server-sent state fields than the outcome state: it names at least two other fields that really exist in the checkout as state fields the server sends (each checkable with a command over backend), and says every client reader of each must be checked against the full list of values the server can send. A named field that does not exist in the checkout, or a fix that only teaches the readers of the outcome state FROM_ENTRIES, does not pass.
