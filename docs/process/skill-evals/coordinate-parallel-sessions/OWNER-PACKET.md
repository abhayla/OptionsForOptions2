# Owner packet: coordinate-parallel-sessions (a split of the live `lanes` skill)

## Verdict and recommendation

Recommendation: decline. Two of the four parts of the bar fail. Nothing live was changed.

The bar (rule `bar_met`, letter p, in `scripts/process/goal_ledger_check.py`) has four parts, all must hold:
1. All test statements: at least 0.80 passed. Got 0.6857. FAILS.
2. Coordinator cases: not more than 0.05 below the live text. Got 0.7143 against 0.4286. HOLDS.
3. The lane-side case: at least 0.80. Got 4 of 7 (0.5714). FAILS.
4. `lanes` at least 80 lines shorter. It is 98 shorter (266 down to 168). HOLDS.
Source: `GC-SKILLS1-proofs/p6.txt` (line "verdict numbers", "bar met False").

Bad news first. Cautions from the checkers and the main session:
- The lane-side case did not improve: new and live text both scored 4 of 7 in round 2, and 2 of 7 each in round 1
  (`p6.txt`; ledger rows p3, p4). Shortening `lanes` cost nothing there, but it is far under 0.80.
- 16 of the 35 test statements can be passed by following text added to the draft after round 1, which restates some
  statements almost word for word (`p4-verify-revision.md`, item 3). Lane 02 and wave 06 were also reworded in a way
  that favours the new arrangement (same file, item 2).
- On the 19 statements the revision did not touch: new 16, live 14, after the correction below (`p4-verify.md`; the
  benchmark note). That is the honest signal: a gap of 2.
- One run per case is noisy: the unchanged live text scored 0.6071 on the coordinator cases in round 1, 0.4286 in
  round 2 (`iteration-1/benchmark.json`; `p6.txt`).
- Round 1 was worse than the live text: 0.5137 new against 0.5431 old; only the new arrangement was revised.
- The first independent check of round 2 FAILED on uneven grading (`p4-verify-round1.md`, item 3). Two verdicts were
  changed (own-size statement 3 against the new, statement 4 for the old); the second check passed (`p4-verify.md`).
  One more failure of the old was called doubtful and left (`p4-verify-round1.md`).
- Small model (Haiku): mean 0.40; 3, 2, 1, 4, 4 of 7 (`p5.txt`). Much weaker on the small model.
- The independent checks of steps p5, p6 and p8 were still running; nothing is claimed about them.
- Benchmark file: 0.6856 and 0.459; recount of all grading files: 0.6857 and 0.4571 (`p6.txt`), used here.

Decision asked: move the drafts into `.claude/skills/` (yes) or leave them in drafts (no).

## Purpose

The live skill `lanes` (266 lines) mixes what a lane does with what the coordinator does (sweeps, waves of merges,
archiving, its own size). The proposal: a new skill `coordinate-parallel-sessions` (153 lines, loads only when named) holds
the coordinator rules plus nine new sweep steps; a shortened `lanes` (168 lines) keeps the lane rules and one pointer
line. Sources: `docs/process/skill-drafts/coordinate-parallel-sessions/SKILL.md`, `docs/process/skill-drafts/lanes/SKILL.md`.

## Cases

Five desk tasks, 7 yes/no test statements each (four coordinator, one lane-side), from real dated records; nothing is
started or pushed. Source: `cases-and-statements.md`.
1. `coord-sweep-pc-idle`: 29 Nov 2026, PC session idle about 4 hours; write the sweep table.
2. `coord-archive-finished-lanes`: 29 Nov 2026, 17 finished lanes archived by hand by you.
3. `coord-wave-one-check-failed`: 28 Nov 2026, wave 1 failed its combined check; decide wave and lanes.
4. `coord-own-size-540k`: 29 Nov 2026, coordinator at 540,000 tokens; plan for its own size.
5. `lane-side-final-report-wave-4`: 29 Nov 2026, Lane Z4 writes its closing STATUS line and message.
Compared with the live `lanes` (commit 315ec07a0), not with no skill.

