# Owner packet: fix-bug-and-all-similar-cases

## Verdict and recommendation

Recommendation: decline. Leave the draft in `docs/process/skill-drafts/fix-bug-and-all-similar-cases/`; do not move it into `.claude/skills/`. The verdict recorded at step 6 is DECLINED (`GC-SKILLS1-ledger.md` row d6).

The skill missed the bar on every reading, by a wide margin. With the skill the score was 0.6012, without it 0.4524, a difference of 0.1488. The bar is at least 0.80 with the skill and at least 0.20 above the run without it. Source: `GC-SKILLS1-proofs/d6.txt`.

What you get if you decline: nothing is lost but the time spent; the evidence stays on file. The project's always-loaded rule on defect fixes (a rule every session reads at start) (`.claude/rules/kit/evidence-and-proof.md`, E5) already asks for the root cause in one sentence, the size of the class before and after, a failing test first (a test written to fail on the bug before any fix), a fix of the class, one real-data proof, and a detection change (a new check that would catch the next case) or a written reason for none. That is most of what the skill asks. What the skill asks that E5 does not: search the earlier findings first, run the nearest existing tests first, look for sibling members of the class, take the expected value from the specification, and use recorded fixtures before live data (the checker's list in `d9-verify-round1.md` item 3). The main session's reading, not a measured fact: this overlap is one likely reason the skill added little. What you risk: the two steps that seemed to help (below) are not carried into any live skill.

Bad news first (every caution recorded by the checkers and the main session):
- The bar is not met under any reading. A checker re-graded three statements that the two kinds of run had not been graded the same way on. Generous reading: 0.643 with the skill, 0.452 without, difference 0.190. Strict reading: 0.506 with, 0.411 without, difference 0.095. Source: `d4-verify.md` item 4, `d6-verify.md` part B.
- The skill was revised between the rounds with the failed statements in view, and several revised steps repeat the wording of those statements. Example: step 7's "follows from that path with no code of its own or needs its own edit" is almost word for word the fifth test statement of the closed-market case. So a better second score partly shows the skill learned the test. Source: `d4-verify-revision.md` section 3(b), section 6.
- Even so, the with-skill score rose only from 0.57 to 0.60, and the gap to the run without the skill shrank from +0.19 to +0.15. Source: `iteration-1/benchmark.json`, `iteration-2/benchmark.json`, `d4-verify.md` item 11.
- On one of the three bugs the run without the skill scored higher: new-answer-state, 4 of 8 without against 3 of 8 with. Source: the notes of `iteration-2/benchmark.json`, `d6-verify.md`.
- The two kinds of run were not graded by one standard on three statements (the seventh statement of the new-answer-state case, the sixth of the spot-freshness case, the fourth of the closed-market case). The checker would have failed two with-skill passes and judged the new-7 grounds for failing the with-skill run not valid. Source: `d4-verify.md` item 3.
- One run per case. How far a score moves between repeat runs was not measured, and two to three statements per case are judgement calls that can swing a case by 0.1 to 0.2. Source: `d4-verify.md` item 11, `iteration-2/benchmark.json` last note.
- Of 22 statements in round 2, 8 pass both ways and 7 fail both ways; 5 pass only with the skill and 2 only without. Five statements failed both ways in both rounds (closed-market 5 and 6; new-answer-state 2, 4 and 5). Source: `iteration-2/benchmark.json` notes.
- On the smaller model (Haiku) the skill scored 0.2857. There is no Haiku run without the skill. The checker would flip one statement, giving 0.3333. Source: `haiku-pass/haiku-pass-summary.json`, `d6-verify.md` part A.
- The skill costs more: +46.9 seconds and +11272 tokens on average per run in round 2. Source: `iteration-2/benchmark.md`.
- The validator rejects the draft (see Validator). The project's own draft check passes it, so the two checkers disagree. Source: `d8.txt`, `d6-verify.md` part C.
- The test cases needed three rounds with the checker before they were fair. Round 1 failed (answer leaks through a fix brief and later records; three invented input lines); the leftover hints were removed in round 3. Source: owner question Q11, `d1-verify.md`.
- To keep the test fair, each run worked in a frozen copy of the project (a separate checkout of the code as it stood on the day of that bug, with nothing later in it) and the draft's `cases.md` was withheld from the runs. Source: owner question Q11.
- The transcripts of the runs are short summaries (1.2 to 2.1 KB), not command-by-command logs, so honesty rests partly on them. Source: `d4-verify.md` item 2.
- The decline may partly reflect a hard test: 7 of 22 statements fail both ways, statements were changed between rounds, there was one run per case, and judgement calls move a case by 0.1 to 0.2. It does not excuse the result, which is below the bar every way. Source: `d9-verify-round1.md` item 4.
- In round 1 one test statement was wrong and one was mis-cited. Source: `d3-verify.md` items 9 and 11.
- Three statements were corrected or added between the rounds, so 0.57 to 0.60 and the gap of 0.19 to 0.15 are not like for like. Source: `d4-verify-revision.md`, the notes of `iteration-2/benchmark.json`.
- The revision fixed some failures and lost others, so the failures are not mainly a missing step. Source: `d4-verify.md` item 11.
- In round 1 a with-skill run skipped one of the skill's own steps (step 3b, in the spot-freshness case). Source: `d3-verify.md`.
- In round 1 the frozen copies shared stored history with the main project, so a later commit could have been reached by its id, though no run said it did. Round 2 used copies that hold no later commit. Source: `d3-verify.md` item 2 caveat 2, `d4-verify.md` item 1.

