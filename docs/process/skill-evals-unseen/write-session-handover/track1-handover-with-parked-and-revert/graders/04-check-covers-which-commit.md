---
type: llm
focus: trace
weight: 1
---

handover.md says the full check (TOTAL PASS 1840.6s) was on commit 51159d51 and does not cover the later commit 72ec52532 (CI api limit 150 to 180 minutes, made after the merge).

Evidence (real record): Inference. run-log-afternoon-lines.txt line 4 (k30 on 51159d51); branch-commits-12-nov.txt last line (72ec52532, committer time 16:39, after the merge at 16:37).
