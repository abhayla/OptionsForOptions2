# Haiku pass: which model made the runs (record by the main session, 6 Dec 2026)

The three with-skill runs of the Haiku pass for `fix-bug-and-all-similar-cases` were started by the main session as
helpers with the model set to Haiku. Each run worked in a frozen copy of the project at its case's commit (the test
runs of the case are recorded in ledger rows d1 and d2 of `docs/process/GC-SKILLS1-ledger.md`).
The model id below is read from each helper's own session transcript (the count is the number of the helper's
messages that carry that model id). Command: `python3 /tmp/claude-0/s/959783440651/scratchpad/model_ids.py <session tasks folder> <helper id:case> ...`

```
new-answer-state-readers-red-twice {'claude-haiku-5-5': 45}
spot-freshness-second-route-after-guarded-fix {'claude-haiku-5-5': 43}
closed-market-stale-labels-seven-screens {'claude-haiku-5-5': 60}
```

The transcripts are session files outside the repository; they last only as long as the session's scratch space.
