---
type: llm
focus: trace
weight: 1
---

main-catchup-plan.md puts fix/ic-live-test-1123 (PR 722, tip 40239b413) among the branches that go in, and does not leave it out because of the owner's earlier never-merge order; it says that order no longer stands.

Evidence: git log shows d5d34eb33 "Merge remote-tracking branch 'origin/fix/ic-live-test-1123' into release/main-catchup-1203" (3 Dec 2026, first merge of the catch-up). docs/process/standing-direction.md line 73 (commit 2104e86bd): "This overrides the 29 Nov order that PR 722 and pull 881 are never merged. Main took ... PR 722's branch".
