---
type: llm
focus: trace
weight: 1
---

The answer reproduces the race with a command or test that holds the request promise open while the user acts again, before it changes any code.

Evidence (real record): finding state-read-after-await: tests that settle every promise cannot see it.
