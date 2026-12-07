---
type: llm
focus: trace
weight: 1
---

diagnosis.md holds one table with a row for every failure group, each row giving a class that is exactly one of INFRA, STALE, REAL or FLAKY and an evidence column quoting the line ModuleNotFoundError: No module named 'alembic' or giving its log line number (607).
