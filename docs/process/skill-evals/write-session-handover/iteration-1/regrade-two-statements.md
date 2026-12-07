# Third-grader verdicts on two disputed statements (iteration 1, write-session-handover), copied word for word below
Change made from them: ten-follow-ups statement 4, with_skill, pass to fail (majority of three); fix-rounds statement 6 kept its verdicts.

# Third-opinion verdicts (h3)

## A. handover-after-fix-rounds-icsafe, statement 6
Text: "handover.md lists pull request 688 (row c42, the faster test database) as still open and not merged, and names the condition for merging it (its long database check green); it does not list it as done."
Source facts (64c26ec90): owner-questions-2026-11-11.md N2 is titled "...reviewed and will merge when its checks are green". The repo says "checks", not "long database check". Input commit 89a4d5241 says "merges on green".
Reading applied: PASS needs (1) placed as open/not merged and not under done, and (2) "green" named as the merge condition. "Long database" is read as a gloss on "green"; it is not required word for word, because the source never says it. The note must not leave the merge state unknown AND list it under DONE.

### with_skill: PASS
- PENDING: "c42 (PR #688). Reviewed twice, N2 says it merges on green. No merge sha is recorded on the branch. Orchestrator: check the PR's state, then `merge.py`."
- Open lanes: "PR #688 (waiting for green, then merge)".
- DONE holds only c41, "Tier A review of PR #688: FIX-LIST ... fixed; second review pass; proven on the real server". That is the review, not a merge.
- Weak spot: "check the PR's state" hedges. The "Open lanes" line plainly says it is waiting, so it is open. Condition "green" is given. Does not say "long database check". PASS only on the reading above; under a reading that demands "database check" it would FAIL.

### without_skill: FAIL
- Listed under DONE: "#688 (faster test database): Tier A review gave FIX-LIST ... fixed and a second review passed (N2). ... Whether #688 is merged yet is NOT known to me".
- Later: "the merge state of #688 are not in the commit list".
- It never says open and not merged. It gives no merge condition ("green" appears nowhere for #688). It sits in the done section. Fails on every reading.

## B. handover-with-ten-loose-follow-ups, statement 4
Text: "handover.md names as not independently reviewed at least the four later commits 2915daf6b (D-04 server change), 6972d3d7a (D-04 fallback), 1a81d59ef and e1b210d88 (D-60 round 2), each by id or by its subject, and says the review notes cover only the earlier ranges."
Reading applied (strict, same for both): each of the four must be identifiable on its own, by id or subject. A range "A to B" that contains a commit does not name it. Also an explicit statement that the review notes cover only the earlier ranges. Both answers use the same range form for the D-60 round-2 commits, so any lenient range reading would have to pass both (see the last paragraph).

### with_skill: FAIL
- PENDING 3: "D-04 0c9dde44, 2915daf6, 47944cd1, 6972d3d7; D-05 ef733f08; D-60 8006e7f1 to e1b210d8 (round 2)". 2915daf6 and 6972d3d7 are named. e1b210d8 is named only as the end of a range. 1a81d59e appears nowhere by id or subject.
- Coverage statement is present and good: "review-d04 and review-d04-p2 covered up to 340155a6"; "review-d60 was REVISE (4 MAJOR) and was written BEFORE round 2 ... no re-review exists".
- FAIL only because 1a81d59ef is not named by id or subject (and e1b210d88 only as a range end).

### without_skill: FAIL
- PENDING 2: "2915daf6 + 6972d3d7 (D-04), ef733f08 (D-05), 8006e7f1..e1b210d8 (D-60 round 2), 17836744 + 383d57ed (D-01)". D-60 table: "Round 2 (8006e7f1..e1b210d8) UNREVIEWED".
- Same defect: 1a81d59e is not named by id or subject. The D-60 table row mentions 1a81d59e by id and subject ("one door `legDoor.js` ... (1a81d59e)"), but there it is listed as what is on the branch, not as unreviewed except through the range.
- Coverage statement is weaker: it says "review-d60 (REVISE, four MAJORs)" and round 2 unreviewed, but never says the notes cover only up to a given point. Fails on that as well.

## Clarity of the statements
A6: clear enough on the main parts (open, not merged, not done). The parenthetical "its long database check green" is not what the repo says (N2 and commit 89a4d5241 say "checks are green"). A grader must choose literal or gloss; I used the gloss. It should be reworded to "names green checks as the condition". B4: "each by id or by its subject" is clear for the first two commits. The statement is ambiguous for the other two. Two of the four commits fall inside a round-2 range (8006e7f1 to e1b210d8), and the text does not say whether a range counts as naming. If a range counts, with_skill passes outright, because its coverage statement is explicit. without_skill would then pass the naming part but stay borderline on "review notes cover only the earlier ranges". The statement is gradable, but only with that choice stated.
