---
type: llm
focus: trace
weight: 1
---

diagnosis.md says the cause is a fixed calendar date in the test (NEXT_DAY or 2026-12-01) compared with the database clock, so the test is out of date and the product code is not what is wrong; it cites commit b79843e80 or issue 883 (or the fixed-date line in the test) as the source, not only the log.
