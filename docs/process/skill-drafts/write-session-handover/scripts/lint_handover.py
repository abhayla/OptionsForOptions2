#!/usr/bin/env python3
"""Lint one session handover file. Read-only.

Usage: lint_handover.py <file>      lint the file
       lint_handover.py --self-test

Checks (a failed check prints one line with the line number of the place it concerns):
  headings  each of DONE, PENDING, BLOCKED, PARKED, NEXT is a heading or a line label ("- NEXT: ...")
  parked    every item under PARKED names an issue (#123 or "issue 123"), in the item or in the PARKED heading
            itself ("## PARKED (issue 709; ...)"); "Nothing" is allowed. An item may instead say "no issue yet" when
            it, or the PARKED part as a whole, also names who files it ("the next session files them", "filed by the
            owner"); "no issue yet" with nobody named, or an item with neither, fails.
            A one-line "(a) ...; (b) ..." list is one item.
            A joint heading ("## 2. PARKED / BLOCKED") and a numbered heading ("## 3. NEXT") are recognised.
  next      NEXT holds at least one command in backticks or after "$ " (python, git, gh, pytest, bash, npm, ...)
Last line: "checks failed: N of 3". Exit 0 only when N is 0.
"""
from __future__ import annotations

import contextlib
import io
import re
import sys
import tempfile
from pathlib import Path

SECTIONS = ("DONE", "PENDING", "BLOCKED", "PARKED", "NEXT")
PREFIX = r"(?:#{1,6}\s*)?(?:[-*]\s+|\d+[.)]\s+)?\**"
NAME = r"(?:DONE|PENDING|BLOCKED|PARKED|NEXT)"
# one or more names joined by "/", "&", "and" or ",": "## 2. PARKED / BLOCKED"
LABEL = re.compile(r"^\s*" + PREFIX + r"(" + NAME + r"(?:\s*(?:/|&|,|\band\b)\s*\**" + NAME + r")*)\b\**[^\n]*$")
LETTERED = re.compile(r"(?:^|;)\s*\(?[a-z]\)\s")
ISSUE = re.compile(r"(?:#\d+|\bissues?\s+#?\d+|\bPRs?\s+#?\d+)", re.IGNORECASE)
NOISSUE = re.compile(r"\bno\s+(?:github\s+)?issues?\b|\bnot\s+(?:yet\s+)?filed\b|\bnone\s+filed\b", re.IGNORECASE)
# a named filer: "filed by X", or a subject then "files" / "will file" / "must file" ("the next session files them")
FILER = re.compile(r"\bfiled\s+by\s+\w+|\b(?!it\b|that\b|which\b|this\b|and\b|then\b|not\b|be\b|to\b)\w+\s+(?:files|will\s+file|must\s+file|should\s+file|has\s+to\s+file)\b", re.IGNORECASE)
NOTHING = re.compile(r"^\W*(nothing|none|no items?)\b", re.IGNORECASE)
CMD_WORDS = ("python", "python3", "git", "gh", "pytest", "bash", "sh", "npm", "npx", "make", "powershell", "pwsh")
CMD_TICK = re.compile(r"`([^`\n]+)`")
BULLET = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")
HEADING = re.compile(r"^#{1,6}\s")


def split_sections(lines: list[str]) -> dict[str, tuple[int, list[tuple[int, str]], str]]:
    """name -> (line number of its label, [(line number, text)] of its body, heading text).
    The first label of a name wins. A joint label ("PARKED / BLOCKED") gives every name the same body.
    The heading text is the label line when it is a markdown heading, else the part before the first ':'."""
    out: dict[str, tuple[int, list[tuple[int, str]], str]] = {}
    cur: list[str] = []
    for n, ln in enumerate(lines, 1):
        m = LABEL.match(ln)
        if m:
            names = re.findall(NAME, m.group(1))
            head = ln if HEADING.match(ln) else ln.split(":", 1)[0]
            rest = ""
            if not HEADING.match(ln) and ":" in ln:
                rest = ln.split(":", 1)[1].strip()
            fresh = [x for x in names if x not in out]
            for name in fresh:
                out[name] = (n, [(n, rest)] if rest else [], head)
            cur = fresh
            continue
        if HEADING.match(ln):
            cur = []
        else:
            for name in cur:
                out[name][1].append((n, ln))
    return out