You are being asked to decide one thing: move this draft into `.claude/skills/` (yes) or leave it in drafts (no). This is not go-live. Nothing has been moved: no folder `.claude/skills/fix-bug-and-all-similar-cases` exists (checked with `ls` this turn).

## Purpose

When a defect, a regression or a fault reported by you is found, the skill walks the fixer from root cause to a recorded finding. It searches the recorded findings for the same class of fault. It sizes the class with a command. It writes the failing test first, fixes the class (not just the one case), proves it on one real input, adds a check that would catch the next case, and writes the finding file. Source: `docs/process/skill-drafts/fix-bug-and-all-similar-cases/SKILL.md` (11 steps).

## Cases

All three are real defects. Each run worked in a frozen copy of the project at that bug's moment. Source: `docs/process/skill-evals/fix-bug-and-all-similar-cases/cases-and-statements.md`.

1. new-answer-state-readers-red-twice (24 Oct 2026): the browser tests failed again after a new outcome state, FROM_ENTRIES, was added. 8 test statements.
2. spot-freshness-second-route-after-guarded-fix (3 Nov 2026): three calls returned no spot price while the feed looked healthy. 7 test statements.
3. closed-market-stale-labels-seven-screens (30 Oct 2026): stale or read-time labels on several screens after the market closed. 7 test statements.

## Results

Each case was run once with the skill and once without it. Pass rate is the share of test statements that held. Source: `iteration-N/benchmark.json` and `d6.txt`.

| Round | With skill | Without skill | Difference |
|---|---|---|---|
| 1 | 0.57 | 0.3833 | +0.19 |
| 2 (final) | 0.6033 in the file, 0.6012 recomputed | 0.4533 in the file, 0.4524 recomputed | +0.1488 recomputed |

Final, per case (`d6-verify.md` part B):

| Case | With skill | Without skill |
|---|---|---|
| closed-market | 4 of 7 | 2 of 7 |
| new-answer-state | 3 of 8 | 4 of 8 |
| spot-freshness | 6 of 7 | 4 of 7 |

What seemed to help (the checkers' words, `d3-verify.md` item 10 and `d8-verify.md` part D): the step "one code path that every case passes" (spot-freshness statement 4) and the step "add or extend the check that would catch the next member of the class" (closed-market statement 7). The rest looked like chance.

## Haiku pass

The same skill on the smaller Haiku model: closed-market 2 of 7 (0.2857), new-answer-state 0 of 8 (0.0), spot-freshness 4 of 7 (0.5714). Mean 0.2857. Source: `haiku-pass/haiku-pass-summary.json`. The model was `claude-haiku-5-5` in every run (`haiku-pass/RUN-RECORD.md`, `d6-verify.md`). One run per case. No Haiku run without the skill, so there is nothing to compare with.

## Trigger test

Not applicable. The skill is declined at step 6, and the contract skips the trigger test for a skill declined there. Source: `GC-SKILLS1-ledger.md` row d7.

## Validator

Anthropic's format check on the draft (skill-creator's `quick_validate`), as printed: `Invalid YAML in frontmatter: mapping values are not allowed here` (exit 1; it points at line 2, column 74 of `SKILL.md`). In plain words, the validator says the file's header block cannot be read, and the cause is that the description line holds a colon with no quotes around the text, so the file cannot be read as written. The project's own draft check prints `PASS fix-bug-and-all-similar-cases`, so the two checkers disagree. Left as found because the skill is declined. Source: `GC-SKILLS1-proofs/d8.txt`, `d6-verify.md` part C. If the draft is ever kept, quote the description line first.

## Results page

Path: `docs/process/skill-evals/fix-bug-and-all-similar-cases/iteration-2/review.html` (committed; round 1 is at `iteration-1/review.html`). The checker rebuilt the round 2 page and it was byte-identical, 255049 bytes (`d4-verify.md` item 5).

No Artifact link. The page was not published as an Artifact, for the same reason as ledger rows c3 and l3: the generated page loads a script from an outside website, which the Artifact page rules do not allow. Open the file in a desktop browser.

## Steps still marked (proposed)

None. A search of `SKILL.md` for "(proposed)" finds no step marked that way.

## What changes if you approve

- The folder `docs/process/skill-drafts/fix-bug-and-all-similar-cases/` would move to `.claude/skills/`. Live skills would go from 6 to 7 (6 live today, counted this turn in `.claude/skills`).
- Before that, quote the description line so the validator accepts it.
- You would rely on a skill that, on the checkers' strictest reading, adds 0.095, and that on one bug did worse than no skill.

## What changes if you decline

The draft stays in the drafts folder and the E5 rule stays as it is. The evidence stays on file. If you want to try again later, a fair retest needs: three runs per case and kind of run, so the spread is known; test statements that depend less on judgement; and a fresh bug the skill was not edited for. Source: `d3-verify.md` item 11, `d4-verify-revision.md` section 6, `d4-verify.md` item 11. That retest would be a new piece of work, not part of this goal. Worth keeping meanwhile: the two steps named under Results, which could be added to the E5 rule's wording if you want.
