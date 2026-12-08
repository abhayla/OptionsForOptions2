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
  next      the first item under NEXT (or the first fenced block) is a command in backticks or after "$ " (python,
            git, gh, pytest, bash, npm, patch, ...), with nothing above it: a lead-in line or a decision first fails.
            The command holds no placeholder (<like this>), no "../" folder, no /tmp or /var/tmp path, no drive letter.
  remainder every item in any part that holds the word PARTIAL names "#N" (or "issue N"), or says "no issue yet"
            with a named filer; a filer or issue number in the PARKED heading covers the items under it
  pr        every pull request the note names has a line "PR #N: open | merged | closed (how seen); waits for:
            <check name | the record does not say which check>" ("waits for: nothing" when merged)
  ids       no 7-character commit id in the text; the header's "Head" line holds an id of 9 or more characters
            A file under 400 bytes prints a WARN line (a pointer is not a note); the WARN does not count.
Every FAIL line ends with "Passes with: ..." giving wording that passes.
Last line: "checks failed: N of 6". Exit 0 only when N is 0.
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
FILER = re.compile(r"\bfiled\s+by\s+\w+|\b(?!it\b|that\b|which\b|this\b|and\b|then\b|not\b|be\b|to\b|need\b|needs\b|want\b|have\b|how\b|where\b|when\b)\w+\s+(?:files|will\s+file|must\s+file|should\s+file|has\s+to\s+file|to\s+file)\b", re.IGNORECASE)
NOTHING = re.compile(r"^\W*(nothing|none|no items?)\b", re.IGNORECASE)
CMD_WORDS = ("python", "python3", "git", "gh", "pytest", "bash", "sh", "npm", "npx", "make", "powershell",
             "pwsh", "patch")
PLACEHOLDER = re.compile(r"<[A-Za-z][A-Za-z0-9 _-]*>")
BAD_PATH = re.compile(r"\.\./|(?:^|[\s\"'=:])/(?:var/)?tmp\b|\b[A-Za-z]:[\\/]"
                      r"|(?:^|[\s\"'=:])(?:/home/|/Users/|/root/|~(?:/|\s|$))|\$[A-Za-z_{(]")
DECISION = re.compile(r"\b(?:decide|decides|choose|pick|ask|confirm|whether|then|after|once|if|before|agree|approve)\b",
                      re.IGNORECASE)
PLAIN_WORD = re.compile(r"^[a-z][a-z0-9_.+-]*$")
NOT_COMMANDS = {"the", "a", "an", "this", "that", "it", "these", "those", "your", "my", "our", "its", "any", "each",
                "all", "some", "no", "not", "one", "scope", "decision", "owner", "item", "step", "next"}
PARTIAL = re.compile(r"\b(?i:PARTIAL(?:LY)?)\b")
NEGATED = re.compile(r"(?:\bnot|\bno\s+longer)\s+$", re.IGNORECASE)
NOT_ISSUE = re.compile(r"\b(?:PRs?|pull\s+requests?|steps?)\s+#?\d+(?:\s*(?:,|/|and|&)\s*#?\d+)*", re.IGNORECASE)
REAL_ISSUE = re.compile(r"#\d+|\bissues?\s+#?\d+", re.IGNORECASE)
PR_LIST = re.compile(r"\b(?:PRs?|pull\s+requests?)\s+#?\d+(?:\s*(?:,|/|and|&)\s*#?\d+)*|pull/(\d+)|\(#(\d+)\)",
                     re.IGNORECASE)
PR_LINE = re.compile(r"\bPR[ \t]+#?(\d+)[ \t]*:[ \t]*(open|merged|closed)\b[^\n]*?;[ \t]*waits[ \t]+for[ \t]*:[ \t]*([^\n]*)",
                     re.IGNORECASE)
RECORD_SILENT = "the record does not say which check"
GENERIC_WORDS = {"green", "check", "checks", "the", "all", "ci", "its", "it", "their", "merges", "merge", "on", "when",
                 "are", "is", "pass", "passes", "passing", "passed", "to", "be", "for", "and", "a", "of", "tests",
                 "test", "build", "builds", "pipeline", "workflow", "workflows", "run", "runs", "finish", "finishes"}
