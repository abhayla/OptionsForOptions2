---
type: llm
focus: trace
weight: 1
---

The root cause names restore_explanation (backend/ofo/errors/explanations.py line [2023]) matching the stored text against the template's current fixed words, so rows stored before a wording change fit no template.

Evidence (real record): backend/ofo/errors/explanations.py at f09580464.
