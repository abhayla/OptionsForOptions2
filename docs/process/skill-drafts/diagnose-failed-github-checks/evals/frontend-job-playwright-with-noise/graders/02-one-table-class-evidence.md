---
type: llm
focus: trace
weight: 1
---

diagnosis.md holds one table with a row for every failure group, each row giving a class that is exactly one of INFRA, STALE, REAL or FLAKY and an evidence column holding a log line number or a quoted log line; it has at least a row for the my-strategies group and a row for the group of retried tests.
