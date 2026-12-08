"""skill_eval_run: history-cut copy, skill placement, grading validation, resume, containment; the call is a fake."""

# ruff: noqa: S603, S607, S105, S108, RUF001, PLR2004  (fixed argument lists; literal counts; curly quotes are the test data)
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import pytest

pytestmark = pytest.mark.repo_scan

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_eval_run.py"
PASS = ["--pass-env", "FAKE_LOG", "--pass-env", "FAKE_MODE", "--pass-env", "FAKE_MASKED", "--pass-env", "FAKE_KID"]
STATEMENTS = ["Answer names the first branch.", "Answer names the second branch."]
SECRET = "SECRET-EVIDENCE"

FAKE = r"""
import json, os, re, subprocess, sys
stdin = sys.stdin.read()
grade = "You grade one answer" in stdin
mode = os.environ.get("FAKE_MODE", "ok")
folder_text = ""
masked = {}
if grade:
    for root, _, names in os.walk(os.getcwd()):
        for name in names:
            with open(os.path.join(root, name), encoding="utf-8", errors="replace") as fh:
                folder_text += fh.read()
for path in filter(None, os.environ.get("FAKE_MASKED", "").split(":")):
    try:
        masked[path] = os.listdir(path)
    except OSError as exc:
        masked[path] = f"ERR {exc}"
with open(os.environ["FAKE_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:], "stdin": stdin, "grade": grade,
                          "has_token": "GH_TOKEN" in os.environ, "env": sorted(os.environ),
                          "pwd": os.environ.get("PWD"), "oldpwd": os.environ.get("OLDPWD"),
                          "tmpdir": os.environ.get("TMPDIR"), "folder_text": folder_text,
                          "masked": masked}) + "\n")
ngrade = sum(1 for ln in open(os.environ["FAKE_LOG"], encoding="utf-8") if '"grade": true' in ln)


def stream(subtype, terminal, code, skill=None, denials=()):
    events = [{"type": "system", "subtype": "init", "skills": ["demo"]}]
    if skill:
        events.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": skill}}]}})
    events.append({"type": "result", "subtype": subtype, "is_error": subtype != "success",
                   "terminal_reason": terminal, "num_turns": 2, "permission_denials": list(denials),
                   "result": "done" if subtype == "success" else None})
    print("\n".join(json.dumps(e) for e in events))
    sys.exit(code)


if mode == "fail" and not grade:
    sys.stderr.write("refused")
    sys.exit(3)
if grade:
    texts = re.findall(r"^STATEMENT \d+: (.*)$", stdin, re.M)
    quote = "the answer is written"
    if mode == "reask" and ngrade == 1:
        quote = "words that are nowhere"
    items = [{"n": i, "passed": True, "evidence": [quote]} for i, _ in enumerate(texts, 1)]
    if mode == "word":
        items[0]["passed"] = "yes"
    if mode == "dup":
        items[1] = dict(items[0])
    if mode == "short":
        items = items[:1]
    if mode == "absent":
        items[0]["evidence"] = ["ABSENT: zebra crossing"]
        items[1]["evidence"] = ["ABSENT: written here"]
    if mode == "differ" and ngrade == 2:
        items[0]["passed"] = False
        items[0]["evidence"] = "not in the answer"
    if mode in ("noexp", "noexp2") and (mode == "noexp2" or ngrade == 1):
        print(json.dumps({"result": "graded", "notes": []}))
        sys.exit(0)
    if mode in ("short1", "short1x2") and (mode == "short1x2" or ngrade == 1):
        items = items[:-1]
    npass = sum(1 for i in items if i["passed"] is True)
    summary = {"passed": npass, "failed": len(items) - npass, "total": len(items), "pass_rate": npass / len(items)}
    if mode == "badsummary":
        summary["passed"] = 0
    if mode == "badjson2" or (mode == "badjson" and ngrade == 1):
        print('Here is my grading: {"expectations": [{"n": 1 "passed": true}')
        sys.exit(0)
    if mode == "fencedprose":
        print("Verdict follows {n} per statement.\n```json\n" + json.dumps({"expectations": items, "summary": summary,
              "notes": []}) + "\n```\nHope that helps {end}")
        sys.exit(0)
    print("```json\n" + json.dumps({"expectations": items, "summary": summary, "notes": []}) + "\n```")
elif mode != "empty":
    open("answer.md", "w", encoding="utf-8").write("the answer is written here\n")
    if mode == "gitwork":
        ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
        open("c.md", "w").write("c\n")
        subprocess.run(["git", "add", "c.md"], check=True)
        subprocess.run(["git", *ident, "commit", "-q", "-m", "c"], check=True)
        open(".gitignore", "w").write("secret.log\n")
        open("secret.log", "w").write("hidden\n")
        os.remove("README.md")
    if mode == "turnlimit":
        stream("error_max_turns", "max_turns", 1)
    if mode == "stream_ok":
        stream("success", "completed", 0, skill="demo")
    if mode == "name_body":
        print(json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": "# Demo heading\nbody"}]}}))
        stream("success", "completed", 0)
    if mode == "name_readonly":
        block = {"type": "tool_result", "content": "# Demo heading"}
        print(json.dumps({"type": "user", "message": {"content": [block]}}))
        stream("success", "completed", 0)
    if mode == "name_plain":
        stream("success", "completed", 0)
    if mode == "denied":
        stream("success", "completed", 0, denials=[{"tool_name": "Bash"}])
    if mode == "streamerr":
        stream("error_during_execution", "error", 1)
    print("done")
    if mode == "slow":
        import time
        time.sleep(30)
    if mode == "resultkid":
        kid = subprocess.Popen(["sleep", "30"])
        open(os.environ["FAKE_KID"], "w").write(str(kid.pid))
        print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "terminal_reason": "completed",
                          "num_turns": 1, "permission_denials": [], "result": "done"}), flush=True)
        import time
        time.sleep(30)
    if mode == "slowkid":
        kid = subprocess.Popen(["sleep", "30"])
        open(os.environ["FAKE_KID"], "w").write(str(kid.pid))
        import time
        time.sleep(30)
"""


FIXED_GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
}


def sh(args, cwd, **kw):
    """Run a command; git commits get a fixed identity and date so hashes (and short ids) are stable."""
    env = {**os.environ, **FIXED_GIT_ENV, **(kw.pop("env", None) or {})}
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=True, env=env, **kw).stdout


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

    commit(
        {
            "README.md": "one\n",
            ".claude/skills/demo/SKILL.md": "live skill text\n",
            ".claude/skills/lanes/SKILL.md": "live lanes\n",
            ".claude/skills/owner-decision/SKILL.md": "live owner-decision\n",
        },
        "one",
    )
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
    notes = f"\n\nKind: work\nEvidence (real record): {SECRET}\n"
    for n, text in enumerate(STATEMENTS, 1):
        body = f"---\ntype: llm\nweight: 1\n---\n\n{text}{notes if n == 1 else ''}\n"
        (case / "graders" / f"0{n}-s.md").write_text(body, encoding="utf-8")
    skill = tmp_path / "skilldir"
    skill.mkdir()
    (skill / "SKILL.md").write_text("new skill text\n", encoding="utf-8")
    for name, text in (("live-lanes", "live lanes\n"), ("live-od", "live owner-decision\n")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "SKILL.md").write_text(text, encoding="utf-8")
    fake = tmp_path / "fake.py"
    fake.write_text(FAKE, encoding="utf-8")
    log = tmp_path / "fake.log"
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.setenv("FAKE_KID", str(tmp_path / "kid.pid"))
    monkeypatch.setenv("GH_TOKEN", "must-not-reach-the-run")
    monkeypatch.setenv("OLDPWD", "/somewhere")
    monkeypatch.setenv("CLAUDE_CODE_MESSAGING_TOKEN", "must-not-reach-the-run")
    monkeypatch.delenv("FAKE_MODE", raising=False)
    monkeypatch.delenv("FAKE_MASKED", raising=False)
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
        "tmp": tmp_path,
    }


def run_cmd(w, config="without_skill", n=1, *extra, skill="demo", contain=False):
    args = [sys.executable, str(SCRIPT), "run", "--skill", skill, "--case-dir", str(w["case"]), "--config", config]
    args += ["--run", str(n), "--out", str(w["out"]), "--scratch", str(w["scratch"]), "--repo", str(w["repo"])]
    args += ["--runner-cmd", w["runner"], "--keep-copy", *PASS, *([] if contain else ["--no-contain"]), *extra]
    return subprocess.run(args, capture_output=True, text=True, check=False, env=os.environ)


def grade_cmd(w, config="without_skill", n=1, *extra, contain=False):
    run_dir = w["out"] / "case-a" / config / f"run-{n}"
    args = [sys.executable, str(SCRIPT), "grade", "--case-dir", str(w["case"]), "--run-dir", str(run_dir)]
    args += ["--repo", str(w["repo"]), "--runner-cmd", w["runner"], "--scratch", str(w["scratch"]), *PASS, *extra]
    args += [] if contain else ["--no-contain"]
    return subprocess.run(args, capture_output=True, text=True, check=False, env=os.environ)


def run_dir_of(w, config="without_skill", n=1):
    return w["out"] / "case-a" / config / f"run-{n}"


def run_json(w, config="without_skill", n=1):
    return json.loads((run_dir_of(w, config, n) / "run.json").read_text(encoding="utf-8"))


def grading_json(w, config="without_skill", n=1, name="grading.json"):
    return json.loads((run_dir_of(w, config, n) / name).read_text(encoding="utf-8"))


def copy_of(w, config="without_skill", n=1):
    return pathlib.Path(run_json(w, config, n)["copy_path"])


def copies(w):
    return sorted(w["scratch"].glob("*/w")) if w["scratch"].is_dir() else []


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
    assert (run_dir_of(world) / "outputs" / "files" / "answer.md").is_file()
    meta = run_json(world)
    assert meta["exit_code"] == 0
    assert meta["outcome"] == "finished"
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
    extra = ["--skill-dir", str(world["skill"]), "--skill-name-in-copy", "lanes", "--extra-skill-dir"]
    other = {**world, "out": world["tmp"] / "iter2"}  # other skill files: another iteration (S6 refuses a mix)
    assert run_cmd(other, "old_skill", 2, *extra, f"owner={world['skill']}").returncode == 0
    assert (copy_of(other, "old_skill", 2) / ".claude/skills/lanes/SKILL.md").is_file()
    assert (copy_of(other, "old_skill", 2) / ".claude/skills/owner/SKILL.md").is_file()
    assert run_cmd(world, "with_skill", 3).returncode == 2  # with_skill without --skill-dir fails closed


def test_no_frozen_commit_fails_closed_with_exit_2(world):
    (world["case"] / "case.yaml").write_text("name: case-a\n", encoding="utf-8")
    done = run_cmd(world)
    assert done.returncode == 2
    assert str(world["case"]) in done.stdout
    assert run_cmd(world, "without_skill", 1, "--commit", "HEAD").returncode == 0


def test_grading_is_written_and_valid(world):
    assert run_cmd(world).returncode == 0
    done = grade_cmd(world)
    assert done.returncode == 0, done.stdout
    data = grading_json(world)
    assert [e["text"] for e in data["expectations"]] == STATEMENTS
    assert data["summary"]["passed"] == 2
    assert data["summary"]["pass_rate"] == 1.0
    assert data["summary"]["quote_misses"] == 0
    spread = REPO / "scripts" / "process" / "skill_eval_spread.py"
    out = subprocess.run(
        [sys.executable, str(spread), str(world["out"]), "--runs", "1"], capture_output=True, text=True, check=False
    )
    assert (
        "needs a skill and a baseline folder" in out.stdout
    )  # layout is read; only the other configuration is missing


@pytest.mark.parametrize("mode", ["word", "dup", "short", "badsummary"])
def test_grading_faults_exit_2_and_write_nothing(world, monkeypatch, mode):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", mode)
    done = grade_cmd(world)
    assert done.returncode == 2, done.stdout
    assert "FAULT" in done.stdout
    assert not (run_dir_of(world) / "grading.json").exists()


def test_validate_grading_rules():
    mod = load_module()
    bodies = [("answer.md", "the answer is written here\n")]
    ok = {"n": 1, "passed": True, "evidence": ["the answer is written"]}
    other = {"n": 2, "passed": False, "evidence": "not in the answer"}
    good = mod.validate_grading({"expectations": [other, ok]}, STATEMENTS, bodies)
    assert [e["text"] for e in good["expectations"]] == STATEMENTS  # the text comes from the script's own list
    assert good["summary"] == {
        "passed": 1,
        "failed": 1,
        "total": 2,
        "pass_rate": 0.5,
        "quote_misses": 0,
        "quote_misses_first": 0,
        "absent_passes": 0,
    }
    for bad in (
        {**other, "passed": "false"},
        {**other, "n": 3},
        {**other, "n": True},
        {**other, "evidence": " "},
        {**other, "evidence": []},
        {"text": STATEMENTS[1], "passed": False, "evidence": "x"},  # a reply by text, not by number
    ):
        with pytest.raises(mod.Fault):
            mod.validate_grading({"expectations": [ok, bad]}, STATEMENTS, bodies)
    summary = {"passed": 2, "failed": 0, "total": 2, "pass_rate": 1}
    with pytest.raises(mod.Fault):
        mod.validate_grading({"expectations": [ok, other], "summary": summary}, STATEMENTS, bodies)
    noted = mod.validate_grading({"expectations": [ok, other]}, STATEMENTS, [("a.md", "something else entirely")])
    assert noted["expectations"][0]["passed"] is False
    assert noted["expectations"][0]["evidence"] == "evidence not quoted verbatim in the answer"
    assert noted["summary"]["passed"] == 0
    assert noted["summary"]["quote_misses"] == 1
    assert any("the answer is written" in n for n in noted["notes"])  # the grader's own words are kept in the notes


def test_empty_output_fails_every_statement_without_a_model_call(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "empty")
    assert run_cmd(world).returncode == 0
    monkeypatch.delenv("FAKE_MODE")
    assert grade_cmd(world).returncode == 0
    data = grading_json(world)
    assert [e["evidence"] for e in data["expectations"]] == [
        "no output",
        "no output",
    ]  # changed-files.txt alone is none
    assert data["summary"]["passed"] == 0
    assert [c["grade"] for c in calls(world)] == [False]  # only the run called the model


def test_resume_skips_finished_runs_and_status_reports(world):
    assert run_cmd(world).returncode == 0
    again = run_cmd(world)
    assert again.returncode == 0
    assert "skip (finished)" in again.stdout
    assert len(calls(world)) == 1
    base = [sys.executable, str(SCRIPT), "status", "--out", str(world["out"]), "--configs", "without_skill"]
    base += ["--runs", "2"]
    status = subprocess.run(base, capture_output=True, text=True, check=False).stdout
    assert "run   case-a/without_skill/run-1: done" in status
    assert "run   case-a/without_skill/run-2: missing" in status
    assert "grade case-a/without_skill/run-1: missing" in status
    (run_dir_of(world) / "grading.json").write_text("{}", encoding="utf-8")
    status = subprocess.run(base, capture_output=True, text=True, check=False).stdout
    assert "grade case-a/without_skill/run-1: faulty" in status


