# Run method for skill tests (3 runs per case while tuning, 5 for the final unseen score)

Written 7 Dec 2026 (plan section 1). Grading follows `GRADING-STANDARD.md`. Checked against skill-creator's script.
"Sha" below means the long code that names one saved commit.

## 1. Folder layout

```
docs/process/skill-evals/<skill>/iteration-<n>/
  <case-name>/                     any folder name; eval_metadata.json inside is optional
    eval_metadata.json
    with_skill/run-1/  outputs/  grading.json  timing.json
    with_skill/run-2/  ...
    with_skill/run-3/  ...
    without_skill/run-1..3/        (or old_skill/run-1..3/ when the baseline is the live skill text)
```

`scripts/process/skill_eval_run.py` writes each run folder: `outputs/stdout.txt` (the program's answer text),
`outputs/changed-files.txt` (one line per file the run added, changed or deleted against the frozen copy, such as
`file changed by the run: docs/x.md`; so "no file was edited" can be quoted), `outputs/files/` (files the run made or
changed, never skill text), `stream.jsonl` (the program's full result stream, not shown to the grader), `run.json`,
`timing.json`, then `grading.json` (and `grading-2.json` when a second grading was asked for). Beside the run folder,
`attempts-run-<n>.jsonl` holds one line per attempt (outcome, exit code, seconds). `run.json` and `grading.json` carry
`hashes` (sha256 of the prompt, the statement list, the grading standard and every skill file placed; `skill_files` is
`{}` for a run without a skill); `eval_metadata.json` holds the first values. `status --out <iteration>` lists done,
missing and faulty steps and exits 1 if any is not done; `compare-gradings --out <iteration>` prints, per configuration,
how many statements two gradings of the same run scored differently.

The configuration names the scripts accept are `with_skill`, `without_skill` and `old_skill` (there is no
`new_skill`). The skill folder is called `with_skill`; the baseline folder is `without_skill` (no skill) or
`old_skill` (live text: `owner-decision`, `coordinate-parallel-sessions`). The aggregation script quietly accepts a lone folder named `baseline` as the baseline column (labelled 'Baseline');
only the project's spread checker rejects it. So always use `without_skill` or `old_skill`. A folder with `grading.json` directly inside (no `run-N`) counts as
one run: that is the old single-run layout of iterations 1 and 2, readable only with `--runs 1`.

## 2. The two commands

```
python /root/.claude/skills/synced/cf744e36-6eba-42aa-a542-9294dcadc19b_beedd636-c465-4e7e-bdb4-5fab4f7a67e2/skill-creator/scripts/aggregate_benchmark.py docs/process/skill-evals/<skill>/iteration-<n>
python scripts/process/skill_eval_spread.py docs/process/skill-evals/<skill>/iteration-<n>
```

The first writes `benchmark.json` and `benchmark.md` (the viewer reads them). It reads only the `summary` block of
each `grading.json` (passed, failed, total, pass_rate); with no `summary` it shows 0%. The script's own `grade` step writes it, counted from the statements (a summary the grader sends is only checked against it).
The second is the project's check and decides. It expects exactly 3 runs per configuration (`--runs 5` for the final
unseen score; `--runs 1` reads an old folder). It exits 2 and names the file when a run folder or `grading.json` is
missing, a run number is skipped, there are more runs than expected, `passed` is not true or false, or `summary` is
missing or disagrees with the statements.

## 3. Reading the numbers

Per case and overall, per configuration, the checker prints the `mean` (passed statements over all statements, so the
order or numbering of runs changes nothing), the `lowest` and `highest` run, and an `error`: how far the mean could
plausibly move if the same runs were repeated. For each case it takes how much that case's run pass rates vary, then
combines the cases weighted by their share of the statements. The error of a lead (skill mean minus baseline mean) is
the two configurations' errors combined (square root of the sum of squares). Two errors is the margin used below.
It also prints a table per statement (runs passed with the skill out of the runs, the same for the baseline) and
how many statements are better, equal or worse with the skill. `cases with gap shown: <k> of <n>` counts the cases
whose gap is larger than two errors of that gap. After it come the recorded timeouts, turn-limit hits, redos and quote
misses per configuration (`not recorded` when the run folders do not hold them; a `--force` rerun is not counted as a redo), then per
configuration: `quote misses first`, the `permission denials` count, the `absent passes` count (statements passed
by the `ABSENT:` form, for a person to read), the with-skill runs that did not load the skill (`skill_loaded` false,
each run named) and the runs with containment off (each named). With `--bar` or `--rule` the exit is 2 when a
with-skill run did not load the skill (unless `--allow-unloaded`) or a run had containment off (unless
`--allow-uncontained`); an allowance is printed in the output. Also the hashes it compared.
It stops with exit 2 when the statement lists, or the recorded hashes of the skill files, prompt, statements and
grading standard, differ between runs of one case and configuration (`--allow-unhashed` for old folders; it is printed).
`--cases-root` (the case folders with their `case.yaml`) is required for `--bar` and `--rule`: it stops when the cases
run differ from the cases there, when a case has no configuration folder, or when cases use different configuration names.
(`benchmark.md` averages per-case rates, so it can differ by a point or two; report the checker's and say so.)

## 4. The rule: a result counts only when two errors do not change it

A statement such as "the mean is at least 0.80" is `met` when the mean minus two errors is still at least 0.80, `not met`
when the mean plus two errors is still below it, and `not shown` in between: the runs cannot tell, and the packet says so
and never rounds up. The same test applies to the lead. The comparison is exact (no rounding): a value exactly two errors
above the line is `met`. With one run no error exists: `not shown (only 1 run)`.
Worked example: skill mean 0.90 with error 0.0167 and lead 0.34 with error 0.024. Bar 0.80: 0.90 - 0.033 = 0.867, met.
Bar 0.95: 0.90 + 0.033 = 0.933 is below 0.95, `not met`. Bar 0.90: 0.867 is below it and 0.933 above, `not shown`.
`--bar 0.80 --lead 0.20` applies this to the overall mean and the lead. `--rule owner-decision` (overall mean 0.80; lead 0.20
on `away` cases; at least 2 `everyday` cases whose mean difference is not below 0, each difference and its band printed)
and `--rule coordinate` (`coordinator` cases: mean 0.80 and lead at least -0.05; `helper` case: with-skill mean 0.80, a
number the main session fixed under the owner's instruction A9; `--lanes-lines-saved N` at least 80) read `kind:` from each
case's `case.yaml`. Lines saved are counted by the person: `wc -l` of the live `lanes/SKILL.md` minus the draft's.
Runs: tuning on open cases uses 3 runs; the final unseen score uses 5 runs per case per configuration (`--runs 5`),
because a skill truly at 0.90 is shown met about 71 times in 100 with 5 runs against 21 under the earlier rule with 3 (modelled, see `REVIEW-2026-12-07.md`).
After the 5-run score, one run per case per configuration is graded a second time by another grader call; the report
gives the count of statements graded differently (the script that runs it belongs to `skill_eval_run.py`; this
document only requires the count and that the first grading stays the one scored).
The stop rule "a loop gains less than two errors of the mean" is read by a person from two `spread` outputs (the
earlier loop and the later one); no script computes it.

## 5. A run in a frozen copy of the project

`python scripts/process/skill_eval_run.py run ...` does this, in this order:
1. Commit: from the case (SOURCE.md line "Frozen commit", "Task set at commit", "checkout at" or "Frozen copy for the
   runs: commit"; or `frozen_commit` in case.yaml). `--commit` is only for a case naming none; a differing one stops
   the run (exit 2); `plan --list-commits` lists them.
2. Texts: the statement of each grader file is the text before its first blank line; what follows must start with
   `Kind:`, `Class:` or `Evidence` (real-record notes, never shown to a grader or written to a result), anything else
   stops the run. The script takes sha256 of the prompt, the statements and the grading standard; a later run of the
   same case (or `grade`) with a different value stops (exit 2), as does a different set of skill files placed in the
   same case and configuration. `grade` also checks `git diff --quiet <frozen sha> -- <case>/graders` when the case folder
   or its skill folder holds `FROZEN.md`, and fails when `git ls-files -o --exclude-standard -- <case>/graders`
   lists an untracked file.
3. Copy: `git archive <commit> | tar -x` into a new random folder `<scratch>/<8 hex>/w` (default scratch
   `/var/tmp/skill-eval`, outside everything that is hidden; the folder name holds neither case nor configuration; an
   `owner.json` beside it records the process id and start time). Delete `docs/process/skill-evals-unseen/`,
   `docs/process/skill-drafts/`, `docs/process/skill-evals/`.
4. Skill by configuration, never editing the live folder. with_skill: only the allowlist of `--skill-dir` is placed:
   SKILL.md, `scripts/`, `references/`, `assets/` and files SKILL.md names by relative path or by repo-root path
   (`.claude/skills/<x>/...`, `docs/process/skill-drafts/<x>/...`); never `cases.md`, `OWNER-PACKET.md`, `evals/`,
   caches or `.git`. without_skill: the skill's folder is removed from the copy. old_skill: the copy keeps the version in
   the frozen tree unless `--skill-dir` gives today's live folder. `--extra-skill-dir name=path` places a second skill;
   `plan` gives the baseline configurations `--old-extra-skill-dir name=path` instead. Skills that replace a live skill
   (`coordinate-parallel-sessions` also replaces `lanes`; `owner-decision` replaces itself) are checked by content: a
   baseline's placed SKILL.md must equal `git show HEAD:.claude/skills/<name>/SKILL.md`, a with-skill one must differ;
   otherwise exit 2. Skill names are plain names (no `/`, no `..`).
5. The case's `place-files.sh` runs in the copy; then `git init` and ONE commit (no history), branch `main`: this is
   the base commit against which changed files are listed. A case that has `copy-refs.txt` gets a copy with history
   instead: the frozen commit and everything before it is fetched into the copy as `refs/remotes/origin/main`, and
   `main` is a child of it. The child commit holds the placed files and the deletion of the hidden folders, so
   `main` = `origin/main` plus the placed files, `git merge-base main origin/main` is the frozen commit, and `git cherry
   origin/main <ref>` works. Guard, before the child commit is made: if any commit in the frozen commit's history touches
   `docs/process/skill-evals-unseen/`, `docs/process/skill-drafts/` or `docs/process/skill-evals/`, the run stops (exit
   2) and names the first such commit. run.json records `history: {origin_main: <sha>, commits: <n>, guard: ok}`
   (`null` for a case without copy-refs.txt). The refs of step 6 are still checked on their own. The cost is a larger
   copy (about 80 to 150 MB for the audit cases, against a few MB without history).
   A case whose frozen commit is the tip of a branch can instead set two keys in `case.yaml`: `copy_branch: <name>`
   and `copy_base: <sha>`. The copy then has the real history and no made-up commit: HEAD is the real frozen commit
   checked out under the branch name, `main` is the real base commit, and so `git rev-list --count main..HEAD` is the
   real number of commits on the branch. The placed files (case inputs, the skill) stay untracked in the working tree,
   and the list of changed files leaves them out, so only the run's own work is listed. Only one key, `main` as the
   branch name, a base that is not an ancestor of the frozen commit, or the keys together with `copy-refs.txt` stop the
   run (exit 2). The hidden-folder guard above covers every commit reachable in the copy. run.json records
   `history: {branch, base, commits, base_tree, guard: ok}`. Without the keys, the behaviour above stays.
6. If the case has `copy-refs.txt`: line 1 `main <commit>` must be the frozen commit; each other line is
   `<ref in the main repository> <ref name in the copy>`; the object is fetched by sha, named, and no remote is left.
   A ref with a commit dated after the frozen commit, or with a frozen folder in its tree, stops the run (exit 2)
   unless `--allow-leaky-refs` is given; the facts per ref are in run.json. Refs bring their own history.
7. `claude -p` runs inside the copy in its own process group: prompt on standard input, `--model claude-sonnet-5-5`,
   tools and turns from the case, `--output-format stream-json`, `WebFetch` and `WebSearch` off. Environment is an
   allowlist (PATH, HOME, LANG, LC_*, TERM, proxy and certificate variables; names passed with `--pass-env` are recorded);
   TMPDIR and XDG_STATE_HOME point at private folders of the run; no token is passed. Containment: the call (and the
   grader's call) runs under `unshare --mount --propagation private --pid --fork --mount-proc`: a private mount
   namespace and a private pid namespace with its own `/proc`. Hidden by an empty tmpfs: the main checkout, the
   repository, `/tmp/claude-0`, `$HOME/.claude/projects`, the iteration folder and the cases root (when it lies outside
   the checkout, so the other cases and their graders too), and the whole scratch root except the run's own work
   folder (the run's folder is bound to a stash beside the scratch root, the root is hidden, the folder is bound
   back), so a parallel run's copy cannot be listed. With the pid namespace the call sees only its own processes:
   `/proc/<pid>/root` of the host and `/proc/<ppid>/environ` (credential names) are gone. The call runs with the
   every capability dropped (t7: `setpriv --no-new-privs --bounding-set -all --inh-caps -all --ambient-caps -all`;
   CapBnd, CapInh, CapPrm, CapEff and CapAmb are all 0 in `/proc/self/status`), so even as root it cannot `umount` a
   mask, cannot mount, cannot `mknod`, cannot read raw devices or trace a process, and cannot undo the masks by a new
   user namespace. `/dev` is replaced by a tmpfs holding only `null zero random urandom tty full` (bound from the
   host), the `fd stdin stdout stderr` links and an empty `shm`; `cat /dev/vda` fails. The runner uses pipes, so no
   `/dev/pts` is given. Still reachable: local sockets, and the network (not stopped). If the namespace cannot be built, or something the call needs lies
   under a hidden folder, the run stops (exit 2) unless `--no-contain` is given; that choice is recorded in run.json
   (`containment.on`) and `spread` refuses a gated read of it unless `--allow-uncontained`. A call that passes
   the timeout has its whole process group killed. Once the stream's result event has arrived the timeout no longer
   applies: the call and any leftover process it started get 10 s (`--result-grace`), then the whole process group is
   killed, and the outcome comes from the result event (step 8), not from the exit.
   Broad mask (t6): inside the namespace `/var/tmp`, `/tmp`, `/home`, `/root` and `/opt` are each replaced by an
   empty tmpfs; only these come back (bound from a stage folder moved into place): the run's own work folder, the
   runner command and its interpreter (under `/opt` the whole toolchain folder, e.g. `/opt/node22`,
   `/opt/claude-code`), and only these files of the Claude config (t7; not the whole of `$HOME/.claude`, so its
   `projects`, `sessions`, `session-env`, history, `skills` and `plugins` are not there): `$HOME/.claude.json` and
   `$HOME/.claude/` `settings.json`, `settings.local.json`, `.credentials.json`, `policy-limits.json` (with its
   `.signature.json` and `.stamp.json`), `remote-settings.json` (with `.synced-at`) and `launcher-settings.json`
   (`CLAUDE_CONFIG_FILES`). t8 adds two more read-only file binds (the first real run failed in 0.8 s with
   "Not logged in" and "Ignoring extra certs ... No such file"): the CA bundle file named by `NODE_EXTRA_CA_CERTS` /
   `SSL_CERT_FILE` (`/root/.ccr/ca-bundle.crt`; the file only, not `/root/.ccr`) because the proxy's certificate is
   checked from it, and the login token `/home/claude/.claude/remote/.oauth_token` (`LOGIN_FILES`; found with
   `strace`, the CLI opens it at start, `.api_key` is absent; `.session_ingress_token` is not needed). Neither
   holds a repo or grader, so the scan still passes. `claude --version` opens none of them; the list is the settings, credentials and policy
   files a headless call reads, and the call creates its other state fresh on the tmpfs. Likewise t7 replaces `/mnt`,
   `/srv`, `/media`, `/usr/local/src` and `/var/lib` (only `/var/lib/ca-certificates` and `/var/lib/ccr-ca-store`
   come back) by empty tmpfs. So a full clone under `/var/tmp/<name>` or `/tmp/<name>` (graders, the unseen folder)
   or a bare clone in `/srv` is not there to find. The call starts again from its work folder looked
   up afresh, so `..` cannot lead back into the unmasked tree. Before the call a scan inside the same namespace
   (`find /`, 30 s cap; only `/proc` and `/sys` skipped; run as root with its capabilities kept, so it reads at least
   all the call can) refuses on any of: a `.git` folder or file, or a bare-repository shape (a `HEAD` file whose
   folder holds `objects` and `refs`), anywhere, except the `.git` of the run's own copy; a name matching
   `grader*` or `skill?evals?unseen*` in any letter case, as folder, file or link; a `*.bundle` file; a `*.tar*` file
   named like the repository. Any exit status of `find` but 0 (a read error, the time cap) also stops the run, with
   the `find` stderr in the FAULT line. run.json records `scan_clean: true` (null with `--no-contain`). A clone in a
   folder that is neither masked nor bound back is not hidden: the scan finds it and the run refuses to start.
   Known limit: the scan runs once before the call starts; a repository that appears inside the namespace later
   (a mount or a write by the call itself) is not seen. The masks (and the dropped capabilities, so the call cannot
   mount) are what cover that gap.
   run.json also names the setting `skill_in_program_list` (was `skill_listed_in_session`; `spread` reads both).
8. The turn cap (`max_turns`, `--max-turns`) counts model messages (assistant messages in the stream), not tool
   round trips; run.json records both `num_turns` (the program's count) and `model_messages` (counted from the stream).
   Outcome class, from the program's own result: `finished` (result `success`, whatever the exit code: a leftover
   child that kept the process alive does not turn it into `timed_out`), `turn_limit` (the program exits 1
   with `error_max_turns`: graded as it stands with the note "run reached its turn limit"), `timed_out` (graded with
   the note "run timed out"), or `error` (exit 1 of the script; run it again; every attempt is a line in
   `attempts-run-<n>.jsonl`, and after 3 failed attempts the script refuses with exit 2). run.json also records whether
   a with-skill run loaded the skill (`skill_loaded`: a Skill tool call naming it, or a `<command-name>` expansion of it in
   the stream), the skills loaded, and denied tool calls. Manual-start skills (SKILL.md front matter
   `disable-model-invocation: true`) are injected by the tool (owner, 8 Dec 2026, Q2; GC-SKILLS2 t10), because `/name`
   does nothing in a headless run (a real stream, 8 Dec 2026, shows no expansion, no Skill call). The tool does what the slash
   command does interactively: it puts the SKILL.md body (front matter removed) before the case prompt, in a fixed wrapper:
   `The user started the skill /<name>. Its instructions follow between the markers.\n<<<SKILL <name>\n<body>\nSKILL>>>\n\n<case prompt>`.
   This applies to with_skill and old_skill runs, for the skill under test and then each manual-start `--extra-skill-dir`
   skill, in order. run.json records `skill_start: "injected"`, `skill_injected_sha256` (hash of the injected body; the
   per-skill hashes are in `skill_injected`), `skill_loaded: true`, `skill_loaded_evidence: "injected by the tool"`, and
   `sent_prompt_sha256` (hash of what was sent, every run). Old run.json fields (`skill_started_by_name`,
   `skill_use_unproven`) are still read by `skill_eval_spread`. eval_metadata.json holds the CASE prompt (prompt.md text)
   and commit; every run, whatever it sends, is compared to that, so configs with different sent prompts do not fault and
   a changed prompt.md or commit does. Auto skills and without_skill runs get the case prompt as it is. The outputs are built in a staging folder; a `--force` run replaces the earlier run only after its call returned
   (an erroring forced run leaves the old one). The copy is deleted at once unless `--keep-copy`. A failed run is never
   graded (`grade` exits 2).
9. `grade` gives a second Sonnet call a request built inside the script, with `./statements.md` (statement sentences
   only), `./task.md`, `./GRADING-STANDARD.md` and a neutral copy of `outputs/` (no configuration name in its path), in
   the same containment. Before the call the script also writes `./facts.md` into that folder: for each backticked
   path and each hex id of 7 to 40 characters in the answer files, one line "exists at the frozen commit: yes | no"
   (a path is looked up in the frozen commit's tree, an id must be an ancestor of the frozen commit; an unknown id is
   "no"; the check only reads the main repository). It lists nothing later than the frozen commit and never the case's
   graders, SOURCE.md or the hidden folders. The grader brief says to use it for any clause about whether a path or
   commit exists, and its hash is stored in `grading.json` under `hashes.facts`. The grader replies as text, by statement number: `{"expectations": [{"n": 1, "passed": true,
   "evidence": ["quote", ...]}], "notes": []}`; the script fills in the statement text. Evidence may be a list; each
   quote must be found in the body of an output file (never in the script's file headers) after folding case, `*`, `_`,
   backticks, curly against straight quotes and dashes, and have at least 3 words (split on spaces and `/ . : ,`, so `a/b.py:3` is 4) or be 20 or more characters long. A pass with a missing quote is
   asked of the grader once more (the whole reply); a pass still missing is scored as a fail and counted in
   `summary.quote_misses` (`quote_misses_first` counts the first reply). An `ABSENT: <words>` entry counts only for a
   statement whose grader file carries the line `Check: absence` (the script gives the grader a flag "this statement
   asks for an absence", never the line); for any other statement it is a quote miss. The words must be at least 2, or
   one path-like token of at least 8 characters, and occur in no answer file body; the words stay in `grading.json`
   for a reviewer, and `summary.absent_passes` counts such passes. The script cannot judge whether they were the
   right words. The grader may also quote lines of `changed-files.txt`. Empty output (only the changed-files
   list) fails all statements. `grade --second` writes `grading-2.json` beside `grading.json`, same rules and a fresh
   call.

## 6. Freezing the statements (two commits)

A statement passable by copying later skill wording is rewritten once, before freezing, by a helper that has not seen the revised skill text.
The scripts do the bookkeeping: `skill_eval_run.py` only *checks* `FROZEN.md` (`grade` compares the graders with the
frozen commit); `skill_eval_run.py freeze --cases-root <folder> --out <FROZEN.md>` writes it: the current commit sha, the
date and the sha256 of every grader file and `case.yaml` under the root, and it refuses (exit 2) when any of those files
is modified, staged or untracked. The spread checker compares the recorded hashes. The freeze happens after this change
of method, not before.
1. Commit one holds only the open cases' statement files. Its sha and date go in
   `docs/process/skill-drafts/<skill>/evals/FROZEN.md`.
2. Commit two holds only the unseen cases' statement files (in each case folder: `case.yaml` and `graders/*.md`). Its
   sha and date go in `docs/process/skill-evals-unseen/<skill>/FROZEN.md`, inside the folder the rewriter may not open.
3. After each commit, any edit to a frozen statement voids the score; a needed change becomes a new case, never an edit.

## 7. What this design can and cannot support

It supports one claim: on these unseen cases, with this grader, the skill's answers pass more statements than the
baseline, and by how much across reruns. It cannot support more:
- Two to four cases do not measure how results differ from case to case; the error covers reruns, not a new case.
- Statements are coarse: one statement of 16 is 0.0625, so a single statement can move a case by that much.
- Grader disagreement is not in the error; the second grading above measures it separately.
- The overall number can show a gap that no single case shows; read the per-case lines beside it.

## 8. After a second failed check (owner's rule, 7 Dec 2026)

A serious finding (a leak, a false event or fact, a statement that cannot be graded, a wrong result from a script) goes
to the owner with options. When only small, exactly-worded corrections remain, the builder applies that written list
and a checker confirms that only the listed lines changed; that is not a new review. If the corrections change more than
about 5% of the item or add material beyond the list, that new material gets its own scoped check.
Source list for this rule: `docs/process/research-review-round-limit-2026-12-07.md`. Sources: Google's code review guide (approve with comments); NASA software handbook SWE-119 (all major defects
resolved); Wiegers (re-inspect when about 10% is modified). No published source caps the number of rounds.

## 9. Feedback loop (owner, 8 Dec 2026)

Owner: "approve the skill as it is, and whenever a new issue comes we can use that to update the skill and keep on
improving". Accepted in a gated form; tool `scripts/process/skill_feedback.py`, draft skill
`docs/process/skill-drafts/skill-feedback-loop/SKILL.md`.
1. Capture: a live skill that fails in real use (owner correction, a red check, a wrong output) becomes a new open case
   `docs/process/skill-drafts/<skill>/evals/fb-<date>-<slug>/` (`kind: open`, `source: feedback`, task prompt, inputs in
   `files/`, what happened and what should have happened in `expected_outcome`, the frozen commit). A friction-log row
   is added. Its `graders/` holds a TODO: the statements are written by someone who does not shape the skill.
2. Draft: a helper drafts a fix from general rules only (never the case's figures, names or ids) and the candidate is
   run on all the skill's open cases, old and new, `--runs 3`, into a new iteration.
3. Gate: `skill_feedback.py gate --before <iteration of the live skill> --after <iteration of the candidate>
   --new-case <case>`. FAIL (exit 1) discards the candidate when the new case's mean does not rise by more than two errors
   of the difference (the error definition of section 4), when any old case's mean falls at all (owner rule: keep every
   old case at least as good; no noise allowance), or when a statement that passed in every run now fails in any. Exit 2
   when a case has fewer than 3 runs or unequal run counts, statement texts differ between runs, the frozen commit or
   grading hashes differ, a run did not finish, or `skill_loaded` is not true ("use not proven"). PASS (exit 0) only sends the candidate to the owner; it goes live after the owner's yes.
4. Unseen cases are untouched: never read, never used to draft or gate; they give verdicts only (section 7). The tool
   refuses any path under `skill-evals-unseen`. A case from feedback joins the open set only, so the open set grows
   and the unseen set stays as frozen.
