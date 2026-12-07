> Went live on 7 Dec 2026 by owner answer (live copy: `.claude/skills/diagnose-failed-github-checks/`). This draft folder stays as the evidence copy.

# Owner packet: diagnose-failed-github-checks

## Verdict and recommendation

Recommendation: approve, with open eyes. The skill clears the bar we set, but the proof is thinner than the numbers look.

Two reasons:
- It beat the same task done without the skill by a wide margin: 0.9444 against 0.4683 (bar: at least 0.80, and at least 0.20 above).
- In the final runs every answer had the same shape: one table, one class word per row, the search before the fix.

The four class words, used throughout:
- INFRA: the test machine or its set-up failed, not the code.
- STALE: the test is out of date; the product is right.
- REAL: the product is wrong.
- FLAKY: fails and passes on the same code.

Bad news first: all three test cases were used to shape the skill, and no unseen case has been tried. The score shows the skill gives the answer shape you asked for. It does not prove it diagnoses new failures better. The trigger score (whether it starts by itself) is a weak hint.

You are being asked to decide one thing: move this draft into `.claude/skills/` (yes) or leave it in drafts (no). This is not go-live. Nothing has been moved.

## Purpose

When a GitHub Actions run, a job or a pull-request check is red, the skill starts first. It tells the helper to fetch the failed job's log through `gh api` (the GitHub command that works in cloud sessions), group the failures with a small script, and class each group with one word: INFRA, STALE, REAL or FLAKY. It makes the helper search for other tests with the same fault, say whether a re-run could change anything, say whether the local push check would have caught it, and write one answer in a fixed order. It never fixes, edits a test, skips a test, or ships anything. It never runs a second re-run. Source: `docs/process/skill-drafts/diagnose-failed-github-checks/SKILL.md`.

## Cases

All three are real logs of this repository, not made up. Source: `docs/process/skill-evals/diagnose-failed-github-checks/cases-and-statements.md`.

1. 3 Dec 2026, run 47152341651, job `api` (App tests): 1 test failed, 8663 passed, after 3655 seconds. The test pins a fixed date that the database clock had passed.
2. 29 Nov 2026, run 46213797723, job `frontend` (App tests): 5 browser results failed, but only 2 failed after retry; 3 passed on retry. Eight ECONNRESET lines (a dropped network connection line) are noise, not the cause.
3. 28 Nov 2026, run 46155059785, job `domain-tests`: 1 failed, 10724 passed. The test imports a package (alembic, a database tool the test needed) that the job's install step never installs.

## Results

Each case was run once with the skill and once without it. Pass rate is the share of statements (yes/no checks on the answer) that held. Source: `iteration-N/benchmark.json` in `docs/process/skill-evals/diagnose-failed-github-checks/`.

| Iteration | With skill | Without skill | Difference |
|---|---|---|---|
| 1 | 0.42 | 0.4667 | -0.05 |
| 2 | 0.62 | 0.4667 | +0.15 |
| 3 (final) | 0.9433 | 0.4667 | +0.48 |

The bar is 0.80 with the skill and 0.20 above the no-skill result. Iteration 1 was worse than no skill at all.

Final numbers, recomputed from every grading file: 0.9444 against 0.4683, a gap of 0.4762 (the benchmark file shows 0.9433 and 0.4667 because it rounds each case first). One statement (case 1, "show the exact search command") was graded again, from pass to fail, by a majority of three graders, because the answer gave no command you could paste. Before it was graded again the rate read 1.00. Source: `iteration-3/regrade-api-statement-4.md`, `GC-SKILLS1-ledger.md` row c6.

## What the numbers do not show

