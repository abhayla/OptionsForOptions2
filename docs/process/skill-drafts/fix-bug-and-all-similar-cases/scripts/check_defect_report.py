#!/usr/bin/env python3
"""check_defect_report.py <report file> [--root DIR] | --self-test

Last step of the fix-bug-and-all-similar-cases skill: reads the defect report and prints one line per rule broken.
Every FAIL line ends with the wording that passes. Exit 0 when there is no FAIL, 1 otherwise, 2 on a bad input.
The checker reads words, so it can be gamed; the report is still judged by a reader. Paths are looked up from --root
(default: the working directory, which must be the repository root).
"""
import os
import re
import sys
import tempfile

PARTS = (  # (key, heading pattern, heading wording that passes); the first pattern that matches a heading wins
    ("root", r"root", "## 1. Root cause"),
    ("proof", r"proof|real[- ]data", "## 5. Real-data proof"),
    ("detect", r"detect", "## 6. Detection"),
    ("test", r"test", "## 3. Failing test"),
    ("fix", r"\bfix", "## 4. Fix"),
    ("class", r"class", "## 2. Class and size"),
)
UNFINISHED = ("not yet", "cannot give", "did not list", "still to be read", "next command:")
HEADING = re.compile(r"^\s{0,3}(?:#{1,6}\s+|\*\*)(.{1,100})$")
PATH = re.compile(r"`([A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)+)(?::\d+(?:[-:]\d+)*)?`")
SPEC_ID = re.compile(r"\b(?:REQ|ADR|AC|OD|OQ)-\d+")
CMD = re.compile(r"\b(?:git\s+grep|grep|rg|git\s+ls-files|find|wc|python3?|pytest|sed|awk|ls)\b")
PRINTED = re.compile(
    r"(?:->|=>|→|printed|prints|output|result|counted|count)\W{0,12}(?:\w+\W{1,4}){0,3}?\d+|^\s*\d+\s*$",
    re.I | re.M,
)
LITERAL = re.compile(
    r"(?:assert|expect|asserts)[^\n]*?(?:['\"`‘“][^'\"`\n]{2,}['\"`’”]|(?<![\w\-])\d+(?:\.\d+)?\b)", re.I
)
WEAK = re.compile(r"(?:assert|expect|asserts)[^\n]*(?:not None|no error|nothing throws|does not throw|is available)", re.I)
TEST_FILE = re.compile(r"[\w./\-]*(?:test_[\w\-]+\.py|[\w\-]+\.(?:test|spec)\.(?:js|ts|mjs))")
COUNT = re.compile(r"\b\d+\s+(?:passed|failed|tests?|ok)\b|\bpassed\b", re.I)
EXPECTED = re.compile(r"(?:expect|value|shows?|reads?|equals?|=)[^\n]{0,80}(?:\d|['\"`‘“])", re.I)


def split_parts(text):
    """Return {key: section text} for each part heading found; a section runs to the next part heading."""
    found, order = {}, []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = HEADING.match(line)
        if not m:
            continue
        title = m.group(1).lower()
        for key, pat, _ in PARTS:
            if re.search(pat, title):
                if key not in found:
                    found[key] = i
                    order.append(i)
                break
    out = {}
    for key, start in found.items():
        later = [j for j in order if j > start]
        out[key] = "\n".join(lines[start + 1:(min(later) if later else len(lines))])
    return out


def suggest(root, rel):
    """A path from the root that ends the same way, if exactly one exists (so the fail line can print it)."""
    base = os.path.basename(rel)
    hits = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", ".venv")]
        if base in files or base in dirs:
            full = os.path.relpath(os.path.join(dirpath, base), root).replace(os.sep, "/")
            if full.endswith(rel):
                hits.append(full)
        if len(hits) > 1:
            return None
    return hits[0] if len(hits) == 1 else None