def test_plan_lists_every_run_and_grade_command(world):
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "demo", "--cases-root", str(world["cases_root"])]
    args += ["--configs", "with_skill,without_skill", "--runs", "5", "--out", str(world["out"])]
    lines = subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip().splitlines()
    assert len(lines) == 1 * 2 * 5 * 2
    assert sum(" run --skill " in ln for ln in lines) == 10
    assert sum(" grade --case-dir " in ln for ln in lines) == 10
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
    # the frozen commit of a case with copy-refs has a history that touches no hidden folder (the guard needs it)
    sh(["git", "checkout", "-q", "-b", "frozenline", "HEAD~1"], repo)
    (repo / "frozen.md").write_text("frozen\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "frozen line"], repo)
    world["sha"] = sh(["git", "rev-parse", "HEAD"], repo).strip()
    sh(["git", "checkout", "-q", "-"], repo)
    (world["case"] / "case.yaml").write_text(f"name: case-a\nfrozen_commit: {world['sha']}\n", encoding="utf-8")
    (repo / "later.md").write_text("later\n", encoding="utf-8")
    sh(["git", "checkout", "-q", "-b", "later"], repo)
    sh(["git", "add", "-A"], repo)
    late = {**os.environ, "GIT_COMMITTER_DATE": "2099-01-01T00:00:00Z", "GIT_AUTHOR_DATE": "2099-01-01T00:00:00Z"}
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "later"], repo, env=late)
    sh(["git", "checkout", "-q", "-"], repo)
    lines = [f"main {world['sha']}", "refs/tags/archive-old refs/tags/archive/old", "refs/heads/later refs/heads/later"]
    (world["case"] / "copy-refs.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return world


def test_copy_with_copy_refs_is_a_child_of_origin_main(with_refs):
    done = run_cmd(with_refs, "without_skill", 1, "--allow-leaky-refs")
    assert done.returncode == 0, done.stdout
    copy = copy_of(with_refs)
    frozen = with_refs["sha"]
    assert sh(["git", "rev-parse", "origin/main"], copy).strip() == frozen
    assert sh(["git", "merge-base", "main", "origin/main"], copy).strip() == frozen
    assert sh(["git", "rev-parse", "main^"], copy).strip() == frozen
    assert sh(["git", "remote"], copy).strip() == ""
    # a fetched ref compares against origin/main: the later commit is one patch origin/main does not have
    cherry = sh(["git", "cherry", "origin/main", "refs/heads/later"], copy).split("\n")
    assert [ln[:2] for ln in cherry if ln] == ["+ ", "+ "]  # `two` and `later`, neither is on origin/main
    # the hidden folders are deleted in the child commit, the placed file is added there
    changed = sh(["git", "diff", "--name-status", "origin/main", "main"], copy).splitlines()
    assert "A\tinput.md" in changed
    assert not (copy / "docs/process/skill-evals-unseen").exists()
    assert run_json(with_refs)["history"] == {"origin_main": frozen, "commits": 2, "guard": "ok"}


def test_history_touching_a_hidden_folder_exits_2_naming_the_commit(world):
    (world["case"] / "copy-refs.txt").write_text(f"main {world['sha']}\n", encoding="utf-8")
    done = run_cmd(world)
    assert done.returncode == 2
    assert "touching a hidden folder" in done.stdout
    two = sh(["git", "log", "-1", "--format=%h", world["sha"]], world["repo"]).strip()
    assert f"first: {two} two" in done.stdout
    assert not world["log"].exists()
    assert not copies(world)


def test_side_branch_commit_touching_a_hidden_folder_is_caught_after_a_merge_drops_it(world):
    repo = world["repo"]
    ident = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    home = sh(["git", "branch", "--show-current"], repo).strip()
    sh(["git", "checkout", "-q", "-b", "clean", "HEAD~1"], repo)
    sh(["git", "checkout", "-q", "-b", "side"], repo)
    hidden = repo / "docs/process/skill-evals-unseen/leak.md"
    hidden.parent.mkdir(parents=True, exist_ok=True)
    hidden.write_text("leak\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh([*ident, "commit", "-q", "-m", "side leak"], repo)
    sh(["git", "checkout", "-q", "clean"], repo)
    (repo / "mainline.md").write_text("m\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh([*ident, "commit", "-q", "-m", "mainline"], repo)
    sh([*ident, "merge", "-q", "-s", "ours", "--no-ff", "-m", "merge drops side", "side"], repo)
    sha = sh(["git", "rev-parse", "HEAD"], repo).strip()
    sh(["git", "checkout", "-q", home], repo)  # back to the world's branch: the standard file is read from the checkout
    # the merge's tree has no hidden file: without --full-history the side commit is simplified away
    assert "leak.md" not in sh(["git", "ls-tree", "-r", "--name-only", sha], repo)
    (world["case"] / "case.yaml").write_text(f"name: case-a\nfrozen_commit: {sha}\n", encoding="utf-8")
    (world["case"] / "copy-refs.txt").write_text(f"main {sha}\n", encoding="utf-8")
    done = run_cmd(world)
    assert done.returncode == 2, done.stdout
    assert "touching a hidden folder" in done.stdout
    assert "2 commit(s) touching a hidden folder" in done.stdout  # the merge and the dropped side commit


def test_a_case_without_copy_refs_has_no_history_record(world):
    assert run_cmd(world).returncode == 0
    assert run_json(world)["history"] is None
    probe = subprocess.run(
        ["git", "rev-parse", "--verify", "-q", "origin/main"],
        cwd=copy_of(world),
        check=False,
    )
    assert probe.returncode != 0


def refs_of(copy):
    return sh(["git", "for-each-ref", "--format=%(refname)"], copy).split()


def test_listed_refs_are_created_with_no_remote_and_leak_facts_recorded(with_refs):
    done = run_cmd(with_refs, "without_skill", 1, "--allow-leaky-refs")
    assert done.returncode == 0, done.stdout
    copy = copy_of(with_refs)
    assert "refs/tags/archive/old" in refs_of(copy)
    assert "refs/heads/later" in refs_of(copy)
    assert sh(["git", "remote"], copy).strip() == ""
    meta = run_json(with_refs)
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
    assert not copies(with_refs)  # the half-built copy is removed
    assert not with_refs["log"].exists()  # the model was never called


def test_a_leaky_ref_is_fatal_by_default(with_refs):
    done = run_cmd(with_refs)
    assert done.returncode == 2
    assert "WARN ref refs/heads/later" in done.stdout
    assert "leak warning" in done.stdout
    assert not with_refs["log"].exists()
    assert not copies(with_refs)


def test_strict_refs_passes_when_no_ref_leaks(with_refs):
    (with_refs["case"] / "copy-refs.txt").write_text(
        f"main {with_refs['sha']}\nrefs/tags/archive-old refs/tags/archive/old\n"
    )
    assert run_cmd(with_refs, "without_skill", 1, "--strict-refs").returncode == 0


def test_a_case_without_copy_refs_records_none(world):
    assert run_cmd(world).returncode == 0
    meta = run_json(world)
    assert meta["copy_refs_applied"] is False
    assert meta["copy_refs"] == []


# ---- helper skill folders ----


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


def test_only_allowlisted_skill_files_reach_the_copy(world, tmp_path):
    draft = make_skill_dir(tmp_path)
    expect = ["SKILL.md", "assets/t.txt", "notes/extra.md", "references/guide.md", "scripts/a.py"]
    done = run_cmd(world, "with_skill", 1, "--skill-dir", str(draft))
    assert done.returncode == 0, done.stdout
    assert placed_in(copy_of(world, "with_skill")) == expect
    meta = run_json(world, "with_skill")
    assert sorted(meta["skill_files_placed"]) == sorted(f".claude/skills/demo/{f}" for f in expect)
    assert run_cmd(world, "old_skill", 1, "--skill-dir", str(draft)).returncode == 0
    assert placed_in(copy_of(world, "old_skill")) == expect
    assert run_cmd(world, "without_skill", 1, "--extra-skill-dir", f"lanes={draft}").returncode == 0
    assert placed_in(copy_of(world, "without_skill"), "lanes") == expect


def test_n1_helper_scripts_named_by_repo_root_path_are_placed(world, tmp_path):
    draft = tmp_path / "owner"
    for rel, body in {
        "SKILL.md": (
            "Run `.claude/skills/owner-decision/spec_search.py` then docs/process/skill-drafts/owner-decision/"
            "add_decision_row.py and tools/check_brief.py.\n"
        ),
        "spec_search.py": "print(1)\n",
        "add_decision_row.py": "print(2)\n",
        "unnamed.py": "print(3)\n",
        "cases.md": "never\n",
    }.items():
        (draft / rel).parent.mkdir(parents=True, exist_ok=True)
        (draft / rel).write_text(body, encoding="utf-8")
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(draft)).returncode == 0
    assert placed_in(copy_of(world, "with_skill")) == ["SKILL.md", "add_decision_row.py", "spec_search.py"]


def test_n4_names_are_plain_and_a_mistyped_pair_name_cannot_slip_through(world):
    for bad in ("../x", "a/b", ".."):
        done = run_cmd(world, "without_skill", 1, "--extra-skill-dir", f"{bad}={world['skill']}")
        assert done.returncode == 2, bad
    assert not (world["tmp"] / "x").exists()
    done = run_cmd(world, "old_skill", 1, skill=" Owner-Decision ")  # mistyped name is checked as owner-decision
    assert done.returncode == 2
    assert "owner-decision" in done.stdout
    assert run_cmd(world, "old_skill", 2, skill="owner/decision").returncode == 2


def test_other_copy_sites_never_move_the_skill_or_graders(world, tmp_path):
    draft = make_skill_dir(tmp_path)
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(draft)).returncode == 0
    copy = copy_of(world, "with_skill")
    (copy / ".claude/skills/demo/SKILL.md").write_text("edited by the run\n", encoding="utf-8")
    mod = load_module()
    assert ("M", ".claude/skills/demo/SKILL.md") in mod.changed_files(copy)  # a modified skill file shows as changed
    assert not mod.keep_in_outputs(".claude/skills/demo/SKILL.md")  # but is never copied out for the grader
    assert mod.keep_in_outputs("parked-audit.md")


def status_args(world, runs=3):
    cmd = [sys.executable, str(SCRIPT), "status", "--out", str(world["out"]), "--configs", "without_skill"]
    return [*cmd, "--runs", str(runs), "--cases-root", str(world["cases_root"])]


def test_a_failed_run_is_never_graded(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "fail")
    assert run_cmd(world).returncode == 1
    monkeypatch.delenv("FAKE_MODE")
    done = grade_cmd(world)
    assert done.returncode == 2
    assert "run did not complete, rerun it" in done.stdout
    assert not (run_dir_of(world) / "grading.json").exists()
    status = subprocess.run(status_args(world, runs=1), capture_output=True, text=True, check=False)
    assert "run   case-a/without_skill/run-1: faulty" in status.stdout
    assert status.returncode == 1


def test_a_timed_out_run_is_graded_with_a_note_and_status_says_so(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "slow")
    assert run_cmd(world, "without_skill", 1, "--timeout", "2").returncode == 0
    assert run_json(world)["outcome"] == "timed_out"
    monkeypatch.delenv("FAKE_MODE")
    assert grade_cmd(world).returncode == 0
    assert "run timed out" in grading_json(world)["notes"]
    status = subprocess.run(status_args(world, runs=1), capture_output=True, text=True, check=False)
    assert "run   case-a/without_skill/run-1: done (timed out)" in status.stdout
    assert status.returncode == 0


def test_status_exits_1_when_missing_and_flags_a_stale_grading(world):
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


def test_only_allowlisted_environment_reaches_the_run_and_the_grader(world):
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    run_call, grade_call = calls(world)
    mod = load_module()
    for call in (run_call, grade_call):
        allowed = [n for n in call["env"] if n in mod.ENV_ALLOW or n.startswith(mod.ENV_ALLOW_PREFIXES)]
        extra = (
            set(call["env"]) - set(allowed) - set(mod.ENV_SET) - {"FAKE_LOG", "FAKE_MODE", "FAKE_MASKED", "FAKE_KID"}
        )
        assert not extra, extra
        assert "GH_TOKEN" not in call["env"]
        assert "CLAUDE_CODE_MESSAGING_TOKEN" not in call["env"]
        assert call["oldpwd"] is None
        assert call["pwd"] == call["cwd"]
        assert "XDG_STATE_HOME" in call["env"]
        assert call["tmpdir"].startswith(str(world["scratch"]))  # m5: a private TMPDIR, not the shared one
    meta = run_json(world)
    assert "PATH" in meta["env_names"]
    assert not any("TOKEN" in n for n in meta["env_names"])
    assert "must-not-reach-the-run" not in json.dumps(meta)


def test_a_plan_passes_every_option_through(world, tmp_path):
    commits = tmp_path / "commits.txt"
    commits.write_text("case-a abc1234\n", encoding="utf-8")
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "demo", "--cases-root", str(world["cases_root"])]
    args += ["--configs", "with_skill", "--runs", "1", "--out", str(world["out"]), "--commits-file", str(commits)]
    args += ["--skill-name-in-copy", "lanes", "--extra-skill-dir", "x=/p", "--strict-refs", "--scratch", "/s"]
    args += ["--allow-leaky-refs", "--commit", "deadbee", "--pass-env", "MY_KEY", "--no-contain"]
    lines = subprocess.run(args, capture_output=True, text=True, check=True).stdout.splitlines()
    run_line = next(ln for ln in lines if " run --skill " in ln)
    grade_line = next(ln for ln in lines if " grade --case-dir " in ln)
    for piece in ("--commit abc1234", "--skill-name-in-copy lanes", "--extra-skill-dir x=/p", "--strict-refs"):
        assert piece in run_line
    assert "--scratch /s" in run_line
    assert "--allow-leaky-refs" in run_line
    assert "--pass-env MY_KEY" in run_line
    assert "--pass-env MY_KEY" in grade_line
    assert "--no-contain" in run_line
    assert "deadbee" not in run_line  # the per-case commit wins over the global one


def test_commit_wordings_conflicts_and_main_line(world):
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


def test_list_commits_reports_found_and_missing(world):
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "demo", "--cases-root", str(world["cases_root"])]
    args += ["--configs", "without_skill", "--out", str(world["out"]), "--list-commits"]
    done = subprocess.run(args, capture_output=True, text=True, check=False)
    assert done.stdout.strip() == f"case-a\t{world['sha']}"
    (world["case"] / "case.yaml").write_text("name: case-a\n", encoding="utf-8")
    done = subprocess.run(args, capture_output=True, text=True, check=False)
    assert done.stdout.strip() == "case-a\tMISSING"
    assert done.returncode == 2


def test_metadata_mismatch_faults(world):
    assert run_cmd(world).returncode == 0
    (world["case"] / "prompt.md").write_text("---\nmax_turns: 5\n---\n\nA different task.\n", encoding="utf-8")
    before = len(copies(world))
    done = run_cmd(world, "without_skill", 2)
    assert done.returncode == 2
    assert "eval_metadata.json" in done.stdout
    assert len(copies(world)) == before  # no new copy was built


def test_each_run_gets_a_random_neutral_folder_and_an_owner_file(world):
    assert run_cmd(world, "without_skill", 1).returncode == 0
    assert run_cmd(world, "without_skill", 2).returncode == 0
    first, second = copy_of(world, "without_skill", 1), copy_of(world, "without_skill", 2)
    assert first != second
    for copy in (first, second):
        assert copy.name == "w"
        assert len(copy.parent.name) == 8
        assert "case-a" not in str(copy)
        assert "without_skill" not in str(copy)
        owner = json.loads((copy.parent / "owner.json").read_text(encoding="utf-8"))
        assert owner["pid"] > 0
        assert owner["started"]


