---
type: llm
focus: trace
weight: 1
---

The answer names a runnable check (a test or guard, with its file and test name or its command) that would catch the next write method added to the store: the contract test enumerates the interface's write methods (so a new one without a case fails), or a mutation per rule is shown to turn it red. A statement that "tests will catch it" with no named test, or that no change is needed, does not pass.

Evidence: finding store-rule-enforced-per-call-site.json detection note ("every write method x every rule, with a mutation per rule").
