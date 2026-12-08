"""skill_eval_spread: means, two-error verdicts, rules, consistency checks; fail closed with exit 2."""

# ruff: noqa: S603, PLR2004, PLR0913  (tests run python by a fixed argument list; literal rates)
import importlib.util
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "skill_eval_spread.py"
HASHES = {"prompt": "aaa111", "statements": "bbb222", "standard": "ccc333", "skill_files": {"SKILL.md": "ddd444"}}


def grade(folder, passed, total=10, summary=True, hashes=HASHES, texts=None, run_info=None, misses=None, more=None):
    folder.mkdir(parents=True, exist_ok=True)
    items = [{"text": (texts or {}).get(i, f"s{i}"), "passed": i < passed, "evidence": "q"} for i in range(total)]
    data = {"expectations": items}
    if summary:
        data["summary"] = {"passed": passed, "failed": total - passed, "total": total, "pass_rate": passed / total}
        if misses is not None:
            data["summary"]["quote_misses"] = misses
        data["summary"].update(more or {})
    if hashes is not None:
        data["hashes"] = hashes
    (folder / "grading.json").write_text(json.dumps(data), encoding="utf-8")
    if run_info is not None:
        (folder / "run.json").write_text(json.dumps(run_info), encoding="utf-8")


def build(root, skill_runs, base_runs, case="c1", base="without_skill", total=10, **kw):
    for n, p in enumerate(skill_runs, 1):
        grade(root / case / "with_skill" / f"run-{n}", p, total, **kw)
    for n, p in enumerate(base_runs, 1):
        grade(root / case / base / f"run-{n}", p, total, **kw)


def kdir(tmp_path):
    """A case-root folder next to (never inside) the iteration folder."""
    return tmp_path.parent / f"{tmp_path.name}-cases"


def kind_file(croot, case, kind):
    (croot / case).mkdir(parents=True, exist_ok=True)
    (croot / case / "case.yaml").write_text(f'schema_version: "1.1"\nkind: {kind}\nname: {case}\n', encoding="utf-8")


def build_kinds(root, croot, spec, base="old_skill"):
    """spec: {case: (kind, skill runs, baseline runs)}."""
    for case, (kind, s, b) in spec.items():
        build(root, s, b, case=case, base=base)
        kind_file(croot, case, kind)


def run(root, *extra):
    done = subprocess.run([sys.executable, str(SCRIPT), str(root), *extra], capture_output=True, text=True, check=False)
    return done.returncode, done.stdout


def lines_with(out, *words):
    return [ln for ln in out.splitlines() if all(w in ln for w in words)]


# --- per case and overall numbers ---------------------------------------------------------------------------------


