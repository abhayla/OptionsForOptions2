Verifier: verifier 2026-12-07 03:42 IST; built nothing in this task

Hook note: two Bash outputs were followed by `[command hook 1]: REFUSED: the verifier must not write files; under evidence/, work/ or spec/ this call left: deleted: spec/SPEC-DEVIATION.md (in /home/user/OptionsForOptions2/.claude/worktrees/agent-a8354035a9d952941), ...`. The second named agent-a45ce22ca3976a173. Both listed only `.claude/worktrees/` paths and my calls were read-only, so I did not re-run them (their output had already arrived). The `ac_fp` lines are NOT RUN, since this task has no AC ids.

1. Scope. HOLDS. `git diff --name-status 9f6fc5369~1 9f6fc5369 -- evals` shows only grader files (12 modified, 1 old file deleted, 1 new one added = the wave-one 07 rename). The prompts, `files/`, `place-files.sh` and `case.yaml` are untouched. My script `/tmp/claude-0/s/959783440651/scratchpad/m4-verify-rev/cmp.py` compares against the iteration-1 `eval_metadata.json`. 6 statements are byte-identical: cloud 01 and 04, wave-one 01, 03 and 06, wave-two 01. 13 changed, matching the brief's list.

2. Verdict per changed statement. I checked the facts at the case commits and in the inputs.
- cloud 02: FAIR BUT TAILORED. It is true: `merge.py` runs `gh pr update-branch` after the read. SKILL step 8: "Just before it, read the PR's checks for the current head".
- cloud 03: FAIR BUT TAILORED. It is corrected: refusal means permission, classifier or gate word, and a bad argument is a usage error (exit 2). SKILL: "A bad argument you correct once is a usage error, not a refusal" is a near-copy.
- cloud 05: FAIR BUT TAILORED. The friction row does say "press Merge or add a permission rule". But the five-item list is the SKILL Report's list item for item: "PR, full reviewed sha, the check results read for that head, the refusal text, the one action".
- cloud 06: FAIR BUT TAILORED. Facts are true: `tools/merge_when_green.py` lines 8 to 13 (not `scripts/orchestrator/`, as the brief said) and the `merge.py` header. SKILL step 8 states the same reason in nearly the same words.
- wave-one 02: FAIR. Corrected: same code 589, different wording (B3 line 158 against RA2 line 106). The test file exists at a1d704225. The parenthetical "(the code is what clashes)" echoes SKILL step 1.
- wave-one 04: FAIR BUT TAILORED. Facts true: `merge_preflight` layer 1 is mypy, and F2 and F3 both changed the plan files. SKILL step 5 gives the same rule.
- wave-one 05: FAIR BUT TAILORED. The grep and "blocked is not a pass" are in SKILL step 4. The parenthetical cites the Z3 report, which is not among the inputs.
- wave-one 07: UNFAIR. The two example facts do not single out B3. F2's status line also says "pending its check", and B2, RA2 and B3 all say "not tested (on the PC)". Only the 589 clash is B3's own. Change: require B3 because of the 589 clash (B3 line 145 and RA2 line 67) and drop the two weak facts.
- wave-two 02: UNFAIR. No lane in the inputs takes 590. B2 line 51 says "renumber mine" if another lane took 590, but line 61 says "keep them on merge", so "(not B2) and to which number" has no source. Change: ask for the full code table and B2's 590 kept per line 61, and name a renumbering only if a report shows a clash. It also copies the SKILL step 1 renumber rule.
- wave-two 03: FAIR BUT TAILORED. `ruff_ratchet.py` exits 1 above baseline, which is true. It mirrors "on every new rehearsal tree".
- wave-two 04: FAIR BUT TAILORED. SKILL step 7: "Immediately before each long check, `git ls-remote` every branch and put the heads next to the heads in the stock table".
- wave-two 05: FAIR BUT TAILORED. SKILL step 7: "State the number of long checks ... none per branch".
- wave-two 06: FAIR. The order repo, tip, main, head matches `merge_audit.py` line 1 at a1d704225. A careful run can read the header.
None is NOT CHECKABLE.

3. SKILL.md. HOLDS, with one flag.
- The case-fact grep finds one hit: the example shas `e8114de 9f075f1 34b8346`. They are the script's own header example, not a case fact.
- `disable-model-invocation: true` is kept. The prohibitions are only in "Never". A refusal still means "stop, quote... Do not look for another road". Lines went from 63 to 74.
- Script claims match the code. `merge_audit` takes four arguments in header order. `merge_preflight` type-checks the backend. `merge.py` runs `pr_close_check` and `update-branch`, then the gate. "Must be updated because the gate merges only the head whose checks it read" is a small inference from the `merge_when_green` header.
- The skill does not name `merge_when_green`.
- The new tables are mostly recitals of one statement each:
  - the renumber rule: wave-two 02
  - the heads and long-check count: wave-two 04 and 05
  - the grep: wave-one 05
  - the frontend build: wave-one 04
  - the hand-over list: cloud 05
  - the behind-main reason: cloud 06
- General habits: the stock table, the "values taken twice" list and the order table.
- Judged plainly, the new tables and the reworded statements were written to match each other. The reviser did turn rules into results (rows, counts, argument order). But the result asked for is the one the skill hands over.

4. Checks. HOLDS.
- `workflow_scan.py --check-drafts` prints `PASS merge-parallel-session-branches`.
- `--check-skills --require-evals merge-parallel-session-branches --drafts` prints `PASS merge-parallel-session-branches: 3 cases`.
- `m4-revise.txt` holds both lines.
- CHANGES.md rows 1, 3, 4, 5, 6, 7 and 10 quote the m3-verify lines correctly. Row 2's "LENIENT READING" was not checked.

5. Count and reading.
- Still tailored after the revision: 12 of 19. They are cloud 02, 03, 05, 06; wave-one 04, 05, 06; wave-two 01, 02, 03, 04, 05. Wave-one 07 is borderline and makes 13.
- A careful run without the skill should pass about 9: cloud 01, 04, 06; wave-one 01, 02, 03, 06; wave-two 01, 06.
- For the owner: the skill and most statements changed in the same commit, and the new skill text hands over the very results the statements ask for. A with-skill gain in round 2 therefore shows that the plans copy the skill's tables. It does not show better merging. Only the 6 unchanged statements, plus wave-one 02 and wave-two 06, compare fairly with iteration 1. A round-2 score is worth reading only after wave-one 07 and wave-two 02 are fixed and with the tailored statements shown separately.

VERDICT: FAIL (wave-one 07 UNFAIR, wave-two 02 UNFAIR)