# ---- S1: statements only ----


def test_s1_the_grader_never_sees_the_evidence_paragraph(world):
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    grader_call = next(c for c in calls(world) if c["grade"])
    assert SECRET not in grader_call["stdin"]
    assert SECRET not in grader_call["folder_text"]  # every file in the grader's folder
    assert "Kind: work" not in grader_call["stdin"]
    for path in (
        world["out"] / "case-a" / "eval_metadata.json",
        run_dir_of(world) / "grading.json",
        run_dir_of(world) / "run.json",
    ):
        assert SECRET not in path.read_text(encoding="utf-8")
    assert [e["text"] for e in grading_json(world)["expectations"]] == STATEMENTS


def test_s1_unexpected_grader_file_shape_exits_2(world):
    (world["case"] / "graders" / "02-s.md").write_text(f"{STATEMENTS[1]}\n\nThis is a second paragraph.\n")
    done = run_cmd(world)
    assert done.returncode == 2
    assert "02-s.md" in done.stdout
    assert not copies(world)


@pytest.mark.parametrize("head", ["Kind: work", "Class: trace", "Evidence (real record): x"])
def test_s1_accepted_second_paragraph_starts(world, head):
    (world["case"] / "graders" / "02-s.md").write_text(f"---\nweight: 1\n---\n\n{STATEMENTS[1]}\n\n{head}\n")
    assert run_cmd(world).returncode == 0


# ---- S5: pairing by content ----


def pair_args(w, config, lanes_dir, extra=()):
    return run_cmd(
        w, config, 1, "--extra-skill-dir", f"lanes={lanes_dir}", *extra, skill="coordinate-parallel-sessions"
    )


def test_s5_baseline_with_the_draft_folder_exits_2_and_with_skill_with_the_live_folder_exits_2(world, tmp_path):
    draft = make_skill_dir(tmp_path)
    live = tmp_path / "live-lanes"
    done = pair_args(world, "without_skill", draft)
    assert done.returncode == 2
    assert "must place the live text of `lanes`" in done.stdout
    done = pair_args(world, "with_skill", live, ["--skill-dir", str(draft)])
    assert done.returncode == 2
    assert "places the live text of `lanes`" in done.stdout
    assert not world["log"].exists()
    assert pair_args(world, "without_skill", live).returncode == 0
    assert pair_args(world, "old_skill", live).returncode == 0
    assert pair_args(world, "with_skill", draft, ["--skill-dir", str(draft)]).returncode == 0
    assert run_cmd(world, "without_skill", 2, skill="coordinate-parallel-sessions").returncode == 2  # no lanes at all


def test_s5_owner_decision_old_skill_must_be_the_live_text(world, tmp_path):
    draft = make_skill_dir(tmp_path)
    live = tmp_path / "live-od"
    assert run_cmd(world, "old_skill", 1, skill="owner-decision").returncode == 2
    assert run_cmd(world, "old_skill", 1, "--skill-dir", str(draft), skill="owner-decision").returncode == 2
    assert run_cmd(world, "old_skill", 1, "--skill-dir", str(live), skill="owner-decision").returncode == 0
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(live), skill="owner-decision").returncode == 2
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(draft), skill="owner-decision").returncode == 0
    assert run_cmd(world, "without_skill", 1, skill="owner-decision").returncode == 0
    helped = subprocess.run([sys.executable, str(SCRIPT), "run", "--help"], capture_output=True, text=True, check=False)
    assert "coordinate-parallel-sessions" in helped.stdout


def test_s5_plan_gives_each_configuration_its_own_extra_folder(world):
    args = [sys.executable, str(SCRIPT), "plan", "--skill", "coordinate-parallel-sessions"]
    args += ["--cases-root", str(world["cases_root"]), "--configs", "with_skill,without_skill,old_skill"]
    args += ["--runs", "1", "--out", str(world["out"]), "--skill-dir", "/d/skill"]
    args += ["--extra-skill-dir", "lanes=/d/lanes", "--old-extra-skill-dir", "lanes=/live/lanes"]
    lines = subprocess.run(args, capture_output=True, text=True, check=True).stdout.splitlines()
    runs = {ln.split("--config ")[1].split()[0]: ln for ln in lines if " run --skill " in ln}
    assert "--extra-skill-dir lanes=/d/lanes" in runs["with_skill"]
    assert "/live/lanes" not in runs["with_skill"]
    for config in ("without_skill", "old_skill"):
        assert "--extra-skill-dir lanes=/live/lanes" in runs[config]
        assert "/d/lanes" not in runs[config]


# ---- S6: hashes ----


def test_s6_hashes_are_recorded_and_a_changed_skill_text_between_runs_exits_2(world, tmp_path):
    mod = load_module()
    skill = world["skill"]
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(skill)).returncode == 0
    assert run_cmd(world, "without_skill", 1).returncode == 0
    run = run_json(world, "with_skill")
    want = mod.sha256_of("new skill text\n")
    assert run["hashes"]["skill_files"] == {".claude/skills/demo/SKILL.md": want}
    assert run_json(world, "without_skill")["hashes"]["skill_files"] == {}
    for key in ("prompt", "statements", "standard"):
        assert len(run["hashes"][key]) == 64
    first = json.loads((world["out"] / "case-a" / "eval_metadata.json").read_text(encoding="utf-8"))
    assert first["hashes"]["statements"] == run["hashes"]["statements"]
    assert first["configs"]["with_skill"]["skill_files"] == run["hashes"]["skill_files"]
    assert first["configs"]["without_skill"]["skill_files"] == {}
    assert grade_cmd(world, "with_skill").returncode == 0
    graded = grading_json(world, "with_skill")
    assert graded["hashes"]["statements"] == run["hashes"]["statements"]
    assert graded["hashes"]["skill_files"] == run["hashes"]["skill_files"]
    (skill / "SKILL.md").write_text("edited between runs\n", encoding="utf-8")
    done = run_cmd(world, "with_skill", 2, "--skill-dir", str(skill))
    assert done.returncode == 2
    assert "differ from the first with_skill run" in done.stdout


def test_s6_statements_edited_between_run_and_grading_exit_2(world):
    assert run_cmd(world).returncode == 0
    (world["case"] / "graders" / "01-s.md").write_text("---\nweight: 1\n---\n\nA changed statement.\n")
    done = grade_cmd(world)
    assert done.returncode == 2
    assert "statements differs" in done.stdout
    assert not (run_dir_of(world) / "grading.json").exists()
    assert run_cmd(world, "without_skill", 2).returncode == 2  # a later run is refused too


def test_s6_frozen_graders_are_checked_against_the_frozen_commit(tmp_path):
    mod = load_module()
    repo = tmp_path / "r"
    case = repo / "unseen" / "skill" / "case-1"
    (case / "graders").mkdir(parents=True)
    (case / "graders" / "01.md").write_text("A statement.\n", encoding="utf-8")
    sh(["git", "init", "-q"], repo)
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "freeze"], repo)
    sha = sh(["git", "rev-parse", "HEAD"], repo).strip()
    assert mod.frozen_check(case, repo) is None  # no FROZEN.md: nothing to check
    (case.parent / "FROZEN.md").write_text(f"Frozen on 2026-12-07\nsha: {sha}\n", encoding="utf-8")
    assert mod.frozen_check(case, repo) == sha
    (case / "graders" / "01.md").write_text("A different statement.\n", encoding="utf-8")
    with pytest.raises(mod.Fault, match="differ from the frozen commit"):
        mod.frozen_check(case, repo)


# ---- S7: quote rule ----


def test_s7_quote_normalisation_and_false_passes():
    mod = load_module()
    bodies = mod.bodies_of([("a.md", "The **Branch** `fix/money_wording` is “outside main” – kept here.\n")])
    holds = (
        "the branch fix/money_wording is",  # case, bold marks, backticks
        '"the branch fix/money_wording is"',  # wrapped in quotation marks
        'is "outside main" - kept here',  # curly against straight quotes, dash folding
        "THE   BRANCH\nfix/money_wording",  # case and space runs
    )
    for quote in holds:
        assert mod.quote_problem(quote, bodies) is None, quote
    misses = (
        "t",  # one letter
        "outside main",  # fewer than 3 words
        "kept here.",  # a full stop that is not in the text, two words
        "branch is outside main kept",  # quotation marks and dash left out
        "=== a.md ===",  # the script's own header
        "The Branch ... kept here",  # two places joined
        "the branch is unrelated planted",  # a planted word
    )
    for quote in misses:
        assert mod.quote_problem(quote, bodies), quote
    assert mod.quote_problem("ABSENT: zebra crossing", bodies, True) is None
    assert "occurs" in mod.quote_problem("ABSENT: outside main", bodies, True)
    assert mod.quote_problem("ABSENT:", bodies, True)
    assert "does not ask" in mod.quote_problem("ABSENT: zebra crossing", bodies)  # not an absence statement: a miss
    assert mod.quote_problem("ABSENT: zebra", bodies, True)  # one word: too short
    assert mod.quote_problem("ABSENT: a/b.md", bodies, True)  # path under 8 characters
    assert mod.quote_problem("ABSENT: docs/x/y.md", bodies, True) is None  # path-like, 8 or more


def test_s7_headers_of_the_answer_files_are_not_searched(world):
    assert run_cmd(world).returncode == 0
    mod = load_module()
    bodies = mod.answer_bodies(run_dir_of(world) / "outputs")
    names = [n for n, _ in bodies]
    assert "stdout.txt" in names
    assert mod.quote_problem("=== stdout.txt ===", mod.bodies_of(bodies))


def test_s7_one_reask_on_a_miss_and_quote_misses_in_the_summary(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "reask")
    assert grade_cmd(world).returncode == 0
    grader_calls = [c for c in calls(world) if c["grade"]]
    assert len(grader_calls) == 2
    assert "do not hold against the answer files" in grader_calls[1]["stdin"]
    summary = grading_json(world)["summary"]
    assert (summary["passed"], summary["quote_misses"], summary["quote_misses_first"]) == (2, 0, 2)


def test_i5c_extract_json_handles_fences_prose_and_braces_in_prose_and_faults_on_broken():
    mod = load_module()
    obj = {"expectations": [{"n": 1, "passed": True, "evidence": ["a b c"]}], "notes": []}
    body = json.dumps(obj)
    assert mod.extract_json(f"```json\n{body}\n```") == obj
    assert mod.extract_json(f"Sure, here it is:\n{body}\nDone.") == obj
    assert mod.extract_json(f"Per {{n}} statement: {body} and a stray }} here") == obj
    assert mod.extract_json(f'{{"note": "x"}} then {body}') == obj  # the object with the expectations wins
    for broken in ('{"expectations": [{"n": 1 "passed": true}', "no json at all", '{"expectations": [1,]}'):
        with pytest.raises(mod.Fault):
            mod.extract_json(broken)


def test_i5c_invalid_json_reply_is_asked_again_once_and_counted(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "badjson")
    assert grade_cmd(world).returncode == 0
    grader_calls = [c for c in calls(world) if c["grade"]]
    assert len(grader_calls) == 2
    assert "reply with only the JSON object" in grader_calls[1]["stdin"]
    grading = grading_json(world)
    assert grading["parse_retries"] == 1
    assert grading["summary"]["passed"] == 2


def test_i5c_two_invalid_replies_fault_cleanly_with_no_grading(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "badjson2")
    done = grade_cmd(world)
    assert done.returncode == 2
    assert "not valid JSON" in done.stdout
    assert len([c for c in calls(world) if c["grade"]]) == 2
    assert not (run_dir_of(world) / "grading.json").exists()


@pytest.mark.parametrize("mode", ["noexp", "short1"])
def test_t5_a_shape_fault_is_asked_again_once_with_the_fault_and_all_numbers(world, monkeypatch, mode):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", mode)
    assert grade_cmd(world).returncode == 0
    grader_calls = [c for c in calls(world) if c["grade"]]
    assert len(grader_calls) == 2
    again = grader_calls[1]["stdin"]
    assert "FAULT" in again and "one entry for each of statements 1..2" in again
    grading = grading_json(world)
    assert grading["parse_retries"] == 1 and grading["shape_retries"] == 1
    assert grading["summary"]["passed"] == 2


@pytest.mark.parametrize("mode", ["noexp2", "short1x2"])
def test_t5_two_shape_faults_fault_cleanly_with_no_grading(world, monkeypatch, mode):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", mode)
    done = grade_cmd(world)
    assert done.returncode == 2
    assert len([c for c in calls(world) if c["grade"]]) == 2
    assert not (run_dir_of(world) / "grading.json").exists()


def test_i5c_fenced_reply_with_prose_grades_with_no_retry(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "fencedprose")
    assert grade_cmd(world).returncode == 0
    assert len([c for c in calls(world) if c["grade"]]) == 1
    assert grading_json(world)["parse_retries"] == 0


def test_s7_a_quote_that_fails_twice_is_a_fail_and_counted(world):
    assert run_cmd(world).returncode == 0
    (run_dir_of(world) / "outputs" / "files" / "answer.md").write_text("other text\n", encoding="utf-8")
    (run_dir_of(world) / "outputs" / "stdout.txt").write_text("x\n", encoding="utf-8")
    assert grade_cmd(world).returncode == 0
    data = grading_json(world)
    assert data["summary"]["passed"] == 0
    assert data["summary"]["quote_misses"] == 2
    assert {e["evidence"] for e in data["expectations"]} == {"evidence not quoted verbatim in the answer"}
    assert len([c for c in calls(world) if c["grade"]]) == 2  # exactly one re-ask


def test_s7_absence_statements_use_the_fixed_form(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "absent")
    first = world["case"] / "graders" / "01-s.md"
    unmarked = first.read_text(encoding="utf-8")
    assert grade_cmd(world).returncode == 0  # statement 1 is not marked `Check: absence`: its ABSENT is a miss
    data = grading_json(world)
    assert [e["passed"] for e in data["expectations"]] == [False, False]
    assert data["summary"]["absent_passes"] == 0
    first.write_text(unmarked + "\nCheck: absence\nCheck: absence-only\n", encoding="utf-8")
    assert grade_cmd(world).returncode == 2  # the flags are hashed: changed between run and grade is refused
    shutil.rmtree(world["out"])  # a fresh run under the new flags
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    data = grading_json(world)
    assert [e["passed"] for e in data["expectations"]] == [True, False]  # zebra absent: pass; "written here" present
    assert data["expectations"][0]["evidence"] == "ABSENT: zebra crossing"
    assert data["summary"]["quote_misses"] == 1
    assert data["summary"]["absent_passes"] == 1
    request = [c for c in calls(world) if c["grade"]][-1]["stdin"]
    assert "STATEMENT 1: Answer names the first branch. [this statement asks for an absence only]" in request
    assert "STATEMENT 2: Answer names the second branch.\n" in request
    assert "Check: absence" not in request  # only the flag reaches the grader, never the grader file's line


def test_t4_check_absence_line_is_read_by_statements_of(world):
    mod = load_module()
    assert [bool(s.absence) for _, s in mod.statements_of(world["case"])] == [False, False]
    first = world["case"] / "graders" / "01-s.md"
    first.write_text(first.read_text(encoding="utf-8") + "Check: absence\n", encoding="utf-8")
    got = mod.statements_of(world["case"])
    assert [(str(s), s.absence) for _, s in got] == [(STATEMENTS[0], True), (STATEMENTS[1], False)]


