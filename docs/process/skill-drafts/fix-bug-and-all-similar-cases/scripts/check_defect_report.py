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
    ("detect", r"detect|caught|next one", "## 6. Detection"),
    ("test", r"test", "## 3. Failing test"),
    ("fix", r"\bfix", "## 4. Fix"),
    ("class", r"class", "## 2. Class and size"),
)
UNFINISHED = re.compile(r"^\W*(?:not yet\s*[:.]?\s*$|not yet:|next command:|TODO\b)", re.I)  # a line that STARTS with a placeholder
HEADING = re.compile(r"^\s{0,3}(?:#{1,6}\s+(.{1,100})|\*\*([^*:]{1,100})\*\*\s*)$")  # "## title" or a whole-line bold title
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
TEST_FILE = re.compile(r"[\w./\-]*(?:test_[\w\-]+\.py|[\w\-]+_test\.py|[\w\-]+\.(?:test|spec)\.(?:js|ts|mjs))")
TEST_DIR = re.compile(r"(?:^|/)tests?/")
NEW_FILE = re.compile(r"\b(?:new(?: test)? file|will create|to be created|to add|I would add|would create)\b", re.I)
BACKTICKED = re.compile(r"`([^`\n]+)`")
COUNT = re.compile(r"\b\d+\s+(?:passed|failed|tests?|ok)\b|\bpassed\b", re.I)
FIRST_SENTENCE = re.compile(r"^(.*?[.!?])(?:\s|$)", re.S)
FILE_NAME = re.compile(r"\.(?:py|js|ts|mjs|vue|json|md|txt|toml|ya?ml|sql|sh|html|css)$", re.I)  # a bare file name is no function
SENDER = re.compile(r"\b(?:server|backend|api|endpoint|payload|openapi|schema|serializer)\b", re.I)
RECEIVER = re.compile(r"\b(?:frontend|client|page|screen|card|vue|browser|reader|consumer)s?\b", re.I)
VERDICT = re.compile(r"\b(?:shows?|ignores?|ignored|does not show|not shown|handles?)\b", re.I)
READER = re.compile(r"\b(?:reads|renders|shows|calls|uses)\b", re.I)
LINEREF = re.compile(r"(?::\d+|\bline\s+\d+|\bL\d+)", re.I)
OUTPUT_WORD = re.compile(r"\b(?:render(?:s|ed|ing)?|serialis\w+|serializ\w+|every payload|each payload|output|response|body)\b", re.I)
EXPECTED = re.compile(r"(?:expect|value|shows?|reads?|equals?|=)[^\n]{0,80}(?:\d|['\"`‘“])", re.I)


