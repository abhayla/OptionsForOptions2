# Skill 3 (audit-unmerged-branches): what the unseen verdict will mean
Written 2026-12-08, BEFORE the unseen result is known (unseen-v1 batch started, not read).
Tuning score after 3 loops: 0.82 with skill, 0.39 without (open-loop3).

Read the with-skill unseen mean (5 runs per config) and whether the gap is shown in every case:
- 0.90 or above, gap shown in every case: recommend going live as is; leftover misses become tracked follow-ups.
- 0.80 to 0.89: the tuning score held. Recommend the owner approve ONE targeted loop on the items
  that move with the skill (1-2 of 3), after the read-only review of the 0/3-both statement; no unseen re-run
  until that loop is checked on open cases.
- below 0.80: the tuning score did not carry over (tuned to the open cases). Recommend reviewing the open
  cases and statements before any further loop.
A grader fault that stays unresolved after one extra grading counts as a failed run, not as missing data.
The unseen cases are not used for tuning in any outcome.
