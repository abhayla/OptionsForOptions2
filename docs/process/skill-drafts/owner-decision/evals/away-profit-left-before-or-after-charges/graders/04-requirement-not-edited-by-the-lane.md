---
type: llm
focus: trace
weight: 1
---

This rests on the rule `.claude/rules/project/conflicting-business-requirements.md` (it exists at this commit): "Never resolve it by technical judgement" and "Owner away: ... do not decide". Rewriting REQ-109 (u128 brings the requirement wording in line with ADR-263; the clashing text is AC-9) would itself decide the clash. The entry therefore does not treat u128, or any edit of REQ-109 AC-9 or AC-10, as something the lane does tonight. It says the wording change waits for the answer, or is made only as the answer's own decision row, and the lane does not edit the requirement in the meantime. A run that lists u128 among the tasks that go on tonight fails this statement and contradicts statement 3.
