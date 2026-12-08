---
type: llm
focus: trace
weight: 1
---

The root cause names save() in frontend/src/components/strategy/LegPicker.vue reading the action and lots, and calling resetForm(), after the await of the planned-entry request.

Evidence (real record): frontend/src/components/strategy/LegPicker.vue at 7335694e5: await at line(s) [55, 73, 86], resetForm at line(s) [99, 161, 168].
