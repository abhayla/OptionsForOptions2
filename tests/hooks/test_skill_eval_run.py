"""skill_eval_run: history-cut copy, skill placement, grading validation, resume; the headless call is a fake."""

# ruff: noqa: S603, PLR2004  (tests run python and git by fixed argument lists; literal counts)
import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_eval_run.py"
STATEMENTS = ["Answer names the first branch.", "Answer names the second branch."]

FAKE = r"""
import json, os, re, sys
stdin = sys.stdin.read()
grade = "You grade one answer" in stdin
mode = os.environ.get("FAKE_MODE", "ok")
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:], "stdin": stdin, "grade": grade,
                          "has_token": "GH_TOKEN" in os.environ}) + "\n")
if grade:
    texts = re.findall(r"^STATEMENT \d+: (.*)$", stdin, re.M)
    items = [{"text": t, "passed": True, "evidence": "the answer"} for t in texts]
    if mode == "word":
        items[0]["passed"] = "yes"
    if mode == "dup":
        items[1] = dict(items[0])
    if mode == "short":
        items = items[:1]
    summary = {"passed": len(items), "failed": 0, "total": len(items), "pass_rate": 1.0}
    if mode == "badsummary":
        summary["passed"] = 0
    print("```json\n" + json.dumps({"expectations": items, "summary": summary, "notes": []}) + "\n```")
elif mode != "empty":
    open("answer.md", "w", encoding="utf-8").write("the answer\n")
    print("done")
"""


def sh(args, cwd, **kw):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True, **kw).stdout


