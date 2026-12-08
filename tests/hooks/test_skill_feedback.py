"""skill_feedback: capture writes an open case; gate passes only an improvement that loses nothing."""

# ruff: noqa: S603, PLR2004  (tests run python by a fixed argument list; literal counts)
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_feedback.py"
HEADER = "| Date | Who | What happened | How often / long | Cost | Class | Status |\n|---|---|---|---|---|---|---|\n"


def run(*args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False, cwd=cwd)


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


def grade(folder, flags, run_info=None, hashes=None, names=None):
    folder.mkdir(parents=True)
    info = {"outcome": "finished", "skill_loaded": True, "commit": "c" * 40, "hashes": {"prompt": "h1"}}
    info.update(run_info or {})
    (folder / "run.json").write_text(json.dumps(info), encoding="utf-8")
    items = [
        {"text": (names or [f"s{i}" for i in range(len(flags))])[i], "passed": ok, "evidence": "q"}
        for i, ok in enumerate(flags)
    ]
    p = sum(flags)
    summ = {"passed": p, "failed": len(flags) - p, "total": len(flags), "pass_rate": p / len(flags)}
    data = {"expectations": items, "summary": summ, **({"hashes": hashes} if hashes else {})}
    (folder / "grading.json").write_text(json.dumps(data), encoding="utf-8")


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


# --- GC-SKILLS2 t9: the gate keeps every old case at least as good (owner rule), with no noise allowance -------------


def custom(tmp_path, side, case, runs):
    """Write one case of one side; runs is a list of (flags, kwargs for grade)."""
    for n, (flags, kw) in enumerate(runs, 1):
        grade(tmp_path / side / case / "with_skill" / f"run-{n}", flags, **kw)


def both(tmp_path, before=None, after=None):
    """The OLD iteration and a better-or-equal after, with chosen cases replaced (case -> list of (flags, kw))."""
    for side, repl in (("before", before or {}), ("after", after or {})):
        for case, flags in (dict(OLD) if side == "before" else {**OLD, "new": [[T, T, T, T]] * 3}).items():
            if case not in repl:
                custom(tmp_path, side, case, [(f, {}) for f in flags])
        for case, runs in repl.items():
            custom(tmp_path, side, case, runs)
    return run("gate", "--skill", "demo", "--before", str(tmp_path / "before"), "--after", str(tmp_path / "after"),
               "--new-case", "new")


def test_t9_any_drop_of_an_old_case_fails_even_inside_noise(tmp_path):
    noisy_before = [([T, T, T, T], {}), ([F, F, F, F], {}), ([T, T, T, T], {})]
    noisy_after = [([T, T, T, T], {}), ([F, F, F, F], {}), ([T, T, T, F], {})]
    r = both(tmp_path, {"old1": noisy_before}, {"old1": noisy_after})
    assert r.returncode == 1 and "old1" in r.stdout and "dropped" in r.stdout


def test_t9_run_counts_and_minimum_runs(tmp_path):
    r = both(tmp_path, after={"old1": [([T, T, F, F], {})] * 4})
    assert r.returncode == 2 and "run count" in r.stderr
    r = both(tmp_path / "x", {"old1": [([T, T, F, F], {})] * 2}, {"old1": [([T, T, F, F], {})] * 2})
    assert r.returncode == 2 and "at least 3" in r.stderr


def test_t9_statement_text_must_match_across_all_runs(tmp_path):
    odd = [([T, T, F, F], {})] * 2 + [([T, T, F, F], {"names": ["s0", "s1", "s2", "other"]})]
    r = both(tmp_path, after={"old1": odd})
    assert r.returncode == 2 and "statement" in r.stderr
    r = both(tmp_path / "y", before={"old1": odd})
    assert r.returncode == 2 and "statement" in r.stderr


def test_t9_a_run_with_a_different_statement_count_is_exit_2_not_a_traceback(tmp_path):
    short = [([T, T, F, F], {})] * 2 + [([T, T], {})]
    r = both(tmp_path, after={"old1": short})
    assert r.returncode == 2 and "Traceback" not in r.stderr


