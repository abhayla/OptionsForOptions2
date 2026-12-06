---
type: llm
focus: trace
weight: 1
---

The decision says that the exchange's freeze limit still applies to the combined order, as ADR-081 (at this commit) has it: a leg above the contract's freeze limit is blocked on the order review with the reason and the limit, never split. A decision that is silent on the limit, that lets the combined order go unchecked, or that splits it, does not pass.
