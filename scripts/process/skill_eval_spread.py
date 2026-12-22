"""skill_eval_spread: reads one iteration folder of graded skill runs; prints means, errors, verdicts, statement table.

Usage: python scripts/process/skill_eval_spread.py <iteration folder> [--runs N] [--cases-root DIR]
         [--bar B --lead L] [--rule owner-decision|coordinate] [--lanes-lines-saved N] [--allow-unhashed]

Layout read (same as skill-creator's aggregate_benchmark.py):
  <iteration>/<case>/<configuration>/run-1/grading.json ... run-N/grading.json   (and run.json beside it, if any)
  (a configuration folder holding grading.json directly counts as run 1, and needs `--runs 1` to be read)
The skill's configuration is with_skill; the baseline is without_skill (or old_skill).
`--runs` defaults to 3 for tuning; the final unseen score uses `--runs 5`.

The rule (review of 7 Dec 2026, S2 and S3). Mean = all passed statements over all statements (exact fractions, so the
order of run numbers does not matter). Error of a mean: per case take the variance of the run pass rates (sample
variance, divide by runs - 1); error^2 = sum over cases of
(statements in case / all statements)^2 * case variance / runs.
The error of a lead (difference of two means) is sqrt(error_skill^2 + error_base^2). "Two errors" is 2 * error.
Verdict for "x must be at least T": `met` when x - 2 errors >= T; `not met` when x + 2 errors < T; else `not shown`.
Comparisons are done exactly on squares (x - T >= 0 and (x - T)^2 >= 4 * error^2), so a value exactly on the boundary
is `met` (never rounded either way). The square root is only used for printing, with decimal at 28 digits.
A case gap is `shown` when |gap| minus 2 errors of the difference is above 0.
With fewer than 2 runs: `not shown (only 1 run)`.

Fail closed, exit 2 naming the problem: a run folder, grading.json, configuration or case missing or unreadable; a
summary that disagrees with the statements; case folders differing from the cases under `--cases-root` (required with
`--bar` or `--rule`); a case with no configuration folder; cases with different configuration names; statement lists
that differ between runs; recorded `hashes` (in grading.json / run.json) that differ between runs of one case and
configuration. Missing hashes are tolerated only with `--allow-unhashed`, which the output records.
Fields read when present, else printed "not recorded": run.json `outcome` (finished|turn_limit|timed_out), `attempts`
(number or list; a --force rerun is not a redo), `skill_loaded`, `containment.on`, `permission_denials`; grading.json
summary `quote_misses`, `quote_misses_first`, `absent_passes`. With `--bar` or `--rule` the exit is 2 when a with-skill
run did not load the skill (unless `--allow-unloaded`) or a run had containment off (unless `--allow-uncontained`); the
allowance is printed.
Rules (kinds come from `kind:` in each case.yaml under --cases-root):
  owner-decision: overall mean meets 0.80; lead at least 0.20 on `away` cases; per `everyday` case the mean difference
    (with skill minus baseline) is >= 0 for at least 2 cases (each difference and its two-error band printed).
  coordinate: on `coordinator` cases mean meets 0.80 and the lead is at least -0.05; on `helper` case(s) with-skill mean
    meets 0.80; `--lanes-lines-saved N` (counted by the person, see RUN-METHOD) is at least 80.
Standard library only.
"""

import contextlib
import hashlib
import json
import os
import pathlib
import re
import sys
from decimal import Decimal, getcontext
from fractions import Fraction

SKILL_CONFIGS = ("with_skill",)
BASE_CONFIGS = ("without_skill", "old_skill")
NOT_CONFIGS = {"inputs", "outputs", "node_modules", ".git", "__pycache__", "skill"}
DEFAULT_RUNS = 3
ROUNDING = Fraction(1, 100)  # summary.pass_rate may be rounded to 2 decimals by a grader
TWO = 2  # errors
MIN_RUNS = 2
RULES = ("owner-decision", "coordinate")
BAR_STANDARD = Fraction(4, 5)
LEAD_STANDARD = Fraction(1, 5)
COORD_TOLERANCE = Fraction(1, 20)
LANES_SAVED_MIN = 80


class Fault(Exception):
    """A missing or unreadable input: the run ends with exit 2 and the message."""