def check(text, root="."):
    fails = []

    def fail(rule, what, passes):
        fails.append((rule, f"FAIL {rule}: {what}. Passing wording: {passes}"))

    parts = split_parts(text)
    for key, _, wording in PARTS:
        if key not in parts:
            fail("parts", f"no heading for the {key} part", f"a heading line such as `{wording}`, and the part under it")
    low = text.lower()
    for phrase in UNFINISHED:
        if phrase in low:
            fail("unfinished", f"the report says \"{phrase}\"",
                 "fill the part: run the command, paste its line, and delete the placeholder")
    cls = parts.get("class", "")
    if "class" in parts:
        if not CMD.search(cls):
            fail("class-command", "the class part shows no command",
                 "`git grep -c \"<pattern>\" -- <folder> | wc -l` pasted in the class part")
        if not PRINTED.search(cls):
            fail("class-number", "the class part holds no number the command printed",
                 "`-> 11 (lines; grep -c counts lines, grep -l files)` right under the command")
        if not re.search(r"^\W*Siblings\W*:", cls, re.M | re.I):
            fail("siblings", "no `Siblings:` line in the class part",
                 "`Siblings: <name>, <name> - the same fault can reach <name> because <reason>`")
    seen = set()
    for line in text.splitlines():
        for m in PATH.finditer(line):
            rel = m.group(1)
            if rel in seen or rel.startswith(("http", "-")) or "*" in rel:
                continue
            seen.add(rel)
            if "." not in os.path.basename(rel) and not rel.startswith(("tests/", "backend/", "frontend/")):
                continue  # a division like a/b or a unit, not a path
            if os.path.exists(os.path.join(root, rel)) or re.search(r"\b(?:new file|will create|to be created)\b", line, re.I):
                continue
            near = suggest(root, rel)
            fail("path", f"`{rel}` does not exist from the repository root",
                 f"`{near}`" if near else
                 f"the full path from the root of a file that exists, or say \"new file\" on the line of `{rel}`")
    tst = parts.get("test", "")
    if "test" in parts:
        asserted = re.sub(r"predicted red:.*", "", tst, flags=re.I)  # the red line is not the expected value
        if not LITERAL.search(asserted):
            if WEAK.search(asserted):
                fail("test-weak", "the assert is on \"not None\" or \"no error\" only",
                     "assert the number or the text itself: `asserts total == 1275.5`")
            else:
                fail("test-literal", "the test part holds no asserted literal (a quoted text or a number in an assert)",
                     "`asserts label == \"<the spec's exact text>\"` or `asserts total == 1275.5`")
        if not SPEC_ID.search(tst) and "no spec line (searched:" not in tst.lower():
            fail("test-spec", "the test part names no spec line",
                 "`(REQ-nnn AC-n)` or `no spec line (searched: <the words you grepped>)`")
        if "red" not in tst.lower():
            fail("test-red", "the test part says nothing about red",
                 "`predicted red: <the line you expect>` in a desk task, or the red result you ran")
    prf = parts.get("proof", "")
    if "proof" in parts:
        fixtures = [p for p in PATH.findall(prf) if p.startswith("tests/fixtures/")]
        if not any(os.path.isfile(os.path.join(root, p)) for p in fixtures):
            fail("proof-fixture", "the proof part names no existing file under tests/fixtures/",
                 "`tests/fixtures/<folder>/<file>` found with `ls -R tests/fixtures`, and the value you expect in it")
        if not EXPECTED.search(prf):
            fail("proof-value", "the proof part gives no expected value", "`expected <literal read from that file>`")
        for line in prf.splitlines():
            plain = re.sub(r"^[\s>*\-\d.#]+", "", line).replace("**", "").strip().lower()
            if re.search(r"\blive\b|kite session|\bowner\b", plain) and not plain.startswith("optional second check"):
                fail("proof-live", f"a proof line leans on live data or the owner: \"{line.strip()[:60]}\"",
                     "start that line with `Optional second check:`; the proof itself is the recorded fixture")
    ex = [ln for ln in text.splitlines() if re.match(r"^\W*Existing check\W*:", ln, re.I)]
    if not ex:
        fail("existing-check", "no `Existing check:` line",
             "`Existing check: <one test file>, <its own result line>` or `Existing check: none (<why no test runs here>)`")
    elif not re.search(r":\s*none\s*\(", ex[0], re.I):
        if len(set(TEST_FILE.findall(ex[0]))) != 1 or not COUNT.search(ex[0]):
            fail("existing-check", "the `Existing check:` line must hold one test file and its own count",
                 "`Existing check: tests/test_x.py, 5 passed in 0.4s` (that file alone)")
    return fails