def test_t9_new_case_rise_within_noise_fails(tmp_path):
    before = [([F, F, F, F], {}), ([T, T, T, T], {}), ([F, F, F, F], {})]
    after = [([T, T, T, T], {}), ([F, F, F, F], {}), ([T, T, T, T], {})]
    r = both(tmp_path, {"new": before}, {"new": after})
    assert r.returncode == 1 and "rise within noise" in r.stdout


def test_t9_commit_and_hashes_must_be_equal(tmp_path):
    other = [([T, T, F, F], {"run_info": {"commit": "d" * 40}})] * 3
    r = both(tmp_path, after={"old1": other})
    assert r.returncode == 2 and "commit" in r.stderr
    other = [([T, T, F, F], {"hashes": {"prompt": "zzz"}})] * 3
    r = both(tmp_path / "z", after={"old1": other})
    assert r.returncode == 2 and "hash" in r.stderr


def test_t9_every_run_must_be_finished_and_proven_loaded(tmp_path):
    for n, info in enumerate(({"skill_loaded": None}, {"skill_loaded": False}, {"outcome": "turn_limit"})):
        runs = [([T, T, F, F], {})] * 2 + [([T, T, F, F], {"run_info": info})]
        r = both(tmp_path / str(n), after={"old1": runs})
        assert r.returncode == 2, (info, r.stdout)
    assert "use not proven" in r.stderr or "finished" in r.stderr
    runs = [([T, T, F, F], {})] * 2 + [([T, T, F, F], {"run_info": {"skill_loaded": None}})]
    assert "use not proven" in both(tmp_path / "q", after={"old1": runs}).stderr


# --- GC-SKILLS2 t9: capture refuses unseen folders however the path is spelled -----------------------------------------


def fake_unseen(tmp_path, name="skill-evals-unseen"):
    d = tmp_path / "somewhere" / name / "case"
    d.mkdir(parents=True)
    for n in ("task", "what", "should"):
        (d / f"{n}.txt").write_text("text\n", encoding="utf-8")
    return d


def capture_args(root, task, what, should, *more):
    return ["capture", "--skill", "demo", "--task", str(task), "--what-happened", str(what), "--should", str(should),
            "--root", str(root), "--date", "2026-12-08", "--commit", "abc1234", *more]


def test_t9_relative_path_from_inside_an_unseen_folder_is_refused(tmp_path):
    root, f = repo(tmp_path), texts(tmp_path)
    d = fake_unseen(tmp_path)
    r = run(*capture_args(root, "task.txt", f["what"], f["should"]), cwd=d)
    assert r.returncode == 2 and "unseen" in r.stderr


def test_t9_link_to_an_unseen_folder_is_refused(tmp_path):
    root, f = repo(tmp_path), texts(tmp_path)
    d = fake_unseen(tmp_path)
    (tmp_path / "innocent").symlink_to(d)
    r = run(*capture_args(root, tmp_path / "innocent" / "task.txt", f["what"], f["should"]))
    assert r.returncode == 2 and "unseen" in r.stderr


def test_t9_inputs_folder_holding_a_link_to_unseen_is_refused(tmp_path):
    root, f = repo(tmp_path), texts(tmp_path)
    d = fake_unseen(tmp_path)
    inputs = tmp_path / "inp"
    inputs.mkdir()
    (inputs / "ok.txt").write_text("x", encoding="utf-8")
    (inputs / "sneaky").symlink_to(d)
    r = run(*capture_args(root, f["task"], f["what"], f["should"], "--inputs", str(inputs)))
    assert r.returncode == 2 and "unseen" in r.stderr
    assert not list((root / "docs/process/skill-drafts/demo").glob("evals/*"))


def test_t9_case_variant_and_separator_variant_names_are_refused(tmp_path):
    root, f = repo(tmp_path), texts(tmp_path)
    for n, name in enumerate(("Skill-Evals-Unseen", "skill_evals_unseen", "SKILLEVALSUNSEEN")):
        d = fake_unseen(tmp_path / str(n), name)
        r = run(*capture_args(root, d / "task.txt", f["what"], f["should"]))
        assert r.returncode == 2 and "unseen" in r.stderr, name
