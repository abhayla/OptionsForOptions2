"""skill_feedback: capture writes an open case; gate passes only an improvement that loses nothing."""

# ruff: noqa: S603, PLR2004  (tests run python by a fixed argument list; literal counts)
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_feedback.py"
HEADER = "| Date | Who | What happened | How often / long | Cost | Class | Status |\n|---|---|---|---|---|---|---|\n"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "docs" / "process" / "skill-drafts" / "demo").mkdir(parents=True)
    (root / "docs" / "process" / "friction-log.md").write_text("# Friction log\n\n" + HEADER, encoding="utf-8")
    return root


def texts(tmp_path):
    files = {}
    for name, body in (
        ("task", "Write the note for tomorrow.\n"),
        ("what", "It lied about done.\n"),
        ("should", "Re-measure.\n"),
    ):
        files[name] = tmp_path / f"{name}.txt"
        files[name].write_text(body, encoding="utf-8")
    return files


def test_capture_writes_open_case_and_friction_row(tmp_path):
    root, f = repo(tmp_path), texts(tmp_path)
    inputs = tmp_path / "inp"
    inputs.mkdir()
    (inputs / "a.txt").write_text("x", encoding="utf-8")
    r = run(
        *("capture", "--skill", "demo", "--task", str(f["task"]), "--what-happened", str(f["what"])),
        *("--should", str(f["should"]), "--inputs", str(inputs), "--commit", "abc1234"),
        *("--root", str(root), "--date", "2026-12-08"),
    )
    assert r.returncode == 0, r.stdout + r.stderr
    case = root / "docs/process/skill-drafts/demo/evals/fb-2026-12-08-write-the-note-for-tomorrow"
    assert (case / "prompt.md").read_text(encoding="utf-8").endswith("Write the note for tomorrow.\n")
    yaml = (case / "case.yaml").read_text(encoding="utf-8")
    assert "kind: open" in yaml and "source: feedback" in yaml and "abc1234" in yaml
    assert "It lied about done." in yaml and "Re-measure." in yaml
    assert (case / "files" / "a.txt").is_file()
    assert "TODO" in (case / "graders" / "00-TODO-statements.md").read_text(encoding="utf-8")
    log = (root / "docs/process/friction-log.md").read_text(encoding="utf-8")
    assert log.count("fb-2026-12-08-write-the-note-for-tomorrow") == 1 and log.rstrip().endswith("| new |")


def test_capture_refuses_unseen_path_and_existing_case(tmp_path):
    root, f = repo(tmp_path), texts(tmp_path)
    base = [
        *("capture", "--task", str(f["task"]), "--what-happened", str(f["what"]), "--should", str(f["should"])),
        *("--root", str(root), "--date", "2026-12-08", "--commit", "abc1234"),
    ]
    r = run(*base, "--skill", "../../skill-evals-unseen/x")
    assert r.returncode == 2 and "unseen" in r.stderr
    r = run(*base, "--skill", "demo", "--inputs", str(root / "docs/process/skill-evals-unseen/demo"))
    assert r.returncode == 2 and "unseen" in r.stderr
    assert run(*base, "--skill", "demo").returncode == 0
    again = run(*base, "--skill", "demo")
    assert again.returncode == 2 and "exists" in again.stderr


def grade(folder, flags):
    folder.mkdir(parents=True)
    items = [{"text": f"s{i}", "passed": ok, "evidence": "q"} for i, ok in enumerate(flags)]
    p = sum(flags)
    summ = {"passed": p, "failed": len(flags) - p, "total": len(flags), "pass_rate": p / len(flags)}
    (folder / "grading.json").write_text(json.dumps({"expectations": items, "summary": summ}), encoding="utf-8")


def iteration(root, spec):
    """spec: {case: [statement flags per run]}."""
    for case, runs in spec.items():
        for n, flags in enumerate(runs, 1):
            grade(root / case / "with_skill" / f"run-{n}", flags)
    return root


T, F = True, False
OLD = {"old1": [[T, T, F, F]] * 3, "old2": [[T, T, T, F]] * 3, "new": [[F, F, F, T]] * 3}


def gate(tmp_path, after):
    b = iteration(tmp_path / "before", OLD)
    a = iteration(tmp_path / "after", after)
    return run("gate", "--skill", "demo", "--before", str(b), "--after", str(a), "--new-case", "new")


def test_gate_pass_when_new_improves_and_nothing_lost(tmp_path):
    r = gate(tmp_path, {"old1": [[T, T, T, F]] * 3, "old2": [[T, T, T, F]] * 3, "new": [[T, F, F, T]] * 3})
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith("PASS")


def test_gate_fail_when_an_old_case_drops(tmp_path):
    r = gate(tmp_path, {"old1": [[T, T, F, F]] * 3, "old2": [[T, F, F, F]] * 3, "new": [[T, T, T, T]] * 3})
    assert r.returncode == 1
    assert r.stdout.startswith("FAIL") and "old2" in r.stdout and "dropped" in r.stdout


def test_gate_fail_when_statement_goes_from_every_run_to_a_failure(tmp_path):
    # old1 mean falls only a little inside its error, but s0 passed in all runs before and fails in one run now
    after = {"old1": [[F, T, T, F], [T, T, F, F], [T, T, F, F]], "old2": OLD["old2"], "new": [[T, F, F, T]] * 3}
    r = gate(tmp_path, after)
    assert r.returncode == 1 and "s0" in r.stdout


def test_gate_fail_when_new_case_does_not_improve(tmp_path):
    r = gate(tmp_path, dict(OLD))
    assert r.returncode == 1 and "new" in r.stdout and "not improved" in r.stdout


def test_gate_exit_2_on_missing_case_or_folder(tmp_path):
    b = iteration(tmp_path / "before", OLD)
    a = iteration(tmp_path / "after", {"old1": OLD["old1"], "new": OLD["new"]})
    r = run("gate", "--skill", "demo", "--before", str(b), "--after", str(a), "--new-case", "new")
    assert r.returncode == 2 and "old2" in r.stderr
    r = run("gate", "--skill", "demo", "--before", str(b), "--after", str(tmp_path / "nope"), "--new-case", "new")
    assert r.returncode == 2
    r = run("gate", "--skill", "demo", "--before", str(b), "--after", str(b), "--new-case", "zzz")
    assert r.returncode == 2