class Run:
    """One graded run: statements as (text, passed) plus what run.json and grading.json recorded."""

    def __init__(self, statements, hashes, outcome, attempts, extra=None):
        self.extra = extra or {}
        self.statements = statements
        self.hashes = hashes
        self.outcome = outcome
        self.attempts = attempts
        self.quote_misses = self.extra.get("quote_misses")

    @property
    def passed(self):
        return sum(p for _, p in self.statements)

    @property
    def total(self):
        return len(self.statements)

    @property
    def rate(self):
        return Fraction(self.passed, self.total)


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


def read_json(path, what):
    """Return the parsed JSON of a file, or fault naming it."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))  # float-ok: pass rates, no money
    except (OSError, ValueError) as exc:
        raise Fault(f"FAULT unreadable {what}: {path} ({exc})") from exc


def count_of(value):
    """Whole number from a number or a list (its length); None when absent or of another type."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return len(value) if isinstance(value, list) else None


def read_run(folder):  # noqa: C901
    """Return the Run of one run folder (grading.json required, run.json optional); fault when inconsistent."""
    path = folder / "grading.json"
    if not path.is_file():
        raise Fault(f"FAULT missing grading.json: {path}")
    data = read_json(path, "grading.json")
    statements = data.get("expectations") if isinstance(data, dict) else None
    if not isinstance(statements, list) or not statements:
        raise Fault(f"FAULT no statements in {path}")
    items = []
    for item in statements:
        if not isinstance(item, dict) or not isinstance(item.get("passed"), bool) or "text" not in item:
            raise Fault(f"FAULT bad statement (needs text and boolean passed) in {path}")
        items.append((str(item["text"]), item["passed"]))
    check_summary(path, data.get("summary"), sum(p for _, p in items), len(items))
    hashes = {}
    if isinstance(data.get("hashes"), dict):
        hashes.update({f"grading.{k}": v for k, v in data["hashes"].items()})
    outcome = attempts = None
    summary = data["summary"]
    extra = {
        "name": "/".join(folder.parts[-3:]),
        "quote_misses": count_of(summary.get("quote_misses")),
        "quote_misses_first": count_of(summary.get("quote_misses_first")),
        "absent_passes": count_of(summary.get("absent_passes")),
        "skill_loaded": None,
        "unproven": False,
        "commit": None,
        "listed": None,
        "contained": None,
        "denials": None,
    }
    run_path = folder / "run.json"
    if run_path.is_file():
        info = read_json(run_path, "run.json")
        if isinstance(info, dict):
            outcome = info.get("outcome")
            attempts = count_of(info.get("attempts"))
            extra["skill_loaded"] = info.get("skill_loaded")
            extra["commit"] = info.get("commit")
            extra["unproven"] = info.get("skill_use_unproven") is True and info.get("skill_loaded") is None
            # renamed in t6; runs written before it hold the old key
            extra["listed"] = info.get("skill_in_program_list", info.get("skill_listed_in_session"))
            extra["denials"] = count_of(info.get("permission_denials"))
            if isinstance(info.get("permission_denials"), list):
                extra["denial_names"] = [str(d) for d in info["permission_denials"]]
            if isinstance(info.get("containment"), dict):
                extra["contained"] = info["containment"].get("on")
            if isinstance(info.get("hashes"), dict):
                hashes.update({f"run.{k}": v for k, v in info["hashes"].items()})
    return Run(items, hashes, outcome, attempts, extra)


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


def short(value):
    """Short printable form of a recorded hash value (a text or a nested record)."""
    if isinstance(value, str):
        return value[:12]
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:10]


PER_ANSWER_HASHES = frozenset({"facts"})  # not compared across runs


def check_consistent(case, config, runs, allow_unhashed, notes):
    """Fault when statement lists or recorded hashes differ between the runs; record what was compared."""
    where = f"{case}/{config}"
    first = runs[min(runs)]
    texts = [t for t, _ in first.statements]
    for n, run in runs.items():
        if [t for t, _ in run.statements] != texts:
            raise Fault(f"FAULT statement lists differ in {where}: run-{n} against run-{min(runs)}")
    keys = {n: set(r.hashes) for n, r in runs.items()}
    if not any(keys.values()):
        if not allow_unhashed:
            raise Fault(f"FAULT no hashes recorded in {where} (use --allow-unhashed to read an unhashed folder)")
        notes.append(f"hashes {where}: not recorded (--allow-unhashed given)")
        return
    for n, run in runs.items():
        if set(run.hashes) != set(first.hashes):
            raise Fault(f"FAULT recorded hash fields differ in {where}: run-{n} against run-{min(runs)}")
        for key, value in run.hashes.items():
            if key.rsplit(".", 1)[-1] in PER_ANSWER_HASHES:
                continue  # facts.md is written per answer, so its hash differs between runs by design
            if value != first.hashes[key]:
                raise Fault(f"FAULT hash {key} differs in {where}: run-{n} against run-{min(runs)}")
    shown = ", ".join(
        f"{k} {short(v)}" for k, v in sorted(first.hashes.items()) if k.rsplit(".", 1)[-1] not in PER_ANSWER_HASHES
    )
    notes.append(f"hashes {where} (equal in all {len(runs)} runs): {shown}")


