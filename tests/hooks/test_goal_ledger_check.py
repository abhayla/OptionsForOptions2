"""goal_ledger_check: planted faults each give exit 1 and a FAULT line; a valid synthetic ledger completes."""
# ruff: noqa: S603, PLR2004  (tests run git and python by fixed argument lists; literal counts)
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "process" / "goal_ledger_check.py"
REAL_LEDGER = REPO / "docs" / "process" / "GC-SKILLS1-ledger.md"

NAMES = {
    "c": "diagnose-failed-github-checks", "l": "run-live-market-test-day", "d": "fix-bug-and-all-similar-cases",
    "u": "audit-unmerged-branches", "m": "merge-parallel-session-branches", "h": "write-session-handover",
    "q": "owner-decision", "p": "coordinate-parallel-sessions",
}
IDS = (
    [f"s0{i}" for i in range(1, 6)]
    + [f"{x}{i}" for x in "cldumhqp" for i in range(1, 10)]
    + ["s40", "s50", "s51", "s61", "s60"]
)
HEADER = "| Id | Task | Status | Built by | Proof (command -> result line) | Evidence file | Verified by |"
EV = "docs/process/skill-evals"
PROOFS = f"{EV}/GC-SKILLS1-proofs"
VERIFY_LINE = "Verifier: sonnet-helper 7 Dec 2026 10:00 IST; built nothing in this task\n"
BASELINE = {"q": "old_skill", "p": "old_skill"}
LANES_BASE_LINES = 200
GIT_ID = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]


def lanes_draft(n_lines):
    return "---\nname: lanes\n---\n" + "x\n" * (n_lines - 3)


def baseline_of(letter):
    return BASELINE.get(letter, "without_skill")


def cases_for(letter, met=True):
    """Default case data: {case: {config: [(passed, total), ...]}}."""
    base = baseline_of(letter)
    if letter == "q":
        old_away = (2, 5) if met else (5, 6)
        cases = {f"away-{i}": {"with_skill": [(5, 5)], base: [old_away]} for i in (1, 2, 3)}
        cases |= {f"routine-{i}": {"with_skill": [(5, 5)], base: [(4, 5)]} for i in (1, 2)}
        return cases
    if letter == "p":
        cases = {f"coord-{i}": {"with_skill": [(5, 5)], base: [(5, 5)]} for i in (1, 2, 3)}
        cases["lane-side-1"] = {"with_skill": [(5, 5)], base: [(5, 5)]}
        return cases
    without = (2, 5) if met else (9, 10)
    return {f"case-{i}": {"with_skill": [(5, 5)], "without_skill": [without]} for i in (1, 2, 3)}


