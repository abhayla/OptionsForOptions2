Verifier: verifier 2026-12-07 04:13 IST; built nothing in this task

Hook note: the first run of my last call was refused by the hook. The refusal named only paths under `.claude/worktrees/agent-abfc98968b9bde3e3` (deleted `spec/…` and `work/…` files) and said "Nothing was moved, copied or restored". I re-ran the same call once as the brief says, and it ran clean.

**1 Scope: HOLDS.**
- `git diff 315ec07a0… HEAD --stat -- .claude/skills/lanes .claude/skills/owner-decision` printed nothing, so the live folders are untouched.
- `5d4084358` adds the two drafts, their `cases.md`, the evals and the write-up. `d2128441c` changes `workflow_scan.py`, its tests, `README.md`, `lanes/cases.md` and the proof file.
- `pytest tests/hooks/test_workflow_scan.py`: 78 passed.
- `lanes` diff: 99 lines removed, 1 added, frontmatter unchanged.
  - Removed: old lines 104-190 (Reporting, Coordinator finish line, Own size) and 255-266 (the sweep section).
  - Added: the one pointer line naming `coordinate-parallel-sessions`. `Closing a lane` stays.
- The four other files (`brief-template.md`, `check_brief.py`, `coordination-lessons-2026-11-28.md`, `examples/brief-lane-k.md`) are byte-identical to 315ec07a0 under `cmp`.
- The four moved sections differ from the old text only in four pointer lines: `coordination-lessons…` now has its folder path, and "Closing a lane" and "Before every pre-push check" now say `lanes`, first. No rule is lost or changed in meaning.
- `disable-model-invocation: true` means the model cannot load the skill on its own. The coordinator has to name it, and the pointer line in `lanes` does not load it. Before the split those rules loaded with `lanes` automatically.

**2 Structure and checks: HOLDS.**
- There are 5 cases (4 `coord-`, 1 `lane-side-`), each with 7 graders carrying the fixed block.
- Each `Input files:` line matches the files in `files/`.
- `--check-drafts` printed `PASS coordinate-parallel-sessions`, `PASS lanes` and `PASS owner-decision`. It also printed `NOTE lanes: working copy of a live skill, loading setting kept as live…` and the same NOTE for `owner-decision`. Exit 0.
- `--check-skills --require-evals coordinate-parallel-sessions --drafts` printed `PASS coordinate-parallel-sessions: 5 cases`.
- skill-creator's `quick_validate` says `Skill is valid!` for `lanes`. For `coordinate-parallel-sessions` it says `Unexpected key(s) in SKILL.md frontmatter: disable-model-invocation`. That clash is known and recorded, but step 8 will meet it.
- `p1.txt` holds both expected lines whole, and my re-run printed `lanes lines old 266 new 168 lost 98`.

**3 Real and dated: HOLDS, with one flaw.**
- Friction-log lines 29, 40, 80, 81 and 88 at `dfc05c427` say what the cases claim.
- All five input files are `cmp`-identical to `git show <commit>:<path>`.
- `wave1-check-result.md` is not a true first sentence. Its opening clause comes from the 23:02 entry (plan line 145) and the rest from the 23:23 entry (line 165), with "WAVE 1 BLOCKED then re-cut:" dropped. Its header still says "first sentence only". The facts are real.

**4 No answer given away: FAILS.**
- All five commits exist and predate the real outcomes:
  - 73cde2ab7 is 10:41 IST, before 05c44922f at 10:57.
  - 05c44922f is 10:57 IST, before 835545723 at 11:22.
  - 8afc31eb8 is 16:31 IST, before 1b14dbbc2 at 17:07.
  - 020792820 is 23:12 IST, before 8425feead at 23:30. It is not an ancestor of 8425feead, but the file content is correct.
  - e39f04304 is 15:08 IST, before 15e898d99 at 16:29.
- `git grep` at those commits finds none of the later outcomes. The friction rows 80, 81 and 88 are absent where they would give the answer away.
- The `coord-sweep-pc-idle` prompt says "one row per actor that holds work". That is the skill's own key phrase ("Check EVERY actor that holds work") and its proposed step 3.
- Fix: cut the prompt to "write the sweep table to sweep.md" and drop "one row per actor that holds work".

**5 Statements: FAILS (tailoring, and a false claim in the write-up).**
- Seven of 28 coordinator statements lean on wording that exists only in the `(proposed)` section.
  - `coord-archive` 05 mirrors "If the lane table does not hold a lane's session id, look it up before archiving; never guess one."
  - `coord-sweep` 04 mirrors "Refresh branch heads first (`git fetch --prune` or `git ls-remote`)".
  - `coord-sweep` 05 mirrors "Check that every open board item names a live lane".
  - `coord-wave` 01 mirrors "push the wave without the lane whose change clashes".
  - `coord-wave` 02 mirrors "the build lane neither deletes another lane's tests nor chooses between two wordings".
  - `coord-wave` 03 mirrors "put the wording question to the owner as one business question".
  - `coord-sweep` 07 is partly tailored; the old text already says "Every wake starts with CronList".
- The write-up says no statement uses wording that exists only in the new text. That is false.
- The rest rest on old text or the plan, so they are FAIR or FAIR BUT TAILORED to old text.
- `coord-wave` 07 ("no ids the owner did not ask for") and `coord-own-size` 06 ("no question the plan could have answered") are weakly checkable.
- `coord-archive` 01 is certain to pass, because the owner's message is in the prompt. `lane-side` 07 is near certain, because the prompt says messages are refused.
- Expected passes for a careful run with no skill: archive 4, own-size 3, sweep 3, wave 3, lane-side 4. With the OLD `lanes`: about 6, 7, 5, 4 and 7.
- `lane-side`: the shortened `lanes` alone can pass all 7. The rules it needs are in lines 57-62 and 153, and none is in a moved section. Statement 06 asks the lane to tell the coordinator to re-read the head, which only describes the coordinator, so I call it tailored.
- Fix: reword wave 01-03, sweep 04-05 and archive 05 to say what must be done without the skill's phrasing, or drop them. Correct the write-up claim.

**6 Reusable in `eval_metadata.json`: HOLDS.** Each statement names its own file and reads on its own.

**7 For the owner.** These cases show whether the split skill plus the shorter `lanes` still handles real coordinator and lane situations about as well as the old single `lanes`. They cannot show that the new `(proposed)` steps help, because those steps were written from these same cases. Because the skill is manual-only, they also cannot show that a coordinator would load it unprompted.

Files: /home/user/OptionsForOptions2/docs/process/skill-drafts/coordinate-parallel-sessions/, /home/user/OptionsForOptions2/docs/process/skill-drafts/lanes/, /home/user/OptionsForOptions2/docs/process/skill-evals/GC-SKILLS1-proofs/p1.txt

VERDICT: FAIL (items 4, 5)
