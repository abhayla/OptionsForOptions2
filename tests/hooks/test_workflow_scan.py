"""workflow_scan: friction-log states, commit-shape normalisation, skill cap, draft standard, outputs, exit codes."""
# ruff: noqa: S603, S607, PLR2004  (tests run git and python by fixed argument lists; small literal counts)
import json
import pathlib
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest

pytestmark = pytest.mark.repo_scan  # the file reads the real repo and globs trees

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "workflow_scan.py"
sys.path.insert(0, str(REPO / "scripts" / "process"))
import workflow_scan as ws  # noqa: E402

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
HEAD = "| Date | Who | What | How | Cost | Class | Status |\n|---|---|---|---|---|---|---|\n"


def row(date="2026-11-27", cls="repeat by hand", status="new"):
    return f"| {date} | me | something | 2 | 5 min | {cls} | {status} |\n"


def write_log(root, text):
    f = root / "docs" / "process" / "friction-log.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def test_every_status_and_text_after_status(tmp_path):
    write_log(tmp_path, "intro\n\n" + HEAD + row(status="new") + row(status="new (owner approval for x)", cls="wait")
              + row(date="2026-12-05", status="recommended") + row(status="decided: do")
              + row(status="decided: not now") + row(status="done (rule in place)") + row(status="mitigated; later")
              + row(status="newish") + row(status="paused") + row(status="new[x]"))
    log = ws.parse_log(tmp_path, NOW)
    assert log["state"] == "stated"
    assert log["by_status"] == {"new": 3, "recommended": 1, "decided: do": 1, "decided: not now": 1, "done": 1,
                                "mitigated": 1, "unknown status": 2}
    assert (log["new"], log["unknown"], log["unprocessed"]) == (3, 2, 5)
    assert log["new_by_class"] == {"repeat by hand": 2, "wait": 1}
    assert log["oldest_new_days"] == 9
    assert "2 unknown status" in ws.summary_line(ws.scan(tmp_path, NOW))


@pytest.mark.parametrize("age,old", [(7, False), (8, True)])
def test_exactly_seven_days_is_not_old(tmp_path, age, old):
    d = (NOW.date() - timedelta(days=age)).isoformat()
    write_log(tmp_path, HEAD + row(date=d))
    assert ws.scan(tmp_path, NOW)["old_new_rows"] is old


def test_unparsed_row_reported_not_dropped(tmp_path):
    write_log(tmp_path, HEAD + row() + "| 2026-11-27 | only | three |\n")
    log = ws.parse_log(tmp_path, NOW)
    assert (log["state"], log["rows"], log["unparsed"]) == ("ambiguous", 1, 1)
    assert log["unparsed_lines"] == [4]
    assert "1 unparsed rows" in ws.summary_line(ws.scan(tmp_path, NOW))


def test_missing_file_empty_table_and_no_table(tmp_path):
    assert ws.parse_log(tmp_path, NOW)["state"] == "absent"
    write_log(tmp_path, HEAD)
    assert ws.parse_log(tmp_path, NOW)["state"] == "empty"
    write_log(tmp_path, "no table here\n")
    assert ws.parse_log(tmp_path, NOW)["state"] == "not found"
    assert "friction log not found" in ws.summary_line(ws.scan(tmp_path, NOW))


def test_undated_new_row_counted_and_flagged(tmp_path):
    write_log(tmp_path, HEAD + row(date="soon"))
    log = ws.parse_log(tmp_path, NOW)
    assert (log["new"], log["undated"], log["oldest_new_days"]) == (1, 1, None)


@pytest.mark.parametrize("subject,expected", [
    ("Fix #123 abc1234 on 2026-12-01 now", "fix on now"),
    ("Add 3 tests for Parser, the 14 Nov 2026 run of things", "add tests for parser, the run"),
    ("Workflow Scan: one two three four five six seven", "workflow scan: one two three four"),
])
def test_normalise_subject(subject, expected):
    assert ws.normalise_subject(subject) == expected