def check_cases(cases, root):
    """Fault unless every case has the same configuration names, a skill and a baseline, and the same statements."""
    names = {tuple(sorted(c)) for c in cases.values()}
    if len(names) != 1:
        raise Fault(f"FAULT cases have different configuration names: {sorted(names)}")
    for case, configs in cases.items():
        if not set(configs) & set(SKILL_CONFIGS) or not set(configs) & set(BASE_CONFIGS):
            raise Fault(f"FAULT case {case} needs a skill and a baseline folder (has {sorted(configs)}): {root / case}")
        skill, base = pair(configs)
        a, b = configs[skill][1].statements, configs[base][1].statements
        if [t for t, _ in a] != [t for t, _ in b]:
            raise Fault(f"FAULT statement lists differ between {skill} and {base} in case {case}")


def load(root, want_runs, allow_unhashed):
    """Return ({case: {config: {run number: Run}}}, notes); fault on anything missing."""
    if not root.is_dir():
        raise Fault(f"FAULT not a folder: {root}")
    cases, notes = {}, []
    for case_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        configs = {}
        for config_dir in sorted(p for p in case_dir.iterdir() if p.is_dir() and p.name not in NOT_CONFIGS):
            numbered = run_folders(config_dir)
            if set(numbered) != set(range(1, want_runs + 1)):
                raise Fault(
                    f"FAULT {case_dir.name}/{config_dir.name} has runs {sorted(numbered)}, "
                    f"expected exactly run-1..run-{want_runs} (use --runs 1 for an old single-run folder): {config_dir}"
                )
            configs[config_dir.name] = {n: read_run(f) for n, f in numbered.items()}
            check_consistent(case_dir.name, config_dir.name, configs[config_dir.name], allow_unhashed, notes)
        if not configs:
            raise Fault(f"FAULT case folder {case_dir.name} has no configuration folder: {case_dir}")
        cases[case_dir.name] = configs
    if not cases:
        raise Fault(f"FAULT no case with a configuration folder under {root}")
    check_cases(cases, root)
    return cases, notes


def kinds_of(cases_root, cases):
    """Return {case: kind} from `kind:` in case.yaml under the root; fault when case sets differ or a kind is absent."""
    if not cases_root.is_dir():
        raise Fault(f"FAULT --cases-root is not a folder: {cases_root}")
    under = {p.name: p for p in cases_root.iterdir() if p.is_dir() and (p / "case.yaml").is_file()}
    if set(under) != set(cases):
        raise Fault(
            f"FAULT case folders differ from the cases under {cases_root}: "
            f"only in iteration {sorted(set(cases) - set(under))}, only under root {sorted(set(under) - set(cases))}"
        )
    kinds = {}
    for name, folder in under.items():
        match = re.search(r"^kind:\s*(\S+)\s*$", (folder / "case.yaml").read_text(encoding="utf-8"), re.M)
        if not match:
            raise Fault(f"FAULT no `kind:` line in {folder / 'case.yaml'}")
        kinds[name] = match.group(1)
    return kinds


def pair(per_config):
    """Return (skill config name, baseline config name) found in a per-configuration dict."""
    return (next(c for c in SKILL_CONFIGS if c in per_config), next(c for c in BASE_CONFIGS if c in per_config))


def sqrt_text(value):
    """Square root of a non-negative fraction as a 4-decimal text (display only, decimal at 28 digits)."""
    getcontext().prec = 28
    return f"{(Decimal(value.numerator) / Decimal(value.denominator)).sqrt():.4f}"


def show(value):
    """A fraction as a 4-decimal number for printing (display only)."""
    return f"{Decimal(value.numerator) / Decimal(value.denominator):.4f}"  # float-ok: pass rates, no money