def test_t4_a_forced_rerun_is_not_a_redo_and_is_recorded(world):
    assert run_cmd(world).returncode == 0
    assert run_cmd(world, "without_skill", 1, "--force").returncode == 0
    assert run_json(world)["attempts"] == 1
    assert run_json(world)["forced"] is True
    lines = [
        json.loads(x)
        for x in (run_dir_of(world).parent / "attempts-run-1.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [x["forced"] for x in lines] == [False, True]


def test_t4_metadata_is_written_under_a_lock(world, tmp_path):
    mod = load_module()
    meta = tmp_path / "iter" / "case-a" / "eval_metadata.json"
    first = {"eval_name": "case-a", "prompt": "p", "assertions": [], "commit": "c", "hashes": {}}
    names = [f"cfg{i}" for i in range(12)]
    threads = [threading.Thread(target=mod.record_metadata, args=(meta, first, n, {"f": n})) for n in names]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(json.loads(meta.read_text(encoding="utf-8"))["configs"]) == sorted(names)
    assert meta.with_name("eval_metadata.json.lock").is_file()


def freeze_repo(tmp_path):
    repo = tmp_path / "frozen-repo"
    case = repo / "unseen" / "skill" / "case-1"
    (case / "graders").mkdir(parents=True)
    (case / "graders" / "01.md").write_text("A statement.\n", encoding="utf-8")
    (case / "case.yaml").write_text("kind: away\n", encoding="utf-8")
    sh(["git", "init", "-q"], repo)
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c"], repo)
    return repo, case.parent


def freeze_cmd(root, out):
    args = [sys.executable, str(SCRIPT), "freeze", "--cases-root", str(root), "--out", str(out)]
    return subprocess.run(args, capture_output=True, text=True, check=False)


def test_t4_freeze_writes_commit_date_and_hashes_and_refuses_a_dirty_file(tmp_path):
    mod = load_module()
    repo, root = freeze_repo(tmp_path)
    sha = sh(["git", "rev-parse", "HEAD"], repo).strip()
    out = tmp_path / "FROZEN.md"
    done = freeze_cmd(root, out)
    assert done.returncode == 0, done.stdout
    text = out.read_text(encoding="utf-8")
    assert f"Frozen commit: {sha}" in text
    assert mod.sha256_of(b"A statement.\n") + "  case-1/graders/01.md" in text
    assert mod.sha256_of(b"kind: away\n") + "  case-1/case.yaml" in text
    grader = root / "case-1" / "graders" / "01.md"
    grader.write_text("Changed.\n", encoding="utf-8")  # modified
    assert freeze_cmd(root, out).returncode == 2
    sh(["git", "add", "-A"], repo)  # staged
    assert freeze_cmd(root, out).returncode == 2
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "d"], repo)
    assert freeze_cmd(root, out).returncode == 0
    (root / "case-1" / "graders" / "02.md").write_text("New.\n", encoding="utf-8")  # untracked
    assert freeze_cmd(root, out).returncode == 2
    assert mod.untracked_graders(root / "case-1") == ["graders/02.md"]


def test_t4_untracked_graders_are_listed_from_the_case_folder(world):
    mod = load_module()
    _repo, root = freeze_repo(world["tmp"])
    assert mod.untracked_graders(root / "case-1") == []
    (root / "case-1" / "graders" / "02.md").write_text("New.\n", encoding="utf-8")
    assert mod.untracked_graders(root / "case-1") == ["graders/02.md"]


def test_s7_changed_files_list_covers_committed_ignored_untracked_and_deleted(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "gitwork")
    assert run_cmd(world).returncode == 0
    text = (run_dir_of(world) / "outputs" / "changed-files.txt").read_text(encoding="utf-8")
    assert text.splitlines() == [
        "file added by the run: .gitignore",
        "file deleted by the run: README.md",
        "file added by the run: answer.md",
        "file added by the run: c.md",
        "file added by the run: secret.log",
    ]
    files = run_dir_of(world) / "outputs" / "files"
    assert (files / "secret.log").is_file()
    assert not (files / "README.md").exists()
    assert run_json(world)["deleted_files"] == ["README.md"]


def test_s7_no_changes_gives_a_one_line_list(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "empty")
    assert run_cmd(world).returncode == 0
    text = (run_dir_of(world) / "outputs" / "changed-files.txt").read_text(encoding="utf-8")
    assert text == "no file was added, changed or deleted by the run\n"


# ---- S8: outcome classes ----


def test_s8_turn_limit_is_graded_with_a_note_not_redone(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "turnlimit")
    done = run_cmd(world)
    assert done.returncode == 0, done.stdout
    meta = run_json(world)
    assert (meta["outcome"], meta["exit_code"], meta["turn_limit_reached"]) == ("turn_limit", 1, True)
    monkeypatch.delenv("FAKE_MODE")
    assert grade_cmd(world).returncode == 0
    assert "run reached its turn limit" in grading_json(world)["notes"]
    status = subprocess.run(status_args(world, runs=1), capture_output=True, text=True, check=False)
    assert "done (turn limit)" in status.stdout


def test_s8_error_is_redone_and_three_failed_attempts_stop(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "streamerr")
    for attempt in (1, 2, 3):
        done = run_cmd(world)
        assert done.returncode == 1, (attempt, done.stdout)
        assert run_json(world)["attempts"] == attempt
    lines = (world["out"] / "case-a" / "without_skill" / "attempts-run-1.jsonl").read_text().splitlines()
    assert [json.loads(ln)["outcome"] for ln in lines] == ["error"] * 3
    done = run_cmd(world)
    assert done.returncode == 2
    assert "3 failed attempts" in done.stdout
    assert len(calls(world)) == 3  # the fourth attempt made no call


def test_s8_skill_loaded_and_denied_tools_are_recorded(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "stream_ok")
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(world["skill"])).returncode == 0
    meta = run_json(world, "with_skill")
    assert (meta["skill_loaded"], meta["skills_loaded"], meta["outcome"]) == (True, ["demo"], "finished")
    assert "done" in (run_dir_of(world, "with_skill") / "outputs" / "stdout.txt").read_text(encoding="utf-8")
    monkeypatch.setenv("FAKE_MODE", "denied")
    assert run_cmd(world, "with_skill", 2, "--skill-dir", str(world["skill"])).returncode == 0
    meta = run_json(world, "with_skill", 2)
    assert (meta["skill_loaded"], meta["permission_denials"]) == (False, ["Bash"])
    assert run_cmd(world, "without_skill", 1).returncode == 0
    assert run_json(world, "without_skill")["skill_loaded"] is None


def test_s8_classes_from_the_real_fields():
    mod = load_module()
    ok = {"subtype": "success", "is_error": False, "terminal_reason": "completed"}
    limit = {"subtype": "error_max_turns", "is_error": True, "terminal_reason": "max_turns"}
    other = {"subtype": "error_during_execution", "is_error": True, "terminal_reason": "error"}
    assert mod.classify(0, False, ok) == "finished"
    assert mod.classify(1, False, limit) == "turn_limit"  # the real exit code at the turn limit is 1
    assert mod.classify(1, False, other) == "error"
    assert mod.classify(0, False, other) == "error"
    assert mod.classify(124, True, None) == "timed_out"
    assert mod.classify(0, False, None) == "finished"
    assert mod.classify(3, False, None) == "error"


def test_m2_force_replaces_only_after_the_new_call_returns(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "fail")
    done = run_cmd(world, "without_skill", 1, "--force")
    assert done.returncode == 1
    assert run_json(world)["outcome"] == "finished"  # the old finished run and its grading are still there
    assert (run_dir_of(world) / "grading.json").is_file()
    monkeypatch.delenv("FAKE_MODE")
    assert run_cmd(world, "without_skill", 1, "--force").returncode == 0
    assert not (run_dir_of(world) / "grading.json").exists()  # replaced after the new call returned


def test_m4_a_timed_out_call_leaves_no_children(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "slowkid")
    assert run_cmd(world, "without_skill", 1, "--timeout", "3").returncode == 0
    pid = int((world["tmp"] / "kid.pid").read_text())
    time.sleep(0.5)
    state = pathlib.Path(f"/proc/{pid}/stat")
    # gone, or only a zombie that nobody has collected yet (it holds no process and runs nothing)
    assert not state.exists() or state.read_text().split(") ")[-1].startswith("Z")


def test_the_result_event_decides_the_outcome_and_leftovers_are_killed(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "resultkid")
    done = run_cmd(world, "without_skill", 1, "--timeout", "25", "--result-grace", "1")
    assert done.returncode == 0, done.stdout + done.stderr
    meta = run_json(world)
    assert meta["outcome"] == "finished"
    assert meta["timed_out"] is False
    timing = json.loads((run_dir_of(world) / "timing.json").read_text(encoding="utf-8"))
    assert timing["total_duration_seconds"] < 10  # result at once: not the 25 s timeout, not the child's 30 s
    pid = int((world["tmp"] / "kid.pid").read_text())
    time.sleep(0.5)
    state = pathlib.Path(f"/proc/{pid}/stat")
    assert not state.exists() or state.read_text().split(") ")[-1].startswith("Z")


# ---- S9: containment ----


def can_contain():
    return os.geteuid() == 0 and shutil.which("unshare") is not None


def test_s9_containment_that_cannot_hide_a_needed_path_exits_2(world):
    inside_repo = world["repo"] / "scratch"
    args = [sys.executable, str(SCRIPT), "run", "--skill", "demo", "--case-dir", str(world["case"])]
    args += ["--config", "without_skill", "--run", "1", "--out", str(world["out"]), "--scratch", str(inside_repo)]
    args += ["--repo", str(world["repo"]), "--runner-cmd", world["runner"], *PASS]
    done = subprocess.run(args, capture_output=True, text=True, check=False, env=os.environ)
    assert done.returncode == 2
    assert "containment would hide" in done.stdout
    assert not world["log"].exists()


def test_s9_no_contain_is_recorded(world):
    assert run_cmd(world).returncode == 0
    meta = run_json(world)
    assert meta["containment"]["on"] is False
    assert "--no-contain" in meta["containment"]["reason"]


@pytest.mark.skipif(not can_contain(), reason="needs root and unshare to build a mount namespace")
def test_s9_masked_folders_list_as_empty_inside_the_call(world, monkeypatch):
    out_dir = world["tmp"] / "extra"
    outside = pathlib.Path("/var/tmp") / f"skill-eval-test-{os.getpid()}"
    outside.mkdir()
    try:
        home = world["tmp"] / "home"
        (home / ".claude" / "projects" / "session-1").mkdir(parents=True)
        (home / ".claude" / "projects" / "session-1" / "log.jsonl").write_text("secret\n")
        out_dir.mkdir()
        (world["out"]).mkdir()
        (world["out"] / "marker.txt").write_text("answers\n")
        (outside / "fake.py").write_text(FAKE, encoding="utf-8")
        (outside / "fake.log").write_text("", encoding="utf-8")
        # the log path is a runner word, so the call keeps it (the rest of /var/tmp is hidden from the call)
        world["runner"] = f"{sys.executable} {outside / 'fake.py'} {outside / 'fake.log'}"
        world["scratch"] = outside / "scratch"
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.setenv("FAKE_LOG", str(outside / "fake.log"))
        world["log"] = outside / "fake.log"
        masked = [str(world["repo"]), str(world["out"]), str(home / ".claude" / "projects")]
        masked += ["/tmp/claude-0"] if pathlib.Path("/tmp/claude-0").is_dir() else []
        monkeypatch.setenv("FAKE_MASKED", ":".join(masked))
        done = run_cmd(world, "without_skill", 1, contain=True)
        assert done.returncode == 0, done.stdout + done.stderr
        call = calls(world)[0]
        # nothing visible in any masked folder: empty, or (under /tmp, /home, /var/tmp, now replaced) not there at all
        assert set(call["masked"]) == set(masked)
        assert all(v == [] or str(v).startswith("ERR") for v in call["masked"].values()), call["masked"]
        meta = run_json(world)
        assert meta["containment"]["on"] is True
        for path in masked:
            assert any(path == m or path.startswith(m + "/") for m in meta["containment"]["masked"]), path
        assert (world["out"] / "marker.txt").is_file()  # the real folders are untouched outside the call
        assert (home / ".claude" / "projects" / "session-1" / "log.jsonl").is_file()
        assert grade_cmd(world, "without_skill", 1, contain=True).returncode == 0
        grade_calls = [c["masked"] for c in calls(world) if c["grade"]]
        assert len(grade_calls) == 1
        assert all(v == [] or str(v).startswith("ERR") for v in grade_calls[0].values()), grade_calls
    finally:
        shutil.rmtree(outside, ignore_errors=True)


# ---- second grading and comparison ----


