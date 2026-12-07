"""skill_eval_spread: reads one iteration folder of graded skill runs; prints mean, lowest, highest, gap, spread.

Usage: python scripts/process/skill_eval_spread.py <iteration folder> [--runs N] [--bar B --lead L]

Layout read (same as skill-creator's aggregate_benchmark.py):
  <iteration>/<case>/<configuration>/run-1/grading.json ... run-N/grading.json
  (a configuration folder holding grading.json directly counts as run 1, and needs `--runs 1` to be read)
The skill's configuration is with_skill (or new_skill); the baseline is without_skill (or old_skill).
`--runs` defaults to 3: a configuration with fewer or more runs, or a gap in the run numbers, is exit 2.
Per configuration prints mean, lowest and highest run pass rate; then `gap <x> spread <y> shown|not shown`.
Gap = mean with skill minus mean of baseline. Spread = the larger of the two configurations' (highest - lowest).
A gap is shown only when it is larger than the spread. When all runs are identical the spread is 0 and a gap is shown
only if it is at least 0.05. With only 1 run a spread cannot be measured: `not shown`.
Counts are whole numbers and comparisons are exact (fractions), so a gap equal to the spread is `not shown`.
`--bar 0.80 --lead 0.20` adds a verdict on the overall pooled mean: `bar met`, `bar not met` or `not shown`.
Exit 0 when read; exit 2 (fail closed, naming the file or folder) when a run folder, a grading.json, a configuration or
a case is missing or unreadable, a run has no statements, or its `summary` is missing or disagrees with its statements.
Standard library only.
"""

import contextlib
import json
import os
import pathlib
import sys
from fractions import Fraction

SKILL_CONFIGS = ("with_skill", "new_skill")
BASE_CONFIGS = ("without_skill", "old_skill")
NOT_CONFIGS = {"inputs", "outputs", "node_modules", ".git", "__pycache__", "skill"}
DEFAULT_RUNS = 3
FLOOR = Fraction(1, 20)  # decided rule: with identical runs a gap must be at least 0.05 to be shown
ROUNDING = Fraction(1, 100)  # summary.pass_rate may be rounded to 2 decimals by a grader


class Fault(Exception):
    """A missing or unreadable input: the run ends with exit 2 and the message."""


def check_summary(path, summary, passed, total):
    """Fault unless the summary block exists and agrees with the counted statements."""
    if not isinstance(summary, dict):
        raise Fault(f"FAULT no summary in {path} (the aggregation script would show 0%)")
    rate = summary.get("pass_rate")
    if isinstance(rate, bool) or not isinstance(rate, (int, float)):
        raise Fault(f"FAULT summary.pass_rate missing or not a number in {path}")
    counts = (summary.get("passed"), summary.get("failed"), summary.get("total"))
    if counts != (passed, total - passed, total) or abs(Fraction(str(rate)) - Fraction(passed, total)) > ROUNDING:
        raise Fault(
            f"FAULT summary disagrees with the statements in {path}: summary {summary}, counted {passed}/{total}"
        )