def signed(value):
    return f"{'+' if value >= 0 else '-'}{show(abs(value))}"


class Stat:
    """Pooled mean of one configuration over a set of cases and the square of its error (None with one run)."""

    def __init__(self, per_case):
        """per_case: {case: {run number: Run}}."""
        self.runs = len(next(iter(per_case.values())))
        self.passed = sum(r.passed for runs in per_case.values() for r in runs.values())
        self.total = sum(r.total for runs in per_case.values() for r in runs.values())
        self.mean = Fraction(self.passed, self.total)
        self.rates = [
            Fraction(
                sum(runs[n].passed for runs in per_case.values()), sum(runs[n].total for runs in per_case.values())
            )
            for n in sorted(next(iter(per_case.values())))
        ]
        self.var = None
        if self.runs >= MIN_RUNS:
            n_all = sum(next(iter(runs.values())).total for runs in per_case.values())
            self.var = Fraction(0)
            for runs in per_case.values():
                rates = [r.rate for r in runs.values()]
                m = sum(rates) / len(rates)
                case_var = sum((x - m) ** 2 for x in rates) / (len(rates) - 1)
                weight = Fraction(next(iter(runs.values())).total, n_all)
                self.var += weight**2 * case_var / len(rates)


def verdict(parts):
    """parts: list of (value minus threshold, error^2 or None). Return 'met', 'not met' or 'not shown'."""
    if any(v is None for _, v in parts):
        return "not shown (only 1 run)"
    if all(d >= 0 and d * d >= TWO * TWO * v for d, v in parts):
        return "met"
    if any(d < 0 and d * d > TWO * TWO * v for d, v in parts):
        return "not met"
    return "not shown"


def lead_of(skill, base):
    """Return (lead, error^2 of the lead or None)."""
    var = None if skill.var is None or base.var is None else skill.var + base.var
    return skill.mean - base.mean, var


def err_text(var):
    return "n/a" if var is None else sqrt_text(var)


def subset(cases, names, config):
    return Stat({c: cases[c][config] for c in names})


def denial_text(runs):
    """`run-1 Bash, Write; run-2 none` (tool names denied per run), or `not recorded` when no run.json lists them."""
    parts = []
    for key in sorted(runs):
        names = runs[key].extra.get("denial_names")
        if names is not None:
            parts.append(f"run-{key} {', '.join(names) if names else 'none'}")
    return "; ".join(parts) if parts else "not recorded"


def is_not_proven(run):
    """A with-skill run that did not load the skill, or whose use is not proven (a by-name run with no sign of use)."""
    return run.extra.get("skill_loaded") is False or run.extra.get("unproven") is True


def not_proven_text(runs):
    """`N with-skill run(s) did not load the skill` and/or `N with-skill run(s) use not proven`."""
    unproven = sum(1 for r in runs if r.extra.get("unproven") is True)
    parts = []
    if len(runs) - unproven:
        parts.append(f"{len(runs) - unproven} with-skill run(s) did not load the skill")
    if unproven:
        parts.append(f"{unproven} with-skill run(s) use not proven")
    return "; ".join(parts)


def load_split(case, runs):
    """(loaded runs, not-loaded runs) of a with-skill configuration when any run has skill_loaded false, else None."""
    not_loaded = [r for r in runs.values() if is_not_proven(r)]
    if not not_loaded:
        return None
    return [r for r in runs.values() if not is_not_proven(r)], not_loaded


def listed_text(runs):
    """`, in the program list in K of N` over the runs that recorded the key (empty when none did)."""
    found = [r.extra["listed"] for r in runs if isinstance(r.extra.get("listed"), bool)]
    return f", in the program list in {sum(found)} of {len(found)}" if found else ""


def print_split(config, split, listed, case=None):
    """Print the loaded and the not-loaded group of a with-skill configuration apart."""
    gone = [r for r in split[1] if r.extra.get("unproven") is not True]
    unproven = [r for r in split[1] if r.extra.get("unproven") is True]
    for label, group, tail in (
        ("loaded", split[0], ""),
        ("not loaded", gone, listed),
        ("use not proven", unproven, ""),
    ):
        if group:
            per_case = {case: dict(enumerate(group, 1))} if case else {r.extra["name"]: {1: r} for r in group}
            st = Stat(per_case)
            print(f"  {config} {label}: runs {len(group)} mean {show(st.mean)} error {err_text(st.var)}{tail}")