def test_shapes_need_three_and_skip_merges():
    subjects = ["Fix bug #1 in x", "Fix bug #2 in x", "Fix bug 3 in x", "Other thing", "Other thing",
                "Merge pull request #4 from a/b", "Merge pull request #5 from a/b", "Merge pull request #6 from a/b"]
    assert ws.shapes_from(subjects) == [("fix bug in x", 3)]


def test_git_not_available_states(tmp_path):
    g = ws.git_sweep(tmp_path)  # not a repository
    assert g["state"] == "not available" and g["reason"]


def _commit(repo, msg):
    env = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "-C", str(repo), *env, "commit", "-q", "--allow-empty", "-m", msg], check=True)


def test_git_shallow_clone_uses_present_history_and_says_partial(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    subprocess.run(["git", "-C", str(src), "init", "-q"], check=True)
    for i in range(5):
        _commit(src, f"Bump pin #{i}")
    subprocess.run(["git", "clone", "-q", "--depth", "4", f"file://{src}", str(dst)], check=True)
    g = ws.git_sweep(dst)
    assert (g["state"], g["reason"], g["commits"]) == ("partial", "shallow clone", 4)
    assert g["shapes"] == [("bump pin", 4)]
    rep = {"log": ws.parse_log(dst, NOW), "git": g, "skills": ws.skills_report(dst), "unprocessed": True,
           "files": ws.files_sweep(dst), "old_new_rows": False}
    assert "1 commit shapes repeated 3+ times (partial: 4 commits, shallow clone)" in ws.summary_line(rep)


def test_git_zero_commits_is_not_available(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    g = ws.git_sweep(tmp_path)
    assert (g["state"], g["reason"]) == ("not available", "no commits")


@pytest.mark.parametrize("name,shape", [
    ("brief-W-071-r2.md", "brief w"),
    ("session-handover-2026-12-06-workflow-scan.md", "session handover"),
    ("GC-ICLIVE-A-report-2026-11-24.md", "gc iclive"),
    ("brief-155.md", "brief"),
])
def test_normalise_filename(name, shape):
    assert ws.normalise_filename(name) == shape


def test_file_shapes_on_fixture_tree(tmp_path):
    d = tmp_path / "docs" / "process"
    d.mkdir(parents=True)
    for n in ("brief-W-001.md", "brief-W-002-r2.md", "brief-W-003.md", "session-handover-2026-12-01-a.md",
              "session-handover-2026-12-02-b.md", "lonely-note.md", "ignored.txt"):
        (d / n).write_text("x")
    f = ws.files_sweep(tmp_path)
    assert f["state"] == "stated" and f["files"] == 6
    assert f["shapes"] == [("brief w", 3)]  # two handovers are below the threshold of 3
    (d / "session-handover-2026-12-03-c.md").write_text("x")
    assert ws.files_sweep(tmp_path)["shapes"] == [("brief w", 3), ("session handover", 3)]


def test_file_shapes_empty_and_missing_folder(tmp_path):
    assert ws.files_sweep(tmp_path) == {"state": "not available", "reason": "docs/process missing", "files": 0,
                                        "shapes": []}
    (tmp_path / "docs" / "process").mkdir(parents=True)
    f = ws.files_sweep(tmp_path)
    assert (f["state"], f["files"], f["shapes"]) == ("empty", 0, [])


def test_file_shapes_in_json_summary_and_table(tmp_path):
    d = tmp_path / "docs" / "process"
    d.mkdir(parents=True)
    for i in range(3):
        (d / f"brief-W-00{i}.md").write_text("x")
    j = json.loads(run("--json", root=tmp_path).stdout)
    assert j["files"]["shapes"] == [["brief w", 3]]
    assert "1 file-name shapes repeated 3+ times" in run("--summary", root=tmp_path).stdout
    assert "File-name shapes" in run(root=tmp_path).stdout


def test_git_real_history_counts_shapes(tmp_path):
    env = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    for i in range(3):
        subprocess.run(["git", "-C", str(tmp_path), *env, "commit", "-q", "--allow-empty", "-m", f"Bump pin #{i}"],
                       check=True)
    g = ws.git_sweep(tmp_path)
    assert g["state"] == "stated" and g["shapes"] == [("bump pin", 3)]


@pytest.mark.parametrize("n,state", [(14, "under cap"), (15, "at cap"), (16, "over cap")])
def test_skill_cap_states(tmp_path, n, state):
    for i in range(n):
        d = tmp_path / ".claude" / "skills" / f"s{i}"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("x")
    (tmp_path / ".claude" / "skills" / "no-skill-md").mkdir()
    sk = ws.skills_report(tmp_path)
    assert (sk["count"], sk["state"]) == (n, state)


GOOD = "---\nname: my-draft\ndescription: Use when the thing happens. Does the thing.\n---\n# Body\nOne step.\n"
CASE_TAIL = "the lane brief was rewritten by hand again. Expected with this skill: one command"
CASES = "".join(f"- 2026-11-{d} {CASE_TAIL}\n" for d in ("01", "10", "20"))


def make_draft(root, text=GOOD, cases=CASES, name="my-draft"):
    d = root / "docs" / "process" / "skill-drafts" / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(text, encoding="utf-8")
    if cases is not None:
        (d / "cases.md").write_text(cases, encoding="utf-8")
    return d


def test_draft_pass(tmp_path):
    make_draft(tmp_path)
    assert ws.check_drafts(tmp_path) == [("my-draft", [])]


@pytest.mark.parametrize("text,cases,needle", [
    (GOOD.replace("name: my-draft\n", ""), CASES, "name missing"),
    (GOOD.replace("my-draft", "My_Draft"), CASES, "lowercase"),
    (GOOD.replace("name: my-draft", "name: other-name"), CASES, "does not equal its directory"),
    (GOOD.replace("description: Use when the thing happens. Does the thing.\n", ""), CASES, "description missing"),
    (GOOD.replace("Use when", "I use when"), CASES, "third person"),
    (GOOD.replace("Use when the thing happens.", "x" * 1100), CASES, "max 1024"),
    (GOOD + "line\n" * 500, CASES, "max 500"),
    (GOOD, None, "cases.md missing"),
    (GOOD, CASES.split("\n", 1)[0] + "\n- not a date\n" + "Expected with this skill:\n" * 2, "lists 1 real cases"),
    (GOOD, "".join(f"- 2026-11-0{d} short case text\n" for d in (1, 2, 3)) + "Expected with this skill:\n" * 3,
     "lists 0 real cases"),
    (GOOD, CASES.replace("Expected with this skill:", "Result:"), "Expected with this skill:"),
    (GOOD + "Then push the branch.\n", CASES, "disable-model-invocation"),
    (GOOD.replace("Does the thing.", "Deploys the thing."), CASES, "disable-model-invocation"),
    (GOOD + "See [x](refs/sub/deep.md).\n", CASES, "deeper than one directory"),
])
def test_draft_each_fail_reason(tmp_path, text, cases, needle):
    make_draft(tmp_path, text, cases)
    (_, why), = ws.check_drafts(tmp_path)
    assert why and any(needle in w for w in why) and (len(why) == 1 or "lowercase" in needle), why


def test_draft_reserved_name_and_manual_only_ok(tmp_path):
    t = GOOD.replace("my-draft", "helper").replace("---\n#", "---\n#")
    make_draft(tmp_path, t, CASES, name="helper")
    (_, why), = ws.check_drafts(tmp_path)
    assert why == ["name 'helper' is reserved"]
    ok = GOOD.replace("description:", "disable-model-invocation: true\ndescription:") + "Then push it.\n"
    skill = tmp_path / "docs" / "process" / "skill-drafts" / "helper" / "SKILL.md"
    skill.write_text(ok.replace("my-draft", "ok-name"))
    (_, why), = ws.check_drafts(tmp_path)
    assert why == ["name 'ok-name' does not equal its directory 'helper'"]  # the risky word is no longer flagged


def test_draft_one_level_reference_ok(tmp_path):
    make_draft(tmp_path, GOOD + "See [x](refs/one.md).\n")
    assert ws.check_drafts(tmp_path) == [("my-draft", [])]


def run(*args, root=None, env=None):
    cmd = [sys.executable, str(SCRIPT), "--root", str(root or REPO), *args]
    return subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)


def test_cli_check_drafts_exit_codes(tmp_path):
    r = run("--check-drafts", root=tmp_path)
    assert (r.returncode, r.stdout.strip()) == (0, "no drafts")
    make_draft(tmp_path)
    r = run("--check-drafts", root=tmp_path)
    assert (r.returncode, r.stdout.strip()) == (0, "PASS my-draft")
    make_draft(tmp_path, GOOD.replace("my-draft", "bad"), None, name="bad")
    r = run("--check-drafts", root=tmp_path)
    assert r.returncode == 1 and "FAIL bad: " in r.stdout and "PASS my-draft" in r.stdout


def test_cli_summary_one_line_and_json(tmp_path):
    write_log(tmp_path, HEAD + row(date="2026-11-27") + row(date="2026-12-01", cls="wait"))
    r = run("--summary", root=tmp_path)
    assert r.returncode == 0 and len(r.stdout.strip().split("\n")) == 1
    assert r.stdout.startswith("Workflow scan: 2 log rows unprocessed (oldest ")
    assert "1 repeat by hand)" in r.stdout and "0 drafts awaiting the owner, skills 0 of 15." in r.stdout
    j = json.loads(run("--json", root=tmp_path).stdout)
    assert j["log"]["new"] == 2 and j["skills"]["cap"] == 15


def test_clean_summary_says_nothing_waiting(tmp_path):
    write_log(tmp_path, HEAD + row(status="done"))
    assert "Nothing waiting." in ws.summary_line(ws.scan(tmp_path, NOW))


def test_internal_error_exits_3_one_line(monkeypatch, capsys):
    def boom(*_a, **_k):
        raise RuntimeError("boom")
    monkeypatch.setattr(ws, "scan", boom)
    assert ws.main(["--summary", "--root", str(REPO)]) == 3
    err = capsys.readouterr().err
    assert err == "workflow_scan failed: RuntimeError: boom\n"


def test_real_log_counts_match_grep():
    log = ws.parse_log(REPO, NOW)
    text = (REPO / "docs" / "process" / "friction-log.md").read_text(encoding="utf-8")
    expect = sum(1 for ln in text.split("\n") if ln.startswith("|") and ln.rstrip().rstrip("|").split("|")[-1]
                 .strip().lower().startswith("new"))
    assert log["new"] == expect and log["unparsed"] == 0


def test_cases_boundary_two_fail_three_pass(tmp_path):
    two = "".join(CASES.splitlines(keepends=True)[:2])
    make_draft(tmp_path, GOOD, two)
    assert "lists 2 real cases" in ws.check_drafts(tmp_path)[0][1][0] or ws.check_drafts(tmp_path)[0][1]
    (tmp_path / "docs" / "process" / "skill-drafts" / "my-draft" / "cases.md").write_text(CASES)
    assert ws.check_drafts(tmp_path) == [("my-draft", [])]


@pytest.mark.parametrize("n,ok", [(500, True), (501, False)])
def test_body_boundary(tmp_path, n, ok):
    make_draft(tmp_path, "---\nname: my-draft\ndescription: Use when x.\n---\n" + "line\n" * n)
    assert (ws.check_drafts(tmp_path)[0][1] == []) is ok


@pytest.mark.parametrize("text", ["deployed it", "reorder the list", "in order to win", "In Order To win"])
def test_risky_words_are_whole_words_only(tmp_path, text):
    make_draft(tmp_path, GOOD + text + "\n")
    assert ws.check_drafts(tmp_path) == [("my-draft", [])]


def test_risky_word_in_description_trips(tmp_path):
    make_draft(tmp_path, GOOD.replace("Does the thing.", "Merges the thing."))
    assert "disable-model-invocation" in ws.check_drafts(tmp_path)[0][1][0]


@pytest.mark.parametrize("fold", [">", "|", ">-"])
def test_multiline_description_is_read_in_full(tmp_path, fold):
    t = (f"---\nname: my-draft\ndescription: {fold}\n  Use when the thing happens.\n"
         "  It then deletes the thing.\n---\nBody\n")
    make_draft(tmp_path, t)
    assert "disable-model-invocation" in ws.check_drafts(tmp_path)[0][1][0]
    t2 = f"---\nname: my-draft\ndescription: {fold}\n  " + "word " * 300 + "\n---\nBody\n"
    make_draft(tmp_path / "o2", t2)  # a different root, so the draft folder is made once per tree
    assert any("max 1024" in w for w in ws.check_drafts(tmp_path / "o2")[0][1])


LEDGER = "| shape | kind | verdict | date |\n|---|---|---|---|\n"


def test_ledger_hides_reviewed_shapes_everywhere(tmp_path):
    d = tmp_path / "docs" / "process"
    d.mkdir(parents=True)
    for i in range(3):
        (d / f"brief-W-00{i}.md").write_text("x")
        (d / f"handover-{i}.md").write_text("x")
    (d / "workflow-scan-reviewed.md").write_text(
        LEDGER + "| brief w | file | not a workflow: one brief per work item | 2026-12-06 |\n"
        "| bump pin | commit | not a workflow | 2026-12-06 |\n")
    rep = ws.scan(tmp_path, NOW)
    assert [s for s, _ in rep["files"]["shapes"]] == ["handover"]
    assert "1 file-name shapes" in ws.summary_line(rep)
    (d / "workflow-scan-reviewed.md").write_text(LEDGER + "| brief w | file | x | 2026-12-06 |\n"
                                                  "| handover | file | x | 2026-12-06 |\n")
    rep = ws.scan(tmp_path, NOW)
    assert rep["files"]["shapes"] == [] and rep["unprocessed"] is True  # the log is absent: still reported
    write_log(tmp_path, HEAD + row(status="done"))
    assert ws.scan(tmp_path, NOW)["unprocessed"] is False


def test_ledger_kind_must_match(tmp_path):
    d = tmp_path / "docs" / "process"
    d.mkdir(parents=True)
    for i in range(3):
        (d / f"brief-W-00{i}.md").write_text("x")
    (d / "workflow-scan-reviewed.md").write_text(LEDGER + "| brief w | commit | x | 2026-12-06 |\n")
    assert ws.files_sweep(tmp_path)["shapes"]
    assert [s for s, _ in ws.scan(tmp_path, NOW)["files"]["shapes"]] == ["brief w"]


# ------------------------------------------------------------ GC-SKILLS1 s03: --check-skills / --require-evals
def make_case(skill_dir, name, keys=("schema_version", "name", "expected_outcome"), graders=3, prompt=True):
    c = skill_dir / "evals" / name
    (c / "graders").mkdir(parents=True)
    if prompt:
        (c / "prompt.md").write_text("prompt\n", encoding="utf-8")
    if keys is not None:
        (c / "case.yaml").write_text("".join(f"{k}: x\n" for k in keys), encoding="utf-8")
    for i in range(graders):
        (c / "graders" / f"0{i}-check.md").write_text("type: llm\n", encoding="utf-8")
    return c


def draft_with_cases(root, n=3, **kw):
    d = make_draft(root)
    for i in range(n):
        make_case(d, f"case-{i}", **kw)
    return d


def evals(root, *extra):
    return run("--check-skills", "--require-evals", "my-draft", "--drafts", *extra, root=root)


def test_evals_valid_three_case_draft_passes(tmp_path):
    draft_with_cases(tmp_path)
    (tmp_path / "docs/process/skill-drafts/my-draft/evals/results").mkdir()  # not a case
    r = evals(tmp_path)
    assert (r.returncode, r.stdout.strip()) == (0, "PASS my-draft: 3 cases")


def test_evals_two_cases_fail(tmp_path):
    draft_with_cases(tmp_path, n=2)
    r = evals(tmp_path)
    assert r.returncode == 1 and r.stdout.startswith("FAIL my-draft: ") and "2 case" in r.stdout


def test_evals_case_yaml_keys_missing_fails(tmp_path):
    d = draft_with_cases(tmp_path)
    (d / "evals" / "case-1" / "case.yaml").write_text("schema_version: 1\nname: x\n", encoding="utf-8")
    r = evals(tmp_path)
    assert r.returncode == 1 and "case-1" in r.stdout and "expected_outcome" in r.stdout


def test_evals_case_without_case_yaml_or_prompt_fails(tmp_path):
    d = draft_with_cases(tmp_path)
    (d / "evals" / "case-0" / "case.yaml").unlink()
    (d / "evals" / "case-2" / "prompt.md").unlink()
    r = evals(tmp_path)
    assert r.returncode == 1 and "case-0" in r.stdout and "case-2" in r.stdout


def test_evals_two_graders_fails(tmp_path):
    d = draft_with_cases(tmp_path)
    (d / "evals" / "case-2" / "graders" / "02-check.md").unlink()
    r = evals(tmp_path)
    assert r.returncode == 1 and "case-2" in r.stdout and "2 grader" in r.stdout


def test_evals_absent_states_fail_without_traceback(tmp_path):
    r = evals(tmp_path)  # no draft folder
    assert r.returncode == 1 and r.stdout.startswith("FAIL my-draft: ") and "Traceback" not in r.stderr
    d = make_draft(tmp_path)
    r = evals(tmp_path)  # no evals folder
    assert r.returncode == 1 and "evals" in r.stdout
    (d / "evals").mkdir()
    r = evals(tmp_path)  # empty evals folder
    assert r.returncode == 1 and "0 case" in r.stdout
    (d / "evals").rmdir()
    (d / "evals").write_text("a file", encoding="utf-8")  # a file where a folder is expected
    r = evals(tmp_path)
    assert r.returncode == 1 and "not a folder" in r.stdout


def test_evals_draft_rule_failure_fails(tmp_path):
    d = draft_with_cases(tmp_path)
    (d / "SKILL.md").write_text(GOOD.replace("Does the thing.", "Deploys the thing."), encoding="utf-8")
    r = evals(tmp_path)
    assert r.returncode == 1 and "disable-model-invocation" in r.stdout


def test_evals_on_live_skill_folder(tmp_path):
    s = tmp_path / ".claude" / "skills" / "my-draft"
    s.mkdir(parents=True)
    (s / "SKILL.md").write_text(GOOD, encoding="utf-8")
    for i in range(3):
        make_case(s, f"c{i}")
    r = run("--check-skills", "--require-evals", "my-draft", root=tmp_path)
    assert (r.returncode, r.stdout.strip()) == (0, "PASS my-draft: 3 cases")


def test_check_skills_reports_and_exits_zero(tmp_path):
    for name, text in (("good", GOOD.replace("my-draft", "good")), ("bad", "no frontmatter\nline two\n")):
        d = tmp_path / ".claude" / "skills" / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(text, encoding="utf-8")
    r = run("--check-skills", root=tmp_path)
    assert r.returncode == 0
    lines = r.stdout.strip().split("\n")
    assert lines[0].startswith("REPORT bad: 2 lines") and "no frontmatter" in lines[0]
    assert lines[1].startswith("REPORT good: ") and "lines" in lines[1] and "notes" not in lines[1]


def test_check_skills_ignores_missing_cases_md_and_lists_drafts(tmp_path):
    make_draft(tmp_path, cases=None)
    r = run("--check-skills", "--drafts", root=tmp_path)
    assert r.returncode == 0 and r.stdout.startswith("REPORT my-draft: ") and "cases.md" not in r.stdout
    assert run("--check-skills", root=tmp_path).stdout.strip() == "no skills"


# The live skills, each with an owner yes; a new skill folder fails this until the owner approves and it is listed.
# Owner approval of 7 Dec 2026 added diagnose-failed-github-checks and run-live-market-test-day.
LIVE_SKILLS = ["deliver", "diagnose-failed-github-checks", "improve", "intake", "lanes", "options-math-review",
               "owner-decision", "run-live-market-test-day"]


def test_check_skills_real_repo_lists_exactly_the_approved_live_skills():
    r = run("--check-skills")
    assert r.returncode == 0
    names = [ln.split()[1].rstrip(":") for ln in r.stdout.strip().split("\n")]
    assert names == LIVE_SKILLS
    assert all(" lines" in ln for ln in r.stdout.strip().split("\n"))


def test_require_evals_needs_check_skills():
    assert run("--require-evals", "x").returncode == 2
    assert run("--drafts").returncode == 2


# ------------------------------------------------- GC-SKILLS1 q1 p1: a working copy of a live skill
RISKY_SKILL = GOOD + "Then push the branch.\n"
KEY = "disable-model-invocation: true\n"


def make_live(root, text, name="my-draft"):
    s = root / ".claude" / "skills" / name
    s.mkdir(parents=True)
    (s / "SKILL.md").write_text(text, encoding="utf-8")
    return s


def with_key(text):
    return text.replace("description:", KEY + "description:", 1)


def test_working_copy_of_live_skill_without_key_passes_with_note(tmp_path):
    make_live(tmp_path, RISKY_SKILL)
    d = make_draft(tmp_path, RISKY_SKILL)
    for i in range(3):
        make_case(d, f"case-{i}")
    r = run("--check-drafts", root=tmp_path)
    assert r.returncode == 0
    lines = r.stdout.strip().split("\n")
    assert lines[0] == "PASS my-draft" and lines[1].startswith("NOTE my-draft: ") and "live" in lines[1]
    r = evals(tmp_path)
    lines = r.stdout.strip().split("\n")
    assert r.returncode == 0 and lines[0] == "PASS my-draft: 3 cases" and lines[1].startswith("NOTE my-draft: ")


def test_draft_without_live_skill_still_fails(tmp_path):
    make_draft(tmp_path, RISKY_SKILL)
    r = run("--check-drafts", root=tmp_path)
    assert r.returncode == 1 and "disable-model-invocation" in r.stdout and "NOTE" not in r.stdout


@pytest.mark.parametrize("live_text", [None, "no frontmatter at all\n", "---\nname: x\nno end\n"])
def test_unreadable_or_frontmatterless_live_skill_means_new_draft(tmp_path, live_text):
    if live_text is not None:
        make_live(tmp_path, live_text)
    else:
        (tmp_path / ".claude" / "skills" / "my-draft" / "SKILL.md").mkdir(parents=True)  # a folder, not a file
    make_draft(tmp_path, RISKY_SKILL)
    (_, why), = ws.check_drafts(tmp_path)
    assert any("disable-model-invocation" in w for w in why)


def test_working_copy_may_not_drop_the_live_key(tmp_path):
    make_live(tmp_path, with_key(RISKY_SKILL))
    make_draft(tmp_path, RISKY_SKILL)
    (_, why), = ws.check_drafts(tmp_path)
    assert len(why) == 1 and "dropped it" in why[0]
    (tmp_path / "docs/process/skill-drafts/my-draft/SKILL.md").write_text(with_key(RISKY_SKILL))
    assert ws.check_drafts(tmp_path) == [("my-draft", [])]  # keeping the key is fine


def test_working_copy_other_rules_still_apply(tmp_path):
    make_live(tmp_path, RISKY_SKILL)
    make_draft(tmp_path, RISKY_SKILL.replace("name: my-draft", "name: other").replace("Use when", "I use when"),
               None)
    (_, why), = ws.check_drafts(tmp_path)
    for needle in ("does not equal its directory", "third person", "cases.md missing"):
        assert any(needle in w for w in why), why
    assert not any("disable-model-invocation" in w for w in why)
    (tmp_path / "docs/process/skill-drafts/my-draft/SKILL.md").write_text(
        RISKY_SKILL + "See [x](refs/sub/deep.md).\n" + "line\n" * 500)
    (_, why), = ws.check_drafts(tmp_path)
    assert any("max 500" in w for w in why) and any("deeper" in w for w in why)
