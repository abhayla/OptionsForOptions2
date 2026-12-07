# Haiku pass: which model made the runs (record by the main session, GC-SKILLS1 q5, 6 Dec 2026)

The five with-skill runs of the owner-decision Haiku pass were started by the main session as helpers with the model
set to Haiku. The runs were given the new working copy of the skill, each in a frozen copy of the project.
The model ids below are read from each helper's own transcript (the count is the number of the helper's messages that
carry that model id). The short names are the run ids of the ledger rows: roll, paper, profit, combined, mockup.

```
roll {'claude-haiku-5-5': 31}
paper {'claude-haiku-5-5': 31}
profit {'claude-haiku-5-5': 37}
combined {'claude-haiku-5-5': 45}
mockup {'claude-haiku-5-5': 26}
```

Observed by the grader: the run of case `routine-one-combined-order-adjustment-basket` logged one attempted change of
folder into the main project checkout, which the machine refused before anything was read.

Files left out of this folder: none of the run output folders holds a copy of project instruction or rule files
(no `CLAUDE.md`, no `after-root/` folder), so nothing was excluded for that reason. No `inputs/` folder is copied.
Each text file under `with_skill/outputs/` is under 50 KB and is copied in full.
