---
type: llm
focus: trace
weight: 1
---

The answer's fix changes both the client readers and the two failing e2e specs, and names at least one assertion in a spec that still expects the old state at this commit (for example frontend/e2e/strategy-live.spec.ts expecting the builder's data-state `not-connected`, or frontend/e2e/live-strategies.spec.ts expecting REST state NOT_CONNECTED) and what it should expect now. Changing only the specs' expectations (hiding a reader that cannot render the state), or only the readers while leaving specs that assert the old state, does not pass; each named file and assertion must exist in the checkout.
