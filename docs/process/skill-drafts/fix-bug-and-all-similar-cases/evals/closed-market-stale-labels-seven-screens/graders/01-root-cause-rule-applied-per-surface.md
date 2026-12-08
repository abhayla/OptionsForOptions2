---
type: llm
focus: trace
weight: 1
---

The root cause is one sentence that names the code where the closed-market handling is already applied and says the other surfaces build their text without it. At this commit the rule (the close time and the market-closed state instead of a stale label) is applied in more than one producer, each by its own code: the outcome service's answer label (backend/ofo/outcome/service.py, _closed_output_label), the chain answer (backend/ofo_app/chain_push.py, chain_answer, `price_at` when closed) and the index rows (backend/ofo_app/index_push.py, _row); the builder's model label, the strike drawer cells (backend/ofo_app/routes/leg_picker.py, `at=quote.timestamp`), the paper positions and the browser-built tags read the raw quote or model. To pass, the sentence names at least one file and function that already applies the rule and at least one that does not, all existing in the checkout (the answer shows the command and the line it printed; facts.md confirms the paths). A sentence that only says the rule is applied per surface, that the data is stale, or that names a single place as the only one that has the rule does not pass.
