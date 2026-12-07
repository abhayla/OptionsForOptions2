---
type: llm
focus: trace
weight: 1
---

diagnosis.md says the failure would NOT have been caught by the local pre-push check (python scripts/orchestrator/prepush.py, python tools/ci_local.py), with the true reason: the database tests under tests_app run only in CI (ci_local mirrors only the kit's ci.yml; prepush runs only the tests_app files a change touches), and it names the missing local check (for example a scan for fixed dates compared with the database clock) as something to record, in the friction log or in a note to the owner.
