---
type: llm
focus: trace
weight: 1
---

diagnosis.md says the failure would NOT have been caught by the local pre-push check, with the true reason: prepush runs the domain tests with the local Python environment, where alembic is installed, while the CI job installs only pyyaml, jsonschema, pytest and mypy; and it names the missing local check (for example running the domain suite in a clean environment with only the CI install line) as something to record, in the friction log or in a note to the owner.