def split_parts(text):
    """Return {key: section text} for each part heading found; a section runs to the next part heading."""
    found, order = {}, []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = HEADING.match(line)
        if not m:
            continue
        title = (m.group(1) or m.group(2)).lower()
        first = re.sub(r"^\s*\d+[.)]?\s*", "", title).split(" ")[0] if title.strip() else ""
        # the title's first word (after an optional number) routes before the substring search
        routed = next((key for key, pat, _ in PARTS if first and re.search(pat, first)), None)
        if routed is None:
            routed = next((key for key, pat, _ in PARTS if re.search(pat, title)), None)
        if routed is not None and routed not in found:
            found[routed] = i
            order.append(i)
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
    for line in text.splitlines():
        m = UNFINISHED.match(line)
        if m:
            fail("unfinished", f"a line starts with the placeholder \"{m.group(0).strip()}\"",
                 "fill the part: run the command, paste its line, and delete the placeholder")
            break
    for key, body in parts.items():
        if len(re.sub(r"\s", "", body)) < 20:
            fail("part-body", f"the {key} part holds under 20 characters", "write what you found, in a sentence or two")
    root_text = "\n".join(ln for ln in parts.get("root", "").splitlines() if not re.match(r"^\W*Existing check\W*:", ln, re.I))
    if "root" in parts and not PATH.search(root_text):
        fail("root-path", "the root-cause part names no file path in backticks",
             "`backend/<file>.py:<line>` where the fault is")
    if "root" in parts and PATH.search(root_text):
        m1 = FIRST_SENTENCE.match(re.sub(r"^(?:\d+[.)]|[-*+])\s+", "", root_text.strip()))
        first = m1.group(1) if m1 else root_text.strip()
        toks = [t for t in BACKTICKED.findall(first) if not PATH.fullmatch("`" + t + "`")]
        has_func = any(re.fullmatch(r"[A-Za-z_][\w.]*(?:\(.*\))?", t.strip()) and "/" not in t
                       and not FILE_NAME.search(t.strip()) for t in toks)
        if not PATH.search(first) or not has_func:
            fail("root-sentence", "the first sentence of the root cause does not hold both a backticked file path and the name of the function at fault",
                 "one sentence such as \"`parse_row()` in `backend/x.py` runs before `clock_now()` is read, so ...\" (path, function, and the call order when timing matters)")
    cls = parts.get("class", "")
    if "class" in parts:
        if not any(CMD.search(sp) for sp in BACKTICKED.findall(cls)):
            fail("class-command", "the class part shows no command in backticks",
                 "`git grep -c \"<pattern>\" -- <folder> | wc -l` pasted in the class part")
        if not PRINTED.search(cls):
            fail("class-number", "the class part holds no number the command printed",
                 "`-> 11 (lines; grep -c counts lines, grep -l files)` right under the command")
        if not re.search(r"^\W*Siblings\W*:", cls, re.M | re.I):
            fail("siblings", "no `Siblings:` line in the class part",
                 "`Siblings: <name>, <name> - the same fault can reach <name> because <reason>`")
    if "class" in parts:
        if SENDER.search(root_text) and RECEIVER.search(root_text) and not re.search(r"^\W*Interface\W*:\s*\S{3,}", cls, re.M | re.I):
            fail("class-interface", "the fault crosses a sender/receiver boundary but the class part has no `Interface:` line",
                 "`Interface: <what the sender sends>; receiving side: <every reader of every field of the same shape>` or `Interface: none (<why no boundary>)`")
        for row in cls.splitlines():
            if row.lstrip().startswith("|") and PATH.search(row) and not re.fullmatch(r"[\s|:\-]*", row) \
                    and (re.search(r":\d+", row) or READER.search(row)):
                if not VERDICT.search(row) or not LINEREF.search(row):
                    fail("member-verdict", f"a member table row has no render-site verdict with a line: \"{row.strip()[:60]}\"",
                         "end the row with `shows (path:line)`, `sets but does not show (path:line)` or `ignores on purpose (why)`, read at the render or use site")
                    break
    seen = set()
    for line in text.splitlines():
        for m in PATH.finditer(line):
            rel = m.group(1)
            if rel in seen or rel.startswith(("http", "-")) or "*" in rel:
                continue
            seen.add(rel)
            if "." not in os.path.basename(rel) and not rel.startswith(("tests/", "backend/", "frontend/")):
                continue  # a division like a/b or a unit, not a path
            if os.path.exists(os.path.join(root, rel)) or NEW_FILE.search(line):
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
        if not re.search(r"\bred\b", tst, re.I):
            fail("test-red", "the test part says nothing about red",
                 "`predicted red: <the line you expect>` in a desk task, or the red result you ran")
    prf = parts.get("proof", "")
    if "proof" in parts:
        fixtures = [p for p in PATH.findall(prf) if p.startswith("tests/fixtures/")]
        if not any(os.path.isfile(os.path.join(root, p)) for p in fixtures):
            fail("proof-fixture", "the proof part names no existing file in backticks under tests/fixtures/",
                 "`tests/fixtures/<folder>/<file>` found with `ls -R tests/fixtures`, and the value you expect in it")
        if not EXPECTED.search(prf):
            fail("proof-value", "the proof part gives no expected value", "`expected <literal read from that file>`")
        optional = False  # an "Optional second check:" paragraph is exempt up to the next blank line
        for line in prf.splitlines():
            plain = re.sub(r"^[\s>*\-\d.#]+", "", line).replace("**", "").strip().lower()
            if not plain:
                optional = False
                continue
            if plain.startswith("optional second check"):
                optional = True
            if optional:
                continue
            plain = BACKTICKED.sub(" ", plain)
            plain = re.sub(r"\b(?:no|not|never|without|nothing|none|n't)\b[^.;\n]{0,40}?\blive\b|live strategies|live[-_ ]feed adapter|\b[\w./-]*/live/[\w./-]*", " ", plain)
            if re.search(r"\blive\b|kite session", plain):
                fail("proof-live", f"a proof line leans on live data: \"{line.strip()[:60]}\"",
                     "start that line with `Optional second check:`; the proof itself is the recorded fixture")
    det = parts.get("detect", "")
    if "detect" in parts and not re.search(r"no detection change\s*:", det, re.I):
        if not OUTPUT_WORD.search(det):
            fail("detect-output", "the detection part never says it renders or serialises the outputs",
                 "the check renders or serialises every payload of the affected surfaces in the failing state and asserts the bad output never appears")
        if not re.search(r"^\W*(?:Would have caught|Surfaces caught)\W*:\s*\S{3,}", det, re.M | re.I):
            fail("detect-surfaces", "no `Would have caught:` line naming the surfaces",
                 "`Would have caught: <each affected surface by name> - <what the check shows on it>`")
    ex = [ln for ln in text.splitlines() if re.match(r"^\W*Existing check\W*:", ln, re.I)]
    if not ex:
        fail("existing-check", "no `Existing check:` line",
             "`Existing check: <one test file>, <its own result line>` or `Existing check: none (<why no test runs here>)`")
    elif not re.search(r":\s*none\s*\(", ex[0], re.I):
        files = set(TEST_FILE.findall(ex[0])) | {
            p for p in PATH.findall(ex[0]) if TEST_DIR.search(p) or re.search(r"(?:_test\.py|\.test\.ts|\.spec\.js)$", p)}
        if len(files) != 1 or not COUNT.search(ex[0]):
            fail("existing-check", "the `Existing check:` line must hold one test file and its own count",
                 "`Existing check: tests/test_x.py, 5 passed in 0.4s` (that file alone)")
    return fails


