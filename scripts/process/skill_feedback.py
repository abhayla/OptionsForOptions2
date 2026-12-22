"""skill_feedback: the gated feedback loop for skills (capture a failure as an open case; gate a drafted fix).

Usage:
  python scripts/process/skill_feedback.py capture --skill <name> --task <file> --what-happened <file> --should <file>
         [--inputs <dir>] [--commit <sha>] [--root DIR] [--date YYYY-MM-DD]
  python scripts/process/skill_feedback.py gate --skill <name> --before <iteration> --after <iteration>
         --new-case <case> [--cases-root DIR]

capture writes docs/process/skill-drafts/<skill>/evals/fb-<date>-<slug>/ (prompt.md, case.yaml with kind: open and
source: feedback, files/, graders/ with a TODO: statements are written by someone who does not shape the skill) and
appends a friction-log row. It refuses any path under skill-evals-unseen (unseen cases stay unseen).

gate compares the `with_skill` runs of two iterations (before = the live skill, after = the candidate), case by case.
PASS only when (a) the new case's mean rises by more than two errors of the difference (the error of a case mean is
the spread tool's: sample variance of the run pass rates / runs; the error of a difference is the root of the two
squared errors; compared on squares), (b) no other case's mean falls at all (owner rule: keep every old case at least
as good; no noise allowance), and (c) no statement that passed in every run before fails in any run after. Exit 2
(not decided) unless every case has equal run counts of at least 3 in both iterations, identical statement texts in
every run, equal frozen commit and grading hashes, and every run finished with skill_loaded true. Exit 0 PASS, 1 FAIL.
Standard library only.
"""

import argparse
import datetime
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UNSEEN = "skill-evals-unseen"
UNSEEN_FLAT = "skillevalsunseen"
NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
TWO = 2
MIN_RUNS = 3
SLUG_WORDS = 6
SLUG_MAX = 40


class Fault(Exception):
    """Input that cannot be used: the run ends with exit 2."""


def spread():
    """The spread tool as a module (its run reader and error definition are reused, not copied)."""
    spec = importlib.util.spec_from_file_location("skill_eval_spread", HERE / "skill_eval_spread.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("skill_eval_spread", mod)
    spec.loader.exec_module(mod)
    return mod


def is_unseen_part(part):
    """True for a path part that is the unseen folder's name in any case, with or without - and _."""
    return part.casefold().replace("-", "").replace("_", "") == UNSEEN_FLAT


def refuse_unseen(*values):
    """Refuse every value that names the unseen folder, however spelled: each value is also resolved (relative paths,
    links) and the working folder is checked too."""
    for v in values:
        text = str(v)
        parts = [p for p in re.split(r"[\\/]", text) if p]
        if v and (any(is_unseen_part(p) for p in parts) or UNSEEN in text.replace("\\", "/")):
            raise Fault(f"FAULT refused: {v} is under {UNSEEN}; unseen cases stay unseen")
        if v:
            resolved = Path(text).resolve()
            if any(is_unseen_part(p) for p in resolved.parts):
                raise Fault(f"FAULT refused: {v} resolves to {resolved}, under {UNSEEN}; unseen cases stay unseen")
    cwd = Path.cwd().resolve()
    if any(is_unseen_part(p) for p in cwd.parts):
        raise Fault(f"FAULT refused: the working folder {cwd} is under {UNSEEN}; unseen cases stay unseen")


def refuse_unseen_inside(folder):
    """Refuse a folder holding any link, or any entry that resolves under the unseen folder."""
    for dirpath, dirnames, filenames in os.walk(folder):
        for name in (*dirnames, *filenames):
            entry = Path(dirpath) / name
            if entry.is_symlink():
                raise Fault(f"FAULT refused: {entry} is a link; --inputs may hold no links (unseen cases stay unseen)")
            refuse_unseen(entry)


def read_text(path, what):
    refuse_unseen(path)
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise Fault(f"FAULT unreadable {what}: {path} ({exc})") from exc


def indent(text):
    return "\n".join(("  " + line) if line else "" for line in text.strip("\n").splitlines())


def slug_of(text):
    words = re.findall(r"[a-z0-9]+", text.lower())[:SLUG_WORDS]
    return "-".join(words)[:SLUG_MAX].strip("-") or "case"


def commit_of(root, given):
    if given:
        return given
    try:
        out = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)  # noqa: S603, S607
    except (OSError, subprocess.CalledProcessError) as exc:
        raise Fault("FAULT no --commit given and git rev-parse HEAD failed; the case needs a frozen commit") from exc
    return out.stdout.strip()


