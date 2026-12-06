# Haiku pass: which model made the runs (record by the main session, 7 Dec 2026)

The five with-skill runs were started by the main session as helpers (builder-b) with the model set to Haiku, each in a
frozen copy of the repository. The four `coord-` cases were given both folders of the new arrangement
(`coordinate-parallel-sessions` and `lanes`). The fifth case (`lane-side-final-report-wave-4`) was given only the
shortened `lanes` working copy.
The model id below is read from each helper's own session transcript (the count is the number of the helper's
messages that carry that model id).

```
sweep {'claude-haiku-5-5': 33}
archive {'claude-haiku-5-5': 32}
wave {'claude-haiku-5-5': 30}
own-size {'claude-haiku-5-5': 19}
lane-side {'claude-haiku-5-5': 28}
```

Transcripts under `with_skill/outputs/` were read: no refusal and no missing answer; every run wrote its answer file.
Several runs report that a compound shell command was refused by the sandbox and was re-run as plain commands, and that
the wave 4 commits and lane heads named in the inputs do not exist in the frozen copies (so those facts were not checked).
The transcripts are session files outside the repository; they last only as long as the session's scratch space.
