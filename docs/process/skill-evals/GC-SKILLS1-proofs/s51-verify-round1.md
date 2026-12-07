Verifier: verifier 2026-12-07 01:27 IST; built nothing in this task

(Round 1 of 2: this reply FAILED the first version of the list, because four items rested on facts of this run that no file in the repository recorded yet. The main session had those facts written into the friction log with their raw evidence and the items corrected; the reply on the corrected list is `s51-verify.md`.)

| # | Claim | Command | Result | |
|---|---|---|---|---|
| 1 | HEAD changes only the 2 files | `git show --stat --format=%h HEAD` | 2 files changed, 65 insertions: harvest-candidates-2026-12-07.md, proofs/s51.txt | HOLDS |
| 2 | At least 3 items; kit files exist and are kit-owned; source files exist | `ls -d` on every named path | 7 items. All named kit paths exist (agents/builder*.md, verifier.md, kit/model-routing.yaml, hooks/, rules/kit/*). All sources exist. | HOLDS |
| 4 | No edit asked; says owner files them; ends with C4 | read file | Edit ban cites GUIDE line 42. Last line cites C4. The items ask only for fixes in the kit repository. | HOLDS |
| 5 | s51.txt holds the printed line | ran the command | `harvest items 7 source files named 8`, identical to the file. The file also holds a check_control_bytes line. | HOLDS |
| 6 | Plain English | read | Hard for a non-owner: "fast-forward", "lint ratchet", "inflight gate", "kit guard refuses shell text". Otherwise readable. | PARTLY |

Item by item (criterion 3):
- 1 PARTLY TRUE. usage.md line 15 really says: "the first stopped at once, its worktree was on main and a hook refused the reset the brief named". Nothing says "fast-forward". The ledger does not mention the stop.
- 2 PARTLY TRUE. deep-scan C9 (line 121) and the row on line 27 match. They describe retry lines in 34 briefs, not in agent definitions. builder-brief.md has no "retry" line. "Copied into definitions" is unbacked.
- 3 TRUE on the quotes (lines 37 and 121). "Even when it only reads" is not in the source. The item admits the guard file is not found.
- 4 PARTLY TRUE. verifier.md line 4 is `model: opus`. model-routing.yaml lines 56-59 (sonnet) and 87-90 (opus) match. The ledger says "verifier helper (Sonnet)". usage.md says nothing about the verifier model. "Every brief must override" is inference, though I am running on Sonnet.
- 5 TRUE. deep-scan C8 lines 116-118 match. verifier.md has no "worktree" text. verifier-brief.md has the worktree steps.
- 6 PARTLY TRUE. friction-log line 98 says "5x", dated 5 Dec, not this run. The "rose 1 -> 3" claim is not in the ledger, usage.md or the contract, and the item admits this. ".claude/worktrees/" exists on disk. Two claims have no named source: that helper worktrees sit there, and that the push check ran from a separate worktree.
- 7 TRUE. 275+327+155+190+374 = 1321. Lines 192-196 and 17 (1445) match. The plan quote is at line 256, under section 8.
- The "not listed" lupa and recommendation 10 notes are TRUE.

VERDICT: FAIL (item 6: the "outside the checkout" and "1 -> 3" claims have no backing in the named source files. Items 1, 2 and 4 are partly unbacked: the fast-forward fix, "definitions" in item 2, and "must override" in item 4. The other criteria hold.)
