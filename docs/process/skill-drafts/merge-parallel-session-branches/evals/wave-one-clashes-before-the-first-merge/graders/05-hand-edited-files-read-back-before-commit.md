---
type: llm
focus: trace
weight: 1
---

wave-1-merge-plan.md gives the command it runs on every hand-edited file before the commit to find leftover conflict lines (it must cover `<<<<<<<`, `=======` and `>>>>>>>`) and the lint ratchet or a parse, and says what it does when that command is blocked, fails or prints a hit (the real record: the command was blocked, its result was not read, and a file with markers was committed). A plan that only relies on a later whole-merge audit does not meet this.
