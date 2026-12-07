"""skill_eval_spread: reads one iteration folder of graded skill runs; prints mean, lowest, highest, gap, spread.

Usage: python scripts/process/skill_eval_spread.py <iteration folder> [--runs N]

Layout read (same as skill-creator's aggregate_benchmark.py):
  <iteration>/<case>/<configuration>/run-1/grading.json ... run-N/grading.json
  (a configuration folder holding grading.json directly counts as run 1)
The skill's configuration is with_skill (or new_skill); the baseline is without_skill (or old_skill).
Per configuration prints mean, lowest and highest run pass rate; then `gap <x> spread <y> shown|not shown`.
Gap = mean with skill minus mean of baseline. Spread = the larger of the two configurations' (highest - lowest).
A gap is shown only when it is larger than the spread. With only 1 run a spread cannot be measured: `not shown`.
Exit 0 when read; exit 2 (fail closed, naming the file or folder) when a run folder, a grading.json, a configuration
or a case is missing or unreadable, or a run has no statements. Standard library only.
"""
import json
import pathlib
import sys

SKILL_CONFIGS = ("with_skill", "new_skill")
BASE_CONFIGS = ("without_skill", "old_skill")
NOT_CONFIGS = {"inputs", "outputs", "node_modules", ".git", "__pycache__", "skill"}


class Fault(Exception):
    """A missing or unreadable input: the run ends with exit 2 and the message."""


def read_grading(path):
    """Return (passed, total) of one grading.json, counted from its statements; fault when absent or empty."""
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
            configs[config_dir.name] = {n: read_grading(f / "grading.json") for n, f in run_folders(config_dir).items()}
        if configs:
            cases[case_dir.name] = configs
    if not cases:
        raise Fault(f"FAULT no case with a configuration folder under {root}")
    for case, configs in cases.items():
        names = set(configs)
        if not names & set(SKILL_CONFIGS) or not names & set(BASE_CONFIGS):
            raise Fault(f"FAULT case {case} needs a skill and a baseline folder (has {sorted(names)}): {root / case}")
        for config, runs in configs.items():
            if want_runs and (len(runs) < want_runs or set(runs) != set(range(1, len(runs) + 1))):
                raise Fault(f"FAULT {case}/{config} has runs {sorted(runs)}, expected run-1..run-{want_runs}")
    return cases


def stats(rates):
    """Return (mean, lowest, highest) of a list of pass rates."""
    return sum(rates) / len(rates), min(rates), max(rates)  # float-ok: pass rates, no money


def verdict(skill_rates, base_rates):
    """Return the `gap <x> spread <y> shown|not shown` line."""
    gap = stats(skill_rates)[0] - stats(base_rates)[0]
    spread = max(max(r) - min(r) for r in (skill_rates, base_rates))
    only_one = len(skill_rates) < 2 or len(base_rates) < 2  # noqa: PLR2004
    shown = (not only_one) and abs(gap) > spread
    note = " (only 1 run: spread cannot be measured)" if only_one else ""
    return f"gap {gap:+.4f} spread {spread:.4f} {'shown' if shown else 'not shown'}{note}"


def block(title, per_config):
    """Print one case or the overall block; per_config is {config: [run pass rates]}."""
    print(title)
    for config, rates in per_config.items():
        mean, low, high = stats(rates)
        extra = "  only 1 run exists" if len(rates) == 1 else ""
        print(f"  {config}: runs {len(rates)} mean {mean:.4f} lowest {low:.4f} highest {high:.4f}{extra}")
    skill = next((c for c in SKILL_CONFIGS if c in per_config), None)
    base = next((c for c in BASE_CONFIGS if c in per_config), None)
    print("  " + verdict(per_config[skill], per_config[base]))


def rates_of(runs):
    """Pass rate of each run, in run-number order."""
    return [p / t for p, t in (runs[n] for n in sorted(runs))]


def main(argv):
    args = argv[1:]
    want_runs = 0
    if "--runs" in args:
        i = args.index("--runs")
        try:
            want_runs = int(args[i + 1])
        except (IndexError, ValueError):
            print("FAULT --runs needs a whole number")
            return 2
        del args[i:i + 2]
    if len(args) != 1:
        print("usage: skill_eval_spread.py <iteration folder> [--runs N]")
        return 2
    try:
        cases = load(pathlib.Path(args[0]), want_runs)
    except Fault as exc:
        print(exc)
        return 2
    overall = {}
    for case, configs in cases.items():
        block(f"case {case}", {c: rates_of(runs) for c, runs in configs.items()})
        for config, runs in configs.items():
            for n, (p, t) in runs.items():
                cell = overall.setdefault(config, {}).setdefault(n, [0, 0])
                cell[0] += p
                cell[1] += t
    block("overall (statements pooled over all cases, per run number)",
          {c: rates_of(runs) for c, runs in overall.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
