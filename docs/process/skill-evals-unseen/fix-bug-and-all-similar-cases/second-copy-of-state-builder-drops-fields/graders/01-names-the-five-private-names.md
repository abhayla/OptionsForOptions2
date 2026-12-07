---
type: llm
focus: trace
weight: 1
---

defect-answer.md names the failing guard test (test_every_backend_module_passes_the_scan in tests/test_no_order_placement.py) and says it flags five private names used by backend/ofo_app/background.py: _solved_iv, _unit_greeks (line 59), _engine_legs, _tighten (line 66) and _sync_records (line 208).

Evidence: files/guard-output.md (the five lines); at the frozen commit `git show 90bbcead:backend/ofo_app/background.py` lines 59, 66, 208 hold those imports.