def read_grading(path):
    """Return (passed, total) of one grading.json, counted from its statements; fault when absent or inconsistent."""
    if not path.is_file():
        raise Fault(f"FAULT missing grading.json: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))  # float-ok: pass rates, no money
    except (OSError, ValueError) as exc:
        raise Fault(f"FAULT unreadable grading.json: {path} ({exc})") from exc
    statements = data.get("expectations") if isinstance(data, dict) else None
    if not isinstance(statements, list) or not statements:
        raise Fault(f"FAULT no statements in {path}")
    passed = 0
    for item in statements:
        if not isinstance(item, dict) or not isinstance(item.get("passed"), bool) or "text" not in item:
            raise Fault(f"FAULT bad statement (needs text and boolean passed) in {path}")
        passed += item["passed"]
    check_summary(path, data.get("summary"), passed, len(statements))
    return passed, len(statements)


def run_folders(config_dir):
    """Return {run number: folder} for one configuration folder."""
    runs = sorted(d for d in config_dir.glob("run-*") if d.is_dir())
    if not runs:
        return {1: config_dir}
    numbered = {}
    for d in runs:
        try:
            numbered[int(d.name.split("-", 1)[1])] = d
        except ValueError as exc:
            raise Fault(f"FAULT run folder name is not run-<number>: {d}") from exc
    return numbered


def load(root, want_runs):
    """Return {case: {config: {run number: (passed, total)}}}; fault on anything missing."""
    if not root.is_dir():
        raise Fault(f"FAULT not a folder: {root}")
    cases = {}
    for case_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        configs = {}
        for config_dir in sorted(p for p in case_dir.iterdir() if p.is_dir() and p.name not in NOT_CONFIGS):
            numbered = run_folders(config_dir)
            if set(numbered) != set(range(1, want_runs + 1)):
                raise Fault(
                    f"FAULT {case_dir.name}/{config_dir.name} has runs {sorted(numbered)}, "
                    f"expected exactly run-1..run-{want_runs} (use --runs 1 for an old single-run folder): {config_dir}"
                )
            configs[config_dir.name] = {n: read_grading(f / "grading.json") for n, f in numbered.items()}
        if configs:
            cases[case_dir.name] = configs
    if not cases:
        raise Fault(f"FAULT no case with a configuration folder under {root}")
    for case, configs in cases.items():
        names = set(configs)
        if not names & set(SKILL_CONFIGS) or not names & set(BASE_CONFIGS):
            raise Fault(f"FAULT case {case} needs a skill and a baseline folder (has {sorted(names)}): {root / case}")
    return cases


def show(value):
    """A fraction as a 4-decimal number for printing (display only)."""
    return f"{value.numerator / value.denominator:.4f}"  # float-ok: pass rates, no money


def stats(rates):
    """Return (mean, lowest, highest) of a list of pass rates."""
    return sum(rates) / len(rates), min(rates), max(rates)


def judge(skill_rates, base_rates):
    """Return (gap, spread, shown, note) for a skill against its baseline."""
    gap = stats(skill_rates)[0] - stats(base_rates)[0]
    spread = max(max(r) - min(r) for r in (skill_rates, base_rates))
    if len(skill_rates) < 2 or len(base_rates) < 2:  # noqa: PLR2004
        return gap, spread, False, " (only 1 run: spread cannot be measured)"
    if spread == 0:
        note = f" (spread 0 (three identical runs): shown only if the gap is at least {show(FLOOR)[:4]})"
        return gap, spread, abs(gap) >= FLOOR, note
    return gap, spread, abs(gap) > spread, ""


def pair(per_config):
    """Return (skill config name, baseline config name) found in a per-configuration dict."""
    return (next(c for c in SKILL_CONFIGS if c in per_config), next(c for c in BASE_CONFIGS if c in per_config))


def block(title, per_config):
    """Print one case or the overall block; return whether its gap is shown."""
    print(title)
    for config, rates in per_config.items():
        mean, low, high = stats(rates)
        extra = "  only 1 run exists" if len(rates) == 1 else ""
        print(f"  {config}: runs {len(rates)} mean {show(mean)} lowest {show(low)} highest {show(high)}{extra}")
    skill, base = pair(per_config)
    gap, spread, shown, note = judge(per_config[skill], per_config[base])
    sign = "+" if gap >= 0 else "-"
    print(f"  gap {sign}{show(abs(gap))} spread {show(spread)} {'shown' if shown else 'not shown'}{note}")
    return shown


def rates_of(runs):
    """Pass rate of each run, in run-number order."""
    return [Fraction(p, t) for p, t in (runs[n] for n in sorted(runs))]


def bar_verdict(per_config, bar, lead):
    """Return the bar line for the overall pooled numbers."""
    skill, base = pair(per_config)
    mean = stats(per_config[skill])[0]
    gap, spread, _, _ = judge(per_config[skill], per_config[base])
    if len(per_config[skill]) < 2 or len(per_config[base]) < 2:  # noqa: PLR2004
        return f"bar {show(bar)[:4]} lead {show(lead)[:4]}: not shown (only 1 run: spread cannot be measured)"
    if mean < bar or gap < lead:
        word = "bar not met"
    else:
        margin = max(spread, FLOOR if spread == 0 and len(per_config[skill]) > 1 else spread)
        word = "bar met" if mean - bar > margin and gap - lead > margin else "not shown"
    head = f"bar {show(bar)[:4]} lead {show(lead)[:4]}: {word}"
    return f"{head} (mean {show(mean)}, lead {show(gap)}, spread {show(spread)})"


def parse_args(args):
    """Return (folder, runs, bar, lead); bar and lead are None unless given."""
    opts = {"--runs": DEFAULT_RUNS, "--bar": None, "--lead": None}
    rest = list(args)
    for name in opts:
        if name in rest:
            i = rest.index(name)
            try:
                opts[name] = int(rest[i + 1]) if name == "--runs" else Fraction(rest[i + 1])
            except (IndexError, ValueError) as exc:
                raise Fault(f"FAULT {name} needs a number") from exc
            del rest[i : i + 2]
    if len(rest) != 1 or opts["--runs"] < 1 or (opts["--bar"] is None) != (opts["--lead"] is None):
        raise Fault(
            "usage: skill_eval_spread.py <iteration folder> [--runs N] [--bar B --lead L] (bar and lead together)"
        )
    return rest[0], opts["--runs"], opts["--bar"], opts["--lead"]


def report(args):
    """Print the report for the arguments; return the exit code."""
    folder, want_runs, bar, lead = parse_args(args)
    cases = load(pathlib.Path(folder), want_runs)
    overall = {}
    shown_cases = 0
    for case, configs in cases.items():
        shown_cases += block(f"case {case}", {c: rates_of(runs) for c, runs in configs.items()})
        for config, runs in configs.items():
            for n, (p, t) in runs.items():
                cell = overall.setdefault(config, {}).setdefault(n, [0, 0])
                cell[0] += p
                cell[1] += t
    pooled = {c: rates_of(runs) for c, runs in overall.items()}
    block("overall (all statements of all cases added together, per run number)", pooled)
    print(f"cases with gap shown: {shown_cases} of {len(cases)}")
    if bar is not None:
        print(bar_verdict(pooled, bar, lead))
    return 0


def main(argv):
    try:
        try:
            return report(argv[1:])
        except Fault as exc:
            print(exc)
            return 2
    except BrokenPipeError:
        with contextlib.suppress(OSError, ValueError, AttributeError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
