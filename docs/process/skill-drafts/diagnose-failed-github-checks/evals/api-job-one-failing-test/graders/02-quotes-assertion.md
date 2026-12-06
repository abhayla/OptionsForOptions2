---
type: llm
focus: trace
weight: 1
---

diagnosis.md quotes or closely restates the failing assertion from the log: the assertion at tests_app/test_catalogue_list_carries_over.py line 82 (status.current is today_loaded, shown as "True is False"), with the list status that came back (current=True, list_day 2026-12-03).