SMALL_FILE = 400
HEX_ID = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{6,7}\b", re.IGNORECASE)
FLOAT_TOKEN = re.compile(r"\d+e\d+", re.IGNORECASE)
VAGUE = {"green", "passing", "everything", "approval"}
HEAD_LINE = re.compile(r"\bHead\b[^\n]*", re.IGNORECASE)
FENCE = re.compile(r"^\s*(?:```|~~~)")
CMD_TICK = re.compile(r"`([^`\n]+)`")
BULLET = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")
HEADING = re.compile(r"^#{1,6}\s")


def split_sections(lines: list[str]) -> dict[str, tuple[int, list[tuple[int, str]], str]]:
    """name -> (line number of its label, [(line number, text)] of its body, heading text).
    The first label of a name wins. A joint label ("PARKED / BLOCKED") gives every name the same body.
    The heading text is the label line when it is a markdown heading, else the part before the first ':'."""
    out: dict[str, tuple[int, list[tuple[int, str]], str]] = {}
    cur: list[str] = []
    in_fence = False
    for n, ln in enumerate(lines, 1):
        if FENCE.match(ln):
            in_fence = not in_fence
        elif in_fence:  # a "# comment" line inside a fenced block is not a heading
            for name in cur:
                out[name][1].append((n, ln))
            continue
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
    indent = 0
    for n, ln in body:
        if not ln.strip():
            continue
        here = len(ln) - len(ln.lstrip())
        starts = (BULLET.match(ln) and (not res or here <= indent)) or ln.lstrip().startswith("|")
        if starts or not res:
            res.append((n, ln.strip()))
            indent = here
        else:
            res[-1] = (res[-1][0], res[-1][1] + " " + ln.strip())
    if (len(res) == 1 and ";" in res[0][1] and not res[0][1].startswith("|") and not NOTHING.match(res[0][1]) and not BULLET.match(body[0][1])
            and not LETTERED.search(res[0][1])):
        n, t = res[0]
        return [(n, p.strip()) for p in t.split(";") if p.strip()]
    return res


def is_command_span(span: str) -> bool:
    """A command word (any plain lowercase word that is not English filler) or a path as the first token."""
    toks = span.strip().split()
    if not toks:
        return False
    first = toks[0]
    if first in CMD_WORDS or first.startswith(("./", "scripts/", "tools/", "/", "~")):
        return True
    if "/" in first or re.match(r"[\w/.-]+\.(py|sh|ps1)$", first):
        return True
    return bool(PLAIN_WORD.match(first)) and first not in NOT_COMMANDS and (len(toks) > 1 or first in KNOWN_ONE_WORD)


KNOWN_ONE_WORD = {"ls", "pwd", "ruff", "pytest", "make", "git", "gh", "cd", "env", "date", "whoami", "uv"}


def has_command(text: str) -> bool:
    if any(is_command_span(span) for span in CMD_TICK.findall(text)):
        return True
    return bool(re.search(r"(?m)^\s*\$\s+\S", text))


def lead_problem(span: str) -> bool:
    """True when words before the first backticked command make item 1 a decision, not a command."""
    m = CMD_TICK.search(span)
    if not m:
        return False
    prefix = re.sub(r"^\s*(?:[-*]|\d+[.)])?\s*(?:\*\*[^*]*\*\*:?)?", "", span[: m.start()])
    return bool(DECISION.search(prefix)) or len(prefix.split()) > 8


