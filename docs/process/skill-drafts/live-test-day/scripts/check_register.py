#!/usr/bin/env python3
"""check_register.py <file>: fail any test-register row with no CLOUD or PC ONLY class, or a PC ONLY row with no reason.

Cloud-first rule T1: every check is classed CLOUD or PC ONLY, "with the reason in one phrase". A register is a markdown
table whose first column is the row id (for example TR-001). Class is read from the `Class` column when the header has
one (write `PC ONLY: needs the live feed`), else from anywhere in the row. A PC ONLY reason is the text after
`PC ONLY:` (or `PC ONLY -`), or a non-empty `Reason` column cell.
Prints the count per class. Exit 0 when every row passes, 1 when any row fails, 2 on a bad input.
Usage: python check_register.py <register.md> | --self-test
"""
import re
import sys

ID_RE = re.compile(r"^[A-Za-z]{1,6}-\d+[a-z]?$")  # row ids such as TR-001, D-14, T1-05
CLASS_RE = re.compile(r"\b(PC ONLY|CLOUD)\b")  # upper case only: rule T1 names the two classes
REASON_RE = re.compile(r"PC ONLY\s*[:\-]\s*\S")  # the reason follows the class word


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def check(text):
    """Return (counts, ids with no class, PC ONLY ids with no reason)."""
    counts = {"CLOUD": 0, "PC ONLY": 0}
    no_class, no_reason = [], []
    class_col = reason_col = None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cs = cells(line)
        if "Class" in cs:  # header row: remember the Class and Reason columns
            class_col = cs.index("Class")
            reason_col = cs.index("Reason") if "Reason" in cs else None
            continue
        if not cs or not ID_RE.match(cs[0]):
            continue  # separator row, prose, or a table without row ids
        area = cs[class_col] if class_col is not None and class_col < len(cs) else line
        found = CLASS_RE.search(area)
        if not found:
            no_class.append(cs[0])
            continue
        counts[found.group(1)] += 1
        reason_cell = cs[reason_col] if reason_col is not None and reason_col < len(cs) else ""
        if found.group(1) == "PC ONLY" and not (REASON_RE.search(area) or reason_cell):
            no_reason.append(cs[0])
    return counts, no_class, no_reason


def self_test():
    ok = "| ID | Class | Step |\n|---|---|---|\n| TR-001 | CLOUD | a |\n| TR-002 | PC ONLY: live feed | b |\n"
    assert check(ok) == ({"CLOUD": 1, "PC ONLY": 1}, [], []), check(ok)
    bad = "| ID | Class | Step |\n|---|---|---|\n| TR-003 |  | CLOUD in step text |\n| TR-004 | cloud | x |\n"
    assert check(bad)[1] == ["TR-003", "TR-004"], check(bad)  # only the Class cell counts when the column exists
    bare = "| ID | Class | Reason |\n|---|---|---|\n| T-1 | PC ONLY |  |\n| T-2 | PC ONLY | his real rows |\n"
    assert check(bare)[2] == ["T-1"], check(bare)
    noclass = "| ID | Step |\n|---|---|\n| T-1 | PC ONLY: his data |\n| T-2 | plain |\n"
    assert check(noclass) == ({"CLOUD": 0, "PC ONLY": 1}, ["T-2"], []), check(noclass)
    assert check("no table here") == ({"CLOUD": 0, "PC ONLY": 0}, [], [])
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
    counts, no_class, no_reason = check(text)
    total = counts["CLOUD"] + counts["PC ONLY"] + len(no_class)
    if total == 0:
        print(f"no register rows found in {argv[0]} (first column must be an id like TR-001)", file=sys.stderr)
        return 2
    print(f"rows {total}: CLOUD {counts['CLOUD']}, PC ONLY {counts['PC ONLY']}, no class {len(no_class)}, "
          f"PC ONLY without reason {len(no_reason)}")
    for label, ids in (("no CLOUD or PC ONLY class", no_class), ("PC ONLY with no reason", no_reason)):
        if ids:
            print(f"FAIL: rows with {label}: " + ", ".join(ids[:20]) + (" ..." if len(ids) > 20 else ""))
    if no_class or no_reason:
        return 1
    print("PASS: every row has a class and every PC ONLY row has a reason")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