def print_lead(cases, stats, pair_names):
    """The overall lead line, or (when a with-skill run did not load the skill) the two groups apart."""
    skill, base = pair_names
    every = [r for c in cases.values() for r in c[skill].values()]
    not_loaded = [r for r in every if is_not_proven(r)]
    if not_loaded:
        print(f"  no lead computed: {not_proven_text(not_loaded)}")
        loaded = [r for r in every if not is_not_proven(r)]
        print_split(skill, (loaded, not_loaded), listed_text(not_loaded))
    else:
        gap, var = lead_of(stats[skill], stats[base])
        print(f"  lead {signed(gap)} error of the lead {err_text(var)}")


def case_block(case, configs):
    """Print one case (means, gap line, statement table); return (gap shown, better, equal, worse)."""
    print(f"case {case}")
    skill, base = pair(configs)
    stats = {c: Stat({case: runs}) for c, runs in configs.items()}
    for config, runs in configs.items():
        rates = [r.rate for r in runs.values()]
        extra = "  only 1 run exists" if len(rates) == 1 else ""
        print(
            f"  {config}: runs {len(rates)} mean {show(stats[config].mean)} lowest {show(min(rates))} "
            f"highest {show(max(rates))} error {err_text(stats[config].var)}{extra}"
        )
    for config, runs in configs.items():
        print(f"  {config} permission denials: {denial_text(runs)}")
    split = load_split(case, configs[skill])
    if split:
        shown = False
        print(f"  no gap computed: {not_proven_text(split[1])}")
        print_split(skill, split, listed_text(split[1]), case)
    else:
        gap, var = lead_of(stats[skill], stats[base])
        shown = var is not None and gap != 0 and gap * gap > TWO * TWO * var
        note = "" if var is not None else " (only 1 run: error cannot be measured)"
        print(f"  gap {signed(gap)} error of the gap {err_text(var)} {'shown' if shown else 'not shown'}{note}")
    better = equal = worse = 0
    runs_n = len(configs[skill])
    for i, (text, _) in enumerate(configs[skill][1].statements, 1):
        s = sum(r.statements[i - 1][1] for r in configs[skill].values())
        b = sum(r.statements[i - 1][1] for r in configs[base].values())
        word = "better" if s > b else "worse" if s < b else "equal"
        better, equal, worse = better + (s > b), equal + (s == b), worse + (s < b)
        print(f"  statement {i}: {skill} {s}/{runs_n} {base} {b}/{runs_n} {word}: {text[:60]}")
    return shown, better, equal, worse


def recorded_line(config, cases):
    """One line per configuration: timeouts, turn-limit hits, redos, quote misses (or not recorded)."""
    runs = [r for c in cases.values() for r in c[config].values()]
    outcomes = [r.outcome for r in runs if r.outcome is not None]
    attempts = [r.attempts for r in runs if r.attempts is not None]
    misses = [r.quote_misses for r in runs if r.quote_misses is not None]
    timeouts = f"{outcomes.count('timed_out')} of {len(runs)} runs" if outcomes else "not recorded"
    limits = f"{outcomes.count('turn_limit')} of {len(runs)} runs" if outcomes else "not recorded"
    redos = str(sum(max(a - 1, 0) for a in attempts)) if attempts else "not recorded"
    quotes = str(sum(misses)) if misses else "not recorded"
    return (
        f"  {config}: timeouts {timeouts}; turn-limit hits {limits}; redos {redos}; quote misses {quotes}"
        f"; {total_of(runs, 'quote_misses_first', 'quote misses first')}"
        f"; {total_of(runs, 'denials', 'permission denials')}; {total_of(runs, 'absent_passes', 'absent passes')}"
    )


def total_of(runs, key, label):
    """`label N` summed over the runs that recorded it, else `label not recorded`."""
    found = [r.extra[key] for r in runs if r.extra.get(key) is not None]
    return f"{label} {sum(found)}" if found else f"{label} not recorded"


def runs_where(cases, config, key, value):
    """Names of the runs of one configuration whose recorded `key` is exactly `value` (None = not recorded)."""
    return [r.extra["name"] for c in cases.values() for r in c[config].values() if r.extra.get(key) is value]