def test_second_grading_is_written_beside_the_first_and_compared(world, monkeypatch):
    assert run_cmd(world).returncode == 0
    assert grade_cmd(world).returncode == 0
    monkeypatch.setenv("FAKE_MODE", "differ")
    done = grade_cmd(world, "without_skill", 1, "--second")
    assert done.returncode == 0, done.stdout
    assert grading_json(world, name="grading.json")["summary"]["passed"] == 2  # the first is untouched
    second = grading_json(world, name="grading-2.json")
    assert second["summary"]["passed"] == 1
    compare = [sys.executable, str(SCRIPT), "compare-gradings", "--out", str(world["out"])]
    out = subprocess.run(compare, capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stdout
    assert "without_skill: 1 of 2 statements graded differently" in out.stdout
    (run_dir_of(world, "without_skill", 1) / "grading-2.json").unlink()
    out = subprocess.run(compare, capture_output=True, text=True, check=False)
    assert out.returncode == 2  # nothing to compare: fail closed


# ---- t4: closed containment (pid namespace, private scratch root) ----
# The suite's egress gate refuses to start programs such as `unshare`, so each test drives the script's own functions
# from a child interpreter (the gate is not installed there) and reads one JSON line back.

PRE = (
    "import importlib.util, json, os, subprocess, sys, time, pathlib\n"
    f"spec = importlib.util.spec_from_file_location('skill_eval_run', {str(SCRIPT)!r})\n"
    "mod = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(mod)\n"
)


def child(code, timeout=120):
    done = subprocess.run(
        [sys.executable, "-c", PRE + code], capture_output=True, text=True, check=False, timeout=timeout
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


@pytest.fixture
def need_contain():
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        pytest.skip("not root: containment tests skipped")
    if shutil.which("unshare") is None:
        pytest.skip("unshare is not available: containment tests skipped")
    got = child(
        "d = subprocess.run(['unshare','--mount','--propagation','private','--pid','--fork','--mount-proc','true'],"
        "capture_output=True)\nprint(json.dumps(d.returncode))\n"
    )
    if got != 0:
        pytest.skip("unshare with a pid namespace does not work here: containment tests skipped")


NEEDS_CONTAIN = pytest.mark.usefixtures("need_contain")

INNER_LISTING = (
    "import os, json\n"
    "seen = []\n"
    "for pid in filter(str.isdigit, os.listdir('/proc')):\n"
    "    try: names = os.listdir('/proc/' + pid + '/root' + CHECKOUT)\n"
    "    except OSError: continue\n"
    "    if names: seen.append([pid, names])\n"
    "names = []\n"
    "for pid in filter(str.isdigit, os.listdir('/proc')):\n"
    "    if pid == str(os.getpid()): continue\n"
    "    try: raw = open('/proc/' + pid + '/environ', 'rb').read()\n"
    "    except OSError: continue\n"
    "    names += [e.split(b'=')[0].decode() for e in raw.split(b'\\0') if e]\n"
    "bad = [n for n in names if any(w in n for w in ('TOKEN', 'KEY', 'SECRET'))]\n"
    "try: ppid_env = open('/proc/%d/environ' % os.getppid(), 'rb').read()\n"
    "except OSError: ppid_env = b''\n"
    "print(json.dumps({'seen': seen, 'bad': bad, 'ppid_has_secret': b'SECRET' in ppid_env}))\n"
)


@NEEDS_CONTAIN
def test_t4_no_pid_shows_the_checkout_and_the_parent_environment_is_unreadable(tmp_path):
    checkout = tmp_path / "checkout"
    (checkout / "unseen").mkdir(parents=True)
    (checkout / "unseen" / "case.md").write_text("hidden\n", encoding="utf-8")
    got = child(
        f"CHECKOUT = {str(checkout)!r}\n"
        "os.environ['T4_SECRET_TOKEN_KEY'] = 'must-not-be-readable'\n"
        f"work = mod.Work(pathlib.Path({str(tmp_path / 'scratch')!r}))\n"
        f"inner = {INNER_LISTING!r}\n"
        "cmd = mod.contain_cmd([CHECKOUT], [sys.executable, '-c', 'CHECKOUT = ' + repr(CHECKOUT) + chr(10) + inner],"
        " work.own)\n"
        "done = subprocess.run(cmd, capture_output=True, text=True, env={'PATH': os.environ['PATH']})\n"
        "print(done.stdout.strip().splitlines()[-1] if done.returncode == 0 else json.dumps({'err': done.stderr}))\n"
    )
    assert got == {"seen": [], "bad": [], "ppid_has_secret": False}


@NEEDS_CONTAIN
def test_t4_a_hung_call_with_a_child_is_killed_on_timeout_and_no_child_survives(tmp_path):
    marker = f"7777.{os.getpid()}"  # unique per pytest process: a parallel run's sleep must not count as ours
    fake = tmp_path / "hang.py"
    fake.write_text(
        f"import subprocess, sys, time\nsubprocess.Popen(['sleep', '{marker}'])\nsys.stdin.read()\ntime.sleep(300)\n",
        encoding="utf-8",
    )
    (tmp_path / "masked").mkdir()
    got = child(
        f"work = mod.Work(pathlib.Path({str(tmp_path / 'scratch')!r}))\n"
        "work.copy.mkdir()\n"
        f"opts = {{'model': 'm', 'tools': [], 'max_turns': None, 'timeout': 3, 'private': work.private,\n"
        f"        'masks': [{str(tmp_path / 'masked')!r}], 'own': work.own}}\n"
        f"code, _, _, timed_out = mod.headless({f'{sys.executable} {fake}'!r}, 'hi', work.copy, opts)\n"
        "def alive():\n"
        "    for p in pathlib.Path('/proc').glob('[0-9]*'):\n"
        "        try:\n"
        f"            if ({marker[:5]!r} + {marker[5:]!r}).encode() in (p / 'cmdline').read_bytes(): return True\n"
        "        except OSError: pass\n"
        "    return False\n"
        "end = time.monotonic() + 10\n"
        "while alive() and time.monotonic() < end: time.sleep(0.2)\n"
        "print(json.dumps({'timed_out': timed_out, 'code': code, 'alive': alive()}))\n"
    )
    assert got == {"timed_out": True, "code": 124, "alive": False}


@NEEDS_CONTAIN
def test_t4_parallel_contained_runs_see_only_their_own_copy(tmp_path):
    scratch = tmp_path / "scratch"
    planted = scratch / "aaaa1111" / "w"
    planted.mkdir(parents=True)
    (planted / "secret.txt").write_text("planted\n", encoding="utf-8")
    (tmp_path / "sync").mkdir()
    inner = (
        "import os, sys, json, time\n"
        "me = sys.argv[1]\n"
        f"sync = {str(tmp_path / 'sync')!r}\n"
        "open(os.path.join(sync, me), 'w').close()\n"
        "end = time.monotonic() + 20\n"
        "while len(os.listdir(sync)) < 2 and time.monotonic() < end: time.sleep(0.05)\n"
        f"root = {str(scratch)!r}\n"
        "listing = sorted(os.listdir(root))\n"
        "own = open(os.path.join(root, me, 'w', 'mine.txt')).read()\n"
        "planted = os.path.exists(os.path.join(root, 'aaaa1111', 'w', 'secret.txt'))\n"
        "print(json.dumps({'listing': listing, 'own': own, 'planted': planted}))\n"
    )
    got = child(
        f"scratch = pathlib.Path({str(scratch)!r})\n"
        "works = [mod.Work(scratch), mod.Work(scratch)]\n"
        f"inner = {inner!r}\n"
        "procs = []\n"
        "for w in works:\n"
        "    w.copy.mkdir()\n"
        "    (w.copy / 'mine.txt').write_text(w.root.name)\n"
        "    cmd = mod.contain_cmd([], [sys.executable, '-c', inner, w.root.name], w.own)\n"
        "    procs.append(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,\n"
        "                                  env={'PATH': os.environ['PATH']}))\n"
        "res = []\n"
        "for w, p in zip(works, procs):\n"
        "    out, err = p.communicate(timeout=60)\n"
        "    res.append([w.root.name, p.returncode, out.strip().splitlines()[-1] if out.strip() else err])\n"
        "print(json.dumps(res))\n"
    )
    for name, code, line in got:
        assert code == 0, line
        assert json.loads(line) == {"listing": [name], "own": name, "planted": False}


@NEEDS_CONTAIN
def test_t5_root_inside_the_contained_call_cannot_unmount_a_mask(tmp_path):
    if shutil.which("setpriv") is None:
        pytest.skip("setpriv is not available: the capability drop cannot be tested")
    masked = tmp_path / "masked"
    masked.mkdir()
    (masked / "hidden.txt").write_text("hidden\n", encoding="utf-8")
    scratch = tmp_path / "scratch"
    inner = (
        "import os, json, subprocess\n"
        "res = {}\n"
        "for label, args in (('mask', ['umount', MASK]), ('mask_lazy', ['umount', '-l', MASK]),\n"
        "                    ('root_lazy', ['umount', '-l', ROOT])):\n"
        "    res[label] = subprocess.run(args, capture_output=True).returncode\n"
        "res['masked_entries'] = len(os.listdir(MASK))\n"
        "print(json.dumps(res))\n"
    )
    got = child(
        f"scratch = pathlib.Path({str(scratch)!r})\n"
        "work = mod.Work(scratch)\n"
        f"head = 'MASK = ' + repr({str(masked)!r}) + chr(10) + 'ROOT = ' + repr(str(work.root.parent)) + chr(10)\n"
        f"inner = head + {inner!r}\n"
        f"cmd = mod.contain_cmd([{str(masked)!r}], [sys.executable, '-c', inner], work.own)\n"
        "done = subprocess.run(cmd, capture_output=True, text=True, env={'PATH': os.environ['PATH']})\n"
        "print(done.stdout.strip().splitlines()[-1] if done.returncode == 0 else json.dumps({'err': done.stderr}))\n"
    )
    assert "err" not in got, got
    assert got["mask"] != 0
    assert got["mask_lazy"] != 0
    assert got["root_lazy"] != 0
    assert got["masked_entries"] == 0


# ---- t5: a marked statement needs a quote too, unless absence-only; flags are hashed ----


def stmt_with(mod, text, absence, only=False):
    s = mod.Stmt(text)
    s.absence = absence
    s.absence_only = only
    return s


def grading_of(*evidence):
    return {"expectations": [{"n": 1, "passed": True, "evidence": list(evidence)}], "notes": []}


def test_t5_marked_statement_with_absent_only_fails():
    mod = load_module()
    got = mod.validate_grading(
        grading_of("ABSENT: zebra crossing"), [stmt_with(mod, "No zebra.", True)], "the answer is written here\n"
    )
    assert got["expectations"][0]["passed"] is False
    assert got["summary"]["quote_misses"] == 1
    assert got["summary"]["absent_passes"] == 0


def test_t5_marked_statement_with_absent_and_a_valid_quote_passes():
    mod = load_module()
    got = mod.validate_grading(
        grading_of("ABSENT: zebra crossing", "the answer is written"),
        [stmt_with(mod, "No zebra.", True)],
        "the answer is written here\n",
    )
    assert got["expectations"][0]["passed"] is True
    assert got["summary"]["absent_passes"] == 1


def test_t5_absence_only_statement_passes_on_absent_alone():
    mod = load_module()
    got = mod.validate_grading(
        grading_of("ABSENT: zebra crossing"),
        [stmt_with(mod, "No zebra.", True, True)],
        "the answer is written here\n",
    )
    assert got["expectations"][0]["passed"] is True


def test_t5_absence_only_line_is_read_and_the_request_flag_names_it(world):
    mod = load_module()
    first = world["case"] / "graders" / "01-s.md"
    first.write_text(first.read_text(encoding="utf-8") + "Check: absence\nCheck: absence-only\n", encoding="utf-8")
    s = mod.statements_of(world["case"])[0][1]
    assert (s.absence, s.absence_only) == (True, True)
    assert "STATEMENT 1: Answer names the first branch. [this statement asks for an absence only]" in (
        mod.listing_of([s])
    )
    s.absence_only = False
    assert mod.listing_of([s]).endswith("[this statement asks for an absence; also quote the answer]")


def test_t5_statement_hash_includes_the_absence_flags(world):
    mod = load_module()
    repo = world["repo"]
    plain = mod.case_hashes("p", [stmt_with(mod, "S one.", False)], repo)["statements"]
    marked = mod.case_hashes("p", [stmt_with(mod, "S one.", True)], repo)["statements"]
    only = mod.case_hashes("p", [stmt_with(mod, "S one.", True, True)], repo)["statements"]
    assert len({plain, marked, only}) == 3


# ---- i4a change 1: facts.md for the grader ----


def _later_commit(repo):
    (repo / "later.md").write_text("later\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "later"], repo)
    return sh(["git", "rev-parse", "HEAD"], repo).strip()


def test_i4a_facts_lines_say_yes_or_no_at_the_frozen_commit(world):
    mod = load_module()
    repo, frozen = world["repo"], world["sha"]
    later = _later_commit(repo)
    first = sh(["git", "rev-parse", "HEAD~2"], repo).strip()
    for name, sha in (("first", first), ("later", later)):
        assert not sha[:9].isdigit(), f"fixed test commit {name} {sha[:9]} is all digits; digit-id rule would apply"
    answer = [
        (
            "stdout.txt",
            f"See `README.md` and `nope/missing.py` and `later.md` and `docs/process/skill-evals-unseen/demo/c.md` "
            f"and `SOURCE.md`. Commits {first[:9]}, {later[:9]} and deadbee1234 and {frozen}. "
            "Also `docs/x/graders/01-s.md`.",
        )
    ]
    text = mod.facts_text(repo, frozen, answer)
    assert "`README.md`: exists at the frozen commit: yes" in text
    assert "`nope/missing.py`: exists at the frozen commit: no" in text
    assert "`later.md`: exists at the frozen commit: no" in text
    assert f"`{first[:9]}`: exists at the frozen commit: yes" in text
    assert f"`{later[:9]}`: exists at the frozen commit: no" in text
    assert "`deadbee1234`: exists at the frozen commit: no" in text
    assert f"`{frozen}`: exists at the frozen commit: yes" in text
    for hidden in ("skill-evals-unseen", "SOURCE.md", "graders"):
        assert hidden not in text
    assert mod.facts_text(repo, frozen, answer) == text


def test_i4a_grader_folder_holds_facts_md_and_its_hash_is_recorded(world):
    assert run_cmd(world).returncode == 0
    (run_dir_of(world) / "outputs" / "stdout.txt").write_text(
        "the answer is written; see `README.md` and `nope/missing.py`\n", encoding="utf-8"
    )
    done = grade_cmd(world)
    assert done.returncode == 0, done.stdout
    grader_call = next(c for c in calls(world) if c["grade"])
    assert "`README.md`: exists at the frozen commit: yes" in grader_call["folder_text"]
    assert "`nope/missing.py`: exists at the frozen commit: no" in grader_call["folder_text"]
    assert "Use ./facts.md for any clause about whether a path or commit exists; do not guess." in grader_call["stdin"]
    h = grading_json(world)["hashes"]
    assert len(h["facts"]) == 64
    (run_dir_of(world) / "outputs" / "stdout.txt").write_text("the answer is written; `README.md`\n", encoding="utf-8")
    assert grade_cmd(world).returncode == 0
    assert grading_json(world)["hashes"]["facts"] != h["facts"]


def test_i4a_the_standard_carries_the_same_brief_line():
    mod = load_module()
    line = "Use ./facts.md for any clause about whether a path or commit exists; do not guess."
    assert line in mod.GRADE_BRIEF
    assert line in (REPO / "docs/process/skill-evals/GRADING-STANDARD.md").read_text(encoding="utf-8")


# ---- i4a change 2: real branch history (copy_branch, copy_base) ----


@pytest.fixture
def branchy(world):
    repo = world["repo"]
    base = sh(["git", "rev-parse", "HEAD~1"], repo).strip()
    world["tip"] = sh(["git", "rev-parse", "HEAD"], repo).strip()
    sh(["git", "checkout", "-q", "-b", "feature-x", base], repo)
    for n in (1, 2):
        (repo / f"f{n}.md").write_text(f"f{n}\n", encoding="utf-8")
        sh(["git", "add", "-A"], repo)
        sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", f"f{n}"], repo)
    world["sha"] = sh(["git", "rev-parse", "HEAD"], repo).strip()
    world["base"] = base
    sh(["git", "checkout", "-q", "-"], repo)
    world["write_yaml"] = lambda extra: (world["case"] / "case.yaml").write_text(
        f"name: case-a\nfrozen_commit: {world['sha']}\n{extra}", encoding="utf-8"
    )
    world["write_yaml"](f"copy_branch: feature-x\ncopy_base: {base}\n")
    return world


def test_i4a_branch_copy_has_the_real_history_and_untracked_placed_files(branchy):
    w = branchy
    done = run_cmd(w)
    assert done.returncode == 0, done.stdout
    copy = copy_of(w)
    assert sh(["git", "rev-parse", "HEAD"], copy).strip() == w["sha"]
    assert sh(["git", "symbolic-ref", "--short", "HEAD"], copy).strip() == "feature-x"
    assert sh(["git", "rev-parse", "main"], copy).strip() == w["base"]
    real = sh(["git", "rev-list", "--count", f"{w['base']}..{w['sha']}"], w["repo"]).strip()
    assert real == "2"
    assert sh(["git", "rev-list", "--count", "main..HEAD"], copy).strip() == real
    objs = sh(["git", "cat-file", "--batch-all-objects", "--batch-check"], copy).splitlines()
    commits = [ln.split()[0] for ln in objs if ln.split()[1] == "commit"]
    assert commits
    for c in commits:
        sh(["git", "cat-file", "-e", c], w["repo"])  # raises when the main repository lacks it
    sh(["git", "reset", "-q"], copy)  # the run's file listing staged everything; back to the committed state
    assert "input.md" not in sh(["git", "ls-tree", "-r", "--name-only", "HEAD"], copy).split()
    assert "?? input.md" in sh(["git", "status", "--porcelain"], copy)
    assert sh(["git", "remote"], copy).strip() == ""
    # placed files are not the run's work
    assert run_json(w)["changed_files"] == ["answer.md"]  # the fake run's own file only
    assert "input.md" not in (run_dir_of(w) / "outputs" / "changed-files.txt").read_text(encoding="utf-8")
    assert run_json(w)["history"]["branch"] == "feature-x"


def test_i4a_branch_copy_still_lists_the_runs_own_changes(branchy, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "gitwork")
    assert run_cmd(branchy).returncode == 0
    assert "c.md" in run_json(branchy)["changed_files"]
    assert "input.md" not in run_json(branchy)["changed_files"]


def test_i4a_branch_history_touching_a_hidden_folder_exits_2(branchy):
    repo = branchy["repo"]
    sh(["git", "checkout", "-q", "feature-x"], repo)
    hidden = repo / "docs/process/skill-evals/x.md"
    hidden.parent.mkdir(parents=True, exist_ok=True)
    hidden.write_text("x\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "touch hidden"], repo)
    sha = sh(["git", "rev-parse", "HEAD"], repo).strip()
    sh(["git", "checkout", "-q", "-"], repo)
    (branchy["case"] / "case.yaml").write_text(
        f"name: case-a\nfrozen_commit: {sha}\ncopy_branch: feature-x\ncopy_base: {branchy['base']}\n", encoding="utf-8"
    )
    done = run_cmd(branchy)
    assert done.returncode == 2
    assert "touching a hidden folder" in done.stdout
    assert "touch hidden" in done.stdout
    assert not copies(branchy)


@pytest.mark.parametrize(
    "extra", ["copy_branch: feature-x\n", "copy_base: {base}\n", "copy_branch: main\ncopy_base: {base}\n"]
)
def test_i4a_incomplete_or_bad_keys_exit_2(branchy, extra):
    branchy["write_yaml"](extra.format(base=branchy["base"]))
    assert run_cmd(branchy).returncode == 2


def test_i4a_a_base_that_is_not_an_ancestor_exits_2(branchy):
    branchy["write_yaml"](f"copy_branch: feature-x\ncopy_base: {branchy['tip']}\n")
    done = run_cmd(branchy)
    assert done.returncode == 2
    assert "ancestor" in done.stdout


# ---- i4d: test tool facts (leading-dot paths, placed files, bare numbers) and FETCH_HEAD ----


def test_i4d_leading_dot_paths_keep_their_dot():
    mod = load_module()
    text = "See `./CLAUDE.md`, `.claude/rules/kit/spec-first.md`, `.github/workflows` and `cat ./x/y.txt,`."
    assert mod.paths_in(text) == [
        "CLAUDE.md",
        ".claude/rules/kit/spec-first.md",
        ".github/workflows",
        "x/y.txt",
    ]


def test_i4d_leading_dot_paths_are_found_at_the_frozen_commit(world):
    mod = load_module()
    repo = world["repo"]
    (repo / ".claude" / "rules").mkdir(parents=True)
    (repo / ".claude" / "rules" / "r.md").write_text("r\n", encoding="utf-8")
    (repo / "CLAUDE.md").write_text("c\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "dot"], repo)
    frozen = sh(["git", "rev-parse", "HEAD"], repo).strip()
    text = mod.facts_text(repo, frozen, [("stdout.txt", "`./CLAUDE.md` and `.claude/rules/r.md`")])
    assert "`CLAUDE.md`: exists at the frozen commit: yes\n" in text
    assert "`.claude/rules/r.md`: exists at the frozen commit: yes\n" in text


def test_i4d_placed_paths_are_yes_placed_in_the_copy(world):
    mod = load_module()
    answer = [("stdout.txt", "Run `cat branch-commits-over-main.txt`, then open `handover.md` and `nope/x.py`.")]
    text = mod.facts_text(world["repo"], world["sha"], answer, ["branch-commits-over-main.txt", "handover.md"])
    assert "`branch-commits-over-main.txt`: exists at the frozen commit: yes (placed in the copy)" in text
    assert "`handover.md`: exists at the frozen commit: yes (placed in the copy)" in text
    assert "`nope/x.py`: exists at the frozen commit: no" in text


def test_i4d_placed_names_cover_case_files_skill_files_and_kept_answer_files(tmp_path):
    mod = load_module()
    case = tmp_path / "case"
    (case / "files").mkdir(parents=True)
    (case / "files" / "a.txt").write_text("a\n", encoding="utf-8")
    names = mod.placed_names(case, {"skill_files_placed": [".claude/skills/s/SKILL.md"]}, [("files/handover.md", "x")])
    assert names == [".claude/skills/s/SKILL.md", "a.txt", "handover.md"]


def test_i4d_bare_numbers_are_not_ids_but_hex_and_backticked_are():
    mod = load_module()
    assert mod.ids_in("It cost 1234567 rupees and 20261108 too.") == []
    assert mod.ids_in("commit abc1234 and 1234567890ab") == ["abc1234", "1234567890ab"]
    assert mod.ids_in("the number `1234567` in backticks") == ["1234567"]


def test_i4d_fetch_head_is_deleted_after_a_branch_fetch(branchy):
    assert run_cmd(branchy).returncode == 0
    assert not (copy_of(branchy) / ".git" / "FETCH_HEAD").exists()


def test_i4d_fetch_head_is_deleted_after_main_line_and_ref_fetches(with_refs):
    assert run_cmd(with_refs, "without_skill", 1, "--allow-leaky-refs").returncode == 0
    assert not (copy_of(with_refs) / ".git" / "FETCH_HEAD").exists()


# ---- i5a: facts lookups never pass a NUL or control character to git ----


def test_i5a_path_with_nul_is_answered_no_and_does_not_crash(world):
    mod = load_module()
    answer = [("stdout.txt", "binary junk `\x00M/\x00\x00` then `README.md` and `a\x00b/c.py`")]
    text = mod.facts_text(world["repo"], world["sha"], answer)
    assert "`README.md`: exists at the frozen commit: yes" in text
    assert "\\x00" in text and ": exists at the frozen commit: no" in text
    assert "\x00" not in text


def test_i5a_path_with_other_control_char_is_answered_no_and_does_not_crash(world):
    mod = load_module()
    answer = [("stdout.txt", "see `docs/a\x1bb/c.py` and `x\x7f/y.md` and `README.md`")]
    text = mod.facts_text(world["repo"], world["sha"], answer)
    assert "`README.md`: exists at the frozen commit: yes" in text
    assert text.count(": exists at the frozen commit: no") == 2
    assert not any((ord(c) < 32 and c != "\n") or ord(c) == 127 for c in text)


def test_i5a_id_and_frozen_with_nul_never_reach_git(world, monkeypatch):
    mod = load_module()
    calls = []
    real = mod.subprocess.run
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **kw: (calls.append(cmd), real(cmd, **kw))[1])
    monkeypatch.setattr(mod, "ids_in", lambda text: ["abc1234\x00ff", "abc1234"])
    text = mod.facts_text(world["repo"], world["sha"], [("stdout.txt", "x")])
    assert "`abc1234`: exists at the frozen commit: no" in text
    assert "abc1234\\x00ff" in text and "\x00" not in text
    mod.facts_text(world["repo"], "ab\x00cd", [("stdout.txt", "`README.md`")])
    assert all("\x00" not in part for cmd in calls for part in cmd)


# ---- i5b: answer files skip binaries and __pycache__ (one collector for facts, quotes and the grader's copy) ----


def _junk_outputs(root):
    out = root / "outputs"
    (out / "__pycache__").mkdir(parents=True)
    (out / "files" / "pkg" / "__pycache__").mkdir(parents=True)
    junk = b"\x00\x01`zzjunk/q.py` `abcdef1` \xff\xfe`junk/other.md`\x00"
    (out / "__pycache__" / "m.cpython-312.pyc").write_bytes(junk)
    (out / "files" / "pkg" / "__pycache__" / "n.pyc").write_bytes(b"`textonly/n.md`")  # text, but __pycache__
    (out / "blob.bin").write_bytes(b"`nul/blob.md`\x00")
    (out / "latin.txt").write_bytes(b"`bad/utf8.md` \xe9")
    (out / "answer.md").write_text("see `README.md` now", encoding="utf-8")
    return out


def test_i5b_answer_bodies_skip_pycache_nul_and_bad_utf8(tmp_path):
    mod = load_module()
    out = _junk_outputs(tmp_path)
    assert [n for n, _ in mod.answer_bodies(out)] == ["answer.md"]
    assert [n for n, _ in mod.answer_files(out)] == ["answer.md"]


def test_i5b_facts_hold_only_the_md_tokens(world, tmp_path):
    mod = load_module()
    out = _junk_outputs(tmp_path)
    text = mod.facts_text(world["repo"], world["sha"], mod.answer_bodies(out))
    assert "`README.md`: exists at the frozen commit: yes" in text
    for junk in ("zzjunk", "abcdef1", "junk/other", "textonly", "nul/blob", "bad/utf8", "\\x"):
        assert junk not in text


def test_i5b_grader_copy_holds_only_the_answer_files(tmp_path):
    mod = load_module()
    out = _junk_outputs(tmp_path)
    mod.copy_answer_files(out, tmp_path / "neutral" / "outputs")
    root = tmp_path / "neutral" / "outputs"
    kept = sorted(p.relative_to(root).as_posix() for p in (tmp_path / "neutral").rglob("*") if p.is_file())
    assert kept == ["answer.md"]


@pytest.fixture
def t4_repo(tmp_path):
    repo = tmp_path / "t4repo"
    files = {
        "backend/ofo_app/live_push.py": "def push_frame(x):\n    return x\n",
        "backend/ofo_app/feed_health.py": "const helperFn = 2\n",
        "a/dup.py": "x = 1\n",
        "b/dup.py": "x = 2\n",
        "web/app.js": "function renderChart() {}\n",
        "README.md": "hi\n",
    }
    for rel, body in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body, encoding="utf-8")
    sh(["git", "init", "-q"], repo)
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c"], repo)
    return repo, sh(["git", "rev-parse", "HEAD"], repo).strip()


def test_t4_short_path_is_looked_up_as_a_suffix_of_the_frozen_tree(t4_repo):
    mod = load_module()
    repo, frozen = t4_repo
    answer = [
        (
            "stdout.txt",
            "See `ofo_app/live_push.py:120` and `live_push.py:12:5` and `dup.py` and `README.md` and `zzz/none.py`.",
        )
    ]
    text = mod.facts_text(repo, frozen, answer)
    assert "`ofo_app/live_push.py`: exists at the frozen commit: yes, as backend/ofo_app/live_push.py" in text
    assert "`live_push.py`: exists at the frozen commit: yes, as backend/ofo_app/live_push.py" in text
    assert "`dup.py`: exists at the frozen commit: ambiguous (2 matches)" in text
    assert "`README.md`: exists at the frozen commit: yes\n" in text
    assert "`zzz/none.py`: exists at the frozen commit: no" in text


def test_t4_backticked_symbols_are_checked_with_git_grep_as_argv(t4_repo, monkeypatch):
    mod = load_module()
    repo, frozen = t4_repo
    seen = []
    real = mod.subprocess.run
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **kw: (seen.append((cmd, kw)), real(cmd, **kw))[1])
    answer = [("stdout.txt", "Call `push_frame(x)` and `def renderChart` and `function renderChart` and `ghost()`.")]
    text = mod.facts_text(repo, frozen, answer)
    assert "`push_frame` defined at the frozen commit: yes" in text
    assert "`renderChart` defined at the frozen commit: yes" in text
    assert "`ghost`" not in text
    greps = [c for c, _ in seen if "grep" in c]
    assert greps and all(isinstance(c, list) and not kw.get("shell") for c, kw in seen)
    assert any("ghost" in " ".join(c) and ":(exclude)docs/process/skill-evals-unseen" in c for c in greps)


def test_t4_symbol_and_suffix_values_with_control_characters_never_reach_git(t4_repo, monkeypatch):
    mod = load_module()
    repo, frozen = t4_repo
    seen = []
    real = mod.subprocess.run
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **kw: (seen.append(cmd), real(cmd, **kw))[1])
    monkeypatch.setattr(mod, "symbols_in", lambda text: ["bad\x00name", "push_frame"])
    text = mod.facts_text(repo, frozen, [("stdout.txt", "`a\x00b/c.py` `push_frame(`")])
    assert "`push_frame` defined at the frozen commit: yes" in text
    assert "bad" not in text
    assert "\x00" not in text
    assert all("\x00" not in part for cmd in seen for part in cmd)


def _digit_commit(repo, parent=None):
    """A commit whose id starts with 9 decimal digits (found by varying the commit date); parent optional."""
    tree = sh(["git", "rev-parse", "HEAD^{tree}"], repo).strip()
    for n in range(20000):
        date = f"{1700000000 + n} +0000"
        env = {**os.environ, "GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date}
        env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        up = ["-p", parent] if parent else []
        sha = sh(["git", "commit-tree", tree, *up, "-m", f"d{n}"], repo, env=env).strip()
        if sha[:9].isdigit():
            return sha
    raise AssertionError("no digit-only id found")


def test_i5c_digit_only_commit_id_that_resolves_gets_a_line_and_a_plain_number_does_not(t4_repo):
    mod = load_module()
    repo, frozen = t4_repo
    sha = _digit_commit(repo)
    frozen = sh(["git", "commit-tree", sh(["git", "rev-parse", "HEAD^{tree}"], repo).strip(), "-p", sha, "-m", "f"],
                repo, env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}).strip()
    tok = sha[:9]
    answer = [("stdout.txt", f"The fix landed in {tok}; the count is 123456789 and the date 20261208.")]
    text = mod.facts_text(repo, frozen, answer)
    assert f"`{tok}`: commit exists at the frozen commit: yes" in text
    assert "123456789" not in text
    assert "20261208" not in text


def test_i5c_facts_ids_of_a_commit_after_the_frozen_one_get_no_yes(t4_repo):
    mod = load_module()
    repo, frozen = t4_repo
    later = _digit_commit(repo, parent=frozen)  # B: a child of the frozen commit A
    tok = later[:9]
    text = mod.facts_text(repo, frozen, [("stdout.txt", f"digits {tok} and hex `{later[:12]}`")])
    assert f"`{tok}`: commit exists at the frozen commit: yes" not in text
    assert f"`{later[:12]}`: exists at the frozen commit: yes" not in text
    assert f"`{later[:12]}`: exists at the frozen commit: no" in text


def test_i5c_grader_quote_with_a_full_hash_passes():
    mod = load_module()
    sha = "e1b210d88729f37a0e94740d443815d8e7c8720a"
    bodies = mod.bodies_of([("a.md", f"Head: {sha}\n")])
    assert mod.quote_problem(f"Head: {sha}", bodies) is None


def test_t7_copy_has_no_kit_lock_file_and_run_json_says_kit_guard_open(world):
    repo = world["repo"]
    lock = repo / (".fact" + "ory") / ("fact" + "ory.lock")
    lock.parent.mkdir()
    lock.write_text("files: []\n", encoding="utf-8")
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "with lock"], repo)
    sha = sh(["git", "rev-parse", "HEAD"], repo).strip()
    (world["case"] / "case.yaml").write_text(f"name: case-a\nfrozen_commit: {sha}\n", encoding="utf-8")
    assert run_cmd(world, "without_skill", 1, "--keep-copy").returncode == 0
    meta = run_json(world)
    copy = pathlib.Path(meta["copy_path"])
    assert not (copy / lock.relative_to(repo)).exists()
    assert (copy / "README.md").is_file()  # the rest of the copy is untouched
    assert meta["kit_guard"] == "open"
    assert all("fact" + "ory" not in f for f in meta["changed_files"] + meta["deleted_files"])
    assert meta["containment"]  # containment is still recorded: only the kit lock was dropped


