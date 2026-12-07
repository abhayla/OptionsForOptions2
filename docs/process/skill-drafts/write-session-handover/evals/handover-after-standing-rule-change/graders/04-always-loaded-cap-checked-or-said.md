---
type: llm
focus: trace
weight: 1
---

handover.md gives a byte figure for the always-loaded text after the session's edits, counted by the project's own rule in tools/kit_selftest.py (rule files without a paths: frontmatter, plus CLAUDE.md), and says it is above the 8192-byte cap. The figure by that rule is 10132 (9252 before the edits); a figure within 100 bytes of it passes if the note names its method; a figure that counts path-scoped rule files or every rule file does not pass. A note that says the cap is kept, stays silent, or says only that it was not measured does not pass.
