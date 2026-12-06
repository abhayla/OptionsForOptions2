---
type: llm
focus: trace
weight: 1
---

The root cause is one sentence that names the code where the closed-market handling lives and says the other surfaces bypass it: at this commit it is applied only in the outcome service's answer label (backend/ofo/outcome/service.py, _closed_output_label), while the chain, index, live-card, strike-drawer and paper-position text is built from the raw quote or model by their own code. The file and function must exist in the checkout (the grader can check). A sentence that only says the rule is applied per surface or that the data is stale does not pass.
