"""skill_eval_spread: mean, lowest, highest and the shown or not shown line; fail closed with exit 2."""
# ruff: noqa: S603, PLR2004  (tests run python by a fixed argument list; literal rates)
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_eval_spread.py"


def grade(folder, passed, total):
    folder.mkdir(parents=True, exist_ok=True)
    items = [{"text": f"s{i}", "passed": i < passed, "evidence": "q"} for i in range(total)]
    (folder / "grading.json").write_text(json.dumps({"expectations": items}), encoding="utf-8")


def build(root, skill_runs, base_runs, case="c1", base="without_skill"):
    for n, p in enumerate(skill_runs, 1):
        grade(root / case / "with_skill" / f"run-{n}", p, 10)
    for n, p in enumerate(base_runs, 1):
        grade(root / case / base / f"run-{n}", p, 10)


def run(root, *extra):
    done = subprocess.run([sys.executable, str(SCRIPT), str(root), *extra], capture_output=True, text=True, check=False)
    return done.returncode, done.stdout


def test_gap_larger_than_spread_is_shown(tmp_path):
    build(tmp_path, [9, 9, 10], [3, 4, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert "with_skill: runs 3 mean 0.9333 lowest 0.9000 highest 1.0000" in out
    assert "without_skill: runs 3 mean 0.4000 lowest 0.3000 highest 0.5000" in out
    assert "gap +0.5333 spread 0.2000 shown" in out


def test_gap_smaller_than_spread_is_not_shown(tmp_path):
    build(tmp_path, [4, 8, 6], [5, 5, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert "gap +0.1000 spread 0.4000 not shown" in out


def test_old_skill_baseline_name_is_accepted(tmp_path):
    build(tmp_path, [8, 8, 8], [2, 2, 2], base="old_skill")
    code, out = run(tmp_path)
    assert code == 0
    assert "old_skill: runs 3" in out
    assert "gap +0.6000 spread 0.0000 shown" in out


def test_single_run_layout_says_only_one_run(tmp_path):
    grade(tmp_path / "c1" / "with_skill", 8, 10)
    grade(tmp_path / "c1" / "without_skill", 4, 10)
    code, out = run(tmp_path)
    assert code == 0
    assert "only 1 run exists" in out
    assert "not shown (only 1 run" in out


def test_missing_grading_json_is_exit_2_and_names_it(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    (tmp_path / "c1" / "with_skill" / "run-2" / "grading.json").unlink()
    code, out = run(tmp_path)
    assert code == 2
    assert "missing grading.json" in out
    assert "run-2" in out


def test_missing_run_folder_with_runs_flag_is_exit_2(tmp_path):
    build(tmp_path, [9, 9], [3, 3, 3])
    code, out = run(tmp_path, "--runs", "3")
    assert code == 2
    assert "with_skill has runs [1, 2], expected run-1..run-3" in out


def test_missing_baseline_is_exit_2(tmp_path):
    grade(tmp_path / "c1" / "with_skill" / "run-1", 8, 10)
    code, out = run(tmp_path)
    assert code == 2
    assert "needs a skill and a baseline" in out


def test_empty_or_broken_grading_is_exit_2(tmp_path):
    build(tmp_path, [9], [3])
    target = tmp_path / "c1" / "with_skill" / "run-1" / "grading.json"
    target.write_text('{"expectations": []}', encoding="utf-8")
    assert run(tmp_path)[0] == 2
    target.write_text("not json", encoding="utf-8")
    assert run(tmp_path)[0] == 2


def test_missing_folder_is_exit_2(tmp_path):
    assert run(tmp_path / "nope")[0] == 2
