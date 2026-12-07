"""skill_eval_spread: mean, lowest, highest and the shown or not shown line; fail closed with exit 2."""

# ruff: noqa: S603, PLR2004  (tests run python by a fixed argument list; literal rates)
import importlib.util
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_eval_spread.py"


def grade(folder, passed, total, summary=True):
    folder.mkdir(parents=True, exist_ok=True)
    items = [{"text": f"s{i}", "passed": i < passed, "evidence": "q"} for i in range(total)]
    data = {"expectations": items}
    if summary:
        data["summary"] = {"passed": passed, "failed": total - passed, "total": total, "pass_rate": passed / total}
    (folder / "grading.json").write_text(json.dumps(data), encoding="utf-8")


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
    assert "cases with gap shown: 1 of 1" in out


def test_gap_smaller_than_spread_is_not_shown(tmp_path):
    build(tmp_path, [4, 8, 6], [5, 5, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert "gap +0.1000 spread 0.4000 not shown" in out
    assert "cases with gap shown: 0 of 1" in out


def test_gap_exactly_equal_to_spread_is_not_shown(tmp_path):
    build(tmp_path, [2, 4, 5], [0, 0, 2])  # means 0.3667 and 0.0667: gap 0.3, spread 0.3 exactly
    code, out = run(tmp_path)
    assert code == 0
    assert "gap +0.3000 spread 0.3000 not shown" in out


def test_identical_runs_need_a_gap_of_at_least_0_05(tmp_path):
    build(tmp_path, [5, 5, 5], [5, 5, 5], case="same")
    build(tmp_path, [6, 6, 6], [5, 5, 5], case="small")
    build(tmp_path, [7, 7, 7], [2, 2, 2], case="big")
    code, out = run(tmp_path)
    assert code == 0
    assert "spread 0 (three identical runs): shown only if the gap is at least 0.05" in out
    assert "gap +0.0000 spread 0.0000 not shown" in out
    assert "gap +0.1000 spread 0.0000 shown" in out
    assert "gap +0.5000 spread 0.0000 shown" in out
    assert "cases with gap shown: 2 of 3" in out


def test_old_skill_baseline_name_is_accepted(tmp_path):
    build(tmp_path, [8, 8, 8], [2, 2, 2], base="old_skill")
    code, out = run(tmp_path)
    assert code == 0
    assert "old_skill: runs 3" in out
    assert "gap +0.6000 spread 0.0000 shown" in out


def test_single_run_layout_needs_runs_1_and_says_only_one_run(tmp_path):
    grade(tmp_path / "c1" / "with_skill", 8, 10)
    grade(tmp_path / "c1" / "without_skill", 4, 10)
    code, out = run(tmp_path)
    assert code == 2
    assert "expected exactly run-1..run-3 (use --runs 1" in out
    code, out = run(tmp_path, "--runs", "1")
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


def test_fewer_runs_than_expected_is_exit_2(tmp_path):
    build(tmp_path, [9, 9], [3, 3, 3])
    code, out = run(tmp_path)
    assert code == 2
    assert "c1/with_skill has runs [1, 2], expected exactly run-1..run-3" in out


def test_four_runs_with_runs_3_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9, 9], [3, 3, 3])
    code, out = run(tmp_path, "--runs", "3")
    assert code == 2
    assert "c1/with_skill has runs [1, 2, 3, 4]" in out


def test_gap_in_run_numbers_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    (tmp_path / "c1" / "without_skill" / "run-2").rename(tmp_path / "c1" / "without_skill" / "run-4")
    code, out = run(tmp_path)
    assert code == 2
    assert "c1/without_skill has runs [1, 3, 4]" in out


def test_missing_baseline_is_exit_2(tmp_path):
    for n in (1, 2, 3):
        grade(tmp_path / "c1" / "with_skill" / f"run-{n}", 8, 10)
    code, out = run(tmp_path)
    assert code == 2
    assert "needs a skill and a baseline" in out


def test_empty_or_broken_grading_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    target = tmp_path / "c1" / "with_skill" / "run-1" / "grading.json"
    target.write_text('{"expectations": []}', encoding="utf-8")
    assert run(tmp_path)[0] == 2
    target.write_text("not json", encoding="utf-8")
    assert run(tmp_path)[0] == 2


def test_string_passed_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    target = tmp_path / "c1" / "with_skill" / "run-1" / "grading.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    data["expectations"][0]["passed"] = "true"
    target.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(tmp_path)
    assert code == 2
    assert "boolean passed" in out


def test_summary_that_disagrees_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    target = tmp_path / "c1" / "with_skill" / "run-3" / "grading.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    data["summary"]["passed"] = 2
    target.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(tmp_path)
    assert code == 2
    assert "summary disagrees" in out
    assert "run-3" in out


def test_missing_summary_or_pass_rate_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    grade(tmp_path / "c1" / "with_skill" / "run-1", 9, 10, summary=False)
    code, out = run(tmp_path)
    assert code == 2
    assert "no summary" in out
    grade(tmp_path / "c1" / "with_skill" / "run-1", 9, 10)
    target = tmp_path / "c1" / "with_skill" / "run-1" / "grading.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    del data["summary"]["pass_rate"]
    target.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(tmp_path)
    assert code == 2
    assert "pass_rate missing" in out


def test_missing_folder_is_exit_2(tmp_path):
    assert run(tmp_path / "nope")[0] == 2


def test_bar_met(tmp_path):
    build(tmp_path, [10, 10, 10], [1, 1, 1])
    code, out = run(tmp_path, "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "bar 0.80 lead 0.20: bar met" in out


def test_bar_not_met(tmp_path):
    build(tmp_path, [6, 6, 7], [3, 4, 5])
    code, out = run(tmp_path, "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "bar not met" in out


def test_bar_cleared_by_less_than_spread_is_not_shown(tmp_path):
    build(tmp_path, [7, 8, 9], [1, 1, 1])  # mean 0.8 clears the bar 0.80 by 0, spread 0.2
    code, out = run(tmp_path, "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "bar 0.80 lead 0.20: not shown" in out


def test_bar_without_lead_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 10], [3, 4, 5])
    assert run(tmp_path, "--bar", "0.80")[0] == 2


def test_closed_reader_gives_no_traceback(tmp_path, monkeypatch):
    build(tmp_path, [9, 9, 10], [3, 4, 5])
    spec = importlib.util.spec_from_file_location("skill_eval_spread", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Closed:
        def write(self, _text):
            raise BrokenPipeError

        def flush(self):
            raise BrokenPipeError

    monkeypatch.setattr(sys, "stdout", Closed())
    assert module.main(["x", str(tmp_path)]) == 0


def test_bar_with_one_run_is_not_shown(tmp_path):
    grade(tmp_path / "c1" / "with_skill", 10, 10)
    grade(tmp_path / "c1" / "without_skill", 1, 10)
    code, out = run(tmp_path, "--runs", "1", "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "bar 0.80 lead 0.20: not shown (only 1 run: spread cannot be measured)" in out
    assert "bar met" not in out