def test_case_gap_larger_than_two_errors_is_shown(tmp_path):
    build(tmp_path, [9, 9, 10], [3, 4, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert "with_skill: runs 3 mean 0.9333 lowest 0.9000 highest 1.0000 error 0.0333" in out
    assert "without_skill: runs 3 mean 0.4000 lowest 0.3000 highest 0.5000 error 0.0577" in out
    assert "gap +0.5333 error of the gap 0.0667 shown" in out
    assert "cases with gap shown: 1 of 1" in out


def test_case_gap_inside_two_errors_is_not_shown(tmp_path):
    build(tmp_path, [4, 8, 6], [5, 5, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert "gap +0.1000 error of the gap 0.1155 not shown" in out
    assert "cases with gap shown: 0 of 1" in out


def test_identical_runs_have_error_zero_and_any_gap_is_shown(tmp_path):
    build(tmp_path, [5, 5, 5], [5, 5, 5], case="same")
    build(tmp_path, [6, 6, 6], [5, 5, 5], case="small")
    code, out = run(tmp_path)
    assert code == 0
    assert "gap +0.0000 error of the gap 0.0000 not shown" in out
    assert "gap +0.1000 error of the gap 0.0000 shown" in out


def test_old_skill_baseline_name_is_accepted(tmp_path):
    build(tmp_path, [8, 8, 8], [2, 2, 2], base="old_skill")
    code, out = run(tmp_path)
    assert code == 0
    assert "old_skill: runs 3" in out
    assert "gap +0.6000" in out


def test_overall_is_the_same_whatever_the_run_numbers(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    build(tmp_path / "a", [8, 9, 10], [1, 2, 3])
    build(tmp_path / "a", [4, 4, 6], [2, 2, 3], case="c2")
    build(tmp_path / "b", [10, 8, 9], [3, 1, 2])  # same results, different run numbers
    build(tmp_path / "b", [6, 4, 4], [3, 2, 2], case="c2")
    ca, oa = run(tmp_path / "a", "--cases-root", str(tmp_path / "ka"), "--bar", "0.5", "--lead", "0.1")
    assert ca == 2  # no case.yaml under the root yet: refused
    for name in ("ka", "kb"):
        kind_file(tmp_path / name, "c1", "standard")
        kind_file(tmp_path / name, "c2", "standard")
    _, oa = run(tmp_path / "a", "--cases-root", str(tmp_path / "ka"), "--bar", "0.5", "--lead", "0.1")
    _, ob = run(tmp_path / "b", "--cases-root", str(tmp_path / "kb"), "--bar", "0.5", "--lead", "0.1")
    pick = lambda o: [ln for ln in o.splitlines() if ln.startswith(("bar ", "  with", "  without", "  lead"))]  # noqa: E731
    assert pick(oa) == pick(ob)
    assert lines_with(oa, "bar 0.50 lead 0.10")


def test_noisy_baseline_does_not_block_the_skill_margin(tmp_path):
    # the old rule charged the baseline's highest-lowest against the skill; the lead error now adds in quadrature
    build(tmp_path, [10, 10, 10], [1, 3, 5])
    kind_file(kdir(tmp_path), "c1", "standard")
    code, out = run(tmp_path, "--cases-root", str(kdir(tmp_path)), "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "bar 0.80 lead 0.20: bar met" in out


def test_statement_table_and_counts(tmp_path):
    for n, passed in enumerate([4, 4, 4], 1):
        grade(tmp_path / "c1" / "with_skill" / f"run-{n}", passed, 4)
    for n, passed in enumerate([1, 2, 2], 1):  # baseline passes s0 3 of 3, s1 2 of 3; skill passes all
        grade(tmp_path / "c1" / "without_skill" / f"run-{n}", passed, 4)
    code, out = run(tmp_path)
    assert code == 0
    assert "statement 1: with_skill 3/3 without_skill 3/3 equal" in out
    assert "statement 2: with_skill 3/3 without_skill 2/3 better" in out
    assert "statement 4: with_skill 3/3 without_skill 0/3 better" in out
    assert "statements better 3 equal 1 worse 0" in out


def test_statement_worse_is_counted(tmp_path):
    build(tmp_path, [0, 0, 0], [1, 1, 1], total=2)
    _, out = run(tmp_path)
    assert "statements better 0 equal 1 worse 1" in out


# --- the two-error bar rule, exact on the boundary ----------------------------------------------------------------


def bar_run(tmp_path, bar, lead="0.60"):
    kind_file(kdir(tmp_path), "c1", "standard")
    return run(tmp_path, "--runs", "2", "--cases-root", str(kdir(tmp_path)), "--bar", bar, "--lead", lead)


def test_value_exactly_two_errors_above_the_bar_is_met(tmp_path):
    # skill runs 0.9 and 0.7: mean 0.8, error exactly 0.1; baseline 0 with no spread: lead 0.8, error 0.1
    build(tmp_path, [9, 7], [0, 0])
    code, out = bar_run(tmp_path, "0.60")
    assert code == 0
    assert "bar 0.60 lead 0.60: bar met" in out


def test_value_just_inside_two_errors_is_not_shown(tmp_path):
    build(tmp_path, [9, 7], [0, 0])
    _, out = bar_run(tmp_path, "0.6001")
    assert "bar 0.60 lead 0.60: not shown" in out
    assert "bar met" not in out


def test_value_exactly_two_errors_below_the_bar_is_not_shown_not_not_met(tmp_path):
    build(tmp_path, [9, 7], [0, 0])
    _, out = bar_run(tmp_path, "1.00", lead="0.10")  # mean + 2 errors = 1.00 exactly: not below the bar
    assert "bar 1.00 lead 0.10: not shown" in out
    _, out = bar_run(tmp_path, "1.0001", lead="0.10")
    assert "bar not met" in out


def test_bar_not_met_when_lead_is_too_small(tmp_path):
    build(tmp_path, [10, 10, 10], [9, 9, 9])
    kind_file(kdir(tmp_path), "c1", "standard")
    _, out = run(tmp_path, "--cases-root", str(kdir(tmp_path)), "--bar", "0.80", "--lead", "0.20")
    assert "bar 0.80 lead 0.20: bar not met" in out


def test_bar_with_one_run_is_not_shown(tmp_path):
    grade(tmp_path / "c1" / "with_skill", 10)
    grade(tmp_path / "c1" / "without_skill", 1)
    kind_file(kdir(tmp_path), "c1", "standard")
    code, out = run(tmp_path, "--runs", "1", "--cases-root", str(kdir(tmp_path)), "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "bar 0.80 lead 0.20: not shown (only 1 run)" in out
    assert "bar met" not in out
    assert "only 1 run exists" in out


def test_bar_without_lead_or_without_cases_root_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 10], [3, 4, 5])
    kind_file(kdir(tmp_path), "c1", "standard")
    assert run(tmp_path, "--bar", "0.80", "--cases-root", str(kdir(tmp_path)))[0] == 2
    assert run(tmp_path, "--bar", "0.80", "--lead", "0.2")[0] == 2
    assert run(tmp_path, "--rule", "coordinate")[0] == 2
    assert run(tmp_path, "--rule", "nonsense", "--cases-root", str(kdir(tmp_path)))[0] == 2


# --- cases-root, configuration names ------------------------------------------------------------------------------


def test_case_folders_must_equal_the_cases_under_the_root(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    kind_file(kdir(tmp_path), "c1", "standard")
    kind_file(kdir(tmp_path), "c2", "standard")  # never started: no folder in the iteration
    code, out = run(tmp_path, "--cases-root", str(kdir(tmp_path)), "--bar", "0.8", "--lead", "0.2")
    assert code == 2
    assert "only under root ['c2']" in out
    build(tmp_path, [9, 9, 9], [3, 3, 3], case="c3")  # run for a case the root does not have
    kind_file(kdir(tmp_path), "c2", "standard")
    (tmp_path / "c2").mkdir()
    code, out = run(tmp_path, "--cases-root", str(kdir(tmp_path)), "--bar", "0.8", "--lead", "0.2")
    assert code == 2


def test_case_folder_without_configuration_folder_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    (tmp_path / "c2").mkdir()
    (tmp_path / "c2" / "eval_metadata.json").write_text("{}", encoding="utf-8")
    code, out = run(tmp_path)
    assert code == 2
    assert "case folder c2 has no configuration folder" in out


def test_cases_without_a_kind_line_are_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    (kdir(tmp_path) / "c1").mkdir(parents=True)
    (kdir(tmp_path) / "c1" / "case.yaml").write_text("name: c1\n", encoding="utf-8")
    code, out = run(tmp_path, "--cases-root", str(kdir(tmp_path)), "--bar", "0.8", "--lead", "0.2")
    assert code == 2
    assert "no `kind:` line" in out


def test_mixed_baseline_names_across_cases_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3], case="a", base="without_skill")
    build(tmp_path, [9, 9, 9], [3, 3, 3], case="b", base="old_skill")
    code, out = run(tmp_path)
    assert code == 2
    assert "different configuration names" in out


# --- same texts in every run --------------------------------------------------------------------------------------


def test_statement_lists_that_differ_between_runs_are_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    grade(tmp_path / "c1" / "with_skill" / "run-2", 5, 8)  # 8 statements instead of 10
    code, out = run(tmp_path)
    assert code == 2
    assert "statement lists differ in c1/with_skill: run-2 against run-1" in out
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    grade(tmp_path / "c1" / "with_skill" / "run-3", 9, texts={0: "reworded"})
    assert "statement lists differ" in run(tmp_path)[1]


def test_hashes_that_differ_between_runs_are_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    other = {**HASHES, "skill_files": {"SKILL.md": "eee555"}}
    grade(tmp_path / "c1" / "with_skill" / "run-3", 9, hashes=other)
    code, out = run(tmp_path)
    assert code == 2
    assert "hash grading.skill_files differs in c1/with_skill: run-3 against run-1" in out


def test_per_answer_facts_hash_may_differ_between_runs(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    for n in (1, 2, 3):
        grade(tmp_path / "c1" / "with_skill" / f"run-{n}", 9, hashes={**HASHES, "facts": f"fff{n}"})
    code, out = run(tmp_path)
    assert code == 0, out
    assert "FAULT" not in out


def test_differing_statements_hash_still_faults_when_facts_also_differ(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    grade(tmp_path / "c1" / "with_skill" / "run-1", 9, hashes={**HASHES, "facts": "f1"})
    grade(tmp_path / "c1" / "with_skill" / "run-2", 9, hashes={**HASHES, "facts": "f2", "statements": "zzz"})
    grade(tmp_path / "c1" / "with_skill" / "run-3", 9, hashes={**HASHES, "facts": "f3"})
    code, out = run(tmp_path)
    assert code == 2
    assert "hash grading.statements differs in c1/with_skill: run-2 against run-1" in out


def test_run_json_hashes_are_compared_too(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    for n, h in enumerate(["p1", "p1", "p2"], 1):
        grade(tmp_path / "c1" / "with_skill" / f"run-{n}", 9, run_info={"hashes": {"prompt": h}})
    code, out = run(tmp_path)
    assert code == 2
    assert "hash run.prompt differs" in out


def test_hashes_compared_are_printed(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    code, out = run(tmp_path)
    assert code == 0
    assert "hashes c1/with_skill (equal in all 3 runs): grading.prompt aaa111" in out


def test_missing_hashes_need_allow_unhashed_and_are_recorded(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3], hashes=None)
    code, out = run(tmp_path)
    assert code == 2
    assert "no hashes recorded in c1/with_skill" in out
    code, out = run(tmp_path, "--allow-unhashed")
    assert code == 0
    assert "hashes c1/with_skill: not recorded (--allow-unhashed given)" in out


def test_hashes_present_in_some_runs_only_is_exit_2(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    grade(tmp_path / "c1" / "with_skill" / "run-2", 9, hashes=None)
    code, out = run(tmp_path, "--allow-unhashed")
    assert code == 2
    assert "recorded hash fields differ" in out


# --- what the run recorded ----------------------------------------------------------------------------------------


def test_outcomes_attempts_and_quote_misses_are_printed_or_not_recorded(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    _, out = run(tmp_path)
    assert "with_skill: timeouts not recorded; turn-limit hits not recorded; redos not recorded; quote misses" in out
    outcomes = ["finished", "timed_out", "turn_limit"]
    for n, outcome in enumerate(outcomes, 1):
        grade(
            tmp_path / "c1" / "with_skill" / f"run-{n}",
            9,
            run_info={"outcome": outcome, "attempts": n},
            misses=n,
        )
    _, out = run(tmp_path)
    assert "with_skill: timeouts 1 of 3 runs; turn-limit hits 1 of 3 runs; redos 3; quote misses 6" in out
    assert "without_skill: timeouts not recorded" in out


def test_t7_permission_denials_are_printed_per_case_and_configuration(tmp_path):
    build(tmp_path, [9, 9, 9], [3, 3, 3])
    grade(tmp_path / "c1" / "with_skill" / "run-1", 9, run_info={"permission_denials": ["Bash", "Write"]})
    grade(tmp_path / "c1" / "with_skill" / "run-2", 9, run_info={"permission_denials": []})
    grade(tmp_path / "c1" / "with_skill" / "run-3", 9, run_info={"permission_denials": ["Bash"]})
    _, out = run(tmp_path)
    assert "  with_skill permission denials: run-1 Bash, Write; run-2 none; run-3 Bash" in out
    assert "  without_skill permission denials: not recorded" in out


# --- the rules ----------------------------------------------------------------------------------------------------

OD_GOOD = {
    "away-1": ("away", [10, 10, 10], [2, 2, 2]),
    "away-2": ("away", [9, 9, 9], [3, 3, 3]),
    "routine-1": ("everyday", [10, 10, 10], [9, 9, 9]),
    "routine-2": ("everyday", [9, 9, 9], [9, 9, 9]),
}


def od(tmp_path, spec, *extra):
    build_kinds(tmp_path / "it", tmp_path / "k", spec)
    return run(tmp_path / "it", "--cases-root", str(tmp_path / "k"), "--rule", "owner-decision", *extra)


def test_owner_decision_met(tmp_path):
    code, out = od(tmp_path, OD_GOOD)
    assert code == 0
    assert "overall mean at least 0.80: met" in out
    assert "lead on away cases at least 0.20: met" in out
    assert "routine-1: difference +0.1000, two-error band" in out
    assert "at least 2 everyday cases not lower: met (2 of 2)" in out
    assert "rule owner-decision: met" in out


def test_owner_decision_not_met_on_a_low_mean(tmp_path):
    spec = {**OD_GOOD, "away-1": ("away", [3, 3, 3], [1, 1, 1]), "away-2": ("away", [3, 3, 3], [1, 1, 1])}
    code, out = od(tmp_path, spec)
    assert code == 0
    assert "overall mean at least 0.80: not met" in out
    assert "rule owner-decision: not met" in out


def test_owner_decision_not_met_when_one_everyday_case_is_lower_and_one_is_equal_only(tmp_path):
    spec = {**OD_GOOD, "routine-1": ("everyday", [8, 8, 8], [9, 9, 9])}
    _, out = od(tmp_path, spec)
    assert "routine-1: difference -0.1000" in out
    assert "at least 2 everyday cases not lower: not met (1 of 2)" in out
    assert "rule owner-decision: not met" in out


def test_owner_decision_not_shown_when_noise_covers_the_bar(tmp_path):
    spec = {k: (kind, [7, 8, 9], [1, 1, 1]) for k, (kind, _, _) in OD_GOOD.items()}  # mean exactly 0.80, error above 0
    _, out = od(tmp_path, spec)
    assert "overall mean at least 0.80: not shown" in out
    assert "rule owner-decision: not shown" in out


def test_owner_decision_needs_away_and_everyday_cases(tmp_path):
    spec = {k: v for k, v in OD_GOOD.items() if v[0] == "away"}
    code, out = od(tmp_path, spec)
    assert code == 2
    assert "needs at least one `everyday` case" in out


COORD_GOOD = {
    "coord-1": ("coordinator", [9, 9, 9], [9, 9, 9]),
    "coord-2": ("coordinator", [10, 10, 10], [9, 9, 9]),
    "lane-side-1": ("helper", [9, 9, 9], [2, 2, 2]),
}


def coord(tmp_path, spec, *extra):
    build_kinds(tmp_path / "it", tmp_path / "k", spec)
    return run(tmp_path / "it", "--cases-root", str(tmp_path / "k"), "--rule", "coordinate", *extra)


def test_coordinate_met_with_lines_saved(tmp_path):
    code, out = coord(tmp_path, COORD_GOOD, "--lanes-lines-saved", "98")
    assert code == 0
    assert "coordinator mean at least 0.80: met" in out
    assert "coordinator lead at least -0.05: met" in out
    assert "helper case with-skill mean at least 0.80: met" in out
    assert "lanes lines saved at least 80: met (98 given)" in out
    assert "rule coordinate: met" in out


def test_coordinate_lines_saved_below_80_or_absent(tmp_path):
    _, out = coord(tmp_path, COORD_GOOD, "--lanes-lines-saved", "79")
    assert "lanes lines saved at least 80: not met (79 given)" in out
    assert "rule coordinate: not met" in out
    _, out = coord(tmp_path, COORD_GOOD)
    assert "lanes lines saved at least 80: not shown (--lanes-lines-saved not given)" in out
    assert "rule coordinate: not shown" in out


def test_coordinate_not_met_when_coordinator_is_more_than_0_05_below_the_live_text(tmp_path):
    spec = {
        **COORD_GOOD,
        "coord-1": ("coordinator", [8, 8, 8], [10, 10, 10]),
        "coord-2": ("coordinator", [8, 8, 8], [10, 10, 10]),
    }
    _, out = coord(tmp_path, spec, "--lanes-lines-saved", "98")
    assert "coordinator lead at least -0.05: not met" in out
    assert "rule coordinate: not met" in out


def test_coordinate_not_met_when_the_helper_case_is_low(tmp_path):
    spec = {**COORD_GOOD, "lane-side-1": ("helper", [5, 5, 5], [5, 5, 5])}
    _, out = coord(tmp_path, spec, "--lanes-lines-saved", "98")
    assert "helper case with-skill mean at least 0.80: not met" in out


def test_coordinate_needs_a_helper_case(tmp_path):
    spec = {k: v for k, v in COORD_GOOD.items() if v[0] == "coordinator"}
    code, out = coord(tmp_path, spec)
    assert code == 2
    assert "needs at least one `helper` case" in out


# --- fail closed on bad input (kept from the first version) ---------------------------------------------------------


def test_single_run_layout_needs_runs_1_and_says_only_one_run(tmp_path):
    grade(tmp_path / "c1" / "with_skill", 8)
    grade(tmp_path / "c1" / "without_skill", 4)
    code, out = run(tmp_path)
    assert code == 2
    assert "expected exactly run-1..run-3 (use --runs 1" in out
    code, out = run(tmp_path, "--runs", "1")
    assert code == 0
    assert "only 1 run exists" in out
    assert "only 1 run: error cannot be measured" in out


def test_five_runs_are_read_with_runs_5(tmp_path):
    build(tmp_path, [9] * 5, [3] * 5)
    assert run(tmp_path, "--runs", "5")[0] == 0
    assert run(tmp_path)[0] == 2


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
        grade(tmp_path / "c1" / "with_skill" / f"run-{n}", 8)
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
    grade(tmp_path / "c1" / "with_skill" / "run-1", 9, summary=False)
    code, out = run(tmp_path)
    assert code == 2
    assert "no summary" in out
    grade(tmp_path / "c1" / "with_skill" / "run-1", 9)
    target = tmp_path / "c1" / "with_skill" / "run-1" / "grading.json"
    data = json.loads(target.read_text(encoding="utf-8"))
    del data["summary"]["pass_rate"]
    target.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(tmp_path)
    assert code == 2
    assert "pass_rate missing" in out


def test_missing_folder_is_exit_2(tmp_path):
    assert run(tmp_path / "nope")[0] == 2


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


# --- t4: what the runs recorded about loading, containment, denials and absence passes ---------------------------


def recorded(tmp_path, skill_info, base_info, **kw):
    root = tmp_path / "it"
    for n in (1, 2, 3):
        grade(root / "c1" / "with_skill" / f"run-{n}", 9, run_info=skill_info(n), **kw)
        grade(root / "c1" / "without_skill" / f"run-{n}", 3, run_info=base_info(n), **kw)
    kind_file(tmp_path / "k", "c1", "away")
    return root


def test_t4_unloaded_uncontained_denials_and_absence_passes_are_printed(tmp_path):
    root = recorded(
        tmp_path,
        lambda n: {
            "outcome": "finished",
            "attempts": 1,
            "skill_loaded": n != 2,
            "permission_denials": [{}] * n,
            "containment": {"on": True},
        },
        lambda n: {"outcome": "finished", "attempts": 1, "skill_loaded": None, "containment": {"on": n != 3}},
        misses=1,
        more={"quote_misses_first": 2, "absent_passes": 1},
    )
    code, out = run(root)
    assert code == 0  # no --bar and no --rule: printed, not gated
    assert "with_skill: skill not loaded in 1 run(s): c1/with_skill/run-2" in out
    assert "without_skill: containment off in 1 run(s): c1/without_skill/run-3" in out
    assert "with_skill: timeouts 0 of 3 runs; turn-limit hits 0 of 3 runs; redos 0; quote misses 3" in out
    assert "; quote misses first 6; " in out
    assert "permission denials 6; absent passes 3" in out


def test_t4_the_gates_exit_2_unless_the_allowance_is_given_and_recorded(tmp_path):
    root = recorded(
        tmp_path,
        lambda n: {"outcome": "finished", "attempts": 1, "skill_loaded": n != 2, "containment": {"on": True}},
        lambda n: {"outcome": "finished", "attempts": 1, "containment": {"on": n != 3}},
    )
    gate = ["--cases-root", str(tmp_path / "k"), "--bar", "0.80", "--lead", "0.20"]
    code, out = run(root, *gate)
    assert code == 2
    assert "FAULT 1 with-skill run(s) did not load the skill: c1/with_skill/run-2" in out
    assert "FAULT 1 run(s) had containment off: c1/without_skill/run-3" in out
    code, out = run(root, *gate, "--allow-unloaded")
    assert code == 2  # containment still off
    code, out = run(root, *gate, "--allow-unloaded", "--allow-uncontained")
    assert code == 0
    assert "allowed (--allow-unloaded given): 1 with-skill run(s) did not load the skill" in out
    assert "allowed (--allow-uncontained given): 1 run(s) had containment off" in out


def test_t4_runs_that_recorded_nothing_are_not_gated(tmp_path):
    root = recorded(tmp_path, lambda n: {"outcome": "finished"}, lambda n: {"outcome": "finished"})
    code, out = run(root, "--cases-root", str(tmp_path / "k"), "--bar", "0.80", "--lead", "0.20")
    assert code == 0
    assert "permission denials not recorded; absent passes not recorded" in out


# --- t6: runs where the skill did not load are never folded into a lead ----------------------------------------------


def build_loaded(root, loaded_flags, skill_runs, base_runs, case="c1"):
    for n, (p, flag) in enumerate(zip(skill_runs, loaded_flags, strict=True), 1):
        grade(root / case / "with_skill" / f"run-{n}", p, run_info={"skill_loaded": flag, "outcome": "ok"})
    for n, p in enumerate(base_runs, 1):
        grade(root / case / "without_skill" / f"run-{n}", p, run_info={"outcome": "ok"})


def test_t6_no_gap_or_lead_when_a_with_skill_run_did_not_load_the_skill(tmp_path):
    build_loaded(tmp_path, [True, True, False], [9, 9, 2], [3, 4, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert not lines_with(out, "gap +"), out
    assert not lines_with(out, "gap -"), out
    assert not lines_with(out, "  lead "), out
    assert lines_with(out, "with_skill loaded:", "runs 2", "mean 0.9000")
    assert lines_with(out, "with_skill not loaded:", "runs 1", "mean 0.2000")
    assert "cases with gap shown: 0 of 1" in out


def test_t6_gap_is_still_printed_when_every_with_skill_run_loaded(tmp_path):
    build_loaded(tmp_path, [True, True, True], [9, 9, 10], [3, 4, 5])
    code, out = run(tmp_path)
    assert code == 0
    assert "gap +0.5333 error of the gap 0.0667 shown" in out
    assert lines_with(out, "  lead +")
    assert not lines_with(out, "not loaded:")


def test_t6_old_and_new_listed_keys_are_both_read(tmp_path):
    for n, key in enumerate(("skill_listed_in_session", "skill_in_program_list", "skill_in_program_list"), 1):
        grade(
            tmp_path / "c1" / "with_skill" / f"run-{n}",
            9,
            run_info={"skill_loaded": False, key: True, "outcome": "ok"},
        )
        grade(tmp_path / "c1" / "without_skill" / f"run-{n}", 4, run_info={"outcome": "ok"})
    code, out = run(tmp_path)
    assert code == 0
    assert lines_with(out, "with_skill not loaded:", "in the program list in 3 of 3")


# --- GC-SKILLS2 t9: a by-name run with no proof of use is not proven, so no lead -----------------------------------------


def test_t9_unproven_use_gives_no_lead_and_is_printed(tmp_path):
    unproven = {"skill_loaded": None, "skill_started_by_name": True, "skill_use_unproven": True}
    for n, extra in enumerate(({"skill_loaded": True}, {"skill_loaded": True}, unproven), 1):
        grade(tmp_path / "c1" / "with_skill" / f"run-{n}", 9, run_info={**extra, "outcome": "ok"})
        grade(tmp_path / "c1" / "without_skill" / f"run-{n}", 4, run_info={"outcome": "ok"})
    code, out = run(tmp_path)
    assert code == 0
    assert not lines_with(out, "  lead "), out
    assert "no lead computed: 1 with-skill run(s) use not proven" in out
    assert lines_with(out, "with_skill use not proven:", "runs 1")
