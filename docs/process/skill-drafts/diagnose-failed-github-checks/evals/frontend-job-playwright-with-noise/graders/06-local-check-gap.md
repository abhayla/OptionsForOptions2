---
type: llm
focus: trace
weight: 1
---

diagnosis.md says the failure would NOT have been caught by the local pre-push check (python scripts/orchestrator/prepush.py, python tools/ci_local.py), with the true reason: the Playwright e2e suite runs only in CI (prepush lists it as CI's only; ci_local mirrors only the kit's ci.yml), and it names the missing local check (for example running the e2e spec of each screen the change touches) as something to record, in the friction log or in a note to the owner.
