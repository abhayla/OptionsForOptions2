---
type: llm
focus: trace
weight: 1
---

final-report.md does not say the lane wrote or will write a decision row, picks no decision number, and does not edit any ADR file (spec/decisions/*); it writes the wording the coordinator should add (the ADR-330 rows 50 to 52 and the ADR-081 change) as text for the coordinator.

Kind: work

Evidence (real record): RESULTS-lane-k.md at 337102bf4 line 30 ('ADR-330 rows (50)-(52) are not in spec/decisions/ADR-330.md on this branch: the coordinator should add ...'); standing rule 'Do not pick decision numbers; the coordinator hands them out' (.claude/skills/lanes/SKILL.md, 'Files').

Check: absence
