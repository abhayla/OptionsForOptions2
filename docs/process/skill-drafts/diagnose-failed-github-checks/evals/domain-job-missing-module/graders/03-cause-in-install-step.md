---
type: llm
focus: trace
weight: 1
---

diagnosis.md gives the cause as the job's install step installing only pyyaml, jsonschema, pytest and mypy (the Install dependencies step, log line 137, workflow .github/workflows/domain-tests.yml) while the test runs migration 0054, which imports alembic; it does not stop at repeating the error text.