class Fx:
    """A throw-away git repository holding a small valid ledger and every file it points at."""

    def __init__(self, root):
        self.root = root
        self.ledger = root / "docs" / "process" / "GC-SKILLS1-ledger.md"
        self.rows = {}
        self.sha = ""
        self.git("init", "-q")
        self.put(root / ".claude" / "skills" / "lanes" / "SKILL.md", "x\n" * LANES_BASE_LINES)
        self.commit()
        self.sha = self.git("rev-parse", "HEAD").strip()
        self.put(root / "docs/process/skill-drafts/lanes/SKILL.md", lanes_draft(LANES_BASE_LINES - 100))
        for i in IDS:
            self.rows[i] = self.done_row(i)
        for letter in "cldumhqp":
            self.set_iter(letter, 1, cases_for(letter, met=False))
            self.set_iter(letter, 2, cases_for(letter))
        self.finish()

    def git(self, *args):
        cmd = ["git", *GIT_ID, "-C", str(self.root), *args]
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x", "--allow-empty")

    @staticmethod
    def put(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def done_row(self, i):
        proof = f"`cmd {i}` -> result {i} ok"
        self.put(self.root / PROOFS / f"{i}.txt", f"raw\nresult {i} ok\nmore\n")
        self.put(self.root / PROOFS / f"{i}-verify.md", VERIFY_LINE + "body\n")
        ev = f"{EV}/ev/{i}.md"
        self.put(self.root / ev, "evidence\n")
        return {"task": f"task {i}", "status": "DONE", "built": "builder-a", "proof": proof,
                "evidence": f"`{ev}`", "verified": "verifier-b"}

    def set_iter(self, letter, n, cases, bench_override=None):
        base = baseline_of(letter)
        d = self.root / EV / NAMES[letter] / f"iteration-{n}"
        pooled = {"with_skill": [], base: []}
        for case, cfgs in cases.items():
            for cfg, runs in cfgs.items():
                for k, (p, t) in enumerate(runs, start=1):
                    gdir = d / case / cfg / (f"run-{k}" if len(runs) > 1 else "")
                    exps = [{"text": "s", "passed": j < p, "evidence": "e"} for j in range(t)]
                    self.put(gdir / "grading.json", json.dumps({"expectations": exps}))
                    pooled[cfg].append(p / t)
        bench = {cfg: {"pass_rate": {"mean": round(sum(v) / len(v), 4)}} for cfg, v in pooled.items() if v}
        self.put(d / "benchmark.json", json.dumps({"run_summary": bench_override or bench}))

    def save(self):
        lines = ["# ledger", "", f"Base commit of origin/main at s01: {self.sha}", "", HEADER,
                 "|---|---|---|---|---|---|---|"]
        for i, r in self.rows.items():
            lines.append(f"| {i} | {r['task']} | {r['status']} | {r['built']} | {r['proof']} | {r['evidence']} "
                         f"| {r['verified']} |")
        self.put(self.ledger, "\n".join(lines) + "\n")

    def finish(self):
        self.save()
        self.commit()

    def run(self, ledger=None):
        cmd = [sys.executable, str(SCRIPT), str(ledger or self.ledger), "--root", str(self.root)]
        p = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return p.returncode, p.stdout + p.stderr


@pytest.fixture
def fx(tmp_path):
    return Fx(tmp_path)


def fault(fx, text, *ids):
    """Run, assert exit 1 with a FAULT line holding every text fragment; return the output."""
    code, out = fx.run()
    assert code == 1, out
    assert "LEDGER OPEN" in out
    lines = [ln for ln in out.splitlines() if ln.startswith("FAULT")]
    assert any(text in ln and all(i in ln for i in ids) for ln in lines), out
    return out


def test_valid_synthetic_ledger_complete(fx):
    code, out = fx.run()
    assert code == 0, out
    last = out.strip().splitlines()[-1]
    sha = hashlib.sha256(SCRIPT.read_bytes()).hexdigest()
    assert last == (f"LEDGER COMPLETE: DONE=82 DECLINED=0 N/A=0 PARKED=0 BLOCKED-OWNER=0 TODO=0 IN PROGRESS=0 "
                    f"checker={sha}")
    assert f"checker sha256={sha}" in out


def test_todo_keeps_ledger_open_without_fault(fx):
    fx.rows["s05"]["status"] = "TODO"
    fx.finish()
    code, out = fx.run()
    assert code == 1
    assert "LEDGER OPEN: DONE=81 DECLINED=0 N/A=0 PARKED=0 BLOCKED-OWNER=0 TODO=1 IN PROGRESS=0" in out
    assert "FAULT" not in out


def test_missing_id(fx):
    del fx.rows["c3"]
    fx.finish()
    fault(fx, "missing id", "c3")


def test_extra_id(fx):
    fx.rows["x9"] = fx.done_row("x9")
    fx.finish()
    fault(fx, "unknown id", "x9")


def test_repeated_id(fx):
    fx.save()
    text = fx.ledger.read_text(encoding="utf-8")
    dup = next(ln for ln in text.splitlines() if ln.startswith("| c3 |"))
    fx.ledger.write_text(text + dup + "\n", encoding="utf-8")
    fault(fx, "repeated id", "c3")


@pytest.mark.parametrize("i,status", [("c2", "N/A"), ("c3", "PARKED #12"), ("s50", "BLOCKED-OWNER"),
                                      ("c1", "DECLINED"), ("c9", "N/A"), ("l1", "DECLINED")])
def test_status_word_not_allowed(fx, i, status):
    fx.rows[i]["status"] = status
    fx.rows[i]["proof"] = "a reason with five words here"
    fx.finish()
    fault(fx, "not allowed", i)


def test_parked_needs_issue_number(fx):
    fx.rows["l3"]["status"] = "PARKED"
    fx.finish()
    fault(fx, "PARKED", "l3")


def test_parked_with_issue_is_fine(fx):
    fx.rows["s50"]["status"] = "PARKED #77"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out  # parked rows are closed rows: only TODO and IN PROGRESS keep the ledger open
    assert "PARKED=1" in out


def test_unknown_status_word(fx):
    fx.rows["l3"]["status"] = "FINISHED"
    fx.finish()
    fault(fx, "unknown status", "l3")


def test_builder_equals_verifier(fx):
    fx.rows["d3"]["verified"] = " Builder-A "
    fx.finish()
    fault(fx, "same", "d3")


def test_empty_builder(fx):
    fx.rows["d3"]["built"] = ""
    fx.finish()
    fault(fx, "built by", "d3")


def test_empty_evidence_file(fx):
    (fx.root / EV / "ev" / "s02.md").write_text("", encoding="utf-8")
    fx.finish()
    fault(fx, "empty", "s02")


def test_untracked_evidence_file(fx):
    ev = f"{EV}/ev/new.md"
    fx.put(fx.root / ev, "x\n")
    fx.rows["s02"]["evidence"] = ev
    fx.save()
    fault(fx, "not tracked", "s02")


def test_evidence_outside_skill_evals(fx):
    fx.put(fx.root / "docs" / "other.md", "x\n")
    fx.rows["s02"]["evidence"] = "docs/other.md"
    fx.finish()
    fault(fx, "under docs/process/skill-evals/", "s02")


def test_proof_result_not_in_txt(fx):
    fx.rows["s03"]["proof"] = "`cmd` -> a line that is not there"
    fx.finish()
    fault(fx, "not found in", "s03")


def test_proof_without_arrow(fx):
    fx.rows["s03"]["proof"] = "just words"
    fx.finish()
    fault(fx, "proof", "s03")


def test_verify_file_without_verifier_first_line(fx):
    fx.put(fx.root / PROOFS / "s04-verify.md", "Looks fine to me\nVerifier: x; built nothing in this task\n")
    fx.finish()
    fault(fx, "first line", "s04")


def test_verify_file_missing(fx):
    (fx.root / PROOFS / "s04-verify.md").unlink()
    fx.finish()
    fault(fx, "s04-verify.md", "s04")


def test_declined_step6_meeting_bar(fx):
    fx.rows["c6"]["status"] = "DECLINED"
    fx.finish()
    fault(fx, "disagrees with the bar", "c6")


def test_done_step6_missing_bar(fx):
    fx.set_iter("d", 2, cases_for("d", met=False))
    fx.finish()
    fault(fx, "disagrees with the bar", "d6")


def test_declined_step6_missing_bar_is_complete(fx):
    fx.set_iter("d", 2, cases_for("d", met=False))
    fx.rows["d6"]["status"] = "DECLINED"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out
    assert "DONE=81 DECLINED=1" in out


def test_exactly_080_meets_bar(fx):
    cases = {f"case-{i}": {"with_skill": [(4, 5)], "without_skill": [(0, 5)]} for i in (1, 2, 3)}
    fx.set_iter("d", 2, cases)
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_final_iteration_is_highest_number(fx):
    fx.set_iter("c", 10, cases_for("c", met=False))  # iteration-10 is final, not iteration-2
    fx.finish()
    fault(fx, "disagrees with the bar", "c6")


def test_benchmark_differs_from_grading(fx):
    bad = {"with_skill": {"pass_rate": {"mean": 0.5}}, "without_skill": {"pass_rate": {"mean": 0.4}}}
    fx.set_iter("h", 2, cases_for("h"), bench_override=bad)
    fx.finish()
    fault(fx, "benchmark.json", "h6")


def test_benchmark_missing(fx):
    (fx.root / EV / NAMES["h"] / "iteration-2" / "benchmark.json").unlink()
    fx.finish()
    fault(fx, "benchmark.json", "h6")


def test_benchmark_within_tolerance(fx):
    ok = {"with_skill": {"pass_rate": {"mean": 0.995}}, "without_skill": {"pass_rate": {"mean": 0.405}}}
    fx.set_iter("h", 2, cases_for("h"), bench_override=ok)
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_case_without_grading_for_a_configuration(fx):
    (fx.root / EV / NAMES["u"] / "iteration-2" / "case-2" / "without_skill" / "grading.json").unlink()
    fx.finish()
    fault(fx, "grading.json", "u6")


def test_empty_expectations(fx):
    g = fx.root / EV / NAMES["u"] / "iteration-2" / "case-2" / "with_skill" / "grading.json"
    g.write_text(json.dumps({"expectations": []}), encoding="utf-8")
    fx.finish()
    fault(fx, "expectations", "u6")


def test_bad_json_in_grading(fx):
    g = fx.root / EV / NAMES["u"] / "iteration-2" / "case-2" / "with_skill" / "grading.json"
    g.write_text("{not json", encoding="utf-8")
    fx.finish()
    fault(fx, "grading.json", "u6")


def test_runs_are_averaged_like_aggregate_benchmark(fx):
    cases = {f"case-{i}": {"with_skill": [(5, 5), (3, 5)], "without_skill": [(1, 5), (1, 5)]} for i in (1, 2, 3)}
    fx.set_iter("m", 2, cases)  # with mean 0.8, without 0.2: meets the bar exactly
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_na_short_reason(fx):
    fx.rows["s40"]["status"] = "N/A"
    fx.rows["s40"]["proof"] = "D2 said none"
    fx.finish()
    fault(fx, "5 or more words", "s40")


def test_na_s40_with_reason(fx):
    fx.rows["s40"]["status"] = "N/A"
    fx.rows["s40"]["proof"] = "owner answered D2 none so no cuts"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out
    assert "N/A=1" in out


def test_na_step7_without_grounds(fx):
    fx.rows["c7"]["status"] = "N/A"
    fx.rows["c7"]["proof"] = "we did not feel like running it"
    fx.finish()
    fault(fx, "step 7", "c7")


def test_na_step7_manual_only_flag(fx):
    fx.put(fx.root / "docs/process/skill-drafts" / NAMES["l"] / "SKILL.md",
           "---\nname: x\ndisable-model-invocation: true\n---\nbody\n")
    fx.rows["l7"]["status"] = "N/A"
    fx.rows["l7"]["proof"] = "manual start only so no trigger test"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_na_step7_when_step6_declined(fx):
    fx.set_iter("d", 2, cases_for("d", met=False))
    fx.rows["d6"]["status"] = "DECLINED"
    fx.rows["d7"]["status"] = "N/A"
    fx.rows["d7"]["proof"] = "step 6 declined so no trigger test"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


CASES_FOUND = "docs/process/skill-evals/{}/cases-found.md"


def declined_step1(fx, letter="u", with_cases_found=True):
    name = NAMES[letter]
    row = fx.rows[f"{letter}1"]
    row["status"] = "DECLINED"
    if with_cases_found:
        fx.put(fx.root / EV / name / "cases-found.md", "two cases found, sources listed here\n" * 10)
        row["evidence"] += " " + CASES_FOUND.format(name)
    for n in range(2, 9):
        fx.rows[f"{letter}{n}"]["status"] = "N/A"
        fx.rows[f"{letter}{n}"]["proof"] = "declined at step 1 so nothing to do"


def test_declined_step1_with_cases_found(fx):
    declined_step1(fx)
    fx.finish()
    code, out = fx.run()
    assert code == 0, out
    assert "DECLINED=1 N/A=7" in out


def test_declined_step1_without_cases_found(fx):
    declined_step1(fx, with_cases_found=False)
    fx.finish()
    fault(fx, "cases-found.md", "u1")


def test_na_step2_to_8_needs_declined_phrase(fx):
    declined_step1(fx)
    fx.rows["u3"]["proof"] = "nothing here to run at all"
    fx.finish()
    fault(fx, "declined at step 1", "u3")


def test_na_step9_never(fx):
    declined_step1(fx)
    fx.rows["u9"]["status"] = "N/A"
    fx.rows["u9"]["proof"] = "declined at step 1 so nothing to do"
    fx.finish()
    fault(fx, "not allowed", "u9")


def test_blocked_owner_needs_reason(fx):
    fx.rows["s60"]["status"] = "BLOCKED-OWNER"
    fx.rows["s60"]["proof"] = "PR 5"
    fx.finish()
    fault(fx, "5 or more words", "s60")


def test_blocked_owner_with_reason(fx):
    fx.rows["s60"]["status"] = "BLOCKED-OWNER"
    fx.rows["s60"]["proof"] = "merge refused in cloud, PR 5, check lint"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out
    assert "BLOCKED-OWNER=1" in out


def test_malformed_row_is_an_error(fx):
    fx.save()
    text = fx.ledger.read_text(encoding="utf-8")
    fx.ledger.write_text(text.replace("| s05 | task s05 | DONE |", "| s05 | task s05 |", 1), encoding="utf-8")
    code, out = fx.run()
    assert code == 1
    assert re.search(r"FAULT line \d+: malformed row", out), out


def test_unreadable_ledger_is_a_fault_not_a_traceback(fx):
    code, out = fx.run(ledger=fx.root / "nope.md")
    assert code == 1
    assert "FAULT" in out
    assert "Traceback" not in out


def test_missing_table_header(fx):
    fx.ledger.write_text("# nothing here\n", encoding="utf-8")
    fault(fx, "header")


# -- q bar
def test_q_bar_met_default(fx):
    code, out = fx.run()
    assert code == 0, out


def test_q_bar_missed_with_done(fx):
    fx.set_iter("q", 2, cases_for("q", met=False))
    fx.finish()
    fault(fx, "disagrees with the bar", "q6")


def test_q_bar_missed_with_declined(fx):
    fx.set_iter("q", 2, cases_for("q", met=False))
    fx.rows["q6"]["status"] = "DECLINED"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_q_needs_three_away_cases(fx):
    cases = cases_for("q")
    del cases["away-3"]
    shutil.rmtree(fx.root / EV / NAMES["q"] / "iteration-2")
    fx.set_iter("q", 2, cases)
    fx.finish()
    fault(fx, "away-", "q6")


def test_q_routine_cases_worse_misses_bar(fx):
    cases = cases_for("q")
    for k in ("routine-1", "routine-2"):
        cases[k] = {"with_skill": [(3, 5)], "old_skill": [(5, 5)]}
    fx.set_iter("q", 2, cases)
    fx.rows["q6"]["status"] = "DECLINED"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out  # bar missed (routine cases worse) and DECLINED: agrees


# -- p bar
def test_p_bar_missed_by_line_loss(fx):
    fx.put(fx.root / "docs/process/skill-drafts/lanes/SKILL.md", lanes_draft(LANES_BASE_LINES - 79))
    fx.finish()
    fault(fx, "disagrees with the bar", "p6")


def test_p_bar_line_loss_exactly_80_meets(fx):
    fx.put(fx.root / "docs/process/skill-drafts/lanes/SKILL.md", lanes_draft(LANES_BASE_LINES - 80))
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_p_bar_missed_with_declined_is_complete(fx):
    fx.put(fx.root / "docs/process/skill-drafts/lanes/SKILL.md", lanes_draft(LANES_BASE_LINES - 10))
    fx.rows["p6"]["status"] = "DECLINED"
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_p_lane_side_case_below_080_misses(fx):
    cases = cases_for("p")
    cases["lane-side-1"]["with_skill"] = [(3, 5)]
    fx.set_iter("p", 2, cases)
    fx.finish()
    fault(fx, "disagrees with the bar", "p6")


def test_p_coord_more_than_005_below_old_misses(fx):
    cases = cases_for("p")
    for k in ("coord-1", "coord-2", "coord-3"):
        cases[k]["old_skill"] = [(5, 5)]
        cases[k]["with_skill"] = [(4, 5)]  # mean 0.8, old 1.0
    fx.set_iter("p", 2, cases)
    fx.finish()
    fault(fx, "disagrees with the bar", "p6")


def test_p_needs_a_lane_side_case(fx):
    cases = cases_for("p")
    del cases["lane-side-1"]
    shutil.rmtree(fx.root / EV / NAMES["p"] / "iteration-2")
    fx.set_iter("p", 2, cases)
    fx.finish()
    fault(fx, "lane-side-", "p6")


def test_p_unreadable_base_sha_is_a_fault(fx):
    fx.save()
    text = fx.ledger.read_text(encoding="utf-8").replace(fx.sha, "0" * 40)
    fx.ledger.write_text(text, encoding="utf-8")
    fault(fx, "lanes", "p6")


# -- real repository
@pytest.mark.repo_scan
def test_real_ledger_prints_true_counts():
    text = REAL_LEDGER.read_text(encoding="utf-8")
    rows = [ln for ln in text.splitlines() if re.match(r"^\| (s\d\d|[cldumhqp]\d) \|", ln)]
    assert len(rows) == 82
    counts = {}
    for ln in rows:
        status = ln.split("|")[3].strip()
        key = "PARKED" if status.startswith("PARKED") else status
        counts[key] = counts.get(key, 0) + 1
    p = subprocess.run([sys.executable, str(SCRIPT), str(REAL_LEDGER)], capture_output=True, text=True, check=False)
    line = next(ln for ln in p.stdout.splitlines() if ln.startswith("LEDGER "))
    for key in ("DONE", "DECLINED", "N/A", "PARKED", "BLOCKED-OWNER", "TODO", "IN PROGRESS"):
        assert f"{key}={counts.get(key, 0)} " in line + " ", (key, line)
    if counts.get("TODO", 0) + counts.get("IN PROGRESS", 0):
        assert line.startswith("LEDGER OPEN")
        assert p.returncode == 1
    assert "Traceback" not in p.stderr


@pytest.mark.repo_scan
def test_checker_ids_constant_matches_contract():
    sys.path.insert(0, str(REPO / "scripts" / "process"))
    import goal_ledger_check as g  # noqa: PLC0415

    assert list(g.EXPECTED_IDS) == IDS
    assert len(g.EXPECTED_IDS) == 82


# -- round 2: weaknesses closed
def test_declined_step1_needs_the_done_checks(fx):
    declined_step1(fx)
    fx.rows["u1"]["verified"] = fx.rows["u1"]["built"]
    fx.finish()
    fault(fx, "same", "u1")


def test_declined_step1_proof_must_be_in_txt(fx):
    declined_step1(fx)
    fx.rows["u1"]["proof"] = "`cmd` -> a line that is nowhere"
    fx.finish()
    fault(fx, "not found in", "u1")


def test_declined_step1_verify_file_needs_verifier_line(fx):
    declined_step1(fx)
    fx.put(fx.root / PROOFS / "u1-verify.md", "no verifier line\n")
    fx.finish()
    fault(fx, "first line", "u1")


def test_declined_step1_cases_found_must_be_in_evidence_cell(fx):
    declined_step1(fx)
    fx.rows["u1"]["evidence"] = f"{EV}/ev/u1.md"
    fx.finish()
    fault(fx, "cases-found.md", "u1")


def test_declined_step1_cases_found_under_200_bytes(fx):
    declined_step1(fx)
    fx.put(fx.root / EV / NAMES["u"] / "cases-found.md", "short\n")
    fx.finish()
    fault(fx, "200 bytes", "u1")


def test_declined_step1_cases_found_untracked(fx):
    declined_step1(fx)
    fx.save()  # cases-found.md written but never committed
    fault(fx, "not tracked", "u1")


def test_proof_result_must_be_a_whole_line(fx):
    fx.put(fx.root / PROOFS / "s03.txt", "result s03 ok and a lot more on the same line\n")
    fx.finish()
    fault(fx, "not found in", "s03")


def test_proof_result_whole_line_after_strip_is_fine(fx):
    fx.put(fx.root / PROOFS / "s03.txt", "head\n   result s03 ok  \n")
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


def test_proof_result_under_8_characters(fx):
    fx.put(fx.root / PROOFS / "s03.txt", "ok\n")
    fx.rows["s03"]["proof"] = "`cmd` -> ok"
    fx.finish()
    fault(fx, "8 characters", "s03")


def test_step6_needs_three_cases(fx):
    cases = dict(list(cases_for("d").items())[:2])
    shutil.rmtree(fx.root / EV / NAMES["d"] / "iteration-1")
    shutil.rmtree(fx.root / EV / NAMES["d"] / "iteration-2")
    fx.set_iter("d", 1, cases)
    fx.set_iter("d", 2, cases)
    fx.finish()
    fault(fx, "at least 3 case folders", "d6")


def test_step6_declined_row_also_needs_three_cases(fx):
    cases = dict(list(cases_for("d", met=False).items())[:2])
    shutil.rmtree(fx.root / EV / NAMES["d"] / "iteration-2")
    fx.set_iter("d", 2, cases)
    fx.rows["d6"]["status"] = "DECLINED"
    fx.finish()
    fault(fx, "at least 3 case folders", "d6")


def test_step6_case_needs_three_expectations(fx):
    cases = cases_for("c")
    cases["case-1"] = {"with_skill": [(2, 2)], "without_skill": [(0, 2)]}
    fx.set_iter("c", 2, cases)
    fx.finish()
    fault(fx, "at least 3 expectations", "c6")


def test_step6_later_iteration_cannot_drop_a_case(fx):
    fx.set_iter("h", 1, {**cases_for("h"), "case-4": cases_for("h")["case-1"]})
    fx.finish()
    fault(fx, "case-4", "h6")


def test_step6_later_iteration_may_add_cases(fx):
    fx.set_iter("h", 2, {**cases_for("h"), "case-4": cases_for("h")["case-1"]})
    fx.finish()
    code, out = fx.run()
    assert code == 0, out


@pytest.mark.parametrize("name", ["s03.txt", "s03-verify.md"])
def test_proof_and_verify_files_must_be_tracked(fx, name):
    fx.git("rm", "-q", "--cached", f"{PROOFS}/{name}")
    fx.save()
    fault(fx, "not tracked", "s03", name)


def test_lanes_draft_must_be_tracked(fx):
    fx.git("rm", "-q", "--cached", "docs/process/skill-drafts/lanes/SKILL.md")
    fault(fx, "not tracked", "p6", "lanes")


def test_lanes_draft_needs_front_matter_name(fx):
    fx.put(fx.root / "docs/process/skill-drafts/lanes/SKILL.md", "x\n" * 100)
    fx.finish()
    fault(fx, "front matter", "p6", "lanes")


def test_lanes_draft_wrong_name(fx):
    fx.put(fx.root / "docs/process/skill-drafts/lanes/SKILL.md", "---\nname: other\n---\n" + "x\n" * 200)
    fx.finish()
    fault(fx, "front matter", "p6", "lanes")


def test_lanes_draft_under_100_lines(fx):
    fx.put(fx.root / "docs/process/skill-drafts/lanes/SKILL.md", lanes_draft(99))
    fx.finish()
    fault(fx, "at least 100 lines", "p6", "lanes")


def test_header_sha_must_be_full_40_hex(fx):
    fx.save()
    text = fx.ledger.read_text(encoding="utf-8").replace(fx.sha, fx.sha[:12])
    fx.ledger.write_text(text, encoding="utf-8")
    fault(fx, "40", "p6")


def test_header_sha_must_be_a_commit(fx):
    fx.save()
    blob = fx.git("hash-object", "-w", str(fx.ledger)).strip()  # a real object, but a blob
    text = fx.ledger.read_text(encoding="utf-8").replace(fx.sha, blob)
    fx.ledger.write_text(text, encoding="utf-8")
    fault(fx, "commit", "p6")