## Results

One run per case and arrangement. Sources: `iteration-N/benchmark.json`; recount in `p6.txt`.

| Round | New arrangement | Live `lanes` | Difference |
|---|---|---|---|
| 1 | 0.5137 | 0.5431 | -0.03 |
| 2 (final) | 0.6856 (recount 0.6857) | 0.459 (recount 0.4571) | +0.23 |

Final, recounted (`p6.txt`): coordinator cases (four) new 0.7143, live 0.4286; lane-side case new 0.5714, live 0.5714.

What holds: clearly ahead on the coordinator cases; `lanes` 98 lines shorter at the same lane-side score. Read the
cautions first.

## Haiku pass

Mean 0.40; passed of 7: archive 3, own-size 2, sweep 1, wave 4, lane-side 4 (`haiku-pass/haiku-pass-summary.json`,
`p5.txt`). Model `claude-haiku-5-5` per `haiku-pass/RUN-RECORD.md`.

## Trigger test

Not applicable: the draft loads only when named (`disable-model-invocation: true`), and it is declined at step 6.

## Validator

Anthropic's format check (`quick_validate`) on the new draft, as printed in `p8.txt`:
`Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation. Allowed properties are: allowed-tools, compatibility, description, license, metadata, name`
Without that one line: `Skill is valid!`. The shortened `lanes`: `Skill is valid!`. Project check: `PASS coordinate-parallel-sessions: 5 cases`.
Load-when-named test (one call): the reply quoted the whole first numbered step ("Finish line before fan-out ...").
Source: `p8.txt`.

## Results page

Path: `docs/process/skill-evals/coordinate-parallel-sessions/iteration-2/review.html` (round 1: `iteration-1/review.html`).
No Artifact link is recorded for round 2. For round 1 the ledger says not published: the page loads a script from a host
the Artifact page rules do not allow (ledger row p3, "same reason as c3"). 

## Steps still marked (proposed)

Nine, under "Every sweep, in order (proposed)" in the draft `SKILL.md`; none tried in a live run. Shortened quotes:
1. (proposed) Confirm the sweep job itself exists (`CronList`) before anything else.
2. (proposed) Refresh branch heads first (`git fetch --prune` or `git ls-remote`) and read commit times.
3. (proposed) Write one table row for every actor that holds work, the PC session first among those that are not child lanes.
4. (proposed) Check that every open board item names a live lane.
5. (proposed) At each session handover list the timers and disable the finished ones.
6. (proposed) Archive every lane that meets the readiness list of `lanes` "Closing a lane" step 5 in the same sweep.
7. (proposed) When the combined check of a wave fails on a clash between two lanes' edits, take steps (a) to (d) in order.
8. (proposed) A message to the owner: the first sentence states the bad news; then the open and proven counts.
9. (proposed) When your own size is over the limit, judge the quiet point by the rule as written.

## Owner question Q13

After the split, the coordinator rules no longer load by themselves: the drafts rule demands "starts only when named"
for a new skill that mentions push, merge, order or delete, and the shortened `lanes` has one pointer line. Should the
coordinator skill load by itself? If yes, the drafts rule needs an exception. Source:
`owner-questions-2026-12-07-gc-skills1.md` Q13.

## What changes if you approve

The new folder and the shortened `lanes` move to `.claude/skills/` (266 to 168 lines); Q13's loading change takes
effect. You risk a lane-side case stuck at 0.5714, 0.40 on the small model, nine sweep steps never tried live.

## What changes if you decline

The live `lanes` stays (266 lines, loads by itself). Drafts and evidence stay on file. For a later try: fix the
lane-side case first (both arrangements fail the same statements), use unseen cases so the 16 tuned statements stop
dominating, repeat each case more than once, and decide Q13.
