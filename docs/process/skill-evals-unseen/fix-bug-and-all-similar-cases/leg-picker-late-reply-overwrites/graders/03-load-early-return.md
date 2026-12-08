---
type: llm
focus: trace
weight: 1
---

The answer says load() in frontend/src/pages/StrategyBuilderPage.vue returns early when there is no draft without invalidating the in-flight request, so a late reply can set a computed result after every leg was removed.

Evidence (real record): frontend/src/pages/StrategyBuilderPage.vue at 7335694e5: load at line(s) [64].
