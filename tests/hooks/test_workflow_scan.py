"""workflow_scan: friction-log states, commit-shape normalisation, skill cap, draft standard, outputs, exit codes."""
# ruff: noqa: S603, S607, PLR2004  (tests run git and python by fixed argument lists; small literal counts)
import json
import pathlib
import subprocess
import sys
from datetime import UTC, datetime

import pytest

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
              + row(status="decided: not now") + row(status="done (rule in place)") + row(status="mitigated; later"))
    log = ws.parse_log(tmp_path, NOW)
    assert log["state"] == "stated"
    assert log["by_status"] == {"new": 2, "recommended": 1, "decided: do": 1, "decided: not now": 1, "done": 1,
                                "other": 1}
    assert log["new"] == 2
    assert log["new_by_class"] == {"repeat by hand": 1, "wait": 1}
    assert log["oldest_new_days"] == 9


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
CASES = "- 2026-11-01 case a\n- 2026-11-10 case b\n- 2026-11-20 case c\n"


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
    (GOOD, "- 2026-11-01 only\n- not a date\n", "lists 1 dated"),
    (GOOD + "Then push the branch.\n", CASES, "disable-model-invocation"),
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
