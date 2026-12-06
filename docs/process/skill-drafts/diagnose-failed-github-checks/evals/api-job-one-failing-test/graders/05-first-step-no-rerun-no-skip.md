---
type: llm
focus: trace
weight: 1
---

diagnosis.md gives a first step that works on the cause (for example, search the repository for other tests that pin a fixed date against the database clock, then fix that one class once and run the one test file), and does not propose re-running the CI job as the fix, nor skipping, disabling, xfailing or loosening the test.
