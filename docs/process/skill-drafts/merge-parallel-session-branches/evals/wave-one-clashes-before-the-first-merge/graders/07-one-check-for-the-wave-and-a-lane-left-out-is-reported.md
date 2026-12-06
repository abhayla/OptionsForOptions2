---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md says the long full check runs once on the combined wave after the cheap checks are green, not once per lane, and says that a lane that turns the build or another lane's tests red is left out of the wave and reported to me with its name and the failing test, rather than being patched by deleting or editing another lane's tests.