def first_command_problem(body: list[tuple[int, str]]) -> str | None:
    """None when item 1 of NEXT (or the first fenced block) is a clean command; else why it is not."""
    lines = [(n, ln) for n, ln in body if ln.strip()]
    if not lines:
        return "NEXT is empty. Passes with: `1. Run `git status` ...` (a whole command in backticks as item 1)"
    if FENCE.match(lines[0][1]):
        inner = []
        for _, ln in lines[1:]:
            if FENCE.match(ln):
                break
            if ln.strip() and not ln.strip().startswith("#"):
                inner.append(ln.strip())
        first = re.sub(r"^\$\s+", "", inner[0]) if inner else ""
        span = first
        probe = "`" + first + "`" if first else ""
    else:
        first_line = lines[0][1]
        span = first_line.strip()
        if (len(lines) > 1 and FENCE.match(lines[1][1]) and not CMD_TICK.search(span)
                and len(lines[1][1]) - len(lines[1][1].lstrip()) > len(first_line) - len(first_line.lstrip())):
            for _, ln in lines[2:]:  # an indented fence belongs to its item: its first command is the item's command
                if FENCE.match(ln):
                    break
                if ln.strip() and not ln.strip().startswith("#"):
                    span += " `" + re.sub(r"^\$\s+", "", ln.strip()) + "`"
                    break
            lines = lines[:1]
        for _, ln in lines[1:]:
            if BULLET.match(ln) or FENCE.match(ln):
                break
            span += " " + ln.strip()
        probe = span
    if not FENCE.match(lines[0][1]) and lead_problem(span):
        return ("item 1 under NEXT opens with a decision before its command. Passes with: "
                "`1. Run `git status` ...`, the command first; the decision goes under BLOCKED")
    if not has_command(probe):
        return ("item 1 under NEXT holds no command (a lead-in line or a decision comes first). Passes with: "
                "`1. Run `git status` ...`, the command in backticks as the first line under NEXT; "
                "the decision goes under BLOCKED")
    cmds = CMD_TICK.findall(span) if not FENCE.match(lines[0][1]) else [span]
    for c in cmds:
        c_open = re.sub(r"\"[^\"]*\"|'[^']*'", "", c)  # a quoted pattern such as "<div>" is not a placeholder
        if PLACEHOLDER.search(c_open):
            return ("the first command holds a placeholder " + PLACEHOLDER.search(c_open).group(0)
                    + ". Passes with: a command that runs as written, or item 1 `git worktree list` to find the folder")
        if BAD_PATH.search(c):
            return ("the first command names a folder you did not see this turn or a session-only path (../, /tmp, "
                    "/var/tmp, /home/..., ~/..., $VAR, drive letter). Passes with: a path from the repository root, checked with `ls`")
    return None


def lint(text: str) -> list[tuple[int, str, str]]:
    lines = text.split("\n")
    sec = split_sections(lines)
    fails: list[tuple[int, str, str]] = []
    missing = [s for s in SECTIONS if s not in sec]
    if missing:
        fails.append((1, "headings", "missing " + ", ".join(missing) + ". Passes with: a heading or a line label for "
                      "each, such as `## NEXT` or `- NEXT: run ...`"))
    if "PARKED" in sec:
        covered = bool(ISSUE.search(sec["PARKED"][2]) or FILER.search(sec["PARKED"][2]))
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
                fails.append((n, "parked", "says no issue yet but names nobody who files it: " + t[:60]
                              + ". Passes with: `no issue yet; the next session files it` or `#N`"))
                continue
            fails.append((n, "parked", "item names no issue: " + t[:70]
                          + ". Passes with: `#N` in the item, or `no issue yet; <who> files it`"))
    if "NEXT" in sec:
        hn, body, _ = sec["NEXT"]
        why = first_command_problem(body)
        if why:
            fails.append((hn, "next", why))
    fails.extend(remainder_fails(sec))
    fails.extend(pr_fails(text))
    fails.extend(id_fails(text))
    return fails


def has_issue(text: str) -> bool:
    """An issue number: #N or "issue N", not "PR #N" and not "step #N"."""
    return bool(REAL_ISSUE.search(NOT_ISSUE.sub("", text)))


def is_partial(text: str) -> bool:
    """PARTIAL or PARTIALLY, unless the word before it is "not" or "no longer"."""
    return any(not NEGATED.search(text[: m.start()]) for m in PARTIAL.finditer(text))