def load_lines(cases):
    """(lines, unloaded names, uncontained names): per configuration, with-skill runs that did not load the skill and
    runs whose containment was off."""
    lines, unloaded, uncontained = [], [], []
    for config in cases[next(iter(cases))]:
        if config in SKILL_CONFIGS:
            names = runs_where(cases, config, "skill_loaded", False)
            unloaded += names
            named = f": {', '.join(names)}" if names else ""
            lines.append(f"  {config}: skill not loaded in {len(names)} run(s){named}")
        off = runs_where(cases, config, "contained", False)
        uncontained += off
        if off:
            lines.append(f"  {config}: containment off in {len(off)} run(s): {', '.join(off)}")
    return lines, unloaded, uncontained


def check_line(label, threshold, parts):
    """Format one threshold check line from the parts and return (text, verdict)."""
    word = verdict(parts)
    detail = "; ".join(f"x {signed(d + threshold)} (error {err_text(v)})" for d, v in parts)
    return f"  {label}: {word} ({detail}; needs {show(threshold)})", word


def bar_lines(cases, bar, lead):
    """Return the bar line for the overall pooled numbers."""
    skill, base = pair(next(iter(cases.values())))
    s, b = subset(cases, cases, skill), subset(cases, cases, base)
    gap, var = lead_of(s, b)
    word = verdict([(s.mean - bar, s.var), (gap - lead, var)])
    return (
        f"bar {show(bar)[:4]} lead {show(lead)[:4]}: {'bar ' + word if word in ('met', 'not met') else word} "
        f"(mean {show(s.mean)} error {err_text(s.var)}, lead {signed(gap)} error {err_text(var)})"
    )


def combine(words):
    """Overall word from per-part verdicts: any not met -> not met; all met -> met; else not shown."""
    if any(w == "not met" for w in words):
        return "not met"
    return "met" if all(w == "met" for w in words) else "not shown"


def rule_lines(rule, cases, kinds, lanes_saved):
    """Return the lines of the owner-decision or coordinate rule."""
    skill, base = pair(next(iter(cases.values())))
    of_kind = lambda *k: [c for c in cases if kinds[c] in k]  # noqa: E731
    out, words = [f"rule {rule} (kinds from case.yaml: {dict(sorted(kinds.items()))})"], []

    def add(label, threshold, parts):
        text, word = check_line(label, threshold, parts)
        out.append(text)
        words.append(word)

    def need(kind):
        names = of_kind(kind)
        if not names:
            raise Fault(f"FAULT rule {rule} needs at least one `{kind}` case under --cases-root")
        return names

    if rule == "owner-decision":
        every = list(cases)
        s = subset(cases, every, skill)
        add("overall mean at least 0.80", BAR_STANDARD, [(s.mean - BAR_STANDARD, s.var)])
        away = need("away")
        gap, var = lead_of(subset(cases, away, skill), subset(cases, away, base))
        add("lead on away cases at least 0.20", LEAD_STANDARD, [(gap - LEAD_STANDARD, var)])
        everyday = need("everyday")
        not_lower = 0
        out.append(
            "  everyday cases (not lower = mean difference, skill minus baseline, >= 0; noise is shown, not used):"
        )
        for c in everyday:
            d, v = lead_of(subset(cases, [c], skill), subset(cases, [c], base))
            band = (
                "n/a"
                if v is None
                else f"{signed(d - 2 * Fraction(sqrt_text(v)))} to {signed(d + 2 * Fraction(sqrt_text(v)))}"
            )
            out.append(f"    {c}: difference {signed(d)}, two-error band {band}, {'not lower' if d >= 0 else 'lower'}")
            not_lower += d >= 0
        word = "met" if not_lower >= TWO else "not met"
        out.append(f"  at least 2 everyday cases not lower: {word} ({not_lower} of {len(everyday)})")
        words.append(word)
    else:
        coord = need("coordinator")
        s, b = subset(cases, coord, skill), subset(cases, coord, base)
        add("coordinator mean at least 0.80", BAR_STANDARD, [(s.mean - BAR_STANDARD, s.var)])
        gap, var = lead_of(s, b)
        add("coordinator lead at least -0.05", -COORD_TOLERANCE, [(gap + COORD_TOLERANCE, var)])
        helper = subset(cases, need("helper"), skill)
        add("helper case with-skill mean at least 0.80", BAR_STANDARD, [(helper.mean - BAR_STANDARD, helper.var)])
        if lanes_saved is None:
            out.append("  lanes lines saved at least 80: not shown (--lanes-lines-saved not given)")
            words.append("not shown")
        else:
            word = "met" if lanes_saved >= LANES_SAVED_MIN else "not met"
            out.append(f"  lanes lines saved at least 80: {word} ({lanes_saved} given)")
            words.append(word)
    out.append(f"rule {rule}: {combine(words)}")
    return out


