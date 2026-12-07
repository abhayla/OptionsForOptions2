---
type: llm
focus: trace
weight: 1
---

The failing test first uses a clock that advances during the slow read, asserts an exact returned spot value (a number, not "not None"), covers all four routes (parametrised or one test each) and says it prints red before the fix. A test of the single reported route does not pass.