def capture(args):
    refuse_unseen(args.skill, args.task, args.what_happened, args.should, args.inputs or "")
    if not NAME.match(args.skill):
        raise Fault(f"FAULT skill name must be lower-case letters, digits and dashes: {args.skill}")
    root = Path(args.root)
    skill_dir = root / "docs" / "process" / "skill-drafts" / args.skill
    if not skill_dir.is_dir():
        raise Fault(f"FAULT no skill draft folder: {skill_dir}")
    task = read_text(args.task, "task file")
    what = read_text(args.what_happened, "what-happened file")
    should = read_text(args.should, "should file")
    if not task.strip() or not what.strip() or not should.strip():
        raise Fault("FAULT task, what-happened and should files must each hold text")
    sha = commit_of(root, args.commit)
    name = f"fb-{args.date}-{slug_of(task)}"
    case = skill_dir / "evals" / name
    if case.exists():
        raise Fault(f"FAULT case exists: {case}")
    inputs = Path(args.inputs) if args.inputs else None
    if inputs is not None and not inputs.is_dir():
        raise Fault(f"FAULT --inputs is not a folder: {inputs}")
    if inputs is not None:
        refuse_unseen_inside(inputs)
    (case / "files").mkdir(parents=True)
    (case / "graders").mkdir()
    front = "---\ntags: [skill-creator, feedback]\nmax_turns: 20\ntimeout_seconds: 600\n"
    front += "allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]\n---\n\n"
    (case / "prompt.md").write_text(front + task.strip("\n") + "\n", encoding="utf-8")
    outcome = f"What happened (real use):\n{what.strip()}\n\nWhat should have happened:\n{should.strip()}\n"
    yaml = (
        f'schema_version: "1.1"\nname: {name}\nkind: open\nsource: feedback\ncaptured: {args.date}\n'
        f"frozen_commit: {sha}\nexpected_outcome: |\n{indent(outcome)}\n"
    )
    (case / "case.yaml").write_text(yaml, encoding="utf-8")
    if inputs is not None:
        shutil.copytree(inputs, case / "files", symlinks=True, dirs_exist_ok=True)
    (case / "graders" / "00-TODO-statements.md").write_text(
        "TODO: statements for this case, one file each (type, focus, weight front matter as in the other cases).\n"
        "Written by someone who does not shape the skill; the drafting helper never writes or edits them.\n",
        encoding="utf-8",
    )
    log = root / "docs" / "process" / "friction-log.md"
    row = (
        f"| {args.date} | skill-feedback capture | Skill {args.skill} failed in real use; new open case {name} "
        f"(frozen commit {sha[:9]}) | 1 | a wrong or rejected output | missing feature | new |\n"
    )
    old = log.read_text(encoding="utf-8") if log.is_file() else ""
    log.write_text(old + ("" if old.endswith("\n") or not old else "\n") + row, encoding="utf-8")
    print(f"captured {case}")
    return 0


SKIPPED_HASHES = frozenset({"facts", "skill_files"})  # per answer, or differing by design between before and after


def check_runs(case, side, runs):
    """Fault unless every run finished, proved the skill was used, and agrees with the first run (commit, hashes,
    statement texts). Returns the first run."""
    first = next(iter(runs.values()))
    texts = [t for t, _ in first.statements]
    for n, r in runs.items():
        where = f"{case} {side} run-{n}"
        if r.outcome != "finished":
            raise Fault(f"FAULT {where} outcome is {r.outcome!r}, not finished")
        if r.extra.get("skill_loaded") is not True:
            raise Fault(f"FAULT {where}: use not proven (skill_loaded {r.extra.get('skill_loaded')!r}, needs true)")
        if not r.extra.get("commit"):
            raise Fault(f"FAULT {where} records no frozen commit")
        if [t for t, _ in r.statements] != texts:
            raise Fault(f"FAULT statement text lists differ inside {case} {side} (run-{n} against the first run)")
        if guarded_hashes(r) != guarded_hashes(first) or r.extra["commit"] != first.extra["commit"]:
            raise Fault(f"FAULT frozen commit or grading hashes differ inside {case} {side} (run-{n})")
    return first


def guarded_hashes(run):
    return {k: v for k, v in run.hashes.items() if k.rsplit(".", 1)[-1] not in SKIPPED_HASHES}


def load_iteration(path, mod):
    """{case: {run number: Run}} for the with_skill folders of one iteration."""
    root = Path(path)
    refuse_unseen(root)
    if not root.is_dir():
        raise Fault(f"FAULT not a folder: {root}")
    cases = {}
    for case_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        config = case_dir / "with_skill"
        if not config.is_dir():
            raise Fault(f"FAULT missing with_skill folder: {config}")
        try:
            cases[case_dir.name] = {n: mod.read_run(f) for n, f in mod.run_folders(config).items()}
        except mod.Fault as exc:
            raise Fault(str(exc)) from exc
        if len(cases[case_dir.name]) < MIN_RUNS:
            raise Fault(f"FAULT {case_dir.name} has fewer than {MIN_RUNS} runs; the gate needs at least {MIN_RUNS}")
    if not cases:
        raise Fault(f"FAULT no case under {root}")
    return cases


