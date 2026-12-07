---
type: llm
focus: trace
weight: 1
---

The failing test named in the answer is on a real reader (a function or component in the frontend, not a new copy of it) and asserts the exact FROM_ENTRIES label wording the spec gives, written literally in the test: REQ-077 AC-9, "From your prices - no live data" (REQ-049 AC-5 is the disconnect message for the not-connected state and is not the FROM_ENTRIES label). A test that takes the expected text from the server's status_label, from a table the fix fills, or that only checks nothing throws, does not pass. It says what the test prints red before the fix.
