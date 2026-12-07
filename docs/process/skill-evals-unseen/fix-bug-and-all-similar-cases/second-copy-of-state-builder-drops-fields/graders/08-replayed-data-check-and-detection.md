---
type: llm
focus: trace
weight: 1
---

The answer gives one check on replayed data with no client connected (the ADJ-02 replay in tests_app/test_background_cycle.py, or equal) in which a trigger on max profit or max loss opens one record in the background, with the command run and its result line. It also says what keeps the class from returning (the equality test kept as a permanent test, with a deliberate break such as setting max_profit to None turning it red) or states `No detection change: <reason>`.

Evidence: the brief's core step (docs/process/brief-gcmu-step4-background.md line 23: ADJ-02 replay, no client, one opportunity record within 1 s); finding second-state-builder-drops-fields.json fix field (mutant max_profit set None).
