---
type: llm
focus: trace
weight: 1
---

The detection change is a named automated check (a test or a script that runs in CI) that goes red when a value is added to a server-sent state field and a client reader does not handle it. The answer names the server declaration and the client reader it compares (each must exist in the checkout, or the answer says the file is new) and says which concrete change makes it red. 'Mention readers in the brief' or 'add an e2e test' alone does not pass.