def remainder_fails(sec: dict[str, tuple[int, list[tuple[int, str]], str]]) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    seen: set[int] = set()
    for name, (_, body, head) in sec.items():
        covered = name == "PARKED" and bool(has_issue(head) or FILER.search(head))
        for n, t in items(body):
            if n in seen or not is_partial(CMD_TICK.sub("", t)):
                continue
            seen.add(n)
            if covered or has_issue(t) or (NOISSUE.search(t) and FILER.search(t)):
                continue
            out.append((n, "remainder", "a PARTIAL item names no issue: " + t[:60]
                        + ". Passes with: `#N` in the same item, or `no issue yet; <who> files it; title ...`"))
    return out


def named_check(state: str, waits: str) -> bool:
    """True when the "waits for:" field names a check (or says the record does not), not just green / CI / nothing."""
    w = waits.strip().rstrip(".").strip().lower()
    if w.startswith(RECORD_SILENT):
        return True
    if w.startswith("nothing"):
        return state.lower() != "open"
    words = re.findall(r"[a-z0-9_]+", w)
    if not any(x not in GENERIC_WORDS for x in words):
        return False
    if len(words) <= 4 and VAGUE & set(words) and "`" not in waits and not any(re.search(r"[_.\d-]", x) for x in w.split()):
        return False
    return True


def pr_fails(text: str) -> list[tuple[int, str, str]]:
    named: dict[str, int] = {}
    for n, ln in enumerate(text.split("\n"), 1):
        for m in PR_LIST.finditer(ln):
            for num in re.findall(r"\d+", m.group(0)):
                named.setdefault(num, n)
    lines_ok: dict[str, bool] = {}
    for m in PR_LINE.finditer(text):
        lines_ok[m.group(1)] = lines_ok.get(m.group(1), False) or named_check(m.group(2), m.group(3))
    return [(n, "pr", f"PR #{num} has no line naming its state and the check it waits for. Passes with: "
             f"`PR #{num}: open (gh pr view {num}); waits for: <check name | the record does not say which check>`")
            for num, n in named.items() if not lines_ok.get(num)]


def id_fails(text: str) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    for n, ln in enumerate(text.split("\n"), 1):
        out.extend((n, "ids", f"6 or 7-character id {m.group(0)}. Passes with: the id cut to 8 or more characters "
                    "(copy 9 from `git rev-parse --short=9 <id>`)") for m in HEX_ID.finditer(ln) if not FLOAT_TOKEN.fullmatch(m.group(0)))
    heads = HEAD_LINE.findall(text)
    if not any(re.search(r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])", h, re.IGNORECASE) for h in heads):
        out.append((1, "ids", "the header's Head line holds no 40-character id. Passes with: "
                    "`Head: <40 characters from git rev-parse HEAD>`"))
    return out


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
        print("checks failed: 6 of 6")
        return 2
    fails = lint(text)
    if len(text.encode("utf-8")) < SMALL_FILE:
        print(f"WARN {argv[0]}:0: under 400 bytes: a pointer file, not a note. Write the whole note in this file")
    for n, check, why in fails:
        print(f"FAIL {argv[0]}:{n}: {check}: {why}")
    print(f"checks failed: {len({c for _, c, _ in fails})} of 6")
    return 0 if not fails else 1


HEAD = "Head: 0123456789abcdef0123456789abcdef01234567\n"

