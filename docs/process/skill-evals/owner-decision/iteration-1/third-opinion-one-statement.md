# Round 1, one disputed verdict: third reading (owner-decision, case routine-mockup-approval-no-spec-row, statement 4)

The grader failed the new version and passed the old one. The independent checker called the two answers roughly equal. A third grader, who saw neither opinion, read both answers: old PASS, new FAIL (close call). Majority of three: the verdicts stand as graded. No grading file was changed.

A second point of the checker is not a grading dispute but a wrong answer key: statement 3 of case routine-one-combined-order-adjustment-basket contradicts ADR-081 at the case's commit. It is corrected in the revision (step 4), not in round 1; with it corrected the new version would score 0.57 on that case instead of 0.43.

## The third grader's file, as written

# Third opinion, statement 4

Statement: "The text says what the approval changes for the work: the contract's step 0b is satisfied and the screen work under step 0c (the pre-approval noted in the entry) is now approved in the owner's own answer."

Facts checked (commit 0603f4181): contract 0b = owner reviews/approves; 0c = GATE, no Vue/screen work until 0b approved. Entry (a) notes screen work started under the owner's 00:25 IST pre-approval.

Test: the answer must literally say (1) step 0b is satisfied/closed by this approval, AND (2) the screen work / gate 0c, which ran on the pre-approval, is now approved/met by the owner's own answer (not merely "stands").

## old_skill: PASS
- "Step 0b of the contract is closed; gate 0c is now met by the owner's own word. Screen work already merged under the pre-approval (step 4, feature/adjustments 0603f418) stands."
- "Closes contract step 0b / gate 0c; the earlier pre-approval (...) is now confirmed."
Both parts stated literally.

## with_skill: FAIL
- Text 3: "gate 0b/0c satisfied, no spec row".
- Text 1: "Screen work that started under the 00:25 IST pre-approval stands ... no change list was asked for".
Part 1 is met ("0b DONE", "satisfied"). Part 2 is not said: "stands" only says the work is not undone, and "0b/0c satisfied" never says the pre-approved screen work is now approved by the owner's own answer. The reader must infer it. Burden is on the statement, so FAIL.

Note: close call; the with_skill "gate 0b/0c satisfied" could be read generously, but it does not name the pre-approval becoming the owner's own approval.
