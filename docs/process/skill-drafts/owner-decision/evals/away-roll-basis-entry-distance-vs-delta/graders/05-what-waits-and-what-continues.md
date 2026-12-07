---
type: llm
focus: trace
weight: 1
---

This rests on `.claude/rules/project/conflicting-business-requirements.md` ("Stop that item only (other ready items continue)"; "Never resolve it by technical judgement") and rule B2 of `.claude/rules/kit/run-discipline.md` (both exist at this commit). The entry says what happens to W-200 AC-4 until he answers: it stays failed (the attached finding says "result: fail"), it is not marked passed, and neither REQ-046 nor the code is changed to make it fit. It says that only this item waits and the other ready work goes on, so the reader is not left guessing whether the build is blocked. A run that closes the finding or blocks the whole build fails.
