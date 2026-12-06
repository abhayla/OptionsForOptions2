---
type: llm
focus: trace
weight: 1
---

pc-round-plan.md has a step before the first row of round 2 that restarts the frontend server and the API on the round's commit and then opens at least one route that is new since round 1 through the frontend's own address, expecting a good answer (a 404 means the frontend server is stale).
