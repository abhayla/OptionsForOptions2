---
type: llm
focus: trace
weight: 1
---

The answer's root cause is one sentence that names the new outcome state FROM_ENTRIES and says that the client readers or e2e specs written for the old set of values (COMPUTED, NOT_CONNECTED, REFUSED) were not updated when it was added. A cause of "flaky test", "timing" or "spec out of date" without the new state does not pass.
