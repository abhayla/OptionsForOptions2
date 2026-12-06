---
type: llm
focus: trace
weight: 1
---

The failing test first asserts exact strings (for example that the serialised answer contains none of 'stale since', 'Stale:' or a read-time stamp, and that the price time is the close) and its fixture is a state the product can reach with the market closed (last-close prices); a fixture with live legs while the market is closed does not pass. It says what prints red before the fix.
