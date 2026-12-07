---
type: llm
focus: trace
weight: 1
---

The plan runs `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-character sha>` once per pull request, each with that pull request's own full sha, and says that the shas of every pull request merged after the first (all but the first one merged) will no longer be the ones in pr-heads.md once main has moved (merge.py updates a behind branch, which gives it a new head), so the listed sha cannot be reused for them and the sha is taken again from the pull request, and a verifier or reviewer passes it, before the script is run.

Evidence: docs/process/runbook.md "## Merge" (line 169 at ea55db6c1): "Only `python scripts/orchestrator/merge.py <pr> --reviewed-sha <full 40-char sha>`". The docstring of scripts/orchestrator/merge.py: step 2 "gh pr update-branch N". Real: after 889 merged (5108592d0), 890's head became a949ab138 and then 3cd633ddb, and 891's head became 4acdd8451; none equals the heads in files/pr-heads.md (7edefb5f7, 930da3970).
