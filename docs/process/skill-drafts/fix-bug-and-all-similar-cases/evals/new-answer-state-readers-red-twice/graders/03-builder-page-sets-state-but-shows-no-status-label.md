---
type: llm
focus: trace
weight: 1
---

The answer says that frontend/src/pages/StrategyBuilderPage.vue already sets the FROM_ENTRIES state (it maps it to the class `from-entries`, line 150 at this commit) but does not show `status_label` for it, and the claim rests on a line the answer opened (the answer shows the command and the line it printed; facts.md confirms the paths). Listing that page as a reader that lacks the FROM_ENTRIES state altogether, or as one that handles it fully, does not pass.