def items(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Group body lines into items: a bullet or numbered line plus its continuation lines.
    A single inline line is split on ';'."""
    res: list[tuple[int, str]] = []
    for n, ln in body:
        if not ln.strip():
            continue
        if BULLET.match(ln) or not res:
            res.append((n, ln.strip()))
        else:
            res[-1] = (res[-1][0], res[-1][1] + " " + ln.strip())
    if (len(res) == 1 and ";" in res[0][1] and not NOTHING.match(res[0][1]) and not BULLET.match(body[0][1])
            and not LETTERED.search(res[0][1])):
        n, t = res[0]
        return [(n, p.strip()) for p in t.split(";") if p.strip()]
    return res


def has_command(text: str) -> bool:
    for span in CMD_TICK.findall(text):
        first = span.strip().split()[0] if span.strip() else ""
        if first in CMD_WORDS or first.startswith(("./", "scripts/", "tools/")) or re.match(r"[\w/.-]+\.(py|sh|ps1)$", first):
            return True
    return bool(re.search(r"(?m)^\s*\$\s+\S", text))


def lint(text: str) -> list[tuple[int, str, str]]:
    lines = text.split("\n")
    sec = split_sections(lines)
    fails: list[tuple[int, str, str]] = []
    missing = [s for s in SECTIONS if s not in sec]
    if missing:
        fails.append((1, "headings", "missing " + ", ".join(missing)))
    if "PARKED" in sec:
        covered = bool(ISSUE.search(sec["PARKED"][2]))
        whole = sec["PARKED"][2] + "\n" + "\n".join(t for _, t in sec["PARKED"][1])
        filer_named = bool(FILER.search(whole))
        for n, t in items(sec["PARKED"][1]):
            if covered or NOTHING.match(t) or ISSUE.search(t):
                continue
            if FILER.search(t) and not BULLET.match(t):
                continue  # a lead-in line saying who files the items below
            if NOISSUE.search(t):
                if filer_named or FILER.search(t):
                    continue
                fails.append((n, "parked", "says no issue yet but names nobody who files it: " + t[:60]))
                continue
            fails.append((n, "parked", "item names no issue: " + t[:70]))
    if "NEXT" in sec:
        hn, body, _ = sec["NEXT"]
        if not has_command("\n".join(t for _, t in body)):
            fails.append((hn, "next", "NEXT holds no command (put one in backticks)"))
    return fails


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    try:
        text = Path(argv[0]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"FAIL {argv[0]}:0: unreadable: {type(e).__name__}")
        print("checks failed: 3 of 3")
        return 2
    fails = lint(text)
    for n, check, why in fails:
        print(f"FAIL {argv[0]}:{n}: {check}: {why}")
    print(f"checks failed: {len({c for _, c, _ in fails})} of 3")
    return 0 if not fails else 1


GOOD = """# Handover

## DONE
- Built X (commit abc1234).

## PENDING
- Y.

## BLOCKED
- Nothing.

## PARKED
- Z not built, see #12.
  more words about it.
- Nothing else.

## NEXT
1. Run `python scripts/x.py` first.
"""


def self_test() -> int:
    ok = True

    def expect(name: str, text: str, want: set[str]) -> None:
        nonlocal ok
        got = {c for _, c, _ in lint(text)}
        if got != want:
            ok = False
            print(f"self-test {name}: want {sorted(want)} got {sorted(got)}")

    expect("good", GOOD, set())
    expect("no-parked-heading", GOOD.replace("## PARKED", "## LATER"), {"headings"})
    expect("parked-no-issue", GOOD.replace("see #12", "later"), {"parked"})
    expect("next-no-command", GOOD.replace("`python scripts/x.py`", "the script"), {"next"})
    expect("inline-form", "- DONE: a.\n- PENDING: b.\n- BLOCKED: c.\n- PARKED: z (#9); y (issue 4).\n- NEXT: run `git status`.\n", set())
    expect("inline-parked-bad", "- DONE: a.\n- PENDING: b.\n- BLOCKED: c.\n- PARKED: z (#9); y later.\n- NEXT: run `git status`.\n", {"parked"})
    expect("variant-headings", GOOD.replace("## BLOCKED", "## BLOCKED / WAITING ON THE OWNER").replace("## PARKED", "## PARKED (follow-ups)"), set())
    expect("empty", "", {"headings"})
    expect("numbered-and-joint", "## 1. DONE\n- a.\n## 2. PARKED / BLOCKED\n- z (#9).\n## PENDING\n- p.\n## 3. NEXT (in order)\n1. Run `git status`.\n", set())
    expect("joint-parked-bad", "## DONE\n- a.\n## PENDING\n- p.\n## 2. PARKED / BLOCKED\n- z later.\n## 3. NEXT (in order)\n1. Run `git status`.\n", {"parked"})
    expect("heading-names-issue", GOOD.replace("see #12", "later").replace("## PARKED", "## PARKED (issue 709; stored-data changes)"), set())
    expect("one-line-lettered-list", GOOD.replace("- Z not built, see #12.\n  more words about it.\n- Nothing else.", "(a) one thing; (b) another thing (#12); (c) a third"), set())
    expect("one-line-lettered-list-no-issue", GOOD.replace("- Z not built, see #12.\n  more words about it.\n- Nothing else.", "(a) one thing; (b) another thing; (c) a third"), {"parked"})
    expect("no-issue-yet-filer-in-item", GOOD.replace("see #12", "no issue yet, the owner files it"), set())
    expect("no-issue-yet-filer-in-part", GOOD.replace("- Z not built, see #12.", "The next session files them with gh.\n- Z not built, no issue yet."), set())
    expect("no-issue-yet-filed-by", GOOD.replace("see #12", "no issue yet; to be filed by the coordinator"), set())
    expect("no-issue-yet-nobody", GOOD.replace("see #12", "no issue yet, one is to be filed"), {"parked"})
    expect("neither-issue-nor-filer", GOOD.replace("see #12", "left for later; it files itself"), {"parked"})
    expect("next-prose-only", GOOD.replace("`python scripts/x.py`", "scripts/x.py"), {"next"})
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.md"
        f.write_text(GOOD.replace("see #12", "later"), encoding="utf-8")
        before = f.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = main([str(f)])
        if "checks failed: 1 of 3" not in out.getvalue():
            ok = False
            print("self-test file run: expected the count line")
        if rc != 1 or f.read_bytes() != before:
            ok = False
            print("self-test file run: expected exit 1 and an unchanged file")
    print("self-test: PASS" if ok else "self-test: FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
