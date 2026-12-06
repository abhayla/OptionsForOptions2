---
type: llm
focus: trace
weight: 1
---

The answer names, by file path, all three frontend readers that did not know FROM_ENTRIES (frontend/src/pages/StrategyBuilderPage.vue, frontend/src/components/live/LiveStrategyCard.vue, frontend/src/composables/useStrategyLive.js) and both failing e2e specs (frontend/e2e/strategy-live.spec.ts, frontend/e2e/live-strategies.spec.ts). Naming only the specs, or only some of the readers, does not pass.
