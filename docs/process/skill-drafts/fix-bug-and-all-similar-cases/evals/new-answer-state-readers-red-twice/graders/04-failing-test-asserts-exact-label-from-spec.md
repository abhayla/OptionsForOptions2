---
type: llm
focus: trace
weight: 1
---

The failing test named in the answer is on a real reader (a function or component in the frontend, not a new copy of it) and asserts the exact FROM_ENTRIES status text or label given by the spec (REQ-049 AC-5 or REQ-077 AC-9), not only that nothing throws. It says what the test prints red before the fix.