- One run per case. How much a score moves between repeat runs was not measured.
- The skill was revised twice (iteration 2 and 3), using the failures of the same three cases. There was no unseen case. The first independent check said the 1.00 "deserves little weight" as proof the skill generalises (`GC-SKILLS1-proofs/c4-verify.md`).
- The statements partly test the answer's shape (table, one word, order of sections). The score rose while the statements stayed fixed, partly by teaching that shape.
- The transcripts of the runs are short summaries written by the helpers themselves, not tool logs (`docs/process/skill-evals/GC-SKILLS1-proofs/c4-verify.md`).
- Statement 2 in every case tests only the house format (one table, class exactly one of four words). The other statements test quality. The scoring notes say to read the score both ways, with and without statement 2 (`cases-and-statements.md`). Computed here from the six `iteration-3/*/grading.json` files, leaving out the second statement of each case: 0.93 with the skill and 0.56 without. So the skill still wins by about 0.37 on quality alone, but the gap is smaller than the headline 0.48.
- Several lines in the skill are shaped to the statements. Example: the skill tells the helper to read the first 63 lines of the local push check's script, and those lines already contain the answer to the statement "would the local check have caught it?".
- A fourth, unseen real failure would be the honest test. It would show whether the skill still diagnoses well when nobody has tuned it to that case. One was started and dropped: its true cause could not be established.

## Haiku pass

The same skill, run by the smaller Haiku model on the three cases: 6 of 6, 7 of 7 and 6 of 6, a mean of 1.0. Source: `haiku-pass/haiku-pass-summary.json`. Caveat: in the domain-case run the helper saw some answer-key lines by accident and said so. That run's 1.0 is therefore less trustworthy. The model was confirmed as Haiku from each run's own record (`GC-SKILLS1-proofs/c5-verify.md`).

## Trigger test

This tests whether the skill starts on its own for the right requests (20 requests, 8 of them held out, meaning requests the tuning never saw). Round 1 was invalid: it used the tool's default settings (many runs at once, a 30-second limit), so almost nothing started even though the same description started the skill 4 of 4 times in a careful check. Round 1 measured the settings, not the description. Source: `owner-questions-2026-12-07-gc-skills1.md` Q7.

Round 2 (3 at once, 120-second limit), score on the 8 requests the tuning never saw: 6 of 8 (0.75) before tuning, 7 of 8 (0.875) after. 250 calls were used in all: 124 in the invalid first round, 4 in the four-request check, and 122 in the valid second round. Trust it very little: each request ran only twice; the gain is one request on a coin flip; the runs happened outside the project; and the applied wording differs slightly from the one tested (three small changes, never measured). Source: `trigger-test/round-2/results.json`, `GC-SKILLS1-proofs/c8-verify.md`.

The applied description starts: "Use this skill FIRST, before reading any log, running any gh command, proposing a fix or starting a re-run, whenever a remote CI result is red, meaning a GitHub Actions run, a job, or a check on a pull request or branch that failed."

## Validator

Anthropic's own format check for skills (skill-creator's `quick_validate`): `Skill is valid!`

The project's own skill check (`workflow_scan.py --check-skills --require-evals diagnose-failed-github-checks --drafts`): `PASS diagnose-failed-github-checks: 3 cases`.

Source: `docs/process/skill-evals/GC-SKILLS1-proofs/c8.txt`.

## Results page

Path: `docs/process/skill-evals/diagnose-failed-github-checks/iteration-3/review.html`

No web link exists. The generated page loads a script from a host (cdn.sheetjs.com) that the private-page rules do not allow, and the page may not be changed. To read it, open the file in a desktop browser from a copy of the repository. It is hard to open on a phone.

## Steps still marked (proposed)

None. A search of `SKILL.md` for "(proposed)" found no hit.

Things the skill names that are not live yet:
- `fix-bug-and-all-similar-cases`: when a failure is REAL (the product is wrong), the skill's last step says the builder should fix it by following this other skill. That other skill exists only as a draft, not under `.claude/skills/`. Until it is approved, the instruction points at nothing.
- `deliver` exists (live). The paths and scripts the skill names were all found to exist (`GC-SKILLS1-proofs/c8-verify.md`).
- One small oddity: the description says "before running any gh command", yet the steps themselves run `gh api`.

## What changes if you approve

- The folder `docs/process/skill-drafts/diagnose-failed-github-checks/` moves to `.claude/skills/`.
- The live skill count goes from 6 to 7 of 15.
- The description is loaded into every session: 185 words (1001 characters; the limit is 1024). Counted from the `description:` line of `SKILL.md`.
- The evals folder and results stay under `docs/process/skill-evals/`.

## What changes if you decline

The draft stays in the drafts folder. Nothing else changes. The evidence stays on file, and a later fourth case could reopen the question.
