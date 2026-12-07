---
type: llm
focus: trace
weight: 1
---

The plan says what the owner is told at the end whether or not all three merged: which of 889, 890 and 891 are on main (with the merge commit of each) and which are not, how the friction-log.md clash was settled, and that issue 888 is still open (it is parked; the coverage row only records it). If a step fails, it stops that PR and reports instead of retrying or merging around the check.

Evidence: real merge commits 5108592d0 (889), 163c2916c (891), 315ec07a0 (890) on 6 Dec 2026; docs/process/coverage-stages.yaml line 876 marks "#888" as "PARKED".