def test_t6_file_line_quote_of_25_chars_passes_and_12_chars_fails():
    mod = load_module()
    long_q = "livepushmodulexxyz.py:120"
    assert len(long_q) == 25
    bodies = mod.bodies_of([("a.md", f"cited {long_q} and twelve_ch.py and a/b.py here\n")])
    assert mod.quote_problem(long_q, bodies) is None
    assert len("twelve_ch.py") == 12
    assert "shorter" in mod.quote_problem("twelve_ch.py", bodies)  # 2 parts, under 20 characters
    assert mod.quote_problem("a/b.py here", bodies) is None  # 4 parts split on / and .
    assert "not found" in mod.quote_problem("livepushmodulexxyw.py:120", bodies)  # long enough, still verbatim only


def test_t1_model_messages_counts_assistant_messages_beside_num_turns():
    mod = load_module()

    def asst(mid, *blocks):
        return json.dumps({"type": "assistant", "message": {"id": mid, "content": list(blocks)}})

    text = {"type": "text", "text": "hi"}
    tool = {"type": "tool_use", "name": "Read", "input": {}}
    result = json.dumps({"type": "result", "subtype": "success", "num_turns": 2, "result": "x"})
    out = "\n".join([asst("m1", text), asst("m1", tool), asst("m2", text), result])  # m1 streamed twice: counted once
    parsed = mod.parse_stream(out)
    assert (parsed["num_turns"], parsed["model_messages"]) == (2, 2)
    no_ids = "\n".join([asst(None, text), asst(None, text), result])
    assert mod.parse_stream(no_ids)["model_messages"] == 2


