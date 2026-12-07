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
PASS = ["--pass-env", "FAKE_LOG", "--pass-env", "FAKE_MODE"]  # the fake runner needs these two names
STATEMENTS = ["Answer names the first branch.", "Answer names the second branch."]

FAKE = r"""
import json, os, re, sys
stdin = sys.stdin.read()
grade = "You grade one answer" in stdin
mode = os.environ.get("FAKE_MODE", "ok")
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:], "stdin": stdin, "grade": grade,
                          "has_token": "GH_TOKEN" in os.environ, "env": sorted(os.environ),
                          "pwd": os.environ.get("PWD"), "oldpwd": os.environ.get("OLDPWD")}) + "\n")
if mode == "fail" and not grade:
    sys.stderr.write("refused")
    sys.exit(3)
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
    if mode == "slow":
        import time
        time.sleep(30)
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
    monkeypatch.setenv("OLDPWD", "/somewhere")
    monkeypatch.setenv("CLAUDE_CODE_MESSAGING_TOKEN", "must-not-reach-the-run")
    monkeypatch.delenv("FAKE_MODE", raising=False)
    return {
        "repo": repo,
        "sha": sha,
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
    args += ["--runner-cmd", w["runner"], "--keep-copy", *PASS, *extra]
    return subprocess.run(args, capture_output=True, text=True, check=False, env=os.environ)


def grade_cmd(w, config="without_skill", n=1):
    run_dir = w["out"] / "case-a" / config / f"run-{n}"
    args = [sys.executable, str(SCRIPT), "grade", "--case-dir", str(w["case"]), "--run-dir", str(run_dir)]
    args += ["--repo", str(w["repo"]), "--runner-cmd", w["runner"], *PASS]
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
    assert not (copy / "docs/process/skill-evals").exists()  # the third folder is dropped too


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
    assert noted["expectations"][0]["passed"] is False
    assert noted["expectations"][0]["evidence"] == "evidence not quoted verbatim in the answer"
    assert noted["summary"] == {"passed": 0, "failed": 2, "total": 2, "pass_rate": 0.0}
    assert any("the answer" in n for n in noted["notes"])  # the grader's own words are kept in the notes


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
    lines = [f"main {world['sha']}", "refs/tags/archive-old refs/tags/archive/old", "refs/heads/later refs/heads/later"]
    (world["case"] / "copy-refs.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return world


def refs_of(copy):
    return sh(["git", "for-each-ref", "--format=%(refname)"], copy).split()


def test_listed_refs_are_created_with_no_remote_and_leak_facts_recorded(with_refs):
    done = run_cmd(with_refs, "without_skill", 1, "--allow-leaky-refs")
    assert done.returncode == 0, done.stdout
    copy = copy_of(with_refs)
    assert "refs/tags/archive/old" in refs_of(copy)
    assert "refs/heads/later" in refs_of(copy)
    assert sh(["git", "remote"], copy).strip() == ""
    meta = json.loads(
        (with_refs["out"] / "case-a" / "without_skill" / "run-1" / "run.json").read_text(encoding="utf-8")
    )
    assert meta["copy_refs_applied"] is True
    assert meta["allow_leaky_refs"] is True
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
    done = run_cmd(with_refs, "without_skill", 1, "--allow-leaky-refs")
    assert done.returncode == 2
    assert "refs/tags/no-such-tag" in done.stdout
    assert not copy_of(with_refs).exists()  # the half-built copy is removed
    assert not with_refs["log"].exists()  # the model was never called


def test_a_leaky_ref_is_fatal_by_default(with_refs):
    done = run_cmd(with_refs)
    assert done.returncode == 2
    assert "WARN ref refs/heads/later" in done.stdout
    assert "leak warning" in done.stdout
    assert not with_refs["log"].exists()
    assert not copy_of(with_refs).exists()


def test_strict_refs_passes_when_no_ref_leaks(with_refs):
    (with_refs["case"] / "copy-refs.txt").write_text(
        f"main {with_refs['sha']}\nrefs/tags/archive-old refs/tags/archive/old\n"
    )
    assert run_cmd(with_refs, "without_skill", 1, "--strict-refs").returncode == 0


def test_a_case_without_copy_refs_records_none(world):
    assert run_cmd(world).returncode == 0
    meta = json.loads((world["out"] / "case-a" / "without_skill" / "run-1" / "run.json").read_text(encoding="utf-8"))
    assert meta["copy_refs_applied"] is False
    assert meta["copy_refs"] == []


# ---- round 2: faults S1 to S4 and the small items a to g ----


def make_skill_dir(tmp_path):
    """A draft skill folder that also holds what must never reach a run."""
    d = tmp_path / "draft"
    for rel, body in {
        "SKILL.md": "Use `references/guide.md` and see notes/extra.md and ../outside.md.\n",
        "scripts/a.py": "print(1)\n",
        "scripts/__pycache__/a.cpython-312.pyc": "x",
        "references/guide.md": "guide\n",
        "assets/t.txt": "asset\n",
        "notes/extra.md": "named in SKILL.md\n",
        "notes/unnamed.md": "never named\n",
        "cases.md": "the real expected answers\n",
        "OWNER-PACKET.md": "owner only\n",
        "evals/case/graders/01.md": "statement\n",
        ".git/config": "x",
    }.items():
        f = d / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body, encoding="utf-8")
    return d


def placed_in(copy, name="demo"):
    base = copy / ".claude" / "skills" / name
    return sorted(str(p.relative_to(base)) for p in base.rglob("*") if p.is_file())


def test_s1_only_allowlisted_skill_files_reach_the_copy(world, tmp_path):
    draft = make_skill_dir(tmp_path)
    expect = ["SKILL.md", "assets/t.txt", "notes/extra.md", "references/guide.md", "scripts/a.py"]
    done = run_cmd(world, "with_skill", 1, "--skill-dir", str(draft))
    assert done.returncode == 0, done.stdout
    assert placed_in(copy_of(world, "with_skill")) == expect
    meta = json.loads((world["out"] / "case-a" / "with_skill" / "run-1" / "run.json").read_text(encoding="utf-8"))
    assert sorted(meta["skill_files_placed"]) == sorted(f".claude/skills/demo/{f}" for f in expect)
    assert run_cmd(world, "old_skill", 1, "--skill-dir", str(draft)).returncode == 0
    assert placed_in(copy_of(world, "old_skill")) == expect
    extra = ["--extra-skill-dir", f"lanes={draft}"]
    assert run_cmd(world, "without_skill", 1, *extra).returncode == 0
    assert placed_in(copy_of(world, "without_skill"), "lanes") == expect


def test_s1_other_copy_sites_never_move_the_skill_or_graders(world, tmp_path):
    draft = make_skill_dir(tmp_path)
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(draft)).returncode == 0
    copy = copy_of(world, "with_skill")
    (copy / ".claude/skills/demo/SKILL.md").write_text("edited by the run\n", encoding="utf-8")
    mod = load_module()
    assert ".claude/skills/demo/SKILL.md" in mod.changed_files(copy)  # a modified skill file shows up as changed
    assert not mod.keep_in_outputs(".claude/skills/demo/SKILL.md")  # but is never copied out for the grader
    assert mod.keep_in_outputs("parked-audit.md")


def test_s2_unquoted_pass_becomes_a_fail_in_a_real_grading(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "ok")  # the fake grader quotes "the answer", which the answer file holds
    assert grade_cmd(world).returncode == 0
    run_dir = world["out"] / "case-a" / "without_skill" / "run-1"
    (run_dir / "outputs" / "files" / "answer.md").write_text("something else entirely\n", encoding="utf-8")
    (run_dir / "outputs" / "stdout.txt").write_text("x\n", encoding="utf-8")
    assert grade_cmd(world).returncode == 0
    data = json.loads((run_dir / "grading.json").read_text(encoding="utf-8"))
    assert data["summary"]["passed"] == 0
    assert {e["evidence"] for e in data["expectations"]} == {"evidence not quoted verbatim in the answer"}


def test_s3_a_failed_run_is_never_graded(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "fail")
    assert run_cmd(world).returncode == 1
    monkeypatch.delenv("FAKE_MODE")
    done = grade_cmd(world)
    assert done.returncode == 2
    assert "run did not complete, rerun it" in done.stdout
    assert not (world["out"] / "case-a" / "without_skill" / "run-1" / "grading.json").exists()
    status = subprocess.run(status_args(world, runs=1), capture_output=True, text=True, check=False)
    assert "run   case-a/without_skill/run-1: faulty" in status.stdout
    assert status.returncode == 1


def status_args(world, runs=3):
    cmd = [sys.executable, str(SCRIPT), "status", "--out", str(world["out"]), "--configs", "without_skill"]
    return [*cmd, "--runs", str(runs), "--cases-root", str(world["cases_root"])]


def test_s3_a_timed_out_run_is_graded_with_a_note_and_status_says_so(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "slow")
    assert run_cmd(world, "without_skill", 1, "--timeout", "2").returncode == 0
    monkeypatch.delenv("FAKE_MODE")
    assert grade_cmd(world).returncode == 0
    data = json.loads(
        (world["out"] / "case-a" / "without_skill" / "run-1" / "grading.json").read_text(encoding="utf-8")
    )
    assert "run timed out" in data["notes"]
    status = subprocess.run(status_args(world, runs=1), capture_output=True, text=True, check=False)
    assert "run   case-a/without_skill/run-1: done (timed out)" in status.stdout
    assert status.returncode == 0


def test_s3_status_exits_1_when_missing_and_flags_a_stale_grading(world):
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    done = subprocess.run(status_args(world, runs=2), capture_output=True, text=True, check=False)
    assert done.returncode == 1
    assert "total:" in done.stdout
    (world["case"] / "graders" / "03-new.md").write_text(
        "---\nweight: 1\n---\n\nA third statement.\n", encoding="utf-8"
    )
    stale = subprocess.run(status_args(world, runs=1), capture_output=True, text=True, check=False)
    assert "grade case-a/without_skill/run-1: faulty (stale" in stale.stdout
    assert stale.returncode == 1


def test_s4_only_allowlisted_environment_reaches_the_run_and_the_grader(world):
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    run_call, grade_call = calls(world)
    mod = load_module()
    for call in (run_call, grade_call):
        allowed = [n for n in call["env"] if n in mod.ENV_ALLOW or n.startswith(mod.ENV_ALLOW_PREFIXES)]
        extra = set(call["env"]) - set(allowed) - set(mod.ENV_SET) - {"FAKE_LOG", "FAKE_MODE"}
        assert not extra, extra
        assert "GH_TOKEN" not in call["env"]
        assert "CLAUDE_CODE_MESSAGING_TOKEN" not in call["env"]
        assert call["oldpwd"] is None
        assert call["pwd"] == call["cwd"]
    meta = json.loads((world["out"] / "case-a" / "without_skill" / "run-1" / "run.json").read_text(encoding="utf-8"))
    assert "PATH" in meta["env_names"]
    assert not any("TOKEN" in n for n in meta["env_names"])
    assert "must-not-reach-the-run" not in json.dumps(meta)


def test_a_plan_passes_every_option_through(world, tmp_path):
    commits = tmp_path / "commits.txt"
    commits.write_text("case-a abc1234\n", encoding="utf-8")
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "demo", "--cases-root", str(world["cases_root"])]
    args += ["--configs", "without_skill", "--runs", "1", "--out", str(world["out"]), "--commits-file", str(commits)]
    args += ["--skill-name-in-copy", "lanes", "--extra-skill-dir", "x=/p", "--strict-refs", "--scratch", "/s"]
    args += ["--allow-leaky-refs", "--commit", "deadbee"]
    lines = subprocess.run(args, capture_output=True, text=True, check=True).stdout.splitlines()
    run_line = next(ln for ln in lines if " run --skill " in ln)
    for piece in ("--commit abc1234", "--skill-name-in-copy lanes", "--extra-skill-dir x=/p", "--strict-refs"):
        assert piece in run_line
    assert "--scratch /s" in run_line
    assert "--allow-leaky-refs" in run_line
    assert "deadbee" not in run_line  # the per-case commit wins over the global one


def test_b_commit_wordings_conflicts_and_main_line(world):
    mod = load_module()
    case = world["case"]
    for line in (
        "Task set at commit 1234abc",
        "checkout at 1234abc (x)",
        "Frozen copy for the runs: commit 1234abc",
        "Frozen commit: `1234abc`",
        "Frozen commit for the run 1234abc",
    ):
        (case / "case.yaml").write_text("name: x\n", encoding="utf-8")
        (case / "SOURCE.md").write_text(f"intro\n{line}\n", encoding="utf-8")
        assert mod.frozen_commit(case, None) == "1234abc", line
    (case / "SOURCE.md").write_text("Frozen commit: 1234abc\n", encoding="utf-8")
    assert mod.frozen_commit(case, "1234abcdef") == "1234abc"  # same commit, one a prefix of the other
    with pytest.raises(mod.Fault):
        mod.frozen_commit(case, "9999999")
    # a main line that is not the frozen commit exits 2
    (case / "SOURCE.md").write_text("nothing here\n", encoding="utf-8")
    (case / "case.yaml").write_text(f"frozen_commit: {world['sha']}\n", encoding="utf-8")
    (case / "copy-refs.txt").write_text("main HEAD~1\n", encoding="utf-8")
    done = run_cmd(world)
    assert done.returncode == 2
    assert "copy-refs.txt" in done.stdout
    assert run_cmd(world, "without_skill", 1, "--commit", "HEAD~1").returncode == 2


def test_b_list_commits_reports_found_and_missing(world):
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "demo", "--cases-root", str(world["cases_root"])]
    args += ["--configs", "without_skill", "--out", str(world["out"]), "--list-commits"]
    done = subprocess.run(args, capture_output=True, text=True, check=False)
    assert done.stdout.strip() == f"case-a\t{world['sha']}"
    (world["case"] / "case.yaml").write_text("name: case-a\n", encoding="utf-8")
    done = subprocess.run(args, capture_output=True, text=True, check=False)
    assert done.stdout.strip() == "case-a\tMISSING"
    assert done.returncode == 2


def test_e_metadata_mismatch_faults(world):
    assert run_cmd(world).returncode == 0
    (world["case"] / "prompt.md").write_text("---\nmax_turns: 5\n---\n\nA different task.\n", encoding="utf-8")
    done = run_cmd(world, "without_skill", 2)
    assert done.returncode == 2
    assert "eval_metadata.json" in done.stdout
    assert not copy_of(world, "without_skill", 2).exists()


def test_f_existing_copy_folder_exits_2_without_traceback(world):
    copy_of(world).mkdir(parents=True)
    (copy_of(world) / "mine.txt").write_text("another run's file\n", encoding="utf-8")
    done = run_cmd(world)
    assert done.returncode == 2
    assert "Traceback" not in done.stderr
    assert (copy_of(world) / "mine.txt").is_file()  # a folder that is not ours is never deleted


def test_g_skills_that_change_a_live_skill_need_their_pair(world, tmp_path):
    draft = make_skill_dir(tmp_path)

    def run_for(skill, config, *extra):
        args = [sys.executable, str(SCRIPT), "run", "--skill", skill, "--case-dir", str(world["case"])]
        args += ["--config", config, "--run", "1", "--out", str(world["out"]), "--scratch", str(world["scratch"])]
        args += ["--repo", str(world["repo"]), "--runner-cmd", world["runner"], *PASS, *extra]
        return subprocess.run(args, capture_output=True, text=True, check=False)

    for config in ("without_skill", "old_skill", "with_skill"):
        extra = ["--skill-dir", str(draft)] if config == "with_skill" else []
        done = run_for("coordinate-parallel-sessions", config, *extra)
        assert done.returncode == 2, config
        assert "lanes" in done.stdout
    ok = run_for("coordinate-parallel-sessions", "without_skill", "--extra-skill-dir", f"lanes={draft}")
    assert ok.returncode == 0, ok.stdout
    done = run_for("owner-decision", "old_skill")
    assert done.returncode == 2
    assert "owner-decision" in done.stdout
    assert run_for("owner-decision", "old_skill", "--skill-dir", str(draft)).returncode == 0
    helped = subprocess.run([sys.executable, str(SCRIPT), "run", "--help"], capture_output=True, text=True, check=False)
    assert "coordinate-parallel-sessions" in helped.stdout
