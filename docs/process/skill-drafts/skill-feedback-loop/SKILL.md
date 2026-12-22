---
name: skill-feedback-loop
description: Use this skill when a live skill has just failed in real use (the owner says its output is wrong, a check fails after a skill was used, or a friction-log row names a skill) and the failure should improve that skill. It captures the failure as an open test case, has a helper draft a fix, runs the gate, and asks the owner before anything goes live. Not for building a new skill, and never for the unseen cases.
---

# Skill feedback loop (DRAFT, not live)

Owner, 8 Dec 2026: every real failure of a skill may improve it, but a fix goes live only after the gate and the
owner's yes. Method: `docs/process/skill-evals/RUN-METHOD.md` section 9.

## 1. Capture (automatic)
Triggers: the owner says a skill's output is wrong; a check fails after a skill was used; a friction row names a skill.
Write three small files (the task as it was given, what happened, what should have happened), then:
`python scripts/process/skill_feedback.py capture --skill <name> --task <f> --what-happened <f> --should <f>
[--inputs <dir>] [--commit <sha>]`. It makes `docs/process/skill-drafts/<skill>/evals/fb-<date>-<slug>/` and a
friction row. Do not touch `docs/process/skill-evals-unseen/`; the tool refuses it.
Statements: ask someone who did not shape the skill to write `graders/` (replace the TODO file). No statements, no gate.

## 2. Draft (automatic, Sonnet helper)
The helper gets the skill text and the failure in words, and writes a candidate SKILL.md with GENERAL rules only: no
figures, names, ids or quotes from the case. It never reads or edits statements. Run the candidate on all the skill's
open cases, old and new, 3 runs each (`skill_eval_run.py`), into a new iteration beside the live skill's iteration.

## 3. Gate
`python scripts/process/skill_feedback.py gate --skill <name> --before <iteration-live> --after <iteration-candidate>
--new-case <fb case>`. Exit 1 (FAIL): discard the candidate, record the reasons in the friction row; at most 2 drafts
per case, then park it with the evidence (rule B1). Exit 2: fix the input; the gate did not decide.
Exit 0 (PASS): the new case's mean rose by more than two errors of the difference, and no old case's mean fell at all
(any drop, however small, is a FAIL; no noise allowance). Exit 2 when the runs do not allow that claim: fewer than 3
runs per case, unequal run counts, statement texts differing between runs, a different frozen commit or grading hash,
a run not finished, or a run whose use of the skill is not proven (`skill_loaded` not true). Then go to step 4.

## 4. Owner approval
Nothing goes live on PASS alone. Send the owner this message, with the numbers from the gate output:
"Skill <name>: fix ready. Failure: <one line>. New case: <before> to <after>. Old cases: <n> checked, no old case's mean lower, not even slightly
(largest change <case> <+/-x.xxx>). Change: <one line of the general rule added>. Files: <path of the candidate>.
Approve to make it live? Yes / No."
Only after the owner's yes: copy the candidate into the live skill folder and set the friction row to done. On No, keep
the case open and the candidate unused.

## Never
- Use unseen cases to draft, tune or gate; they give verdicts only.
- Put case figures into the skill text.
- Edit a skill live without the yes, or write statements for the case you are fixing.
