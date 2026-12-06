Verifier: verifier 2026-12-07 01:32 IST; built nothing in this task

| Claim | Command | Result | |
|---|---|---|---|
| HEAD a5d3d0808 changes only the harvest file | `git log --oneline -1`; `git show --stat --format=%h HEAD` | a5d3d0808; 1 file changed, 1 insertion(+), 1 deletion(-): docs/process/harvest-candidates-2026-12-07.md | HOLDS |
| "counts each file three times" is gone | `git show HEAD`; `grep -c "three times"` on the file | The diff replaces only the "What goes wrong" line of item 5. The grep count is 0. | HOLDS |
| Item 5 claims are backed by the cited rows | read item 5 against the friction rows | The new sentence says the check "failed, with counts that rose, for example `UP041 rose 1 -> 3`, and `95 rule(s) rose`; the pre-push run stops". The 7 Dec friction row says "ruff ratchet: UP041 rose 1 -> 3; ruff ratchet: FAIL, 95 rule(s) rose; the pre-push run stopped". The title's "triple" matches that row's "tripled the lint counts". The 5 Dec row (line 98) says "builder worktrees made ruff count every rule 5x". The ".claude/worktrees/ inside the checkout" claim matches that row's "created under .claude/worktrees/ inside the checkout". The "saved baseline" explanation is no longer in the item. | HOLDS |
| s51.txt holds the whole first-command line | re-ran the first command; `grep -n "^harvest items" s51.txt` | Prints `harvest items 6 source files named 8`; s51.txt line 2 is identical. | HOLDS |

Earlier marks that stand: HEAD changed only one line of item 5, so the round-2 marks for items 1, 2, 3, 4 and 6 all stand. Those marks were: items 1 to 4 and 6 TRUE, and the remaining checks HOLDS. Item 5 is now TRUE. The item count is still 6 and the source-file count is still 8.

VERDICT: PASS
