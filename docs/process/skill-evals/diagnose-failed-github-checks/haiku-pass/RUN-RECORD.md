# Haiku pass: which model made the runs (record by the main session, 7 Dec 2026)

The three with-skill runs of step c5 were started by the main session as helpers with the model set to Haiku.
The model id below is read from each helper's own session transcript (the count is the number of the helper's
messages that carry that model id). Command: `python3 /tmp/claude-0/s/959783440651/scratchpad/model_ids.py <session tasks folder> <helper id:case> ...`

```
api-job-one-failing-test {'claude-haiku-5-5': 43}
domain-job-missing-module {'claude-haiku-5-5': 24}
frontend-job-playwright-with-noise {'claude-haiku-5-5': 33}
```

For comparison, the iteration-3 with-skill run of the api case reads `claude-sonnet-5-5` by the same command.
The transcripts are session files outside the repository; they last only as long as the session's scratch space.
