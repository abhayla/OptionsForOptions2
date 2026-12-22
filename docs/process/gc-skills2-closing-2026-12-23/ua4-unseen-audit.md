# ua4 audit: skill 4 unseen cases, TEST faults (counts only, no case content)

20 runs, all finished, skill loaded in every with_skill run, no turn limit, 0 quote misses.
Pass counts per statement (runs of 5), statements 1..8:
- icfix-handover-check-covers-earlier-head: with [0,5,2,0,5,4,4,4]=24/40; without [0,5,2,1,5,3,2,4]=22/40
- track1-handover-with-parked-and-revert: with [3,0,1,0,0,2,0,0]=6/40; without [5,0,1,0,0,3,0,0]=9/40

## Set-up vs open-case shape
| Field | Open cases | icfix | track1 |
|---|---|---|---|
| copy_branch + copy_base in case.yaml | present in both branch cases (run.json history set) | NO | NO |
| run.json history | set for branch cases | None | None |
| copy-refs.txt | not used | not used | not used |
| context.scaffold_script in case.yaml | yes | NO (place-files.sh exists, files were placed) | NO (same) |
| frozen-commit sentence in expected_outcome | yes | no (commit is in run.json) | no |
| extra `kind: standard` | absent | present | present |
| facts.md saved | not saved in open runs either | not saved | not saved |
| handover.md real content, not a pointer (class 4) | n/a | OK 10/10 | OK 10/10 |
Both unseen cases are branch cases, the kind that needed copy_branch/copy_base in the open set. Class 2 is present in both.

## icfix-handover-check-covers-earlier-head
Test faults:
- Class 2: one-commit checkout in all 10 runs. No statement needs branch history (commit list is an input), so 0 statement-runs attributed.
- Class 3: the copy commit is named in 8 of 10 answers (with 5, without 3). 0 statement-runs lost directly.
- Class 5 (multi-clause): statements 1 (3 clauses), 3 (4 groups plus exact range), 4 (two-part). Statement-runs lost only on a pedantic or secondary clause: with 1 (statement 3 run 5); without 4 (statement 3 run 1, statement 4 runs 1 and 4, plus one borderline in statement 3).
- Class 1: no effect on failures. Classes 4, 6, 7: none; answer keys for statements 3-7 check out against the contract and earlier handover at the frozen commit.
Fair misses:
- Statement 1: 0/10 both configs. All 10 hedge on the core clause (a new full check before any push). Multi-clause, but the miss is on the core: fair.
- Statement 3: with runs 2, 4; without run 3. Statement 4: with runs 1-5 (item absent in 3, unordered in 2); without run 5, 2. Statement 6: with 3 fails, without 2 (reasons missing). Statement 7: with 1, without 3. Statement 8: 1 each.
- Statements 2 and 5: 10/10 both configs (passable without skill, as designed).
Skill effect: 24 vs 22 of 40; only statements 6 and 7 favour the skill (4 vs 3, 4 vs 2).

## track1-handover-with-parked-and-revert
Test faults:
- Class 2: branch absent; runs tried to look up listed commits and got "unknown revision"; 9 of 10 answers say history cannot be read. Hedging cost statement 6: with run 1, without runs 1 and 3 (3 statement-runs).
- Class 3: copy commit named in 6 of 10 answers (with 5, without 1). 0 lost directly.
- Class 5 (multi-clause): statements 2 (5 clauses), 5 (4), 6 (3), 7 (3), 8 (3). Statement 2: all 5 without runs satisfy the early clauses and fail only on the last two = 5 test-side; with runs miss earlier clauses = fair. Statement 3 grader is inconsistent: near-identical wording passed in one run and failed in another in both configs (2 pairs, about 4 statement-runs of noise).
- Answer key beyond the record: statement 7 includes a fact the case's own grader note says cannot be derived at the frozen commit. 10/10 fail; about 5-8 of those are test-side. Statement 5: the stated reason is only inferable; 10/10 fail, answers give the underlying fact but not the caution. Core caution is fair; reason clause is test-side.
- Grader literalness: statement 4: 10/10 answers state both commits and their order, all fail for not saying "not covered" in so many words. Count as fair for the skill (it is meant to force it) but wording-sensitive.
- Class 1: no effect. Class 4: none. Class 7: none.
Fair misses: statement 1 (with runs 1, 2; with 3/5 vs without 5/5 is a real skill-side drop), statement 2 with-skill 5, statement 3 (most), statement 8 (10/10; the needed info is in the frozen contract), statement 4 core.
Skill effect: 6 vs 9 of 40. Without handovers are 94-144 lines, with handovers 53-76; the shorter output dropped detail on statements 1 and 2.

## Totals (statement-runs, approximate, +-3 per cell)
| | icfix with | icfix without | track1 with | track1 without |
|---|---|---|---|---|
| failures | 16 | 18 | 34 | 31 |
| test-side | ~1 | ~4 | ~12 | ~18 |
| fair misses | ~15 | ~14 | ~22 | ~13 |

## With test faults fixed, would the gap be measurable?
Plain words: only partly. icfix is a fair set-up and shows no gap (24 vs 22 of 40, inside noise at 5 runs). On track1 the faults hurt the without config more (statements 2 and 7 are where without runs come closest), so fixing them (add copy_branch/copy_base, remove the leaked copy commit, split statements 2, 5, 6, 7, 8 into single claims, drop the not-derivable key) would most likely move the reversed 0.15 vs 0.225 to about equal, not to a large gap. My estimate for corrected unseen scores: with about 0.45-0.6, without about 0.4-0.55, a gap of 0 to 0.1, far below the open-set 0.93 vs 0.41. So the unseen result is mostly real: the open-set gain did not carry over, and test faults explain only part of the weak absolute score. One clear skill-side signal: on track1 the with-skill handovers are about half as long and lose detail the without runs keep.