GOOD = """# Defect report

## 1. Root cause
The helper in `backend/x.py` judges the value before the slow read.

Existing check: `tests/test_x.py`, 5 passed in 0.4s. It calls run(); it never calls judge().

## 2. Class and size
Command: `git grep -c "judge(" -- backend | wc -l` -> 4 (files).
Siblings: a, b - the same fault reaches both.

## 3. Failing test
`tests/test_x.py` asserts value == 1275.5 per REQ-900 AC-2. predicted red: assert 0 == 1275.5.

## 4. Fix
One path.

## 5. Real-data proof
`tests/fixtures/f/frame.json` replayed through judge(); expected value 1275.5.
Optional second check: a live session on the owner's machine.

## 6. Detection
A scan test.
"""


def self_test():
    root = tempfile.mkdtemp(prefix="chk-")
    for rel in ("backend/x.py", "tests/test_x.py", "tests/fixtures/f/frame.json"):
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as fh:
            fh.write("x")
    rows = [  # (name, edit of GOOD, rule that must fire, or None for no FAIL at all)
        ("good", lambda t: t, None),
        ("part missing", lambda t: t.replace("## 6. Detection\nA scan test.\n", ""), "parts"),
        ("class no command",
         lambda t: t.replace('`git grep -c "judge(" -- backend | wc -l` -> 4 (files).', "about four."), "class-command"),
        ("class no number", lambda t: t.replace("-> 4 (files)", "(files)"), "class-number"),
        ("no siblings", lambda t: t.replace("Siblings:", "Others:"), "siblings"),
        ("path missing", lambda t: t.replace("`backend/x.py`", "`src/x.py`"), "path"),
        ("path new file ok", lambda t: t.replace("`backend/x.py`", "`backend/new_one.py` (new file)"), None),
        ("test no literal", lambda t: t.replace("asserts value == 1275.5", "asserts the value is right"), "test-literal"),
        ("test weak", lambda t: t.replace("asserts value == 1275.5", "asserts result is not None"), "test-weak"),
        ("test no spec", lambda t: t.replace("REQ-900 AC-2", "the brief"), "test-spec"),
        ("test spec none ok", lambda t: t.replace("REQ-900 AC-2", "no spec line (searched: total, clock)"), None),
        ("test no red", lambda t: t.replace("predicted red: assert 0 == 1275.5.", ""), "test-red"),
        ("proof fixture missing",
         lambda t: t.replace("tests/fixtures/f/frame.json", "tests/fixtures/f/gone.json"), "proof-fixture"),
        ("proof no value", lambda t: t.replace("; expected value 1275.5", ""), "proof-value"),
        ("proof live",
         lambda t: t.replace("replayed through judge();", "replayed through judge(); also a live feed check;"), "proof-live"),
        ("existing check missing",
         lambda t: t.replace("Existing check: `tests/test_x.py`, 5 passed in 0.4s.", "The check ran."), "existing-check"),
        ("existing check no count", lambda t: t.replace("5 passed in 0.4s", "it ran"), "existing-check"),
        ("existing check none ok",
         lambda t: t.replace("`tests/test_x.py`, 5 passed in 0.4s", "none (needs a database)"), None),
        ("unfinished", lambda t: t.replace("One path.", "not yet: next command"), "unfinished"),
    ]
    bad = 0
    for name, edit, want in rows:
        got = {r for r, _ in check(edit(GOOD), root)}
        ok = (not got) if want is None else (want in got)
        bad += not ok
        print(f"  {'ok   ' if ok else 'WRONG'} {name}: expected {want or 'no FAIL'}, got {sorted(got) or 'no FAIL'}")
    for _, msg in check(GOOD.replace("Siblings:", "Others:"), root):
        assert "Passing wording:" in msg, msg
    print("self-test: " + ("PASS" if not bad else f"FAIL ({bad} rows wrong)"))
    return 1 if bad else 0


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    root = "."
    if "--root" in argv:
        i = argv.index("--root")
        if i + 1 >= len(argv):
            print("--root needs a folder", file=sys.stderr)
            return 2
        root = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if len(argv) != 1 or not os.path.isfile(argv[0]):
        print("usage: check_defect_report.py <report file> [--root DIR] | --self-test", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as fh:
        fails = check(fh.read(), root)
    for _, msg in fails:
        print(msg)
    print(f"{len(fails)} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