GOOD = """# Defect report

## 1. Root cause
`round_value()` in `backend/x.py` rounds the value before it is summed.

Existing check: `tests/test_x.py`, 5 passed in 0.4s. It calls run(); it never calls round_value().

## 2. Class and size
Command: `git grep -c "round_value(" -- backend | wc -l` -> 4 (files).
Siblings: a, b - the same fault reaches both.

## 3. Failing test
`tests/test_x.py` asserts value == 1275.5 per REQ-900 AC-2. predicted red: assert 0 == 1275.5.

## 4. Fix
One path for every caller, through the helper.

## 5. Real-data proof
`tests/fixtures/f/frame.json` replayed through round_value(); expected value 1275.5.
Optional second check: a live session on the owner's machine.

## 6. Detection
A scan test renders the output of every caller in the failing state and asserts the bad value never appears.
Would have caught: caller a, caller b - each showed the rounded value.
"""


def self_test():
    with tempfile.TemporaryDirectory(prefix="chk-") as root:
        return _self_test(root)


def _self_test(root):
    for rel in ("backend/x.py", "tests/test_x.py", "tests/fixtures/f/frame.json", "tests/unit/checks.py", "pkg/x_test.py",
                "tests/fixtures/f/live_frame.json", "frontend/src/components/live/PlanCard.vue"):
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as fh:
            fh.write("x")
    rows = [  # (name, edit of GOOD, rule that must fire, or None for no FAIL at all)
        ("good", lambda t: t, None),
        ("part missing", lambda t: t.split("## 6. Detection")[0], "parts"),
        ("class no command",
         lambda t: t.replace('`git grep -c "round_value(" -- backend | wc -l` -> 4 (files).', "about four."), "class-command"),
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
         lambda t: t.replace("replayed through round_value();", "replayed through round_value(); also a live feed check;"), "proof-live"),
        ("existing check missing",
         lambda t: t.replace("Existing check: `tests/test_x.py`, 5 passed in 0.4s.", "The check ran."), "existing-check"),
        ("existing check no count", lambda t: t.replace("5 passed in 0.4s", "it ran"), "existing-check"),
        ("existing check none ok",
         lambda t: t.replace("`tests/test_x.py`, 5 passed in 0.4s", "none (needs a database)"), None),
        ("unfinished", lambda t: t.replace("One path for every caller, through the helper.", "not yet: next command"), "unfinished"),
        ("unfinished TODO", lambda t: t.replace("One path for every", "TODO one path for every"), "unfinished"),
        ("unfinished did-not-list ok", lambda t: t.replace("One path", "The grep did not list any test of the adjustment routes. One path"), None),
        ("unfinished cannot-yet ok", lambda t: t.replace("One path", "The page cannot yet render the label. One path"), None),
        ("proof live feed", lambda t: t.replace("Optional second", "Proof: run it against the live feed.\n\nOptional second"), "proof-live"),
        ("proof live backticked ok",
         lambda t: t.replace("Optional second", "Also `tests/fixtures/f/live_frame.json` read.\n\nOptional second"), None),
        ("proof no live ok", lambda t: t.replace("Optional second", "No live feed is used.\n\nOptional second"), None),
        ("proof Live Strategies ok",
         lambda t: t.replace("Optional second", "It is the Live Strategies card path.\n\nOptional second"), None),
        ("proof live folder path ok",
         lambda t: t.replace("Optional second", "Read `frontend/src/components/live/PlanCard.vue` first.\n\nOptional second"), None),
        ("proof owner word ok", lambda t: t.replace("Optional second", "It shows the same figure the owner saw.\n\nOptional second"), None),
        ("proof optional paragraph ok",
         lambda t: t.replace("a live session on", "a live session\nwith the live broker feed on"), None),
        ("bold heading line", lambda t: t.replace("## 5. Real-data proof", "**5. Real-data proof**"), None),
        ("bold line with colon is no heading",
         lambda t: t.replace("One path for every", "**Real-data note:** one path for every"), None),
        ("detect heading caught", lambda t: t.replace("## 6. Detection", "## 6. How the next one is caught"), None),
        ("new test file ok", lambda t: t.replace("`backend/x.py`", "`backend/new_one.py` (new test file)"), None),
        ("I would add ok", lambda t: t.replace("`backend/x.py`", "I would add `backend/new_one.py`"), None),
        ("existing check tests folder ok",
         lambda t: t.replace("`tests/test_x.py`, 5 passed", "`tests/unit/checks.py`, 5 passed"), None),
        ("existing check _test.py ok", lambda t: t.replace("`tests/test_x.py`, 5 passed", "`pkg/x_test.py`, 5 passed"), None),
        ("part body thin", lambda t: t.replace("One path for every caller, through the helper.", "Done."), "part-body"),
        ("class command not in backticks",
         lambda t: t.replace('`git grep -c "round_value(" -- backend | wc -l`', 'git grep -c "round_value(" -- backend | wc -l'),
         "class-command"),
        ("test red as substring", lambda t: t.replace("predicted red: assert 0 == 1275.5.", "It was ignored."), "test-red"),
        ("sl 5a does not use live ok", lambda t: t.replace("Optional second", "The proof does not use live data; it reads the recorded frame.\n\nOptional second"), None),
        ("sl 5a not against a live feed ok", lambda t: t.replace("Optional second", "It runs offline against the recorded frame, not against a live feed.\n\nOptional second"), None),
        ("sl 5a nothing touches live ok", lambda t: t.replace("Optional second", "Nothing here touches the live feed.\n\nOptional second"), None),
        ("sl 5a live-feed adapter ok", lambda t: t.replace("Optional second", "The live-feed adapter is untouched; the recorded frame is the proof.\n\nOptional second"), None),
        ("sl 5a bare live folder path ok", lambda t: t.replace("Optional second", "See frontend/src/components/live/PlanCard.vue for the card.\n\nOptional second"), None),
        ("sl 5a proof live feed still fails", lambda t: t.replace("Optional second", "Proof: run it against the live feed.\n\nOptional second"), "proof-live"),
        ("sl 5b not yet covered ok", lambda t: t.replace("One path", "Not yet covered by any test: the label is picked from the plan. One path"), None),
        ("sl 5b wrapped not yet ok", lambda t: t.replace("One path for every caller,", "One path for every caller;\nnot yet read wins over the rest,"), None),
        ("sl 5b bare not yet fails", lambda t: t.replace("One path for every caller, through the helper.", "not yet"), "unfinished"),
        ("sl 5b Not yet colon fails", lambda t: t.replace("One path for every caller, through the helper.", "Not yet:"), "unfinished"),
        ("sl 5b next command fails", lambda t: t.replace("One path for every caller, through the helper.", "next command: grep"), "unfinished"),
        ("sl 5c long class heading routes to class",
         lambda t: t.replace("## 2. Class and size", "## 2. Class and size of the root cause"), None),
        ("sl 5c long class heading keeps root",
         lambda t: t.replace("## 2. Class and size", "## 2. Class and size of the root cause").replace("## 1. Root cause\n", "## 1. Cause\n"), "parts"),
        ("root first sentence no function", lambda t: t.replace("`round_value()` in `backend/x.py`", "The helper in `backend/x.py`"), "root-sentence"),
        ("root function after first sentence still fails",
         lambda t: t.replace("`round_value()` in `backend/x.py` rounds", "The summing step in `backend/x.py` rounds").replace("summed.", "summed. See `round_value()`."), "root-sentence"),
        ("root function word ok", lambda t: t.replace("`round_value()` in", "The `round_value` function in"), None),
        ("interface fault without Interface line",
         lambda t: t.replace("rounds the value", "rounds the value the server sends to each page"), "class-interface"),
        ("interface fault with Interface line ok",
         lambda t: t.replace("rounds the value", "rounds the value the server sends to each page").replace("Siblings:", "Interface: every field of the payload; receiving side: each page.\nSiblings:"), None),
        ("interface none ok",
         lambda t: t.replace("rounds the value", "rounds the value the server sends to each page").replace("Siblings:", "Interface: none (one process).\nSiblings:"), None),
        ("member row without verdict",
         lambda t: t.replace("Siblings:", "| `backend/x.py` | reads at 3 | yes |\nSiblings:"), "member-verdict"),
        ("member row with render verdict ok",
         lambda t: t.replace("Siblings:", "| `backend/x.py:3` | sets but does not show (`tests/test_x.py:9`) |\nSiblings:"), None),
        ("detect no output word", lambda t: t.replace("renders the output of", "walks"), "detect-output"),
        ("detect no surfaces line", lambda t: t.replace("Would have caught: caller a", "Callers: caller a"), "detect-surfaces"),
        ("detect none ok", lambda t: t.replace("A scan test renders the output of every caller in the failing state and asserts the bad value never appears.\nWould have caught: caller a, caller b - each showed the rounded value.", "No detection change: the class is closed."), None),
        ("root function bare name ok", lambda t: t.replace("`round_value()` in", "`round_value` in"), None),
        ("root list marker number ok", lambda t: t.replace("`round_value()` in `backend/x.py` rounds", "1. `round_value()` in `backend/x.py` rounds"), None),
        ("root list marker dash ok", lambda t: t.replace("`round_value()` in `backend/x.py` rounds", "- `round_value` in `backend/x.py` rounds"), None),
        ("root bare file name is no function", lambda t: t.replace("`round_value()` in `backend/x.py`", "The code in `backend/x.py` and `x.py`"), "root-sentence"),
        ("member plain count table ok", lambda t: t.replace("Siblings:", "| `backend/x.py` | 3 | 4 |\nSiblings:"), None),
        ("member reader word no line fails", lambda t: t.replace("Siblings:", "| `backend/x.py` | reads it | yes |\nSiblings:"), "member-verdict"),
        ("member line ref no verdict fails", lambda t: t.replace("Siblings:", "| `backend/x.py:3` | 4 |\nSiblings:"), "member-verdict"),
        ("detect response word ok", lambda t: t.replace("renders the output of", "walks the response of"), None),
        ("detect body word ok", lambda t: t.replace("renders the output of", "walks the body of"), None),
        ("root without path", lambda t: t.replace("`round_value()` in `backend/x.py`", "`round_value()`"), "root-path"),
    ]
    bad = 0
    for name, edit, want in rows:
        got = {r for r, _ in check(edit(GOOD), root)}
        ok = (not got) if want is None else (want in got)
        bad += not ok
        print(f"  {'ok   ' if ok else 'WRONG'} {name}: expected {want or 'no FAIL'}, got {sorted(got) or 'no FAIL'}")
    for _, msg in check(GOOD.replace("Siblings:", "Others:"), root):
        assert "Passing wording:" in msg, msg
    for rule, msg in check(GOOD.replace("tests/fixtures/f/frame.json", "tests/fixtures/f/gone.json"), root):
        if rule == "proof-fixture":
            if "in backticks" not in msg:
                bad += 1
                print("  WRONG fixture FAIL text lacks \"in backticks\"")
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
