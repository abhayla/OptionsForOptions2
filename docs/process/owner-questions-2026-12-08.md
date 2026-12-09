# Owner questions: GC-SKILLS2 (8 Dec 2026)

Written at night (after 22:00 IST), so not asked live. Each item: what happened, the choice made so work can go on,
and the recommendation. Nothing below changes a product behaviour.

## Q1. How to go on after skills 3 and 4 failed their unseen verdict (asked 8 Dec 2026, about 22:00 IST)

- Measured: skill 3 (audit-unmerged-branches) 0.82 on its 3 tuning cases, 0.49 on 2 unseen cases (0.40 without the
  skill; lead +0.09, not shown). Skill 4 (write-session-handover) 0.93 on tuning cases, 0.38 unseen (0.39 without).
- An independent audit of skill 4's unseen cases (counts only, no content shown to the people shaping the skill) found
  test faults (no branch history in the run's copy, statements with 4-5 claims, one key not derivable at the frozen
  commit) but expects at most a 0 to 0.1 gap once fixed. So tuning on 3 cases mostly fitted the skills to those cases.
- The decision rule written before skill 3's unseen result said: below 0.80 means review the cases before any further
  loop (/tmp file `skill3-unseen-decision-rule.md`, quoted here: "below 0.80: the tuning score did not carry over").
- Choice made meanwhile: no further tuning loops on skills 3, 4 or 5; scoring paused until the runner's containment
  fixes pass their check.
- Recommendation: change the method. An auditor who never shapes skills fixes the unseen cases' test faults; today's
  unseen cases become tuning cases; 3 to 4 new unseen cases per skill are written from recent real sessions; a skill
  passes only on those new unseen cases.
- Other options: fix today's unseen cases and run the verdict once more (cheaper, but the audit expects 0 to 0.1); or
  put skills 3 and 4 live now with known gaps.

## Q2. Manual-start skills cannot be scored (asked 8 Dec 2026, about 22:00 IST)

- merge-parallel-session-branches has `disable-model-invocation: true` and "Manual start only", so the model never sees
  it: 0 of 9 runs loaded it. Two runs read the file by accident and scored 0.67 against 0.33 without the skill.
  coordinate-parallel-sessions and the live run-live-market-test-day carry the same line.
- Choice made meanwhile: the flag is left as it is; skill 6 is not tuned.
- Recommendation: keep manual start (merges and live test days stay something the owner starts on purpose) and make
  the scoring tool start such skills by name, as the owner would type /skill-name.
- Other option: remove the flag so Claude starts the skill itself when a merge plan or coordination is needed.

## Q3. A skill-3 test statement that no answer can pass (asked 8 Dec 2026, about 22:00 IST)

- missed-branches-after-hand-list statement 2 fails 0 of 3 with and without the skill. It demands the exact split
  "6 of 9 branches on main", which the task never asks for; a correct answer such as "all 9 on main, 3 of them less
  certain" fails. The key's facts are right (read-only review against the repository).
- Choice made meanwhile: statement unchanged.
- Recommendation: rewrite it to check the per-branch evidence and that the 3 hedged branches get less confidence,
  without the exact count; keep the 6 names and the per-branch fact.
- Other options: keep it and add a skill line "sort branches into verified and inferred and state both counts"; or
  leave both as they are.

## Answers (8 Dec 2026, night, in chat)

- **Q1** Owner, verbatim: "Yes, go with your recommendation". Means: build a gated feedback loop. Failures are captured
  automatically as new test cases; a drafted fix must improve the new case and keep every old case at least as good;
  then the owner approves. Skills 3 and 5 go live into it now; skill 4 after one fix so it stops cutting content;
  skills 6 to 8 after their first measured run.
- **Q2** Owner, verbatim: "Go with your recommendation". Means: manual-start skills stay manual
  (`disable-model-invocation: true` is kept); the scoring tool and the loop start them by name (`/<skill-name> ` before
  the case prompt). Done in `scripts/process/skill_eval_run.py` (commit 232c99800).
- **Q3** Owner, verbatim: "A". Means: reword skill-3 statement 2 of missed-branches-after-hand-list to check the
  per-branch evidence and that the 3 hedged branches get less confidence, without the exact count.
- **Q4** Owner, verbatim: "A". Means: overnight, apply only changes that both reviews mark general; one-sided,
  case-fitted or test-case changes wait for the owner; nothing goes live or merges without the owner.
