#!/usr/bin/env python3
"""Workflow scan: a deterministic sweep for unprocessed repeats in the real record (owner, 6 Dec 2026).

    python scripts/process/workflow_scan.py                 human table
    python scripts/process/workflow_scan.py --summary       exactly one line
    python scripts/process/workflow_scan.py --json          the full report as JSON
    python scripts/process/workflow_scan.py --check-drafts  PASS/FAIL line per skill draft; exit 1 on any FAIL
    python scripts/process/workflow_scan.py --check-skills  REPORT line per live skill (never fails); with --drafts
                                                            the drafts; --require-evals <name> checks its evals/

A draft folder named like a live skill under .claude/skills/ is a working copy: it is held to the LIVE skill's
loading setting (the missing disable-model-invocation key is a NOTE line, not a FAIL; dropping a key the live skill
has is a FAIL); every other rule applies. A live folder that is absent or unreadable makes it a new draft.

Reads the friction log (rows by status, `new` rows by class, age of the oldest `new` row), the last 30 days of git
subjects (shapes seen 3+ times), the project skills (count against the cap of 15) and the skill drafts awaiting the
owner. Stdlib only, no network. Exit 0 on success; exit 3 with ONE stderr line on any internal error.
Every answer state is explicit: stated, absent (file missing), not found (no table), empty (zero rows), ambiguous
(unparsed rows), not available (git missing or a shallow clone, with the reason).
Test hook: FRICTION_NOW (ISO time) replaces the clock.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
LOG = Path("docs/process/friction-log.md")
SKILLS_DIR = Path(".claude/skills")
DRAFTS_DIR = Path("docs/process/skill-drafts")
SKILL_CAP = 15
OLD_DAYS = 7
SHAPE_MIN = 3
SHAPE_TOP = 10
SHAPE_WORDS = 6
FILE_SHAPE_WORDS = 2
COLUMNS = 7
NAME_MAX = 64
DESC_MAX = 1024
BODY_MAX = 500
CASES_MIN = 3
MAX_REF_PARTS = 2
LEDGER_COLUMNS = 4
CLASSES = ("wait", "repeat by hand", "same mistake twice", "missing tool", "missing feature", "unclear rule",
           "owner time")
RESERVED_NAMES = {"helper", "utils", "tools", "misc"}
RISKY = re.compile(r"\b(?:push|pushes|merge|merges|deploy|deploys|order|orders|delete|deletes)\b", re.IGNORECASE)
IN_ORDER_TO = re.compile(r"\bin\s+order\s+to\b", re.IGNORECASE)
CASE_LINE = re.compile(r"-\s+20\d\d-\d\d-\d\d\s+(.*)")
CASE_WORDS_MIN = 8
EXPECTED_MARK = "Expected with this skill:"
LEDGER = Path("docs/process/workflow-scan-reviewed.md")
PROCESSED = ("recommended", "decided: do", "decided: not now", "done", "mitigated")
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"


class ScanError(Exception):
    """An internal failure of the scan (reported as exit 3)."""


# ---------------------------------------------------------------- friction log
def _starts_with_word(text: str, word: str) -> bool:
    return re.match(rf"{re.escape(word)}(?=$|[\s(\[;:,.])", text) is not None


def status_kind(status: str) -> str:
    """`new` exactly (or followed by a space or bracket), one of PROCESSED, else `unknown status` (unprocessed)."""
    s = status.strip().lower()
    if _starts_with_word(s, "new"):
        return "new"
    return next((k for k in PROCESSED if _starts_with_word(s, k)), "unknown status")


def class_kind(cell: str) -> str:
    c = cell.strip().lower()
    return next((k for k in CLASSES if c.startswith(k)), "other")


def _age_days(cell: str, today: date) -> int | None:
    try:
        return (today - date.fromisoformat(cell)).days
    except ValueError:
        return None


def _table_head(lines: list[str]) -> int | None:
    return next((i for i, ln in enumerate(lines) if re.match(r"\|\s*Date\s*\|", ln)), None)


def _split_row(ln: str) -> list[str] | None:
    """The cells of a table row; None for a line that is not a row or is the separator."""
    if not ln.startswith("|"):
        return None
    cells = [c.strip() for c in ln.strip().strip("|").split("|")]
    return None if all(re.fullmatch(r":?-{3,}:?", c) for c in cells) else cells


def _finish(out: dict, by_status: Counter, by_class: Counter, oldest: int | None) -> dict:
    out["by_status"] = dict(by_status)
    out["new"] = by_status.get("new", 0)
    out["unknown"] = by_status.get("unknown status", 0)
    out["unprocessed"] = out["new"] + out["unknown"]
    out["new_by_class"] = dict(by_class)
    out["oldest_new_days"] = oldest
    if out["unparsed"]:
        out["state"] = "ambiguous"
    elif out["rows"] == 0:
        out["state"] = "empty"
    return out


def parse_log(root: Path, now: datetime) -> dict:
    """Rows by status; `new` rows by class; age of the oldest `new` row; unparsed rows listed, never dropped."""
    out = {"state": "stated", "rows": 0, "by_status": {}, "new": 0, "unknown": 0, "unprocessed": 0,
           "new_by_class": {}, "oldest_new_days": None, "undated": 0, "unparsed": 0, "unparsed_lines": []}
    f = root / LOG
    if not f.is_file():
        out["state"] = "absent"
        return out
    lines = f.read_text(encoding="utf-8", errors="replace").split("\n")
    head = _table_head(lines)
    if head is None:
        out["state"] = "not found"
        return out
    today = now.astimezone(IST).date()
    by_status: Counter = Counter()
    by_class: Counter = Counter()
    oldest: int | None = None
    for no, ln in enumerate(lines[head + 1:], start=head + 2):
        cells = _split_row(ln)
        if cells is None:
            continue
        if len(cells) != COLUMNS:
            out["unparsed"] += 1
            out["unparsed_lines"].append(no)
            continue
        out["rows"] += 1
        kind = status_kind(cells[-1])
        by_status[kind] += 1
        if kind not in ("new", "unknown status"):
            continue
        if kind == "new":
            by_class[class_kind(cells[5])] += 1
        age = _age_days(cells[0], today)
        if age is None:
            out["undated"] += 1
        else:
            oldest = age if oldest is None else max(oldest, age)
    return _finish(out, by_status, by_class, oldest)


# ------------------------------------------------------------------- git sweep
def normalise_subject(subject: str) -> str:
    s = subject.lower()
    s = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", s)
    s = re.sub(rf"\b\d{{1,2}}\s+(?:{MONTHS})[a-z]*\.?(?:\s+\d{{4}})?", " ", s)
    s = re.sub(r"\b[0-9a-f]{7,40}\b", " ", s)
    s = re.sub(r"#\d+", " ", s)
    s = re.sub(r"\d+", " ", s)
    words = [w for w in re.split(r"\s+", s) if re.search(r"[a-z]", w)]
    return " ".join(words[:SHAPE_WORDS])


def shapes_from(subjects: list[str]) -> list[tuple[str, int]]:
    count = Counter(normalise_subject(s) for s in subjects if not s.startswith("Merge "))
    count.pop("", None)
    rows = [(k, n) for k, n in count.items() if n >= SHAPE_MIN]
    rows.sort(key=lambda kv: (-kv[1], kv[0]))
    return rows[:SHAPE_TOP]


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,  # noqa: S603, S607
                          timeout=20, check=False)


def git_sweep(root: Path) -> dict:
    """Shapes from the last 30 days of subjects. A shallow clone uses the history present, state `partial`."""
    na = {"state": "not available", "shapes": []}
    try:
        shallow = _git(root, "rev-parse", "--is-shallow-repository")
        if shallow.returncode != 0:
            return {**na, "reason": "not a git repository"}
        if _git(root, "rev-parse", "--verify", "-q", "HEAD").returncode != 0:
            return {**na, "reason": "no commits"}
        log = _git(root, "log", "--since=30.days", "--format=%s")
    except (OSError, subprocess.SubprocessError) as e:
        return {**na, "reason": f"git cannot run ({type(e).__name__})"}
    if log.returncode != 0:
        return {**na, "reason": "git log failed"}
    subjects = [s for s in log.stdout.split("\n") if s.strip()]
    is_shallow = shallow.stdout.strip() == "true"
    state = "partial" if is_shallow else "stated" if subjects else "empty"
    return {"state": state, "reason": "shallow clone" if is_shallow else "", "commits": len(subjects),
            "shapes": shapes_from(subjects)}


# ------------------------------------------------------------ file-name shapes
def normalise_filename(name: str) -> str:
    """Name without extension; words containing a digit dropped (dates, numbers, ids); first 2 words, lowercased."""
    stem = name.rsplit(".", 1)[0].lower()
    words = [w for w in re.split(r"[^a-z0-9]+", stem) if w and not re.search(r"\d", w)]
    return " ".join(words[:FILE_SHAPE_WORDS])


def files_sweep(root: Path) -> dict:
    """Shapes of the `*.md` names under docs/process/ (not depth-dependent, unlike git); 3+ files, top 10."""
    base = root / "docs" / "process"
    if not base.is_dir():
        return {"state": "not available", "reason": "docs/process missing", "files": 0, "shapes": []}
    names = [p.name for p in base.rglob("*.md") if "skill-drafts" not in p.relative_to(base).parts]
    count = Counter(normalise_filename(n) for n in names)
    count.pop("", None)
    shapes = sorted(((k, n) for k, n in count.items() if n >= SHAPE_MIN), key=lambda kv: (-kv[1], kv[0]))
    return {"state": "stated" if names else "empty", "reason": "", "files": len(names), "shapes": shapes[:SHAPE_TOP]}


# ---------------------------------------------------------------------- skills
def skill_state(count: int) -> str:
    return "over cap" if count > SKILL_CAP else "at cap" if count == SKILL_CAP else "under cap"


def skills_report(root: Path) -> dict:
    d = root / SKILLS_DIR
    names = sorted(p.parent.name for p in d.glob("*/SKILL.md")) if d.is_dir() else []
    draft_dirs = sorted(p.parent.name for p in (root / DRAFTS_DIR).glob("*/SKILL.md"))
    return {"count": len(names), "cap": SKILL_CAP, "state": skill_state(len(names)), "names": names,
            "drafts": draft_dirs}


# ---------------------------------------------------------------- draft check
def _frontmatter_keys(lines: list[str]) -> dict[str, str]:
    """Top-level `key: value` pairs; indented lines continue the previous value (folded, literal or plain)."""
    parts: dict[str, list[str]] = {}
    key = None
    for ln in lines:
        m = re.match(r"([A-Za-z0-9_-]+)\s*:\s*(.*)$", ln)
        if m:
            key = m.group(1)
            first = m.group(2).strip()
            parts[key] = [] if re.fullmatch(r"[>|][+-]?", first) else [first]
        elif key and ln[:1] in (" ", "\t") and ln.strip():
            parts[key].append(ln.strip())
    return {k: " ".join(v).strip().strip("'\"") for k, v in parts.items()}


def split_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return _frontmatter_keys(lines[1:i]), "\n".join(lines[i + 1:])
    return None, text


def _name_issues(name: str, dirname: str) -> list[str]:
    if not name:
        return ["name missing"]
    why = []
    if not re.fullmatch(r"[a-z0-9-]+", name) or len(name) > NAME_MAX:
        why.append("name must be lowercase letters, digits, hyphens, at most 64 characters")
    if name != dirname:
        why.append(f"name '{name}' does not equal its directory '{dirname}'")
    if name in RESERVED_NAMES:
        why.append(f"name '{name}' is reserved")
    return why


def _description_issues(desc: str) -> list[str]:
    if not desc.strip():
        return ["description missing or empty"]
    why = []
    if len(desc) > DESC_MAX:
        why.append(f"description is {len(desc)} characters (max 1024)")
    if desc.startswith(("I ", "You ")):
        why.append("description must be third person (starts with 'I ' or 'You ')")
    return why


def _cases_issues(cases: Path) -> list[str]:
    if not cases.is_file():
        return ["cases.md missing"]
    lines = cases.read_text(encoding="utf-8", errors="replace").split("\n")
    why = []
    n_cases = sum(1 for ln in lines if (m := CASE_LINE.match(ln)) and len(m.group(1).split()) >= CASE_WORDS_MIN)
    if n_cases < CASES_MIN:
        why.append(f"cases.md lists {n_cases} real cases with a date and {CASE_WORDS_MIN}+ words (need 3)")
    n_expected = sum(ln.count(EXPECTED_MARK) for ln in lines)
    if n_expected < CASES_MIN:
        why.append(f"cases.md has '{EXPECTED_MARK}' {n_expected} times (need 3)")
    return why


def _reference_issues(body: str) -> list[str]:
    why = []
    for target in re.findall(r"\]\(([^)\s]+)\)", body):
        t = target.split("#")[0]
        if not t or re.match(r"[a-z]+:", t) or t.startswith("/"):
            continue
        if len([p for p in t.replace("\\", "/").split("/") if p not in ("", ".")]) > MAX_REF_PARTS:
            why.append(f"reference '{target}' is deeper than one directory")
    return why


LOADING_KEY = "disable-model-invocation"


def live_loading(d: Path) -> bool | None:
    """None unless `d` is a draft folder whose name equals a live skill folder under .claude/skills/ whose SKILL.md
    is readable with frontmatter (a working copy). Then: does the LIVE skill set disable-model-invocation: true?
    Folder absent, SKILL.md unreadable or without frontmatter: None (a new draft, fails closed)."""
    if tuple(d.parent.parts[-len(DRAFTS_DIR.parts):]) != DRAFTS_DIR.parts:
        return None
    live = d.parents[len(DRAFTS_DIR.parts)] / SKILLS_DIR / d.name / "SKILL.md"
    try:
        fm, _ = split_frontmatter(live.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    return None if fm is None else fm.get(LOADING_KEY, "").lower() == "true"


def _check(d: Path, with_cases: bool) -> tuple[list[str], list[str]]:
    """(reasons, notes). A working copy of a live skill keeps the live loading setting: it is not failed for the
    missing key the live skill is excused from (NOTE instead), and may not drop a key the live skill has."""
    fm, body = split_frontmatter((d / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
    if fm is None:
        return ["no frontmatter"], []
    why = _name_issues(fm.get("name", ""), d.name) + _description_issues(fm.get("description", ""))
    n_lines = len(body.strip("\n").split("\n")) if body.strip() else 0
    if n_lines > BODY_MAX:
        why.append(f"body is {n_lines} lines (max 500)")
    if with_cases:
        why += _cases_issues(d / "cases.md")
    has_key = fm.get(LOADING_KEY, "").lower() == "true"
    live, notes = live_loading(d), []
    if live and not has_key:
        why.append(f"live skill sets {LOADING_KEY}: true, the working copy dropped it")
    text = IN_ORDER_TO.sub(" ", body + "\n" + fm.get("description", ""))
    if RISKY.search(text) and not has_key:
        if live is None:
            why.append("mentions push/merge/deploy/order/delete: frontmatter needs disable-model-invocation: true")
        elif not live:
            notes.append(f"NOTE {d.name}: working copy of a live skill, loading setting kept as live "
                         f"({LOADING_KEY} not added; the owner decides it)")
    return why + _reference_issues(body), notes


def check_draft(d: Path, with_cases: bool = True) -> list[str]:
    """Reasons the draft in directory `d` fails the standard (empty list = PASS). A live skill has no cases.md."""
    return _check(d, with_cases)[0]


def check_drafts_noted(root: Path) -> list[tuple[str, list[str], list[str]]]:
    base = root / DRAFTS_DIR
    found = sorted(base.glob("*/SKILL.md")) if base.is_dir() else []
    return [(p.parent.name, *_check(p.parent, True)) for p in found]


def check_drafts(root: Path) -> list[tuple[str, list[str]]]:
    return [(n, why) for n, why, _ in check_drafts_noted(root)]


# ------------------------------------------------------------- skills / evals
NOT_CASES = {"results", "mocks", "node_modules", "files"}
CASE_KEYS = ("schema_version", "name", "expected_outcome")
GRADERS_MIN = 3


def list_skill_dirs(root: Path, drafts: bool) -> list[Path]:
    base = root / (DRAFTS_DIR if drafts else SKILLS_DIR)
    return sorted(p.parent for p in base.glob("*/SKILL.md")) if base.is_dir() else []


def report_skills(root: Path, drafts: bool) -> list[str]:
    """One REPORT line per skill (or draft): line count and rule notes. Reported, never failed."""
    out = []
    for d in list_skill_dirs(root, drafts):
        try:
            n = len((d / "SKILL.md").read_text(encoding="utf-8", errors="replace").splitlines())
            notes = check_draft(d, with_cases=False)
        except OSError as e:
            n, notes = 0, [f"unreadable ({type(e).__name__})"]
        out.append(f"REPORT {d.name}: {n} lines" + (f"; notes: {'; '.join(notes)}" if notes else ""))
    return out


def _yaml_keys(f: Path) -> set[str]:
    return {m.group(1) for ln in f.read_text(encoding="utf-8", errors="replace").split("\n")
            if (m := re.match(r"([A-Za-z0-9_-]+)\s*:", ln))}


def _case_issues(case: Path) -> list[str]:
    why = []
    if not (case / "prompt.md").is_file():
        why.append(f"case {case.name}: prompt.md missing")
    yml = case / "case.yaml"
    if not yml.is_file():
        why.append(f"case {case.name}: case.yaml missing")
    else:
        try:
            missing = [k for k in CASE_KEYS if k not in _yaml_keys(yml)]
        except OSError as e:
            missing, why = [], [*why, f"case {case.name}: case.yaml unreadable ({type(e).__name__})"]
        if missing:
            why.append(f"case {case.name}: case.yaml lacks {', '.join(missing)}")
    gd = case / "graders"
    n = len(list(gd.glob("*.md"))) if gd.is_dir() else 0
    if n < GRADERS_MIN:
        why.append(f"case {case.name}: {n} grader files (need {GRADERS_MIN})")
    return why


def require_evals(root: Path, name: str, drafts: bool) -> tuple[bool, str]:
    """(ok, one PASS/FAIL line) for the case structure under <skill folder>/evals/ plus the draft rules."""
    d = root / (DRAFTS_DIR if drafts else SKILLS_DIR) / name
    where = f"{DRAFTS_DIR if drafts else SKILLS_DIR}/{name}"
    if not d.exists():
        return False, f"FAIL {name}: {where} not found"
    if not d.is_dir():
        return False, f"FAIL {name}: {where} is not a folder"
    why: list[str] = []
    notes: list[str] = []
    if (d / "SKILL.md").is_file():
        try:
            r, notes = _check(d, with_cases=False)
            why += r
        except OSError as e:
            why.append(f"SKILL.md unreadable ({type(e).__name__})")
    else:
        why.append("SKILL.md missing")
    ev = d / "evals"
    cases: list[Path] = []
    if not ev.exists():
        why.append("evals/ folder missing")
    elif not ev.is_dir():
        why.append("evals is not a folder")
    else:
        cases = sorted(p for p in ev.iterdir() if p.is_dir() and p.name not in NOT_CASES)
        if len(cases) < CASES_MIN:
            why.append(f"evals/ has {len(cases)} case folders (need {CASES_MIN})")
        for c in cases:
            why += _case_issues(c)
    if why:
        return False, f"FAIL {name}: " + "; ".join(why)
    return True, "\n".join([f"PASS {name}: {len(cases)} cases", *notes])


# ---------------------------------------------------------------------- report
def parse_ledger(root: Path) -> set[tuple[str, str]]:
    """(kind, shape) pairs reviewed and judged not a workflow; empty when the ledger file is absent."""
    f = root / LEDGER
    if not f.is_file():
        return set()
    out = set()
    for ln in f.read_text(encoding="utf-8", errors="replace").split("\n"):
        cells = _split_row(ln)
        if cells and len(cells) == LEDGER_COLUMNS and cells[1].lower() in ("commit", "file"):
            out.add((cells[1].lower(), cells[0].strip().lower()))
    return out


def scan(root: Path, now: datetime) -> dict:
    log = parse_log(root, now)
    git = git_sweep(root)
    files = files_sweep(root)
    skills = skills_report(root)
    reviewed = parse_ledger(root)
    git["shapes"] = [(s, n) for s, n in git["shapes"] if ("commit", s) not in reviewed]
    files["shapes"] = [(s, n) for s, n in files["shapes"] if ("file", s) not in reviewed]
    actionable = (log["unprocessed"] > 0 or log["unparsed"] > 0 or log["state"] in ("absent", "not found")
                  or bool(git["shapes"]) or bool(files["shapes"]) or bool(skills["drafts"])
                  or skills["state"] == "over cap")
    return {"log": log, "git": git, "files": files, "skills": skills, "unprocessed": actionable,
            "reviewed_shapes": len(reviewed), "old_new_rows": _old(log)}


def _old(log: dict) -> bool:
    age = log["oldest_new_days"]
    return bool(log["unprocessed"]) and age is not None and age > OLD_DAYS


def summary_line(rep: dict) -> str:
    log, git, sk = rep["log"], rep["git"], rep["skills"]
    if log["state"] in ("absent", "not found"):
        first = f"friction log {log['state']}"
    elif log["state"] == "empty":
        first = "friction log empty (0 rows)"
    else:
        oldest = f"oldest {log['oldest_new_days']} days; " if log["oldest_new_days"] is not None else ""
        unknown = f"; {log['unknown']} unknown status" if log["unknown"] else ""
        first = (f"{log['unprocessed']} log rows unprocessed ({oldest}"
                 f"{log['new_by_class'].get('repeat by hand', 0)} repeat by hand{unknown})")
        if log["unparsed"]:
            first += f", {log['unparsed']} unparsed rows"
    if git["state"] == "not available":
        shapes = f"commit shapes not available ({git['reason']})"
    else:
        part = f" (partial: {git['commits']} commits, {git['reason']})" if git["state"] == "partial" else ""
        shapes = f"{len(git['shapes'])} commit shapes repeated {SHAPE_MIN}+ times{part}"
    fl = rep["files"]
    fshapes = (f"file-name shapes not available ({fl['reason']})" if fl["state"] == "not available"
               else f"{len(fl['shapes'])} file-name shapes repeated {SHAPE_MIN}+ times")
    note = "" if sk["state"] == "under cap" else f" ({sk['state']})"
    tail = "Run the improve skill." if rep["unprocessed"] else "Nothing waiting."
    return (f"Workflow scan: {first}, {shapes}, {fshapes}, {len(sk['drafts'])} drafts awaiting the owner, "
            f"skills {sk['count']} of {sk['cap']}{note}. {tail}")


def human_table(rep: dict) -> str:
    log, git, sk = rep["log"], rep["git"], rep["skills"]
    out = [f"Friction log: {log['state']} ({log['rows']} rows)"]
    out.extend(f"  {k:<18}{log['by_status'].get(k, 0)}" for k in ("new", "recommended", "decided: do",
               "decided: not now", "done", "mitigated", "unknown status"))
    lines_note = f" (lines {log['unparsed_lines']})" if log["unparsed"] else ""
    out.append(f"  {'unparsed':<18}{log['unparsed']}{lines_note}")
    if log["new"]:
        out.append("New rows by class: " + ", ".join(f"{k} {v}" for k, v in sorted(log["new_by_class"].items())))
        undated = f" ({log['undated']} undated)" if log["undated"] else ""
        out.append(f"Oldest new row: {log['oldest_new_days']} days{undated}")
    if git["state"] == "not available":
        out.append(f"Commit shapes (30 days): not available ({git['reason']})")
    else:
        part = f" ({git['reason']}, {git['commits']} commits present)" if git["state"] == "partial" else ""
        out.append(f"Commit shapes (30 days, seen {SHAPE_MIN}+ times): {git['state']}{part}, "
                   f"{len(git['shapes'])} shapes")
        out.extend(f"  {n:>4}  {s}" for s, n in git["shapes"])
    fl = rep["files"]
    if fl["state"] == "not available":
        out.append(f"File-name shapes (docs/process): not available ({fl['reason']})")
    else:
        out.append(f"File-name shapes (docs/process, {fl['files']} files, seen {SHAPE_MIN}+ times): {fl['state']}, "
                   f"{len(fl['shapes'])} shapes")
        out.extend(f"  {n:>4}  {s}" for s, n in fl["shapes"])
    out.append(f"Reviewed ledger: {rep['reviewed_shapes']} shapes left out ({LEDGER})")
    out.append(f"Skills: {sk['count']} of {sk['cap']} ({sk['state']})")
    out.append(f"Drafts awaiting the owner: {len(sk['drafts'])}" + "".join(f"\n  {d}" for d in sk["drafts"]))
    out.append(summary_line(rep))
    return "\n".join(out)


def run_check_skills(root: Path, name: str | None, drafts: bool) -> int:
    if name:
        ok, line = require_evals(root, name, drafts)
        print(line)
        return 0 if ok else 1
    lines = report_skills(root, drafts)
    print("\n".join(lines) if lines else ("no drafts" if drafts else "no skills"))
    return 0


def run_check_drafts(root: Path) -> int:
    res = check_drafts_noted(root)
    if not res:
        print("no drafts")
        return 0
    for name, why, notes in res:
        print(f"PASS {name}" if not why else f"FAIL {name}: " + "; ".join(why))
        if not why:
            print(*notes, sep="\n", end="\n" if notes else "")
    return 1 if any(why for _, why, _ in res) else 0


def now_from_env() -> datetime:
    raw = os.environ.get("FRICTION_NOW")
    if not raw:
        return datetime.now(UTC)
    t = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.environ.get("CLAUDE_PROJECT_DIR") or str(Path(__file__).resolve().parents[2]))
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--summary", action="store_true")
    mode.add_argument("--json", action="store_true")
    mode.add_argument("--check-drafts", action="store_true")
    mode.add_argument("--check-skills", action="store_true")
    ap.add_argument("--require-evals", metavar="NAME")
    ap.add_argument("--drafts", action="store_true")
    args = ap.parse_args(argv)
    if (args.require_evals or args.drafts) and not args.check_skills:
        ap.error("--require-evals and --drafts need --check-skills")
    try:
        root = Path(args.root)
        if args.check_skills:
            return run_check_skills(root, args.require_evals, args.drafts)
        if args.check_drafts:
            return run_check_drafts(root)
        rep = scan(root, now_from_env())
        if args.summary:
            print(summary_line(rep))
        elif args.json:
            print(json.dumps(rep, indent=2, sort_keys=True))
        else:
            print(human_table(rep))
        return 0
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"workflow_scan failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
