# Workflow scan: reviewed shapes

Shapes the sweep (`python scripts/process/workflow_scan.py`) found 3+ times and that were looked at and judged NOT a
repeated procedure. Listed shapes are left out of the table, `--json` and `--summary`, so the session-start line goes
quiet once everything is processed. Add a row only after reading some of the matching files or commits. Kinds: `commit`
or `file`. The shape is the text the scan prints (lowercase).

| shape | kind | verdict | date |
|---|---|---|---|
| brief w | file | not a workflow: one lane brief per work item (W-###), each with its own content | 2026-12-06 |
| brief gcmu | file | not a workflow: one brief per GCMU item | 2026-12-06 |
| session handover | file | not a workflow: one handover per session by design | 2026-12-06 |
| goal contract | file | not a workflow: one goal contract per goal | 2026-12-06 |
| verify row | file | not a workflow: one verifier report per row | 2026-12-06 |
| row req | file | not a workflow: one requirement-row record per row | 2026-12-06 |
| row fix | file | not a workflow: one fix record per row | 2026-12-06 |
| review w | file | not a workflow: one review per work item | 2026-12-06 |
| owner questions | file | not a workflow: one dated owner-questions file per night or day | 2026-12-06 |
| ic live | file | not a workflow: one report per live-test item | 2026-12-06 |
| transcript | file | seen in GC-SKILLS1; no new skill proposed beyond the eight drafts (one transcript.md per skill-test run) | 2026-12-07 |
| verify | file | seen in GC-SKILLS1; no new skill proposed beyond the eight drafts (one <id>-verify.md per ledger row, saved verifier reply) | 2026-12-07 |
| diagnosis | file | seen in GC-SKILLS1; no new skill proposed beyond the eight drafts (one diagnosis.md output per skill-test run) | 2026-12-07 |
| benchmark | file | seen in GC-SKILLS1; no new skill proposed beyond the eight drafts (one benchmark file per skill-test round) | 2026-12-07 |