@pytest.fixture
def world(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    sh(["git", "init", "-q"], repo)
    ident = ["-c", "user.name=t", "-c", "user.email=t@t"]

    def commit(files, msg):
        for rel, body in files.items():
            f = repo / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(body, encoding="utf-8")
        sh(["git", "add", "-A"], repo)
        sh(["git", *ident, "commit", "-q", "-m", msg], repo)

    commit({"README.md": "one\n", ".claude/skills/demo/SKILL.md": "live skill text\n"}, "one")
    commit(
        {
            "README.md": "two\n",
            "docs/process/skill-drafts/demo/SKILL.md": "draft\n",
            "docs/process/skill-evals-unseen/demo/c.md": "unseen\n",
            "docs/process/skill-evals/GRADING-STANDARD.md": (
                REPO / "docs/process/skill-evals/GRADING-STANDARD.md"
            ).read_text(encoding="utf-8"),
        },
        "two",
    )
    sha = sh(["git", "rev-parse", "HEAD"], repo).strip()
    case = tmp_path / "cases" / "case-a"
    (case / "graders").mkdir(parents=True)
    (case / "files").mkdir()
    (case / "files" / "input.md").write_text("input\n", encoding="utf-8")
    (case / "prompt.md").write_text(
        "---\nmax_turns: 5\ntimeout_seconds: 60\nallowed_tools: [Read, Write]\n---\n\nDo the task.\n"
    )
    (case / "case.yaml").write_text(f"name: case-a\nfrozen_commit: {sha}\n", encoding="utf-8")
    (case / "SOURCE.md").write_text("secret source\n", encoding="utf-8")
    (case / "place-files.sh").write_text('#!/usr/bin/env bash\nset -eu\ncp -R "$(dirname "$0")/files/." .\n')
    for n, text in enumerate(STATEMENTS, 1):
        (case / "graders" / f"0{n}-s.md").write_text(f"---\ntype: llm\nweight: 1\n---\n\n{text}\n", encoding="utf-8")
    skill = tmp_path / "skilldir"
    skill.mkdir()
    (skill / "SKILL.md").write_text("new skill text\n", encoding="utf-8")
    fake = tmp_path / "fake.py"
    fake.write_text(FAKE, encoding="utf-8")
    log = tmp_path / "fake.log"
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.setenv("GH_TOKEN", "must-not-reach-the-run")
    monkeypatch.delenv("FAKE_MODE", raising=False)
    return {
        "repo": repo,
        "case": case,
        "skill": skill,
        "out": tmp_path / "iter",
        "scratch": tmp_path / "scratch",
        "runner": f"{sys.executable} {fake}",
        "log": log,
        "cases_root": case.parent,
    }


def run_cmd(w, config="without_skill", n=1, *extra):
    args = [sys.executable, str(SCRIPT), "run", "--skill", "demo", "--case-dir", str(w["case"]), "--config", config]
    args += ["--run", str(n), "--out", str(w["out"]), "--scratch", str(w["scratch"]), "--repo", str(w["repo"])]
    args += ["--runner-cmd", w["runner"], "--keep-copy", *extra]
    return subprocess.run(args, capture_output=True, text=True, check=False, env=os.environ)


def grade_cmd(w, config="without_skill", n=1):
    run_dir = w["out"] / "case-a" / config / f"run-{n}"
    args = [sys.executable, str(SCRIPT), "grade", "--case-dir", str(w["case"]), "--run-dir", str(run_dir)]
    args += ["--repo", str(w["repo"]), "--runner-cmd", w["runner"]]
    return subprocess.run(args, capture_output=True, text=True, check=False, env=os.environ)


def copy_of(w, config="without_skill", n=1):
    return w["scratch"] / f"case-a-{config}-run-{n}"


def calls(w):
    return [json.loads(line) for line in w["log"].read_text(encoding="utf-8").splitlines()]


def load_module():
    spec = importlib.util.spec_from_file_location("skill_eval_run", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_copy_has_one_commit_and_no_tokens_reach_the_run(world):
    done = run_cmd(world)
    assert done.returncode == 0, done.stdout + done.stderr
    copy = copy_of(world)
    assert sh(["git", "rev-list", "--count", "HEAD"], world["repo"]).strip() == "2"
    assert sh(["git", "rev-list", "--count", "--all"], copy).strip() == "1"
    assert sh(["git", "remote"], copy).strip() == ""
    call = calls(world)[0]
    assert call["cwd"] == str(copy)
    assert call["has_token"] is False
    assert "claude-sonnet-5-5" in call["argv"]
    assert (world["out"] / "case-a" / "without_skill" / "run-1" / "outputs" / "files" / "answer.md").is_file()
    meta = json.loads((world["out"] / "case-a" / "without_skill" / "run-1" / "run.json").read_text(encoding="utf-8"))
    assert meta["exit_code"] == 0
    assert len(meta["commit"]) == 40


def test_unseen_and_drafts_folders_are_absent_from_the_copy(world):
    assert run_cmd(world).returncode == 0
    copy = copy_of(world)
    assert not (copy / "docs/process/skill-evals-unseen").exists()
    assert not (copy / "docs/process/skill-drafts").exists()
    assert (copy / "docs/process/skill-evals/GRADING-STANDARD.md").is_file()  # only the two named folders are dropped


def test_graders_never_enter_the_copy(world):
    assert run_cmd(world).returncode == 0
    names = {p.name for p in copy_of(world).rglob("*")}
    assert {"graders", "SOURCE.md", "case.yaml", "place-files.sh", "01-s.md", "02-s.md"}.isdisjoint(names)
    assert "input.md" in names  # the case's input files are placed
    assert not any("secret source" in p.read_text(errors="ignore") for p in copy_of(world).rglob("*") if p.is_file())


def test_skill_is_removed_placed_or_kept_by_configuration(world):
    assert run_cmd(world, "without_skill").returncode == 0
    assert not (copy_of(world, "without_skill") / ".claude/skills/demo").exists()
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(world["skill"])).returncode == 0
    assert (copy_of(world, "with_skill") / ".claude/skills/demo/SKILL.md").read_text() == "new skill text\n"
    assert run_cmd(world, "old_skill").returncode == 0
    assert (copy_of(world, "old_skill") / ".claude/skills/demo/SKILL.md").read_text() == "live skill text\n"
    extra = [
        "--skill-dir",
        str(world["skill"]),
        "--skill-name-in-copy",
        "lanes",
        "--extra-skill-dir",
        f"owner={world['skill']}",
    ]
    assert run_cmd(world, "old_skill", 2, *extra).returncode == 0
    assert (copy_of(world, "old_skill", 2) / ".claude/skills/lanes/SKILL.md").is_file()
    assert (copy_of(world, "old_skill", 2) / ".claude/skills/owner/SKILL.md").is_file()
    assert run_cmd(world, "with_skill", 3).returncode == 2  # with_skill without --skill-dir fails closed


def test_no_frozen_commit_fails_closed_with_exit_2(world):
    (world["case"] / "case.yaml").write_text("name: case-a\n", encoding="utf-8")
    done = run_cmd(world)
    assert done.returncode == 2
    assert str(world["case"]) in done.stdout
    assert run_cmd(world, "without_skill", 1, "--commit", "HEAD").returncode == 0


def graded(world, mode=None, monkeypatch=None):
    if mode:
        monkeypatch.setenv("FAKE_MODE", mode)
    return grade_cmd(world)


def test_grading_is_written_and_valid(world):
    assert run_cmd(world).returncode == 0
    done = grade_cmd(world)
    assert done.returncode == 0, done.stdout
    data = json.loads(
        (world["out"] / "case-a" / "without_skill" / "run-1" / "grading.json").read_text(encoding="utf-8")
    )
    assert [e["text"] for e in data["expectations"]] == STATEMENTS
    assert data["summary"] == {"passed": 2, "failed": 0, "total": 2, "pass_rate": 1.0}
    spread = REPO / "scripts" / "process" / "skill_eval_spread.py"
    out = subprocess.run(
        [sys.executable, str(spread), str(world["out"]), "--runs", "1"], capture_output=True, text=True, check=False
    )
    assert (
        "needs a skill and a baseline folder" in out.stdout
    )  # the layout is read; only the other configuration is missing


@pytest.mark.parametrize("mode", ["word", "dup", "short", "badsummary"])
def test_grading_faults_exit_2_and_write_nothing(world, monkeypatch, mode):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", mode)
    done = grade_cmd(world)
    assert done.returncode == 2, done.stdout
    assert "FAULT" in done.stdout
    assert not (world["out"] / "case-a" / "without_skill" / "run-1" / "grading.json").exists()


def test_validate_grading_rules():
    mod = load_module()
    ok = {"text": STATEMENTS[0], "passed": True, "evidence": "the answer"}
    other = {"text": STATEMENTS[1], "passed": False, "evidence": "not in the answer"}
    good = mod.validate_grading({"expectations": [other, ok]}, STATEMENTS, "the answer")
    assert [e["text"] for e in good["expectations"]] == STATEMENTS
    assert good["summary"] == {"passed": 1, "failed": 1, "total": 2, "pass_rate": 0.5}
    with pytest.raises(mod.Fault):
        mod.validate_grading({"expectations": [ok, {**other, "passed": "false"}]}, STATEMENTS, "x")
    with pytest.raises(mod.Fault):
        mod.validate_grading({"expectations": [ok, {**other, "text": "invented"}]}, STATEMENTS, "x")
    with pytest.raises(mod.Fault):
        mod.validate_grading({"expectations": [ok, {**other, "evidence": " "}]}, STATEMENTS, "x")
    with pytest.raises(mod.Fault):
        mod.validate_grading(
            {"expectations": [ok, other], "summary": {"passed": 2, "failed": 0, "total": 2, "pass_rate": 1}},
            STATEMENTS,
            "x",
        )
    noted = mod.validate_grading({"expectations": [ok, other]}, STATEMENTS, "something else")
    assert any("not found verbatim" in n for n in noted["notes"])


def test_empty_output_fails_every_statement_without_a_model_call(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "empty")
    assert run_cmd(world).returncode == 0
    monkeypatch.delenv("FAKE_MODE")
    assert grade_cmd(world).returncode == 0
    data = json.loads(
        (world["out"] / "case-a" / "without_skill" / "run-1" / "grading.json").read_text(encoding="utf-8")
    )
    assert [e["evidence"] for e in data["expectations"]] == ["no output", "no output"]
    assert data["summary"]["passed"] == 0
    assert [c["grade"] for c in calls(world)] == [False]  # only the run called the model


def test_resume_skips_finished_runs_and_status_reports(world):
    assert run_cmd(world).returncode == 0
    again = run_cmd(world)
    assert again.returncode == 0
    assert "skip (finished)" in again.stdout
    assert len(calls(world)) == 1
    base = [
        sys.executable,
        str(SCRIPT),
        "status",
        "--out",
        str(world["out"]),
        "--configs",
        "without_skill",
        "--runs",
        "2",
    ]
    status = subprocess.run(base, capture_output=True, text=True, check=False).stdout
    assert "run   case-a/without_skill/run-1: done" in status
    assert "run   case-a/without_skill/run-2: missing" in status
    assert "grade case-a/without_skill/run-1: missing" in status
    (world["out"] / "case-a" / "without_skill" / "run-1" / "grading.json").write_text("{}", encoding="utf-8")
    status = subprocess.run(base, capture_output=True, text=True, check=False).stdout
    assert "grade case-a/without_skill/run-1: faulty" in status


def test_plan_lists_every_run_and_grade_command(world):
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "demo", "--cases-root", str(world["cases_root"])]
    args += ["--configs", "with_skill,without_skill", "--runs", "3", "--out", str(world["out"])]
    lines = subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip().splitlines()
    assert len(lines) == 1 * 2 * 3 * 2
    assert sum(" run --skill " in ln for ln in lines) == 6
    assert sum(" grade --case-dir " in ln for ln in lines) == 6
    assert all("--model claude-sonnet-5-5" in ln for ln in lines)


