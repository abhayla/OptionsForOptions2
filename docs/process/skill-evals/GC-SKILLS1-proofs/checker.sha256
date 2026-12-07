Verifier: verifier 2026-12-07 00:53 IST; built nothing in this task
7f09850bb6a194ff31f9b957b8de094be7d7ac5c10c764f22e84b868f50ff40c

All planted-fault scripts are in /tmp/claude-0/s/959783440651/scratchpad/s02-verify2/ (plant3.py to plant7.py). Each plant ran on a throw-away git repo built with the test file's `Fx` helper. Each had a valid control ledger that gave `LEDGER COMPLETE` first.

| Claim | Command / attack | Result line | Verdict |
|---|---|---|---|
| 1. HEAD is acf63c864; the two commits change only the three files | `git rev-parse HEAD`; `git diff --name-only HEAD~2 HEAD` | acf63c8648b0b930a24f14600ea6c2ecd06ed31d; the three named files only | HOLDS |
| 1. Standard library only | import scan of the checker | sys, hashlib, pathlib, json, re, subprocess | HOLDS |
| 1. Tests green, nothing skipped | `python -m pytest tests/hooks/test_goal_ledger_check.py -q -p no:cacheprovider -rs` | `85 passed in 10.24s` (no skipped line) | HOLDS |
| 1. ruff clean | `ruff check` on both files | `All checks passed!` | HOLDS |
| 2a. DECLINED on u1 (u2-u8 N/A, u9 DONE) | Control gave exit 0. Then, one at a time: empty proof, empty built, builder equal to verifier, no `u1-verify.md`, `cases-found.md` of 1 byte and of 199 bytes, `cases-found.md` untracked, `cases-found.md` missing from the evidence cell | Each gave exit 1 with its own FAULT line, e.g. `FAULT u1: ...cases-found.md is shorter than 200 bytes` and `...is not tracked by git` | HOLDS |
| 2b. Result is a substring or under 8 characters | `result c3` against the line `result c3 ok`; results of 6 and 7 characters; an 8-character result | Substring: `not found ... as a whole line`. 6 and 7 characters: `shorter than 8 characters`. 8 characters: exit 0 | HOLDS |
| 2c. Step 6, c6 DONE and c6 DECLINED | Final iteration with 2 case folders (also with iteration-1 at 2); 1 folder; a grading.json with 2 expectations (one case, all cases); iteration-2 missing a case that iteration-1 holds; no baseline grading.json (c with without_skill, q with old_skill); no baseline folder; no with_skill grading.json; metadata-only fake case folders | Exit 1 in each: `holds 2 case folders, needs at least 3`; `needs at least 3 expectations`; `dropped case folders held by iteration-1: case-4`; `grading.json missing ... without_skill`. A DECLINED row with 3 real cases gave exit 0 | HOLDS |
| 2d. `<id>.txt` or `<id>-verify.md` untracked | Untracked c3.txt, c3-verify.md and s01.txt; untracked evidence file | `FAULT c3: proof output file ... is not tracked by git`; same for the verify file | HOLDS |
| 2e. p6 DONE with a bad lanes draft, or a bad header sha | Lanes draft empty, 50 lines, 99 lines, untracked, no front matter, `name: lanesx`, `name: lanes` in the body or after the closing `---`; header sha of 7 characters, a non-commit, absent | Exit 1 each: `needs a ---front matter block holding name: lanes`, `must have at least 100 lines`, `is not tracked by git`, `header sha must be a full 40-hex commit id`, `is not a commit holding ...`. Bar edges: a loss of 79 lines gives `disagrees`, a loss of 80 gives exit 0 | HOLDS |
| 3. Regression | Valid ledger; one TODO row; IN PROGRESS; missing id; extra id; repeated id; N/A on c2; benchmark.json 0.05 off (with_skill and baseline); 0.01 off; missing benchmark key; s60 BLOCKED-OWNER with 5 and 3 words | Valid: `LEDGER COMPLETE`, exit 0. TODO: exit 1, no FAULT. The rest: exit 1 with the right FAULT. 0.01 off: exit 0 | HOLDS |
| 4. Real ledger | `python scripts/process/goal_ledger_check.py /home/user/OptionsForOptions2/docs/process/GC-SKILLS1-ledger.md --root /home/user/OptionsForOptions2; echo rc=$?` | `LEDGER OPEN: DONE=2 ... TODO=80 ...`, no FAULT line, rc=1. My own status-column count: 2 DONE and 80 TODO. `checker=` equals the `sha256sum` value above | HOLDS |
| 5. s02.txt | `cat` of the file | Holds `63 failed in 4.86s` and `18 failed, 67 passed` (red), `85 passed in 9.81s` (green, matches my run), and the `LEDGER OPEN: DONE=2 ... TODO=80` line | HOLDS |

Remaining weaknesses that still give `LEDGER COMPLETE` without the work. I ran each one and got exit 0, except where noted.
1. "Tracked" means in the git index, not committed. Changes only staged, or files edited after the commit, still complete. The checker reads the working tree.
2. One 1-byte tracked file can serve as the evidence file for all 82 rows.
3. The header sha can be any commit holding `.claude/skills/lanes/SKILL.md`, including an older, longer one. The p-bar line loss can be inflated this way, and the sha is not tied to the s01 base.
4. If a `run-*` folder exists, a top-level `grading.json` in the same config folder is ignored. A failing grading can be hidden this way.
5. Grading content is not checked beyond 3 or more dict entries per file. Three identical expectations pass, and the grading files are builder-written.
6. Step 7 `N/A` accepts `disable-model-invocation: true` in a draft of any skill, not only l and m. The draft need not be tracked (not run; read from the code, `manual_only` has no tracked check).
7. The result line only needs to appear in the builder-written `<id>.txt` (8 or more characters). The command is never re-run, and the `-verify.md` body is never checked beyond its first line.
8. `BLOCKED-OWNER` on s60 counts as not open, so the ledger can complete with the owner step unanswered. This is probably intended by the spec.

Other findings: the checker prints no traceback on any input I tried.

NOT RUN: a ledger with an unrelated markdown table below the main one, and a hand-edited ledger with a BOM on its first line.

VERDICT: PASS