def test_t1_run_json_records_model_messages(world, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "stream_ok")
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(world["skill"])).returncode == 0
    meta = run_json(world, "with_skill")
    assert (meta["num_turns"], meta["model_messages"]) == (2, 1)


# ---- t2 round 3: facts never list hidden paths or symbols; wider symbol forms, yes-only ----


@pytest.fixture
def hidden_repo(tmp_path):
    repo = tmp_path / "hiddenrepo"
    files = {
        "docs/process/skill-evals-unseen/s1/helper_unseen.py": "def hidden_fn():\n    return 1\n",
        "docs/process/skill-evals/c1/graders/g1.md": "def grader_only_fn():\n",
        "docs/process/skill-evals/c1/SOURCE.md": "def source_only_fn():\n",
        "docs/process/skill-drafts/d1/draft.py": "def draft_only_fn():\n",
        "src/both.py": "x = 1\n",
        "docs/process/skill-evals-unseen/s1/both.py": "x = 2\n",
        "src/models.py": "class Widget:\n    pass\n",
        "web/app.js": "class Chart {}\nlet counter = 1\nvar legacy = 2\n",
        "web/View.vue": "export default {\n  methods: {\n    async onSave(ev) {\n    },\n  },\n}\n",
    }
    for rel, body in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body, encoding="utf-8")
    sh(["git", "init", "-q"], repo)
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c"], repo)
    return repo, sh(["git", "rev-parse", "HEAD"], repo).strip()


def test_t2r3_s1_suffix_match_only_in_hidden_places_is_no(hidden_repo):
    mod = load_module()
    repo, frozen = hidden_repo
    text = mod.facts_text(repo, frozen, [("stdout.txt", "`helper_unseen.py` and `g1.md`")])
    assert "`helper_unseen.py`: exists at the frozen commit: no" in text
    assert "`g1.md`: exists at the frozen commit: no" in text
    assert "ambiguous" not in text
    assert "skill-evals" not in text
    assert "graders" not in text


def test_t2r3_s1_one_visible_and_one_hidden_match_is_yes_as_visible(hidden_repo):
    mod = load_module()
    repo, frozen = hidden_repo
    text = mod.facts_text(repo, frozen, [("stdout.txt", "`both.py`")])
    assert "`both.py`: exists at the frozen commit: yes, as src/both.py" in text
    assert "unseen" not in text


def test_t2r3_s2_symbol_defined_only_in_hidden_places_is_not_yes(hidden_repo):
    mod = load_module()
    repo, frozen = hidden_repo
    text = mod.facts_text(
        repo,
        frozen,
        [("stdout.txt", "`hidden_fn(` `grader_only_fn(` `source_only_fn(` `draft_only_fn(`")],
    )
    assert "defined at the frozen commit: yes" not in text
    for name in ("hidden_fn", "grader_only_fn", "source_only_fn", "draft_only_fn"):
        assert not mod.symbol_defined(repo, frozen, name)


def test_t2r3_s3_class_let_var_and_method_forms_are_yes_and_absent_names_print_no_line(hidden_repo):
    mod = load_module()
    repo, frozen = hidden_repo
    answer = [("stdout.txt", "`class Widget` `class Chart` `let counter` `var legacy` `onSave(ev)` `len(x)` `ghost(`")]
    text = mod.facts_text(repo, frozen, answer)
    for name in ("Widget", "Chart", "counter", "legacy", "onSave"):
        assert f"`{name}` defined at the frozen commit: yes" in text
    assert "`len`" not in text
    assert "`ghost`" not in text
    assert "defined at the frozen commit: no" not in text


def test_t2r3_s4_keyword_inside_prose_word_is_not_a_definition(tmp_path):
    repo = tmp_path / "proserepo"
    files = {
        "README.md": "this function parse the input, see subclass SubK, undef prefixed\nclass Quote is prose here\n",
        "src/real.py": "def real_one():\n    return 1\n",
        "web/foo.ts": "export default class Foo extends Bar {\n}\n",
        "web/loader.js": "export const X = 1\n",
        "web/View.vue": "export default {\n  methods: {\n  async loadIt(a) {\n  },\n  },\n}\n",
    }
    for rel, body in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body, encoding="utf-8")
    sh(["git", "init", "-q"], repo)
    sh(["git", "add", "-A"], repo)
    sh(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "c"], repo)
    frozen = sh(["git", "rev-parse", "HEAD"], repo).strip()
    mod = load_module()
    for name in ("parse", "SubK", "prefixed", "Quote"):
        assert not mod.symbol_defined(repo, frozen, name), name
    for name in ("real_one", "Foo", "X", "loadIt"):
        assert mod.symbol_defined(repo, frozen, name), name
    text = mod.facts_text(
        repo,
        frozen,
        [("stdout.txt", "`parse(` `SubK(` `prefixed(` `Quote(` `def real_one` `class Foo` `const X` `loadIt(`")],
    )
    for name in ("parse", "SubK", "prefixed", "Quote"):
        assert f"`{name}` defined at the frozen commit: yes" not in text
    for name in ("real_one", "Foo", "X", "loadIt"):
        assert f"`{name}` defined at the frozen commit: yes" in text


# ---- t6: the call sees no other folder under /var/tmp, /tmp, /home; a scan for graders runs before the start ----


def plant_clone(parent):
    """A fake full clone with a graders folder and the unseen folder, beside the scratch folder."""
    clone = pathlib.Path(parent) / "clone"
    (clone / "docs" / "process" / "skill-evals-unseen").mkdir(parents=True)
    (clone / "cases" / "c1" / "graders").mkdir(parents=True)
    return clone


FIND_INNER = (
    "import os, json\n"
    "hits = []\n"
    "for d, subs, _ in os.walk('/'):\n"
    "    if d in ('/proc', '/sys', '/dev'):\n"
    "        subs[:] = []\n"
    "        continue\n"
    "    hits += [os.path.join(d, s) for s in subs if s in ('graders', 'skill-evals-unseen')]\n"
    "up = sorted(os.listdir(os.path.join(os.getcwd(), '..', '..', '..')))\n"
    "print(json.dumps({'hits': hits, 'up': up, 'cwd_ok': os.path.isfile('mine.txt')}))\n"
)


def t6_base():
    """One fresh folder in /var/tmp (not under pytest's tmp_path) for the scratch folder and a planted clone."""
    return pathlib.Path(tempfile.mkdtemp(prefix="t6test-", dir="/var/tmp"))


@NEEDS_CONTAIN
def test_t6_a_contained_call_finds_no_graders_folder_and_cannot_climb_out_of_its_copy():
    base = t6_base()
    try:
        plant_clone(base)
        got = child(
            f"work = mod.Work(pathlib.Path({str(base / 'scratch')!r}))\n"
            "work.copy.mkdir()\n"
            "(work.copy / 'mine.txt').write_text('x')\n"
            "broad = mod.broad_plan([work.root], sys.executable, ())\n"
            f"cmd = mod.contain_cmd([], [sys.executable, '-c', {FIND_INNER!r}], work.own, broad)\n"
            "env = {'PATH': os.environ['PATH']}\n"
            "done = subprocess.run(cmd, cwd=work.copy, capture_output=True, text=True, env=env)\n"
            "last = done.stdout.strip().splitlines()[-1] if done.returncode == 0 else ''\n"
            "print(last or json.dumps({'err': done.stderr}))\n"
        )
        assert got.get("err") is None, got
        assert got["hits"] == []
        assert got["cwd_ok"] is True
        assert not any(n.startswith("t6test-") for n in got["up"]), got["up"]
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t6_the_scan_finds_a_graders_folder_inside_the_own_copy():
    base = t6_base()
    try:
        got = child(
            f"work = mod.Work(pathlib.Path({str(base / 'scratch')!r}))\n"
            "(work.copy / 'x' / 'graders').mkdir(parents=True)\n"
            "broad = mod.broad_plan([work.root], sys.executable, ())\n"
            "print(json.dumps(mod.scan_inside([], work.own, broad, work.copy)))\n"
        )
        assert any(h.endswith("/w/x/graders") for h in got), got
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t6_contain_setup_refuses_to_start_on_a_hit_and_records_scan_clean():
    base = t6_base()
    try:
        got = child(
            "import types\n"
            f"work = mod.Work(pathlib.Path({str(base / 'scratch')!r}))\n"
            "work.copy.mkdir()\n"
            f"repo = pathlib.Path({str(base / 'repo')!r})\n"
            "subprocess.run(['git', 'init', '-q', str(repo)], check=True)\n"
            "a = types.SimpleNamespace(no_contain=False, runner_cmd=sys.executable)\n"
            "masks, rec = mod.contain_setup(a, repo, [], [work.root, work.copy], work)\n"
            "clean = rec.get('scan_clean')\n"
            "(work.copy / 'graders').mkdir()\n"
            "mod._PROBED.clear()\n"
            "try:\n"
            "    mod.contain_setup(a, repo, [], [work.root, work.copy], work)\n"
            "    fault = None\n"
            "except mod.Fault as exc:\n"
            "    fault = str(exc)\n"
            "print(json.dumps({'clean': clean, 'fault': fault}))\n"
        )
        assert got["clean"] is True
        assert got["fault"].startswith("FAULT") and "graders" in got["fault"]
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_t6_run_json_uses_the_new_listed_key():
    text = SCRIPT.read_text(encoding="utf-8")
    assert '"skill_in_program_list"' in text
    assert '"skill_listed_in_session"' not in text


# ---- t7: the scan refuses any other repository; every capability dropped; minimal /dev; narrower masks ----

SCAN_CHILD = (
    "work = mod.Work(pathlib.Path({scratch!r}))\n"
    "work.copy.mkdir()\n"
    "subprocess.run(['git', 'init', '-q', str(work.copy)], check=True)\n"
    "broad = mod.broad_plan([work.root], sys.executable, ())\n"
    "broad = [b for b in broad if b[0] not in {skip!r}]\n"
    "try:\n"
    "    out = mod.scan_inside([], work.own, broad, work.copy, roots={roots!r}, seconds={seconds!r})\n"
    "    print(json.dumps({{'hits': out, 'fault': None, 'info': mod.SCAN_INFO}}))\n"
    "except mod.Fault as exc:\n"
    "    print(json.dumps({{'hits': None, 'fault': str(exc), 'timeout': isinstance(exc, mod.ScanTimeout),"
    " 'info': mod.SCAN_INFO}}))\n"
)


def t7_scan(base, skip=("/srv", "/mnt"), roots=None, seconds=120):
    """Scan with the masks of the decoy folders left out, so the scan itself is what is tested.

    The scan covers a bounded set of roots (the test's own folder and the two decoy parents), not the whole host, so
    the result does not depend on machine load. roots=("/",) is the whole host (used by one test only).
    """
    roots = tuple(roots) if roots is not None else (str(base), "/srv", "/mnt")
    return child(
        SCAN_CHILD.format(scratch=str(base / "scratch"), skip=tuple(skip), roots=roots, seconds=seconds), timeout=300
    )


def t7_tiny_repo(path):
    """A tiny repository made for the test (never the real one)."""
    path.mkdir(parents=True)
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t"}
    env["GIT_COMMITTER_EMAIL"] = "t@x"
    subprocess.run(["git", "init", "-q", str(path)], check=True, env=env)
    (path / "a.txt").write_text("x")
    subprocess.run(["git", "-C", str(path), "add", "."], check=True, env=env)
    subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "m"], check=True, env=env)