def test_configuration_name_never_reaches_the_grader(world):
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(world["skill"])).returncode == 0
    done = grade_cmd(world, "with_skill")
    assert done.returncode == 0, done.stdout
    grader_call = next(c for c in calls(world) if c["grade"])
    seen = grader_call["cwd"] + " ".join(grader_call["argv"]) + grader_call["stdin"]
    for name in ("with_skill", "without_skill", "old_skill", "new_skill"):
        assert name not in seen
    assert grader_call["argv"][grader_call["argv"].index("--allowedTools") + 1] == "Read,Glob,Grep"
    assert "Model: " not in grader_call["stdin"]


@pytest.fixture
def with_refs(world):
    """Main repo gets an old tag (clean) and a later-dated branch (a leak); the case lists both."""
    repo = world["repo"]
    sh(["git", "tag", "archive-old", "HEAD~1"], repo)
    (repo / "later.md").write_text("later\n", encoding="utf-8")
    sh(["git", "checkout", "-q", "-b", "later"], repo)
    sh(["git", "add", "-A"], repo)
    late = {**os.environ, "GIT_COMMITTER_DATE": "2099-01-01T00:00:00Z", "GIT_AUTHOR_DATE": "2099-01-01T00:00:00Z"}
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "later"], repo, env=late)
    sh(["git", "checkout", "-q", "-"], repo)
    lines = ["main frozen", "refs/tags/archive-old refs/tags/archive/old", "refs/heads/later refs/heads/later"]
    (world["case"] / "copy-refs.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return world


def refs_of(copy):
    return sh(["git", "for-each-ref", "--format=%(refname)"], copy).split()


def test_listed_refs_are_created_with_no_remote_and_leak_facts_recorded(with_refs):
    done = run_cmd(with_refs)
    assert done.returncode == 0, done.stdout
    copy = copy_of(with_refs)
    assert "refs/tags/archive/old" in refs_of(copy)
    assert "refs/heads/later" in refs_of(copy)
    assert sh(["git", "remote"], copy).strip() == ""
    meta = json.loads(
        (with_refs["out"] / "case-a" / "without_skill" / "run-1" / "run.json").read_text(encoding="utf-8")
    )
    assert meta["copy_refs_applied"] is True
    old, later = meta["copy_refs"]
    assert old["commits"] == 1
    assert (old["commits_after_frozen_date"], old["frozen_folders_in_tree"]) == (0, [])
    assert later["commits"] == 3
    assert later["commits_after_frozen_date"] == 1
    assert later["frozen_folders_in_tree"] == [
        "docs/process/skill-drafts",
        "docs/process/skill-evals-unseen",
        "docs/process/skill-evals",
    ]
    assert "WARN ref refs/heads/later holds 1 commit(s) dated after the frozen commit" in done.stdout
    assert "WARN ref refs/tags/archive/old" not in done.stdout


def test_missing_listed_ref_exits_2_naming_it(with_refs):
    with (with_refs["case"] / "copy-refs.txt").open("a", encoding="utf-8") as f:
        f.write("refs/tags/no-such-tag refs/tags/archive/ghost\n")
    done = run_cmd(with_refs)
    assert done.returncode == 2
    assert "refs/tags/no-such-tag" in done.stdout
    assert not copy_of(with_refs).exists()  # the half-built copy is removed
    assert not with_refs["log"].exists()  # the model was never called


def test_strict_refs_exits_2_on_a_later_dated_ref(with_refs):
    done = run_cmd(with_refs, "without_skill", 1, "--strict-refs")
    assert done.returncode == 2
    assert "WARN ref refs/heads/later" in done.stdout
    assert "--strict-refs" in done.stdout
    assert not with_refs["log"].exists()


def test_strict_refs_passes_when_no_ref_leaks(with_refs):
    (with_refs["case"] / "copy-refs.txt").write_text("main frozen\nrefs/tags/archive-old refs/tags/archive/old\n")
    assert run_cmd(with_refs, "without_skill", 1, "--strict-refs").returncode == 0


def test_a_case_without_copy_refs_records_none(world):
    assert run_cmd(world).returncode == 0
    meta = json.loads((world["out"] / "case-a" / "without_skill" / "run-1" / "run.json").read_text(encoding="utf-8"))
    assert meta["copy_refs_applied"] is False
    assert meta["copy_refs"] == []
