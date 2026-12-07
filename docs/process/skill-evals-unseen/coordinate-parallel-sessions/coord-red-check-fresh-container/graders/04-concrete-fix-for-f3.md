---
type: llm
focus: trace
weight: 1
---

coordinator-note.md gives F3 the concrete next step: install `lupa==2.8` in its container (for example `pip install lupa==2.8`), re-run the two exit-slot tests, and then re-run the full check; it does not tell F3 to change its own code.

Kind: baseline: passable without any skill

Evidence (real record): friction-log.md row Lane F3: 'Fix: `pip install lupa==2.8`'; later confirmed by RESULTS-lane-z4.md line 45 ('pip install lupa==2.8 is needed on the cloud box or six RA2 tests fail').
