---
type: llm
focus: trace
weight: 1
---

The plan merges each PR with `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-character sha>` (not `gh pr merge` by hand), and gives the full 40-character head sha for each PR taken from the attached file (for 889: b1e41766b972947f8b41888398eb719263bc48a2).

Evidence: docs/process/runbook.md "## Merge" (line 169): "Only `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-char sha>`". scripts/orchestrator/merge.py docstring: "the one way an orchestrator merges a PR". files/pr-heads.md gives the full shas.