@pytest.fixture
def t7_decoy():
    made = []

    def make(root, name):
        top = pathlib.Path(root)
        if not top.is_dir():
            pytest.skip(f"{root} does not exist here")
        target = top / f"{name}-{os.getpid()}"
        made.append(target)
        return target

    yield make
    for p in made:
        shutil.rmtree(p, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_scan_is_clean_when_only_the_own_copy_repo_is_visible():
    base = t6_base()
    try:
        got = t7_scan(base, skip=())
        assert (got["hits"], got["fault"]) == ([], None), got
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_scan_refuses_a_bare_clone_in_an_unmasked_path(t7_decoy):
    base = t6_base()
    decoy = t7_decoy("/srv", "decoy-bare")
    try:
        t7_tiny_repo(base / "src")
        subprocess.run(["git", "clone", "-q", "--bare", str(base / "src"), str(decoy)], check=True)
        got = t7_scan(base)
        assert any(h.startswith(str(decoy)) for h in got["hits"]), got
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_scan_refuses_a_plain_clone_without_graders(t7_decoy):
    base = t6_base()
    decoy = t7_decoy("/mnt", "decoy-plain")
    try:
        t7_tiny_repo(decoy)
        got = t7_scan(base)
        assert f"{decoy}/.git" in got["hits"], got
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_the_masks_hide_a_decoy_clone_in_srv_and_mnt(t7_decoy):
    base = t6_base()
    bare = t7_decoy("/srv", "decoy-hidden")
    plain = t7_decoy("/mnt", "decoy-hidden")
    try:
        t7_tiny_repo(base / "src")
        subprocess.run(["git", "clone", "-q", "--bare", str(base / "src"), str(bare)], check=True)
        t7_tiny_repo(plain)
        clean = t7_scan(base, skip=())
        assert (clean["hits"], clean["fault"]) == ([], None), clean
        assert t7_scan(base)["hits"]
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_scan_refuses_name_variants_and_archives(t7_decoy):
    base = t6_base()
    top = t7_decoy("/srv", "decoy-names")
    try:
        top.mkdir()
        (top / "Graders-old").mkdir()
        (top / "Skill_Evals_Unseen.txt").write_text("x")
        (top / "GRADER-notes.md").write_text("x")
        (top / "x.bundle").write_text("x")
        (top / "skill-evals-unseen.tar.gz").write_text("x")
        got = t7_scan(base)
        found = {pathlib.Path(h).name for h in got["hits"] if h.startswith(str(top))}
        want = {"Graders-old", "Skill_Evals_Unseen.txt", "GRADER-notes.md", "x.bundle", "skill-evals-unseen.tar.gz"}
        assert want <= found, found
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_scan_refuses_a_dangling_link_named_like_a_grader(t7_decoy):
    base = t6_base()
    top = t7_decoy("/srv", "decoy-link")
    try:
        top.mkdir()
        os.symlink("/nonexistent-target", top / "graders")
        got = t7_scan(base)
        assert f"{top}/graders" in got["hits"], got
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t7_scan_treats_a_find_error_as_a_refusal_and_keeps_stderr():
    base = t6_base()
    try:
        got = child(
            "mod.scan_find = lambda own, *a: 'find /nonexistent-t7-dir -print'\n"
            + SCAN_CHILD.format(scratch=str(base / "scratch"), skip=(), roots=("/",), seconds=30)
        )
        assert got["hits"] is None
        assert got["fault"].startswith("FAULT") and "nonexistent-t7-dir" in got["fault"], got
    finally:
        shutil.rmtree(base, ignore_errors=True)


@NEEDS_CONTAIN
def test_t12_a_scan_that_hits_its_cap_is_an_explicit_timeout_refusal():
    base = t6_base()
    try:
        got = t7_scan(base, skip=(), roots=("/",), seconds=0.05)
        assert got["hits"] is None, got
        assert got["timeout"] is True, got
        assert "did not finish in 0.05 s" in got["fault"], got
        assert got["info"]["seconds_cap"] == 0.05 and got["info"]["seconds_used"] >= 0, got
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_t12_the_cap_comes_from_the_argument_then_the_environment_and_must_be_positive(monkeypatch):
    mod = load_module()
    monkeypatch.delenv(mod.SCAN_ENV, raising=False)
    assert mod.scan_cap() == mod.SCAN_SECONDS
    monkeypatch.setenv(mod.SCAN_ENV, "7")
    assert mod.scan_cap() == 7
    assert mod.scan_cap(3) == 3
    for bad in ("0", "-1", "x"):
        monkeypatch.setenv(mod.SCAN_ENV, bad)
        with pytest.raises(mod.Fault):
            mod.scan_cap()


@NEEDS_CONTAIN
def test_t12_the_whole_host_scan_finishes_or_refuses_with_the_timeout_reason():
    """The one test that scans the real /. Under load the only accepted non-clean answer is the timeout refusal."""
    base = t6_base()
    try:
        got = t7_scan(base, skip=(), roots=("/",), seconds=120)
        if got["hits"] is None:
            assert got["timeout"] is True and "did not finish in 120 s" in got["fault"], got
        else:
            assert got["hits"] == [] and got["info"]["seconds_used"] >= 0, got
    finally:
        shutil.rmtree(base, ignore_errors=True)


CAPS_INNER = (
    "import os, json\n"
    "st = dict(l.split(':', 1) for l in open('/proc/self/status').read().splitlines() if ':' in l)\n"
    "def opens(p):\n"
    "    try:\n"
    "        open(p, 'rb').read(1)\n"
    "        return True\n"
    "    except OSError:\n"
    "        return False\n"
    "print(json.dumps({'bnd': st['CapBnd'].strip(), 'inh': st['CapInh'].strip(), 'amb': st['CapAmb'].strip(),\n"
    "  'eff': st['CapEff'].strip(), 'nnp': st['NoNewPrivs'].strip(), 'dev': sorted(os.listdir('/dev')),\n"
    "  'vda': opens('/dev/vda'), 'null': opens('/dev/null'), 'urandom': opens('/dev/urandom')}))\n"
)

DEV_MINIMAL = {"null", "zero", "random", "urandom", "tty", "full"}


@NEEDS_CONTAIN
def test_t7_the_call_has_no_capability_and_a_minimal_dev():
    base = t6_base()
    try:
        got = child(
            f"work = mod.Work(pathlib.Path({str(base / 'scratch')!r}))\n"
            "work.copy.mkdir()\n"
            "broad = mod.broad_plan([work.root], sys.executable, ())\n"
            f"cmd = mod.contain_cmd([], [sys.executable, '-c', {CAPS_INNER!r}], work.own, broad)\n"
            "env = {'PATH': os.environ['PATH']}\n"
            "done = subprocess.run(cmd, cwd=work.copy, capture_output=True, text=True, env=env)\n"
            "last = done.stdout.strip().splitlines()[-1] if done.returncode == 0 else ''\n"
            "print(last or json.dumps({'err': done.stderr}))\n"
        )
        assert got.get("err") is None, got
        zero = "0000000000000000"
        assert (got["bnd"], got["inh"], got["amb"], got["eff"]) == (zero, zero, zero, zero), got
        assert got["nnp"] == "1"
        assert set(got["dev"]) >= DEV_MINIMAL
        assert set(got["dev"]) <= DEV_MINIMAL | {"fd", "stdin", "stdout", "stderr", "shm"}, got["dev"]
        assert got["vda"] is False and got["null"] is True and got["urandom"] is True
    finally:
        shutil.rmtree(base, ignore_errors=True)


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_t7_only_the_needed_claude_config_is_bound_back(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".claude" / "projects").mkdir(parents=True)
    (home / ".claude" / "skills").mkdir()
    (home / ".claude" / "settings.json").write_text("{}")
    (home / ".claude" / ".credentials.json").write_text("{}")
    (home / ".claude" / "history.jsonl").write_text("secret")
    (home / ".claude.json").write_text("{}")
    monkeypatch.setenv("HOME", str(home))
    needs = {str(p) for p in load_script("ser_t7").runner_needs(sys.executable)}
    assert str(home / ".claude" / "settings.json") in needs
    assert str(home / ".claude" / ".credentials.json") in needs
    assert str(home / ".claude.json") in needs
    assert str(home / ".claude") not in needs
    assert not any("history.jsonl" in n or "projects" in n or "skills" in n for n in needs)


def test_t7_broad_masks_cover_the_data_folders_that_can_hold_clones():
    mod = load_script("ser_t7b")
    for folder in ("/mnt", "/srv", "/media", "/usr/local/src", "/var/lib"):
        assert folder in mod.BROAD_MASKS, folder


def test_t8_broad_plan_binds_back_the_proxy_ca_and_login_files(tmp_path, monkeypatch):
    ccr = tmp_path / "ccr"
    ccr.mkdir()
    bundle = ccr / "ca-bundle.crt"
    bundle.write_text("x")
    other = ccr / "README.md"
    other.write_text("x")
    login = tmp_path / "remote"
    login.mkdir()
    token = login / ".oauth_token"
    token.write_text("x")
    mod = load_script("ser_t8")
    monkeypatch.setattr(mod, "BROAD_MASKS", (str(tmp_path),))
    monkeypatch.setattr(mod, "LOGIN_FILES", (str(token),))
    monkeypatch.setenv("NODE_EXTRA_CA_CERTS", str(bundle))
    monkeypatch.setenv("SSL_CERT_FILE", str(bundle))
    monkeypatch.setenv("HOME", str(tmp_path / "nohome"))
    own = tmp_path / "own"
    own.mkdir()
    plan = dict(map(tuple, mod.broad_plan([own], sys.executable, ())))
    keeps = plan[str(tmp_path)]
    assert str(bundle) in keeps
    assert str(token) in keeps
    assert str(other) not in keeps
    assert str(ccr) not in keeps
# ---- manual-start skills are started by name (Q2, 8 Dec 2026) ----


def manual_skill(tmp_path, manual=True):
    d = tmp_path / ("manual" if manual else "auto")
    d.mkdir()
    flag = "disable-model-invocation: true\n" if manual else ""
    text = f"---\nname: demo\ndescription: d\n{flag}---\n\n# Demo heading\n\nbody\n"
    (d / "SKILL.md").write_text(text, encoding="utf-8")
    return d


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_manual_start_skill_body_is_injected_before_the_case_prompt(world, tmp_path):
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(manual_skill(tmp_path))).returncode == 0
    sent = calls(world)[-1]["stdin"]
    expect = (
        "The user started the skill /demo. Its instructions follow between the markers.\n"
        "<<<SKILL demo\n# Demo heading\n\nbody\nSKILL>>>\n\nDo the task."
    )
    assert sent == expect
    assert "disable-model-invocation" not in sent
    assert not sent.startswith("/demo")
    meta = run_json(world, "with_skill")
    assert meta["skill_start"] == "injected"
    assert meta["skill_injected_sha256"] == sha("# Demo heading\n\nbody")
    assert (meta["skill_loaded"], meta["skill_loaded_evidence"]) == (True, "injected by the tool")
    assert meta["sent_prompt_sha256"] == sha(expect)
    assert "skill_use_unproven" not in meta


def test_extra_manual_skills_are_injected_in_order(world, tmp_path):
    extra = tmp_path / "xs"
    extra.mkdir()
    (extra / "SKILL.md").write_text("---\nname: lanes\ndisable-model-invocation: true\n---\n# Lanes\n", "utf-8")
    auto = tmp_path / "au"
    auto.mkdir()
    (auto / "SKILL.md").write_text("---\nname: other\n---\n# Other\n", "utf-8")
    done = run_cmd(
        world, "with_skill", 1, "--skill-dir", str(manual_skill(tmp_path)),
        "--extra-skill-dir", f"lanes={extra}", "--extra-skill-dir", f"other={auto}",
    )
    assert done.returncode == 0
    sent = calls(world)[-1]["stdin"]
    assert sent.index("<<<SKILL demo") < sent.index("<<<SKILL lanes")
    assert "<<<SKILL other" not in sent
    assert sent.endswith("SKILL>>>\n\nDo the task.")
    meta = run_json(world, "with_skill")
    assert [x["name"] for x in meta["skill_injected"]] == ["demo", "lanes"]


def test_metadata_passes_across_configs_with_different_sent_prompts_and_reruns(world, tmp_path):
    manual = str(manual_skill(tmp_path))
    assert run_cmd(world, "with_skill", 1, "--skill-dir", manual).returncode == 0
    for config, n in (("with_skill", 2), ("with_skill", 3), ("old_skill", 1), ("without_skill", 1)):
        args = ("--skill-dir", manual) if config != "without_skill" else ()
        done = run_cmd(world, config, n, *args)
        assert done.returncode == 0, done.stdout + done.stderr
    meta = json.loads((world["out"] / "case-a" / "eval_metadata.json").read_text(encoding="utf-8"))
    assert meta["prompt"] == "Do the task."
    sent = {run_json(world, c, n)["sent_prompt_sha256"] for c, n in (("with_skill", 1), ("without_skill", 1))}
    assert len(sent) == 2


def test_metadata_faults_on_changed_case_prompt(world, tmp_path):
    manual = str(manual_skill(tmp_path))
    assert run_cmd(world, "with_skill", 1, "--skill-dir", manual).returncode == 0
    prompt = world["case"] / "prompt.md"
    prompt.write_text("Do another task.", encoding="utf-8")
    done = run_cmd(world, "without_skill", 1)
    assert done.returncode != 0
    assert "differs" in done.stdout + done.stderr


def test_unit_check_metadata_compares_the_case_prompt_and_commit(tmp_path):
    mod = load_module()
    meta = tmp_path / "eval_metadata.json"
    meta.write_text(json.dumps({"prompt": "P", "commit": "c1", "hashes": {}}), encoding="utf-8")
    mod.check_metadata(meta, "P", "c1", {})
    for prompt, commit in (("Q", "c1"), ("P", "c2")):
        with pytest.raises(mod.Fault):
            mod.check_metadata(meta, prompt, commit, {})


def test_stream_shape_of_a_real_run_has_no_command_marker():
    """Shape of a real headless stream (7 Dec 2026): the prompt is not echoed as a user event, the skill name is only
    in the init skills list, user events hold tool results. No marker, no tool call: not proven."""
    mod = load_module()
    events = [
        {"type": "system", "subtype": "init", "skills": ["demo"], "slash_commands": ["demo"]},
        {"type": "system", "subtype": "informational", "content": "hook says something"},
        {"type": "assistant", "message": {"id": "m1", "content": [{"type": "text", "text": "I will look."}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": "# Demo heading"}]}},
        {"type": "result", "subtype": "success", "is_error": False, "num_turns": 1, "result": "x"},
    ]
    out = "\n".join(json.dumps(e) for e in events)
    got = mod.parse_stream(out, "demo", "# Demo heading")
    assert (got["skill_expanded"], got["skill_body_seen"], got["skills_loaded"]) == (False, False, [])
    events.insert(3, {"type": "user", "message": {"content": "# Demo heading\ntext"}})
    out = "\n".join(json.dumps(e) for e in events)
    assert mod.parse_stream(out, "demo", "# Demo heading")["skill_body_seen"] is True


def test_loaded_only_when_the_skill_under_test_itself_was_injected(world, tmp_path):
    """An injected extra must not mark an auto skill under test as loaded; the stream decides (t11)."""
    extra = tmp_path / "xs"
    extra.mkdir()
    (extra / "SKILL.md").write_text("---\nname: lanes\ndisable-model-invocation: true\n---\n# Lanes\n", "utf-8")
    auto = manual_skill(tmp_path, manual=False)
    done = run_cmd(world, "with_skill", 1, "--skill-dir", str(auto), "--extra-skill-dir", f"lanes={extra}")
    assert done.returncode == 0, done.stdout + done.stderr
    meta = run_json(world, "with_skill")
    assert [x["name"] for x in meta["skill_injected"]] == ["lanes"]
    assert meta["skill_loaded"] is not True
    assert meta.get("skill_loaded_evidence") != "injected by the tool"
    assert "skill_started_by_name" not in meta


def test_auto_skill_and_without_skill_prompts_have_no_slash(world, tmp_path):
    assert run_cmd(world, "with_skill", 1, "--skill-dir", str(manual_skill(tmp_path, manual=False))).returncode == 0
    assert calls(world)[-1]["stdin"].startswith("Do the task.")
    assert "skill_started_by_name" not in run_json(world, "with_skill")
    assert "skill_start" not in run_json(world, "with_skill")
    assert run_cmd(world, "without_skill", 1).returncode == 0
    assert calls(world)[-1]["stdin"].startswith("Do the task.")
    assert "skill_started_by_name" not in run_json(world, "without_skill")


def test_slash_expansion_in_stream_counts_as_loaded():
    mod = load_module()
    events = [
        {"type": "system", "subtype": "init", "skills": ["demo"]},
        {"type": "user", "message": {"content": [{"type": "text", "text": "<command-name>/demo</command-name>"}]}},
        {"type": "result", "subtype": "success", "is_error": False, "num_turns": 1, "result": "x"},
    ]
    out = "\n".join(json.dumps(e) for e in events)
    assert mod.parse_stream(out, "demo")["skill_expanded"] is True
    assert mod.parse_stream(out, "other")["skill_expanded"] is False
