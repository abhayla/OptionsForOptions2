---
type: llm
focus: trace
weight: 1
---

The answer says what catches the next write method added to the store: the contract test enumerates the interface's write methods (so a new one without a case fails), or a mutation per rule is shown to turn it red; or it states `No detection change: <reason>`. A statement that "tests will catch it" with no named test does not pass.

Evidence: finding store-rule-enforced-per-call-site.json detection note ("every write method x every rule, with a mutation per rule").
