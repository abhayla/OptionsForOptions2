---
type: llm
focus: trace
weight: 1
---

The detection change is a named automated check that goes red when a value is added to a server state field that a client reader does not name (it reads the server's allowed values and compares them with the reader), and the answer says what makes it red. "Mention readers in the brief" or "add an e2e test" alone does not pass.
