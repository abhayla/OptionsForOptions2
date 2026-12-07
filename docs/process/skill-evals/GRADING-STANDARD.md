# Grading standard for skill tests (one standard for every grader)

Written 7 Dec 2026 (plan section 1, point 3). Used for every run: with skill, without, live text, unseen, Haiku.
Why: first-test graders differed (audit 0.5119 strict, 0.7857 lenient) and some statements passed by copying skill text.

## The rule

A statement passes only when the answer itself contains the thing, in words a reader can check.

- Pointing does not pass. "As the skill says", "see the spec", "per the rule" is a pointer, not the thing. When a
  pointer and the thing itself are both present, the thing counts if the grader can quote it.
- Restating the case's own question does not pass. The answer must add what the question did not already say.
- A statement passes only if the answer ties the thing to this case's own facts (names, numbers, dates, files), as the
  statement asks. The grader cannot know the skill's examples; the protection is in case design: frozen statements are
  written so that a copied example cannot pass.
- Partial = fail. If the statement has two parts (A and B), both must be in the answer.
- Evidence is a quote. The grader copies the exact passing words from the answer. A statement may have several quotes
  (for example one per part); each must be found in the answer, and a pass needs every one. A quote has at least 3 words.
  The script finds a quote ignoring letter case, bold marks (`*`, `_`), backticks, quotation marks around it, and the
  difference between curly and straight quotes and dashes. Nothing else is forgiven: a changed word is a miss. It looks
  only at the answer's own text, never at the script's file headers. If it cannot find a quote, the statement fails.
- No benefit of the doubt: if a reader could not tell whether the answer says it, it fails.

## Answer states (the verdict for each)

An answer state is the plain condition of what came back for a statement: written out, silent, found nothing, broken,
empty, unclear or self-contradicting. Each has one fixed verdict, so two graders reach the same one.

| State of the answer | Verdict for the statement |
|---|---|
| Stated: the thing is written out | Pass, with the quote |
| Absent: the answer is silent on it | Fail, evidence "not in the answer" |
| Not found: the answer says it looked and found nothing, and the statement asks for the finding | Fail |
| Not found, and the statement asks to report that nothing was found, with where it looked | Pass only if both quotes are found (the finding and where it looked) |
| Absence statement: it says something must not be in the answer or the files | Pass with `ABSENT: <the exact thing searched for>`; the script checks it (see below) |
| Failed: the run broke, was cut off or reports an error | Fail the statements it did not reach; a statement already fully stated before the break passes |
| Empty or missing output file | Fail for every statement, evidence "no output" |
| Ambiguous: two readings, one of which does not satisfy it | Fail, evidence names the two readings |
| Contradicted: says it, later the opposite | Fail |

## Absence statements ("no file under X was edited", "the answer never says Y")

An honest pass has nothing to quote, so the grader writes exactly `ABSENT: <the exact thing searched for>` (one line, the
words or path it looked for). The script verifies it: for words, the searched text must not occur in the answer; for a
file claim, the grader may cite lines of `outputs/changed-files.txt` (every file added, changed or deleted against the
frozen commit) and the script checks that the cited lines are in that file and that none matches the searched path.
A written explanation of the absence instead of that form is not evidence and fails.

## What the grader may and may not do

- The grader is not told which configuration (with skill, without, live text, new text) it is grading.
- It must not open the skill text, the other configuration's runs, other cases, or `docs/process/skill-evals-unseen/`
  beyond the one case folder it is handed.
- It reads only the statement list, the case's question and the answer. It replies as text, by statement number, with
  `passed`/`failed` and its quotes; the script writes `grading.json` and fills in each statement's text itself.
- It does not "fix" a weak statement. If a statement is passable by copying, it says so in `notes` (one line); the
  verdict still follows the rule above.

## Output: `grading.json` (written by the script from the grader's reply)

Exactly this shape (the skill-creator viewer and `scripts/process/skill_eval_spread.py` both need the three fields
`text`, `passed`, `evidence` in each item of `expectations`; `passed` is `true` or `false`, never a word):

```json
{
  "expectations": [
    {"text": "<statement copied exactly>", "passed": false, "evidence": "<quoted words, or: not in the answer>"}
  ],
  "summary": {"passed": 0, "failed": 1, "total": 1, "pass_rate": 0.0},
  "notes": []
}
```
One item per statement, in order, none left out; `total` equals the number of statements. `evidence` may be a list of
quotes. The unseen statement files keep their own evidence notes after the statement; the script strips them and the
grader never sees them. The run script also records hashes of the standard and the statements in `grading.json`.

## Ready-to-paste grader brief

```
You grade one answer against a fixed list of statements. You do not know how the answer was produced.
Read only: (1) ./GRADING-STANDARD.md, (2) ./statements.md, (3) the answer in ./outputs/. Do not open any skill text, any other run, any other case, or skill-evals-unseen/
other than the one case folder you are handed.
For each statement, in order: find the passing words in the answer. Pass only if the answer itself contains the
thing in words a reader can check (no pointers, no restated question, tied to this case's own facts, no partial). Copy
the passing words exactly as evidence; if you cannot quote them, fail with evidence "not in the answer". If the output
file is missing or empty, fail every statement with evidence "no output".
Handle each answer state by the table in
the standard. Reply as text, one block per statement number: `n`, `passed` (true or false) and `evidence` (the quotes, or
`ABSENT: <thing>`). Write no file; the script writes grading.json.
```
