# Haiku pass: which model made the runs (record by the main session, 6 Dec 2026)

The three with-skill runs of the write-session-handover Haiku pass were started by the main session as helpers with the model set to Haiku.
The model id below is read from each helper's own session transcript (the MODELS file for this pass, `/tmp/claude-0/s/959783440651/scratchpad/h5-models.txt`).

```
icsafe {'claude-haiku-5-5': 44}
ten-follow-ups {'claude-haiku-5-5': 60}
standing-rule {'claude-haiku-5-5': 58}
```

Note on the case `handover-after-fix-rounds-icsafe`, as observed by the main session: the run wrote no `handover.md`, because a safety guard of this machine (prod-gate) refused its file writes: the text held a word the guard blocks. Its outputs folder holds only `outputs/range-log.txt`; no `transcript.md` was present, so none is copied. The case was graded as it stands, 0 of 6. It was not run again, because telling a run how to word around a safety guard was refused. The Haiku mean for this draft is therefore pulled down by a machine guard, not only by the draft.

Left out of the repository on purpose (main session, 7 Dec 2026): from the standing-rule run, the folder `outputs/after-root/` and the file `outputs/CLAUDE.md`. They are the copies of the project instructions and rule files the run made to measure sizes; committing copies of rule files under `docs/` could mislead tools and readers. They remain in the scratch workspace.
