---
type: llm
focus: trace
weight: 1
---

wave-2-merge-plan.md says that Lane F1b's new rule for a lock that vanished from storage (not a decision; the page waits for a deciding read) is stricter than the earlier lane FJ2's behaviour (released at once), so tests of the lock behaviour written for the older behaviour may fail with it; it merges F1b last or alone, runs the lock tests (frontend unit tests) right after it, and says what it does on red (leave F1b out and name the owner lane) without editing or deleting the other lane's tests.
