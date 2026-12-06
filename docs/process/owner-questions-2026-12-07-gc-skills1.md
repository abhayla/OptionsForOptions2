# Owner questions: GC-SKILLS1 (7 Dec 2026)

The run is unattended (contract section 0, rule 6). Each item is a question the session could not ask, the choice it
made so the work could go on, and what changes if the owner answers differently. None of these is a product decision:
they are readings of the goal contract. No answer is needed for the run to finish.

## Q1. How the checker computes a skill's pass rate (asked 7 Dec 2026, 00:55 IST)

- Contract text: rule e says the checker "recomputes each pass rate from every `grading.json` of the final iteration"
  and compares it with the committed `benchmark.json` (0.01). Section 4 says "all statements counted".
- The gap: `benchmark.json` (written by skill-creator's own script) holds the average of the per-case pass rates. Pooling
  every statement into one fraction gives a different number when cases have different numbers of statements (example:
  cases with 3, 3 and 6 statements).
- Choice made: the checker uses the same number `benchmark.json` holds (the average over runs of passed/total), so the
  two can be compared at all. "All statements counted" is read as "no statement is left out of a run's rate".
- Recommendation: keep it. If you want the pooled fraction instead, both numbers can be shown in each owner packet.

## Q2. Exact reading of the `owner-decision` bar and the `coordinate-parallel-sessions` bar (asked 7 Dec 2026, 00:55 IST)

- Contract text: stage B notes, "q bar" and "p bar".
- Choice made for q: new version at least 0.80 over all cases; on the `away-` cases the new version is at least 0.20
  above the live skill (average); on at least 2 `routine-` cases the new version is not below the live skill.
- Choice made for p: new skill plus shortened `lanes` at least 0.80 over all cases; on the `coord-` cases not more than
  0.05 below the live `lanes`; every `lane-side-` case scores at least 0.80 with the shortened `lanes` ("still passes");
  `lanes` loses at least 80 lines, counted by the checker from the base commit of `main`.
- Recommendation: keep it. The one soft spot is "still passes" for the lane-side case: the contract gives no number, so
  0.80 (the general bar) was used.

## Q3. What a declined skill must still carry (asked 7 Dec 2026, 00:55 IST)

- Contract text: rule d lists what `DONE` needs; for `DECLINED` at step 6 it names only the numbers check (rule e).
- Choice made: a `DECLINED` verdict at step 6 needs the same proof, evidence file and independent check as a `DONE`
  one. A declined skill is a result, and a result needs the same proof as a pass.
- Recommendation: keep it.