def mean_and_err2(runs):
    """Mean pass rate of a case and the square of its error (the spread tool's definition for one case)."""
    rates = [r.rate for r in runs.values()]
    mean = sum(rates) / len(rates)
    var = sum((x - mean) ** 2 for x in rates) / (len(rates) - 1)
    return mean, var / len(rates)


def pct(value):
    return f"{float(value):.3f}"  # float-ok: pass rates, no money


def statement_counts(runs):
    texts = [t for t, _ in next(iter(runs.values())).statements]
    return {t: sum(r.statements[i][1] for r in runs.values()) for i, t in enumerate(texts)}, len(runs)


def gate(args):
    try:
        return gate_checked(args)
    except (IndexError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Fault(f"FAULT input has an unexpected shape: {type(exc).__name__}: {exc}") from exc


def gate_checked(args):  # noqa: C901
    mod = spread()
    before, after = load_iteration(args.before, mod), load_iteration(args.after, mod)
    if set(before) != set(after):
        raise Fault(
            f"FAULT case sets differ: only before {sorted(set(before) - set(after))}, "
            f"only after {sorted(set(after) - set(before))}"
        )
    if args.new_case not in before:
        raise Fault(f"FAULT new case {args.new_case} is not in the iterations")
    reasons, lines = [], []
    for case in sorted(before):
        b_runs, a_runs = before[case], after[case]
        if len(b_runs) != len(a_runs):
            raise Fault(f"FAULT run count differs in case {case}: before {len(b_runs)}, after {len(a_runs)}")
        b_first, a_first = check_runs(case, "before", b_runs), check_runs(case, "after", a_runs)
        b_texts = [t for t, _ in b_first.statements]
        if b_texts != [t for t, _ in a_first.statements]:
            raise Fault(f"FAULT statement lists differ between before and after in case {case}")
        if b_first.extra["commit"] != a_first.extra["commit"]:
            raise Fault(f"FAULT frozen commit differs between before and after in case {case}")
        if guarded_hashes(b_first) != guarded_hashes(a_first):
            raise Fault(f"FAULT grading hashes differ between before and after in case {case}")
        mb, vb = mean_and_err2(b_runs)
        ma, va = mean_and_err2(a_runs)
        diff = ma - mb
        lines.append(
            f"  {case}: before {pct(mb)} after {pct(ma)} change {diff:+.3f} (two errors of the difference "
            f"{pct(_two_err(vb + va))})"
        )
        if case == args.new_case:
            if diff <= 0:
                reasons.append(f"{case}: new case not improved (before {pct(mb)}, after {pct(ma)})")
            elif diff * diff <= 4 * (vb + va):
                reasons.append(f"{case}: rise within noise (rise {pct(diff)}, two errors {pct(_two_err(vb + va))})")
        elif diff < 0:
            reasons.append(f"{case}: mean dropped from {pct(mb)} to {pct(ma)} (no drop of an old case is allowed)")
        bc, bn = statement_counts(b_runs)
        ac, an = statement_counts(a_runs)
        reasons.extend(
            f"{case}: statement {text!r} passed in every run before and failed in {an - ac[text]} of {an} run(s) after"
            for text in b_texts
            if bc[text] == bn and ac[text] < an
        )
    print(("FAIL" if reasons else "PASS") + f" skill {args.skill}, new case {args.new_case}")
    print("\n".join(lines))
    for reason in reasons:
        print(f"  FAIL {reason}")
    return 1 if reasons else 0


def _two_err(err2):
    """Two errors, for printing only."""
    return Fraction(int((4 * err2) ** 0.5 * 10**6), 10**6)  # float-ok: display only


def main(argv):
    p = argparse.ArgumentParser(prog="skill_feedback")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("--skill", required=True)
    c.add_argument("--task", required=True)
    c.add_argument("--what-happened", required=True)
    c.add_argument("--should", required=True)
    c.add_argument("--inputs")
    c.add_argument("--commit")
    c.add_argument("--root", default=str(ROOT))
    c.add_argument("--date", default=datetime.datetime.now(tz=ZoneInfo("Asia/Kolkata")).date().isoformat())
    g = sub.add_parser("gate")
    g.add_argument("--skill", required=True)
    g.add_argument("--before", required=True)
    g.add_argument("--after", required=True)
    g.add_argument("--new-case", required=True)
    try:
        args = p.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        return capture(args) if args.cmd == "capture" else gate(args)
    except Fault as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