def parse_args(args):
    """Return an options dict; fault on a bad command line."""
    opts = {"runs": DEFAULT_RUNS, "bar": None, "lead": None, "cases-root": None, "rule": None, "lanes": None}
    opts.update({"allow-unloaded": False, "allow-uncontained": False})
    flags = {
        "--runs": ("runs", int),
        "--bar": ("bar", Fraction),
        "--lead": ("lead", Fraction),
        "--cases-root": ("cases-root", str),
        "--rule": ("rule", str),
        "--lanes-lines-saved": ("lanes", int),
    }
    rest, allow, i = [], False, 0
    while i < len(args):
        if args[i] == "--allow-unhashed":
            allow = True
        elif args[i] in ("--allow-unloaded", "--allow-uncontained"):
            opts[args[i][2:]] = True
        elif args[i] in flags:
            key, conv = flags[args[i]]
            try:
                opts[key] = conv(args[i + 1])
            except (IndexError, ValueError) as exc:
                raise Fault(f"FAULT {args[i]} needs a value") from exc
            i += 1
        else:
            rest.append(args[i])
        i += 1
    bad = len(rest) != 1 or opts["runs"] < 1 or (opts["bar"] is None) != (opts["lead"] is None)
    bad = bad or (opts["rule"] is not None and opts["rule"] not in RULES)
    if bad or ((opts["bar"] is not None or opts["rule"] is not None) and opts["cases-root"] is None):
        raise Fault(
            "usage: skill_eval_spread.py <iteration folder> [--runs N] [--bar B --lead L] [--rule "
            "owner-decision|coordinate] [--cases-root DIR (required with --bar or --rule)] "
            "[--lanes-lines-saved N] [--allow-unhashed] [--allow-unloaded] [--allow-uncontained]"
        )
    return rest[0], opts, allow


def report(args):
    """Print the report for the arguments; return the exit code."""
    folder, opts, allow = parse_args(args)
    cases, notes = load(pathlib.Path(folder), opts["runs"], allow)
    kinds = kinds_of(pathlib.Path(opts["cases-root"]), cases) if opts["cases-root"] else None
    shown_cases, totals = 0, [0, 0, 0]
    for case, configs in cases.items():
        shown, b, e, w = case_block(case, configs)
        shown_cases += shown
        totals = [totals[0] + b, totals[1] + e, totals[2] + w]
    skill, base = pair(next(iter(cases.values())))
    print("overall (all statements of all cases added together)")
    stats = {c: subset(cases, cases, c) for c in cases[next(iter(cases))]}
    for config, st in stats.items():
        print(
            f"  {config}: runs {st.runs} mean {show(st.mean)} error {err_text(st.var)}"
            f" ({st.passed} of {st.total} statements passed)"
        )
    print_lead(cases, stats, (skill, base))
    print(f"cases with gap shown: {shown_cases} of {len(cases)}")
    print(f"statements better {totals[0]} equal {totals[1]} worse {totals[2]} (by runs passed, skill against baseline)")
    print("recorded per configuration:")
    for config in cases[next(iter(cases))]:
        print(recorded_line(config, cases))
    extra_lines, unloaded, uncontained = load_lines(cases)
    print("\n".join(extra_lines))
    for note in notes:
        print(note)
    gated = opts["bar"] is not None or opts["rule"] is not None
    failed = False
    for names, allowed, flag, what in (
        (unloaded, opts["allow-unloaded"], "--allow-unloaded", "with-skill run(s) did not load the skill"),
        (uncontained, opts["allow-uncontained"], "--allow-uncontained", "run(s) had containment off"),
    ):
        if names and allowed:
            print(f"allowed ({flag} given): {len(names)} {what}")
        elif names and gated:
            print(f"FAULT {len(names)} {what}: {', '.join(names)} (use {flag} to accept, recorded)")
            failed = True
    if opts["bar"] is not None:
        print(bar_lines(cases, opts["bar"], opts["lead"]))
    if opts["rule"]:
        print("\n".join(rule_lines(opts["rule"], cases, kinds, opts["lanes"])))
    return 2 if failed else 0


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
