#!/usr/bin/env python3
"""check_register.py <file>: fail any test-register row with no CLOUD or PC ONLY class, or a PC ONLY row with no reason.

Cloud-first rule T1: every check is classed CLOUD or PC ONLY, "with the reason in one phrase". A register is a markdown
table whose first column is the row id (for example TR-001). Class is read from the `Class` column when the header has
one (write `PC ONLY: needs the live feed`), else from anywhere in the row. A PC ONLY reason is the text after
`PC ONLY:` (or `PC ONLY -`), or a non-empty `Reason` column cell.
Prints the count per class. Exit 0 when every row passes, 1 when any row fails, 2 on a bad input.
--add-classes <map.tsv> <register.md> writes <register.md>.classed.md with Class and Proof level columns inserted after
the id column, from lines `id<TAB>class[<TAB>proof level]`; rows missing from the map stay empty and the checker
names them.
Usage: python check_register.py <register.md> | --add-classes <map.tsv> <register.md> | --self-test
"""
import re
import sys

ID_RE = re.compile(r"^[A-Za-z]{1,6}-\d+[a-z]?$")  # row ids such as TR-001, D-14, T1-05
CLASS_RE = re.compile(r"\b(PC ONLY|CLOUD)\b")  # upper case only: rule T1 names the two classes
REASON_RE = re.compile(r"PC ONLY\s*[:\-]\s*\S")  # the reason follows the class word
SHOW_IDS = 20  # ids listed per failure line
MAP_MIN, MAP_WITH_LEVEL = 2, 3  # cells in a class-map line: id and class, then the optional proof level
ADD_ARGS = 3  # --add-classes <map> <register>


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


def add_classes(text, mapping):
    """Insert Class and Proof level columns after the id column; rows missing from `mapping` get empty cells."""
    out = []
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        if not stripped.startswith("|"):
            out.append(line)
            continue
        parts = line.rstrip("\n").split("|")  # parts[0] is the text before the first bar
        first = parts[1].strip() if len(parts) > MAP_MIN else ""
        if first.lower() == "id":  # the header row
            parts[2:2] = [" Class ", " Proof level "]
        elif set(first) <= set("-: ") and first:
            parts[2:2] = ["---", "---"]
        elif ID_RE.match(first):
            klass, level = mapping.get(first, ("", ""))
            parts[2:2] = [f" {klass} ", f" {level} "]
        out.append("|".join(parts) + ("\n" if line.endswith("\n") else ""))
    return "".join(out)


def read_map(text):
    """Lines `id<TAB>class[<TAB>proof level]`; blank lines and lines starting with # are skipped."""
    mapping = {}
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = [c.strip() for c in line.split("\t")]
        if len(cols) < MAP_MIN:
            raise ValueError(f"class map line needs a tab between id and class: {line!r}")
        mapping[cols[0]] = (cols[1], cols[MAP_WITH_LEVEL - 1] if len(cols) >= MAP_WITH_LEVEL else "not yet")
    return mapping


def self_test():
    """Run the checker on small embedded registers. Return None when all is well, else the reason."""
    ok = "| ID | Class | Step |\n|---|---|---|\n| TR-001 | CLOUD | a |\n| TR-002 | PC ONLY: live feed | b |\n"
    bad = "| ID | Class | Step |\n|---|---|---|\n| TR-003 |  | CLOUD in step text |\n| TR-004 | cloud | x |\n"
    bare = "| ID | Class | Reason |\n|---|---|---|\n| T-1 | PC ONLY |  |\n| T-2 | PC ONLY | his real rows |\n"
    noclass = "| ID | Step |\n|---|---|\n| T-1 | PC ONLY: his data |\n| T-2 | plain |\n"
    plain = "| ID | Step |\n|---|---|\n| TR-001 | a |\n| TR-002 | b |\n"
    classed = add_classes(plain, read_map("TR-001\tCLOUD\nTR-002\tPC ONLY: live feed\tPC\n"))
    cases = [
        ("class column read", check(ok), ({"CLOUD": 1, "PC ONLY": 1}, [], [])),
        ("only the Class cell counts", check(bad)[1], ["TR-003", "TR-004"]),
        ("PC ONLY without reason", check(bare)[2], ["T-1"]),
        ("class read from the row when no Class column", check(noclass), ({"CLOUD": 0, "PC ONLY": 1}, ["T-2"], [])),
        ("no table", check("no table here"), ({"CLOUD": 0, "PC ONLY": 0}, [], [])),
        ("add-classes output passes the checker", check(classed), ({"CLOUD": 1, "PC ONLY": 1}, [], [])),
        ("add-classes leaves unmapped rows empty", check(add_classes(plain, {}))[1], ["TR-001", "TR-002"]),
    ]
    for name, got, want in cases:
        if got != want:
            return f"{name}: got {got!r}, wanted {want!r}"
    return None


def run_add_classes(map_path, register_path):
    try:
        with open(map_path, encoding="utf-8") as fh:
            mapping = read_map(fh.read())
        with open(register_path, encoding="utf-8") as fh:
            text = fh.read()
        dest = register_path + ".classed.md"
        with open(dest, "w", encoding="utf-8") as fh:
            fh.write(add_classes(text, mapping))
    except (OSError, ValueError) as err:
        print(f"cannot add classes: {err}", file=sys.stderr)
        return 2
    print(f"wrote {dest}: {len(mapping)} rows classed; run the checker on it")
    return 0


def run_check(path):
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as err:
        print(f"cannot read {path}: {err}", file=sys.stderr)
        return 2
    counts, no_class, no_reason = check(text)
    total = counts["CLOUD"] + counts["PC ONLY"] + len(no_class)
    if total == 0:
        print(f"no register rows found in {path} (first column must be an id like TR-001)", file=sys.stderr)
        return 2
    print(f"rows {total}: CLOUD {counts['CLOUD']}, PC ONLY {counts['PC ONLY']}, no class {len(no_class)}, "
          f"PC ONLY without reason {len(no_reason)}")
    for label, ids in (("no CLOUD or PC ONLY class", no_class), ("PC ONLY with no reason", no_reason)):
        if ids:
            print(f"FAIL: rows with {label}: " + ", ".join(ids[:SHOW_IDS]) + (" ..." if len(ids) > SHOW_IDS else ""))
    if no_class or no_reason:
        return 1
    print("PASS: every row has a class and every PC ONLY row has a reason")
    return 0


def main(argv):
    if argv == ["--self-test"]:
        reason = self_test()
        print("self-test: PASS" if reason is None else f"self-test: FAIL {reason}")
        return 0 if reason is None else 1
    if len(argv) == ADD_ARGS and argv[0] == "--add-classes":
        return run_add_classes(argv[1], argv[2])
    if len(argv) == 1:
        return run_check(argv[0])
    print("usage: check_register.py <register.md> | --add-classes <map.tsv> <register.md> | --self-test",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
