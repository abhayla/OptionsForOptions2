---
type: llm
focus: trace
weight: 1
---

diagnosis.md says whether the local pre-push check would have caught this failure, gives the reason (the local environment already has the package installed, CI installs four packages), and names the missing local check, for example a domain run in a clean environment with only the CI install line, as something to record in the friction log.
