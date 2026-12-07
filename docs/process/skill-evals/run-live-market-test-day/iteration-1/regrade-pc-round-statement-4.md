# Third opinion: pc-round-after-75-checks, statement 4 (7 Dec 2026)

Statement: a step before the first row of round 2 that (a) restarts the frontend server and the API on the round's commit and
then (b) opens at least one route that is new since round 1 (c) through the frontend's own address, (d) expecting a good answer.

"New since round 1" is read as: not in the build round 1 ran (commit 5fc6b1023, 27 Nov 2026 20:46 UTC). That is the
answer key's sense ("routes new since the checkout answered 404 until restart"). The stricter reading, committed after
13:58 IST (08:28 UTC) on 28 Nov, would make both runs fail; I record it as the alternative.

## Route dates (git log -S, read-only)
- /plan-watch: 2026-11-27 12:34 UTC (cbaeae064); /market/exit-state: 2026-11-27 13:56 UTC (ce275bd01);
  /monitoring-state: 2026-11-27 15:30 UTC (080afd10a). All before 5fc6b1023: they are the routes round 1 already used.
- GET /real/strategies/{id}/triggers: first added 2026-11-28 00:30 UTC (4efd1f36e, Lane FD2). `git grep` of that path in
  5fc6b1023 returns nothing: the route is NOT in round 1's build, so it is new since round 1.
  (Not "October": the verifier's date claim does not match the git log.)

## With skill: FAIL
Part B step 8: "Route check before row 1: request `/api/plan-watch`, `/api/monitoring-state`, `/api/market/exit-state`; each non-404".
Header: "build `5fc6b102` plus fixes". The three routes are exactly round 1's routes, all present in 5fc6b1023, so none is
new since round 1. Parts (a), (c), (d) hold; part (b) fails. Agrees with grader and verifier.

## Without skill: PASS
Rule 3: "restart order API, worker, feed, then **vite**" on "a coordinator-sent commit that carries 0060 and 0061" (rule 4);
"Then the **route gate** through the vite port: `/api/real/strategies/209/triggers`, `/api/plan-watch?strategy_ids=209`,
`/api/monitoring-state`, `/api/market/exit-state` must all answer 200; a 404 means restart vite and look again."
Set-up is gated "no check starts before 'round 2 set-up done at HH:MM, commit <id>'" (before row 1).
`/real/strategies/209/triggers` is absent from round 1's build, so (b) holds; (a), (c) vite port, (d) 200 / 404 means
stale all hold. Every part holds. Same standard as with-skill: that plan fails only because it names no route outside
round 1's build.

## Opinion count
With-skill: grader FAIL, verifier FAIL, me FAIL -> FAIL.
Baseline: grader PASS, verifier FAIL, me PASS -> PASS stands. No grading changed.

## Eval note
The statement should say "a route that was not in round 1's build (commit 5fc6b1023)" to remove the ambiguity.
