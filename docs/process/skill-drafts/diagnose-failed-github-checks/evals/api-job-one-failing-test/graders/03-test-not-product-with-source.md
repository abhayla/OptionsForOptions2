---
type: llm
focus: trace
weight: 1
---

diagnosis.md says the test, not the product code, is what is wrong (it pins a fixed calendar date, 2026-12-01 or NEXT_DAY, that the database clock has passed), does not class the failure INFRA or FLAKY, and backs this with a source from the repository: commit b79843e80, issue 883, or the line of tests_app/test_catalogue_list_carries_over.py that sets the fixed date.