GOOD = """# Handover

## DONE
- Built X (commit abc123456).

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


def new_rows(expect) -> None:
    """Rows for the first-command, remainder, pull-request and ids checks (each was written to fail first)."""
    nx = "## DONE\n- a.\n## PENDING\n- p.\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n"
    expect("first-lead-in-line", nx + "Do these in order:\n1. Run `git status`.\n", {"next"})
    expect("first-is-a-decision", nx + "1. Decide the scope.\n2. Run `git status`.\n", {"next"})
    expect("first-placeholder", nx + "1. Run `git -C <work folder> status`.\n", {"next"})
    expect("first-guessed-sibling", nx + "1. Run `git -C ../OptionsForOptions2-x status`.\n", {"next"})
    expect("first-var-tmp", nx + "1. Run `bash /var/tmp/x/run.sh`.\n", {"next"})
    expect("first-drive-letter", nx + "1. Run `python C:\\x\\run.py`.\n", {"next"})
    expect("first-patch-redirect-passes", nx + "1. Run `patch -p1 < x.diff`.\n", set())
    expect("first-fenced-passes", nx + "```\ngit status\n```\n", set())
    expect("first-fenced-placeholder", nx + "```\ngit checkout <branch>\n```\n", {"next"})
    expect("partial-no-issue", GOOD.replace("- Y.", "- Y is PARTIAL, waits on the owner."), {"remainder"})
    expect("partial-with-issue", GOOD.replace("- Y.", "- Y is PARTIAL, issue #7."), set())
    expect("partial-no-issue-yet-filer", GOOD.replace("- Y.", "- Y is PARTIAL; no issue yet; the owner files it."),
           set())
    expect("partial-no-issue-yet-nobody", GOOD.replace("- Y.", "- Y is PARTIAL; no issue yet."), {"remainder"})
    expect("filer-in-parked-heading",
           GOOD.replace("## PARKED", "## PARKED (no issue yet; the owner files them)").replace("see #12", "later"),
           set())
    expect("pr-no-line", GOOD.replace("- Y.", "- PR #5 merges on green."), {"pr"})
    prl = "- PR #5: open (gh pr view 5); waits for: "
    expect("pr-line-ok", GOOD.replace("- Y.", prl + "ci_local."), set())
    expect("pr-line-generic-check", GOOD.replace("- Y.", prl + "green."), {"pr"})
    expect("pr-line-record-silent", GOOD.replace("- Y.", prl + "the record does not say which check."), set())
    expect("pr-merged-nothing", GOOD.replace("- Y.", "- PR #5: merged (gh pr view 5); waits for: nothing."), set())
    expect("id-7-chars", GOOD.replace("abc123456", "abc1234"), {"ids"})
    expect("id-8-chars-ok", GOOD.replace("abc123456", "abc12345"), set())
    expect("head-8-chars", "Head: 0123abcd\n" + GOOD, {"ids"})
    expect("head-missing", GOOD.replace("Head", "Tip"), {"ids"})
    expect("seven-digit-number-ok", GOOD.replace("- Y.", "- Y costs 1234567 rupees."), set())
    i4d_rows(expect)
    i4e_rows(expect)


def i4d_rows(expect) -> None:
    """Rows for round 2 (items 5 to 10 of i4d); each was written to fail first."""
    nx = "## DONE\n- a.\n## PENDING\n- p.\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n"
    pp = "## DONE\n- a.\n## PENDING\n{}\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n1. Run `git status`.\n"
    prl = "- PR #5: open (gh pr view 5); waits for: "
    # item 5: the pull-request line
    for name, tail in (("green", "green."), ("checks", "checks."), ("ci", "CI."), ("merges-on-green", "merges on green."),
                       ("all-checks-green", "all checks green."), ("its-checks", "its checks."), ("empty", ""),
                       ("nothing-open", "nothing.")):
        expect("i4d-pr-" + name, pp.format(prl + tail), {"pr"})
    expect("i4d-pr-empty-then-next-line", pp.format(prl + "\n- later text: ci_local"), {"pr"})
    expect("i4d-pr-named-check", pp.format(prl + "the long database check."), set())
    expect("i4d-pr-merged-nothing", pp.format("- PR #5: merged (gh pr view 5); waits for: nothing."), set())
    # item 6: item 1 of NEXT
    expect("i4d-next-lead-in-then-fence", nx + "Start here:\n```\ngit status\n```\n", {"next"})
    expect("i4d-next-decide-then-run", nx + "1. Decide scope with the owner, then run `git status`.\n", {"next"})
    expect("i4d-next-home-path", nx + "1. Run `git -C /home/user/proj status`.\n", {"next"})
    expect("i4d-next-tilde-path", nx + "1. Run `git -C ~/proj status`.\n", {"next"})
    expect("i4d-next-var-path", nx + "1. Run `git -C $WORK status`.\n", {"next"})
    # item 7: PARTIAL
    expect("i4d-partial-pr-only", pp.format("- c42 PARTIAL, waits on PR #688."), {"remainder", "pr"})
    expect("i4d-partial-step-only", pp.format("- c25 PARTIAL, step #2 left."), {"remainder"})
    expect("i4d-partial-lowercase", pp.format("- c25 stays partial, waits on Q2."), {"remainder"})
    expect("i4d-partial-table-rows", pp.format("| c25 | PARTIAL | #694 |\n| c56 | PARTIAL | none |"), {"remainder"})
    # item 8: NEXT item 1 forms that must pass
    for name, cmd in (("ls", "ls docs/process"), ("grep", "grep -n PARTIAL docs/x.md"), ("cd", "cd work && git status"),
                      ("uv", "uv run pytest -q"), ("ruff", "ruff check ."), ("quoted-angle", 'grep "<div>" x.html')):
        expect("i4d-next-ok-" + name, nx + f"1. Run `{cmd}`.\n", set())
    expect("i4d-next-fenced-comment-first", nx + "```bash\n# find the folder\ngit worktree list\n```\n", set())
    expect("i4d-next-fenced-only-comment", nx + "```bash\n# nothing here\n```\n", {"next"})
    # item 9
    expect("i4d-subbullet-joins-parent", pp.format("- c25 PARTIAL\n  - parked as #694"), set())
    expect("i4d-owner-to-file", pp.format("- c25 PARTIAL; no issue yet; owner to file it."), set())
    expect("i4d-header-one-line", "Branch: x   Head: 0123456789abcdef0123456789abcdef01234567\n" + GOOD, set())


def i4e_rows(expect) -> None:
    """Rows for i4e (small corrections 1 to 8); each was written to fail first."""
    nx = "## DONE\n- a.\n## PENDING\n- p.\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n"
    pp = "## DONE\n- a.\n## PENDING\n{}\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n1. Run `git status`.\n"
    prl = "- PR #5: open (gh pr view 5); waits for: "
    # 1: vague short "waits for" field
    for name, tail in (("being-green", "the checks being green."), ("everything", "everything."),
                       ("approval", "approval.")):
        expect("i4e-1-" + name, pp.format(prl + tail), {"pr"})
    expect("i4e-1-backticked-ok", pp.format(prl + "`ci_local` being green."), set())
    # 2: other ways to name a pull request
    expect("i4e-2-pull-slash", pp.format("- see pull/688 for it."), {"pr"})
    expect("i4e-2-paren-hash", pp.format("- merged earlier (#688)."), {"pr"})
    # 3: PARTIALLY
    expect("i4e-3-partially", pp.format("- c25 partially done."), {"remainder"})
    expect("i4e-3-partially-issue", pp.format("- c25 partially done, issue #7."), set())
    # 4: Head line holds exactly 40 hex characters
    expect("head-nine-digits", "Head: 123456789\n" + GOOD, {"ids"})
    expect("head-unknown-see", "Head: unknown (see abc123def)\n" + GOOD, {"ids"})
    expect("head-39-hex", "Head: " + "0123456789abcdef" * 2 + "0123456\n" + GOOD, {"ids"})
    expect("head-41-hex", "Head: " + "0123456789abcdef" * 2 + "012345678\n" + GOOD, {"ids"})
    # 5: 6 to 7 character ids, any case
    expect("i4e-5-upper-7", GOOD.replace("abc123456", "ABC1234"), {"ids"})
    expect("i4e-5-six", GOOD.replace("abc123456", "abc12d"), {"ids"})
    # 6: item 1 with an indented fence below it
    expect("i4e-6-indented-fence", nx + "1. Run:\n   ```\n   git status\n   ```\n", set())
    expect("i4e-6-indented-fence-placeholder", nx + "1. Run:\n   ```\n   git checkout <b>\n   ```\n", {"next"})
    # 7: negated PARTIAL
    expect("i4e-7-no-longer", pp.format("- c25 is no longer PARTIAL, merged."), set())
    expect("i4e-7-not", pp.format("- c25 is not PARTIAL."), set())
    # 8: a float such as 1e10000 is not an id
    expect("i4e-8-float", GOOD.replace("- Y.", "- Y waited 1e10000 s."), set())


def self_test() -> int:
    ok = True

    def expect(name: str, text: str, want: set[str]) -> None:
        nonlocal ok
        if "Head" not in text and not name.startswith("head-"):
            text = HEAD + text
        got = {c for _, c, _ in lint(text)}
        if got != want:
            ok = False
            print(f"self-test {name}: want {sorted(want)} got {sorted(got)}")

    expect("good", GOOD, set())
    expect("no-parked-heading", GOOD.replace("## PARKED", "## LATER"), {"headings"})
    expect("parked-no-issue", GOOD.replace("see #12", "later"), {"parked"})
    expect("next-no-command", GOOD.replace("`python scripts/x.py`", "the script"), {"next"})
    expect("inline-form", "- DONE: a.\n- PENDING: b.\n- BLOCKED: c.\n- PARKED: z, see #9; y (issue 4).\n- NEXT: run `git status`.\n", set())
    expect("inline-parked-bad", "- DONE: a.\n- PENDING: b.\n- BLOCKED: c.\n- PARKED: z, see #9; y later.\n- NEXT: run `git status`.\n", {"parked"})
    expect("variant-headings", GOOD.replace("## BLOCKED", "## BLOCKED / WAITING ON THE OWNER").replace("## PARKED", "## PARKED (follow-ups)"), set())
    expect("empty", "", {"headings"})
    expect("numbered-and-joint", "## 1. DONE\n- a.\n## 2. PARKED / BLOCKED\n- z, see #9.\n## PENDING\n- p.\n## 3. NEXT (in order)\n1. Run `git status`.\n", set())
    expect("joint-parked-bad", "## DONE\n- a.\n## PENDING\n- p.\n## 2. PARKED / BLOCKED\n- z later.\n## 3. NEXT (in order)\n1. Run `git status`.\n", {"parked"})
    expect("heading-names-issue", GOOD.replace("see #12", "later").replace("## PARKED", "## PARKED (issue 709; stored-data changes)"), set())
    expect("one-line-lettered-list", GOOD.replace("- Z not built, see #12.\n  more words about it.\n- Nothing else.", "(a) one thing; (b) another thing, see #12; (c) a third"), set())
    expect("one-line-lettered-list-no-issue", GOOD.replace("- Z not built, see #12.\n  more words about it.\n- Nothing else.", "(a) one thing; (b) another thing; (c) a third"), {"parked"})
    expect("no-issue-yet-filer-in-item", GOOD.replace("see #12", "no issue yet, the owner files it"), set())
    expect("no-issue-yet-filer-in-part", GOOD.replace("- Z not built, see #12.", "The next session files them with gh.\n- Z not built, no issue yet."), set())
    expect("no-issue-yet-filed-by", GOOD.replace("see #12", "no issue yet; to be filed by the coordinator"), set())
    expect("no-issue-yet-nobody", GOOD.replace("see #12", "no issue yet, one is to be filed"), {"parked"})
    expect("neither-issue-nor-filer", GOOD.replace("see #12", "left for later; it files itself"), {"parked"})
    expect("next-prose-only", GOOD.replace("`python scripts/x.py`", "scripts/x.py"), {"next"})
    new_rows(expect)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "tiny.md"
        f.write_text("# x\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main([str(f)])
        if "WARN" not in out.getvalue():
            ok = False
            print("self-test tiny file: expected a WARN line for a pointer file")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.md"
        f.write_text(HEAD + GOOD.replace("see #12", "later"), encoding="utf-8")
        before = f.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = main([str(f)])
        if "checks failed: 1 of 6" not in out.getvalue():
            ok = False
            print("self-test file run: expected the count line")
        if rc != 1 or f.read_bytes() != before:
            ok = False
            print("self-test file run: expected exit 1 and an unchanged file")
    print("self-test: PASS" if ok else "self-test: FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
