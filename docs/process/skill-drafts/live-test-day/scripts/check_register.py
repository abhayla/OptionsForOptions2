#!/usr/bin/env python3
"""check_register.py <file>: fail any test-register row that has no CLOUD or PC ONLY class (cloud-first rule T1).

A register is a markdown table whose first column is the row id (for example TR-001). If the header has a
"Class" column, only that cell is read; otherwise the whole row is searched for the words CLOUD or PC ONLY.
Prints the count per class. Exit 0 when every row has a class, 1 when any row has none, 2 on a bad input.
Usage: python check_register.py <register.md> | --self-test
"""
import re
import sys

ID_RE = re.compile(r"^[A-Za-z]{1,6}-\d+[a-z]?$")  # row ids such as TR-001, D-14, T1-05
CLASS_RE = re.compile(r"\b(PC ONLY|CLOUD)\b")  # upper case only: rule T1 names the two classes


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def check(text):
    """Return (counts, unclassed ids) for a register text."""
    counts = {"CLOUD": 0, "PC ONLY": 0}
    missing = []
    class_col = None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cs = cells(line)
        if "Class" in cs:  # header row: remember the Class column
            class_col = cs.index("Class")
            continue
        if not cs or not ID_RE.match(cs[0]):
            continue  # separator row, prose, or a table without row ids
        area = cs[class_col] if class_col is not None and class_col < len(cs) else line
        found = CLASS_RE.search(area)
        if found:
            counts[found.group(1)] += 1
        else:
            missing.append(cs[0])
    return counts, missing


def self_test():
    ok = "| ID | Class | Step |\n|---|---|---|\n| TR-001 | CLOUD | a |\n| TR-002 | PC ONLY | b |\n"
    counts, missing = check(ok)
    assert counts == {"CLOUD": 1, "PC ONLY": 1} and missing == [], (counts, missing)
    bad = "| ID | Class | Step |\n|---|---|---|\n| TR-003 |  | CLOUD in step text |\n| TR-004 | cloud | x |\n"
    counts, missing = check(bad)
    assert missing == ["TR-003", "TR-004"], missing  # only the Class cell counts when the column exists
    noclass = "| ID | Step |\n|---|---|\n| T-1 | runs on PC ONLY data |\n| T-2 | plain |\n"
    counts, missing = check(noclass)
    assert counts["PC ONLY"] == 1 and missing == ["T-2"], (counts, missing)
    assert check("no table here") == ({"CLOUD": 0, "PC ONLY": 0}, [])
    print("self-test: PASS")


def main(argv):
    if argv == ["--self-test"]:
        self_test()
        return 0
    if len(argv) != 1:
        print("usage: check_register.py <register.md> | --self-test", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as fh:
            text = fh.read()
    except OSError as err:
        print(f"cannot read {argv[0]}: {err}", file=sys.stderr)
        return 2
    counts, missing = check(text)
    total = counts["CLOUD"] + counts["PC ONLY"] + len(missing)
    if total == 0:
        print(f"no register rows found in {argv[0]} (first column must be an id like TR-001)", file=sys.stderr)
        return 2
    print(f"rows {total}: CLOUD {counts['CLOUD']}, PC ONLY {counts['PC ONLY']}, no class {len(missing)}")
    if missing:
        print("FAIL: rows with no CLOUD or PC ONLY class: " + ", ".join(missing[:20]) + (" ..." if len(missing) > 20 else ""))
        return 1
    print("PASS: every row has a class")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
