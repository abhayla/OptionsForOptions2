#!/usr/bin/env python3
"""Lint one session handover file. Read-only.

Usage: lint_handover.py [--repo DIR] <file>   lint the file (DIR = the repository the note is about, default cwd;
                                              --repo may also follow the file)
       lint_handover.py --self-test

Checks (a failed check prints one line with the line number of the place it concerns):
  headings  each of DONE, PENDING, BLOCKED, PARKED, NEXT is a heading or a line label ("- NEXT: ...")
  parked    every item under PARKED names an issue (#123 or "issue 123") on that same item; "Nothing" is allowed.
            An item may instead say "no issue yet" when it also names who files it ("the next session files it",
            "filed by the owner"); a heading or lead-in line does not cover its items. "no issue yet" with nobody
            named, or an item with neither, fails.
            A one-line "(a) ...; (b) ..." list is one item.
            A joint heading ("## 2. PARKED / BLOCKED") and a numbered heading ("## 3. NEXT") are recognised.
  next      the first item under NEXT (or the first fenced block) is a command in backticks or after "$ " (python,
            git, gh, pytest, bash, npm, patch, ...), with nothing above it: a lead-in line or a decision first fails.
            The command holds no placeholder (<like this>), no "../" folder, no /tmp or /var/tmp path, no drive letter.
  remainder every item in any part that holds the word PARTIAL names "#N" (or "issue N"), or says "no issue yet"
            with a named filer, on that same item
  followup  every item (list line or table row) under PENDING or BLOCKED carries "#N", or "no issue yet; <who> files
            it" (or a filer), on that item; a "PR #N: ..." line is checked by the pr check instead
  done      every item under DONE carries a commit id (8+ characters) or a test result ("12 passed", "3 of 5", "exit 0")
  blocked   every item under BLOCKED carries "stays open: <what waits for the answer>"
  pr        every pull request the note names has a line "PR #N: open | merged | closed (how seen); waits for:
            <check name | the record does not say which check>" ("waits for: nothing" when merged)
  ids       no 7-character commit id in the text; the header's "Head" line holds an id of 9 or more characters;
            every commit-like id (8 to 40 characters) must resolve with `git cat-file -e <id>^{commit}` in --repo
            ("id <x> not found: remove it or check it"). Ids inside a fenced block opened with ```output are skipped.
            A file under 400 bytes prints a WARN line (a pointer is not a note); the WARN does not count.
Every FAIL line ends with "Passes with: ..." giving wording that passes.
Last line: "checks failed: N of 9". Exit 0 only when N is 0.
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
PR_LIST = re.compile(r"\b(?:PRs?|pull\s+requests?)\s+#?\d+(?:\s*(?:,|/|and|&)\s*#?\d+)*|pull/(\d+)",
                     re.IGNORECASE)
PR_LINE = re.compile(r"\bPR[ \t]+#?(\d+)[ \t]*:[ \t]*(open|merged|closed)\b[^\n]*?;[ \t]*waits[ \t]+for[ \t]*:[ \t]*([^\n]*)",
                     re.IGNORECASE)
RECORD_SILENT = "the record does not say which check"
GENERIC_WORDS = {"green", "check", "checks", "the", "all", "ci", "its", "it", "their", "merges", "merge", "on", "when",
                 "are", "is", "pass", "passes", "passing", "passed", "to", "be", "for", "and", "a", "of", "tests",
                 "test", "build", "builds", "pipeline", "workflow", "workflows", "run", "runs", "finish", "finishes"}
SMALL_FILE = 400
N_CHECKS = 9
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


def lint(text: str, resolve=None) -> list[tuple[int, str, str]]:
    """resolve(id) -> bool tells whether a commit id exists; None skips the existence check."""
    lines = text.split("\n")
    sec = split_sections(lines)
    fails: list[tuple[int, str, str]] = []
    missing = [s for s in SECTIONS if s not in sec]
    if missing:
        fails.append((1, "headings", "missing " + ", ".join(missing) + ". Passes with: a heading or a line label for "
                      "each, such as `## NEXT` or `- NEXT: run ...`"))
    if "PARKED" in sec:
        for n, t in items(sec["PARKED"][1]):
            if NOTHING.match(t) or ISSUE.search(t):
                continue
            if NOISSUE.search(t):
                if FILER.search(t):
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
    fails.extend(item_fails(sec))
    fails.extend(pr_fails(text))
    fails.extend(id_fails(text))
    fails.extend(exists_fails(text, resolve))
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
        for n, t in items(body):
            if n in seen or not is_partial(CMD_TICK.sub("", t)):
                continue
            seen.add(n)
            if has_issue(t) or (NOISSUE.search(t) and FILER.search(t)):
                continue
            out.append((n, "remainder", "a PARTIAL item names no issue: " + t[:60]
                        + ". Passes with: `#N` in the same item, or `no issue yet; <who> files it; title ...`"))
    return out


TABLE_SEP = re.compile(r"^\|[\s|:-]+\|?$")
PR_ITEM = re.compile(r"^(?:[-*]\s+|\d+[.)]\s+)?\**PR\s+#?\d+\s*:", re.IGNORECASE)
STAYS_OPEN = re.compile(r"\bstays?\s+open\s*:", re.IGNORECASE)
EMPTY_STAYS_OPEN = re.compile(r"\bstays?\s+open\s*:\s*(?:nothing|none|n/a|-)?\s*[.;)]*\s*$", re.IGNORECASE)
EMPTY_CLAUSE = re.compile(r"(?i)^(none|nothing|n/a)\.?$")
STAYS_OPEN_MARK = re.compile(r"\bstays?\s+open\s*(?:\*+|_+)?\s*:\s*(?:\*+|_+)?", re.IGNORECASE)


def empty_stays_open(t: str) -> bool:
    """True when every `stays open:` clause in the item is empty: the clause text (markup and closing punctuation
    stripped, cut at the next semicolon) is none / nothing / n/a. Markup such as **...:** or `none` does not hide it."""
    clauses = []
    for m in STAYS_OPEN_MARK.finditer(t):
        c = re.split(r"[;\n]", t[m.end():], maxsplit=1)[0]
        c = re.sub(r"^[\s*_`]+|[\s*_`.);]+$", "", c)
        if EMPTY_CLAUSE.match(c + "."):
            c = c.rstrip(".")
        clauses.append(c)
    return bool(clauses) and all(c in ("", "-") or EMPTY_CLAUSE.match(c) for c in clauses)
TEST_RESULT = re.compile(r"\b\d+\s+(?:passed|failed|green|tests?|checks?)\b|\b\d+\s+of\s+\d+\b|\bexit(?:ed)?\s+(?:code\s+)?\d\b"
                         r"|\bchecks\s+failed\s*:|\b(?:PASS|FAIL)\b|\bpass(?:ed|es)\s+\d+|\b\d+\s*/\s*\d+\s+(?:passed|tests?|checks?)\b"
                         r"|\bchecks?\s+passed\b|\bexit\s+status\s+\d\b|All checks passed")
# 8 to 40 hex characters with at least one digit; all-digit runs count too (a cited id can be all digits)
COMMIT_ID = re.compile(r"(?<![0-9A-Za-z_$])(?=[0-9a-f]*\d)[0-9a-f]{8,40}(?![0-9A-Za-z_]|[.,]\d)", re.IGNORECASE)
DATE_LIKE = re.compile(r"20\d{6}")
CUE = re.compile(r"(?i)\b(?:commits?|committed|merge[ds]?|sha|id|rev|head|base|revert(?:s|ed)?|cherry-picked|fixup)\b(?:\s+(?:is|of|was|id))?\W{0,3}$")
# 8+ character tokens right after a cue word are checked even with no digit ("fix deadbeef")
CUE_HEX = re.compile(r"(?i)\b(?:commits?|committed|merge[ds]?|sha|id|rev|head|base|revert(?:s|ed)?|cherry-picked|fixup|fix(?:es|ed)?)"
                     r"\b(?:\s+(?:is|of|was|id))?\W{0,3}$")
COMMIT_ID_ANY = re.compile(r"(?<![0-9A-Za-z_$])[0-9a-f]{8,40}(?![0-9A-Za-z_]|[.,]\d)", re.IGNORECASE)
COMMIT_URL_SEG = re.compile(r"https?://[^\s]*/commit/$")
UNIT_AFTER = re.compile(r"\s*(?:bytes?|B|ms|s|KB|MB)\b")
UUID_SHAPE = re.compile(r"(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
URL_SPAN = re.compile(r"https?://\S+")
FROM_LIST = re.compile(r"\(from\s+[^)\s][^)]*\)", re.IGNORECASE)


def real_items(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """items() without "Nothing", table separator rows and the header row above a separator."""
    its = [(n, t) for n, t in items(body) if not NOTHING.match(t)]
    if len(its) > 1 and not BULLET.match(its[0][1]) and not its[0][1].startswith("|") \
            and any(BULLET.match(t) or t.startswith("|") for _, t in its[1:]):
        its = its[1:]  # a lead-in sentence above the list is not an item
    out = []
    for i, (n, t) in enumerate(its):
        if TABLE_SEP.match(t):
            continue
        if t.startswith("|") and i + 1 < len(its) and TABLE_SEP.match(its[i + 1][1]):
            continue
        out.append((n, t))
    return out


def item_fails(sec: dict[str, tuple[int, list[tuple[int, str]], str]]) -> list[tuple[int, str, str]]:
    out: list[tuple[int, str, str]] = []
    for name in ("PENDING", "BLOCKED"):
        if name not in sec:
            continue
        if name == "BLOCKED" and "PARKED" in sec and sec["PARKED"][0] == sec["BLOCKED"][0]:
            for n, t in real_items(sec[name][1]):
                if STAYS_OPEN.search(t) and empty_stays_open(t):
                    out.append((n, "blocked", "item has an empty `stays open:` clause: " + t[:60]
                                + ". Passes with: `stays open: <what cannot proceed until the answer>`"))
            continue  # a joint "PARKED / BLOCKED" body is checked by the parked check
        for n, t in real_items(sec[name][1]):
            if PR_ITEM.match(t) or is_partial(CMD_TICK.sub("", t)):
                continue  # the pr check and the remainder check own these
            if has_issue(t) or FILER.search(t):
                continue
            how = ("says no issue yet but names nobody who files it" if NOISSUE.search(t)
                   else "item carries no issue number and no filer")
            out.append((n, "followup", f"{name}: {how}: " + t[:60] + ". Passes with: `#N` in the same item, or "
                        "`no issue yet; <who> files it`; a heading note does not cover its items"))
    if "DONE" in sec:
        for n, t in real_items(sec["DONE"][1]):
            if COMMIT_ID.search(t) or TEST_RESULT.search(CMD_TICK.sub(lambda m: " " + m.group(1) + " ", t)):
                continue
            out.append((n, "done", "DONE item carries no commit id and no test result: " + t[:60]
                        + ". Passes with: the commit id (8+ characters) or the test result line that proves it"))
    if "BLOCKED" in sec:
        shared = [k for k, v in sec.items() if v[0] == sec["BLOCKED"][0] and k != "BLOCKED"]
        if not shared:
            for n, t in real_items(sec["BLOCKED"][1]):
                if not STAYS_OPEN.search(t) or EMPTY_STAYS_OPEN.search(t) or empty_stays_open(t):
                    out.append((n, "blocked", "BLOCKED item has no `stays open:` clause: " + t[:60]
                                + ". Passes with: `stays open: <what cannot proceed until the answer>`"))
    return out


def output_free_lines(text: str) -> list[tuple[int, str]]:
    """(line number, line) for every line not inside a fenced block opened with ```output."""
    res: list[tuple[int, str]] = []
    skip = False
    in_fence = False
    for n, ln in enumerate(text.split("\n"), 1):
        if FENCE.match(ln):
            if not in_fence:
                in_fence = True
                skip = ln.strip().lstrip("`~").strip().lower().startswith("output")
            else:
                in_fence = False
                skip = False
            continue
        if not skip:
            res.append((n, ln))
    return res


def git_resolver(repo: str):
    """Returns (resolve, usable). resolve(id) runs `git cat-file -e <id>^{commit}` in repo."""
    import subprocess
    cache: dict[str, bool] = {}

    def run(args: list[str]) -> int:
        try:
            return subprocess.run(["git", "-C", repo, *args], capture_output=True, timeout=30).returncode
        except (OSError, subprocess.SubprocessError):
            return 128

    usable = run(["rev-parse", "--git-dir"]) == 0

    def resolve(cid: str) -> bool:
        if cid not in cache:
            cache[cid] = run(["cat-file", "-e", cid + "^{commit}"]) == 0
        return cache[cid]
    return resolve, usable


def exists_fails(text: str, resolve) -> list[tuple[int, str, str]]:
    if resolve is None:
        return []
    out: list[tuple[int, str, str]] = []
    seen: set[str] = set()
    for n, ln in output_free_lines(text):
        skip = [m.span() for m in URL_SPAN.finditer(ln)] + [m.span() for m in UUID_SHAPE.finditer(ln)]
        from_list = bool(FROM_LIST.search(ln))
        for m in COMMIT_ID_ANY.finditer(ln):
            cid = m.group(0)
            before = ln[:m.start()]
            url_seg = bool(COMMIT_URL_SEG.search(before))  # the segment after /commit/ in an https URL
            cued = bool(CUE.search(before))
            if not re.search(r"\d", cid) and not CUE_HEX.search(before) and not url_seg:
                continue  # no digit and no cue word right before: an ordinary word
            if (DATE_LIKE.fullmatch(cid) and not cued and not url_seg) or cid in seen:
                continue
            if not url_seg and any(a <= m.start() and m.end() <= b for a, b in skip):
                continue
            if cid.isdigit() and not cued and not url_seg:
                continue  # a figure (bytes, epoch, phone), not a cited commit
            if UNIT_AFTER.match(ln[m.end():]):
                continue
            seen.add(cid)
            if not resolve(cid.lower()):
                if from_list:
                    continue  # an id copied from a given input list: "(from <list file>)" on the same line
                out.append((n, "ids", f"id {cid} not found: if it is a commit, check it with "
                            f"`git cat-file -e {cid}^{{commit}}`; if it is a figure, write it with its unit or drop the word id"))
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
    repo = "."
    if len(argv) == 3 and argv[0] == "--repo":
        repo, argv = argv[1], argv[2:]
    elif len(argv) == 3 and argv[1] == "--repo":
        repo, argv = argv[2], argv[:1]
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    try:
        text = Path(argv[0]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        print(f"FAIL {argv[0]}:0: unreadable: {type(e).__name__}")
        print(f"checks failed: {N_CHECKS} of {N_CHECKS}")
        return 2
    resolve, usable = git_resolver(repo)
    fails = lint(text, resolve if usable else None)
    if not usable:
        fails.append((0, "ids", f"{repo} is not a git repository: ids cannot be checked. Passes with: "
                      "`--repo <the repository the note is about>`"))
    if len(text.encode("utf-8")) < SMALL_FILE:
        print(f"WARN {argv[0]}:0: under 400 bytes: a pointer file, not a note. Write the whole note in this file")
    for n, check, why in fails:
        print(f"FAIL {argv[0]}:{n}: {check}: {why}")
    print(f"checks failed: {len({c for _, c, _ in fails})} of {N_CHECKS}")
    return 0 if not fails else 1


HEAD = "Head: 0123456789abcdef0123456789abcdef01234567\n"

GOOD = """# Handover

## DONE
- Built X (commit abc123456, 12 passed).

## PENDING
- Y (#3).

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
    nx = "## DONE\n- a (commit abc123456).\n## PENDING\n- p (#3).\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n"
    expect("first-lead-in-line", nx + "Do these in order:\n1. Run `git status`.\n", {"next"})
    expect("first-is-a-decision", nx + "1. Decide the scope.\n2. Run `git status`.\n", {"next"})
    expect("first-placeholder", nx + "1. Run `git -C <work folder> status`.\n", {"next"})
    expect("first-guessed-sibling", nx + "1. Run `git -C ../OptionsForOptions2-x status`.\n", {"next"})
    expect("first-var-tmp", nx + "1. Run `bash /var/tmp/x/run.sh`.\n", {"next"})
    expect("first-drive-letter", nx + "1. Run `python C:\\x\\run.py`.\n", {"next"})
    expect("first-patch-redirect-passes", nx + "1. Run `patch -p1 < x.diff`.\n", set())
    expect("first-fenced-passes", nx + "```\ngit status\n```\n", set())
    expect("first-fenced-placeholder", nx + "```\ngit checkout <branch>\n```\n", {"next"})
    expect("partial-no-issue", GOOD.replace("- Y (#3).", "- Y is PARTIAL, waits on the owner."), {"remainder"})
    expect("partial-with-issue", GOOD.replace("- Y (#3).", "- Y is PARTIAL, issue #7."), set())
    expect("partial-no-issue-yet-filer", GOOD.replace("- Y (#3).", "- Y is PARTIAL; no issue yet; the owner files it."),
           set())
    expect("partial-no-issue-yet-nobody", GOOD.replace("- Y (#3).", "- Y is PARTIAL; no issue yet."), {"remainder"})
    expect("filer-in-parked-heading-does-not-cover",
           GOOD.replace("## PARKED", "## PARKED (no issue yet; the owner files them)").replace("see #12", "later"),
           {"parked"})
    expect("pr-no-line", GOOD.replace("- Y (#3).", "- PR #5 merges on green."), {"pr", "followup"})
    prl = "- PR #5: open (gh pr view 5); waits for: "
    expect("pr-line-ok", GOOD.replace("- Y (#3).", prl + "ci_local."), set())
    expect("pr-line-generic-check", GOOD.replace("- Y (#3).", prl + "green."), {"pr"})
    expect("pr-line-record-silent", GOOD.replace("- Y (#3).", prl + "the record does not say which check."), set())
    expect("pr-merged-nothing", GOOD.replace("- Y (#3).", "- PR #5: merged (gh pr view 5); waits for: nothing."), set())
    expect("id-7-chars", GOOD.replace("abc123456", "abc1234"), {"ids"})
    expect("id-8-chars-ok", GOOD.replace("abc123456", "abc12345"), set())
    expect("head-8-chars", "Head: 0123abcd\n" + GOOD, {"ids"})
    expect("head-missing", GOOD.replace("Head", "Tip"), {"ids"})
    expect("seven-digit-number-ok", GOOD.replace("- Y (#3).", "- Y costs 1234567 rupees (#3)."), set())
    i4d_rows(expect)
    i4e_rows(expect)


def i4d_rows(expect) -> None:
    """Rows for round 2 (items 5 to 10 of i4d); each was written to fail first."""
    nx = "## DONE\n- a (commit abc123456).\n## PENDING\n- p (#3).\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n"
    pp = "## DONE\n- a (commit abc123456).\n## PENDING\n{}\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n1. Run `git status`.\n"
    prl = "- PR #5: open (gh pr view 5); waits for: "
    # item 5: the pull-request line
    for name, tail in (("green", "green."), ("checks", "checks."), ("ci", "CI."), ("merges-on-green", "merges on green."),
                       ("all-checks-green", "all checks green."), ("its-checks", "its checks."), ("empty", ""),
                       ("nothing-open", "nothing.")):
        expect("i4d-pr-" + name, pp.format(prl + tail), {"pr"})
    expect("i4d-pr-empty-then-next-line", pp.format(prl + "\n- later text: ci_local"), {"pr", "followup"})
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
    nx = "## DONE\n- a (commit abc123456).\n## PENDING\n- p (#3).\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n"
    pp = "## DONE\n- a (commit abc123456).\n## PENDING\n{}\n## BLOCKED\n- Nothing.\n## PARKED\n- Nothing.\n## NEXT\n1. Run `git status`.\n"
    prl = "- PR #5: open (gh pr view 5); waits for: "
    # 1: vague short "waits for" field
    for name, tail in (("being-green", "the checks being green."), ("everything", "everything."),
                       ("approval", "approval.")):
        expect("i4e-1-" + name, pp.format(prl + tail), {"pr"})
    expect("i4e-1-backticked-ok", pp.format(prl + "`ci_local` being green."), set())
    # 2: other ways to name a pull request
    expect("i4e-2-pull-slash", pp.format("- see pull/688 for it."), {"pr", "followup"})
    expect("i4e-2-paren-hash", pp.format("- merged earlier (#688)."), set())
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
    expect("i4e-7-no-longer", pp.format("- c25 is no longer PARTIAL, merged (#3)."), set())
    expect("i4e-7-not", pp.format("- c25 is not PARTIAL (#3)."), set())
    # 8: a float such as 1e10000 is not an id
    expect("i4e-8-float", GOOD.replace("- Y (#3).", "- Y waited 1e10000 s (#3)."), set())


def i4g_rows(expect_ids) -> None:
    """Rows for loop 2 of skill 4 (i4g): per-item issue, ids exist, DONE evidence, BLOCKED stays open."""
    top = "## DONE\n{d}\n## PENDING\n{p}\n## BLOCKED\n{b}\n## PARKED\n{k}\n## NEXT\n1. Run `git status`.\n"
    ok = dict(d="- a (commit abc123456).", p="- p (#3).", b="- Nothing.", k="- Nothing.")

    def doc(**kw):
        return top.format(**{**ok, **kw})
    cases = [
        ("i4g-base-ok", doc(), set()),
        # (a) every item under PARKED, PENDING, BLOCKED or PARTIAL carries its own issue or filer
        ("i4g-a-pending-bare", doc(p="- p, the next session does it."), {"followup"}),
        ("i4g-a-pending-one-of-two-bare", doc(p="- p (#3).\n- q waits on a date."), {"followup"}),
        ("i4g-a-pending-no-issue-yet-nobody", doc(p="- p, no issue yet."), {"followup"}),
        ("i4g-a-pending-no-issue-yet-filer", doc(p="- p, no issue yet; the next session files it."), set()),
        ("i4g-a-pending-heading-note-no-cover", doc(p="(no issue yet; the owner files them)\n- p.\n- q."), {"followup"}),
        ("i4g-a-pending-table-row-bare", doc(p="| item | who |\n|---|---|\n| p | the owner |"), {"followup"}),
        ("i4g-a-pending-table-row-ok", doc(p="| item | who |\n|---|---|\n| p | #4 |"), set()),
        ("i4g-a-lead-in-line-not-an-item", doc(p="These are open.\n- p (#3)."), set()),
        ("i4g-a-pending-pr-line-exempt", doc(p="- PR #5: merged (gh pr view 5); waits for: nothing."), set()),
        ("i4g-a-blocked-bare", doc(b="- Q1 owner decides; stays open: the push."), {"followup"}),
        ("i4g-a-blocked-ok", doc(b="- Q1 owner decides (#8); stays open: the push."), set()),
        ("i4g-a-parked-bare", doc(k="- z left."), {"parked"}),
        ("i4g-a-parked-two-items-one-bare", doc(k="- z, see #9.\n- y left."), {"parked"}),
        ("i4g-a-partial-row-bare", doc(d="- c25 PARTIAL, commit abc123456."), {"remainder"}),
        ("i4g-a-partial-row-filer", doc(d="- c25 PARTIAL, commit abc123456; no issue yet; the owner files it."), set()),
        # (c) DONE evidence
        ("i4g-c-done-no-evidence", doc(d="- built the thing."), {"done"}),
        ("i4g-c-done-test-result", doc(d="- built the thing; `pytest -q` 12 passed."), set()),
        ("i4g-c-done-of-n", doc(d="- built the thing, 7 of 7 rows pass."), set()),
        ("i4g-c-done-table-row-bare", doc(d="| row | state |\n|---|---|\n| c20 | done |"), {"done"}),
        ("i4g-c-done-table-row-id", doc(d="| row | state |\n|---|---|\n| c20 | done at abc123456 |"), set()),
        # (d) BLOCKED stays open
        ("i4g-d-blocked-no-stays-open", doc(b="- Q3 old folder, owner answers (#9)."), {"blocked"}),
        ("i4g-d-blocked-stays-open", doc(b="- Q3 old folder, owner answers (#9); stays open: its removal."), set()),
        ("i4g-d-blocked-nothing", doc(b="- None."), set()),
    ]
    for name, text, want in cases:
        expect_ids(name, text, want, None)
    # (b) ids must exist
    real = {"abc123456", "0123456789abcdef0123456789abcdef01234567"}
    ex = lambda cid: cid in real  # noqa: E731
    expect_ids("i4g-b-real-ids-ok", doc(), set(), ex)
    expect_ids("i4g-b-unknown-id", doc(d="- a (commit 9e8d7c6b5, 4 passed)."), {"ids"}, ex)
    expect_ids("i4g-b-digits-only-id", doc(d="- a (merge 318274659, 4 passed)."), {"ids"}, ex)
    expect_ids("i4g-b-eight-digit-id", doc(d="- a (merge 31827465, 4 passed)."), {"ids"}, ex)
    expect_ids("i4g-b-date-not-an-id", doc(d="- a (commit abc123456) on 20261123."), set(), ex)
    expect_ids("i4g-b-number-with-comma-not-an-id", doc(d="- a (commit abc123456) costs 12,345,678."), set(), ex)
    expect_ids("i4g-b-output-fence-skipped",
               doc(d="- a (commit abc123456).\n```output\n9e8d7c6b5 old commit\n```"), set(), ex)
    expect_ids("i4g-b-plain-fence-checked",
               doc(d="- a (commit abc123456).\n```\n9e8d7c6b5 old commit\n```"), {"ids"}, ex)
    msg = [w for _, c, w in lint(HEAD + doc(d="- a (commit 9e8d7c6b5, 4 passed)."), ex) if c == "ids"]
    expect_ids("i4g-b-message-wording", "- x\n" if not (msg and msg[0].startswith("id 9e8d7c6b5 not found:")) else doc(), set(), ex)


def i4h_rows(expect_ids) -> None:
    """Rows for loop 2b of skill 4 (i4h): digit figures are not ids, and small gaps."""
    top = "## DONE\n{d}\n## PENDING\n- p (#3).\n## BLOCKED\n{b}\n## PARKED\n- Nothing.\n## NEXT\n1. Run `git status`.\n"

    def doc(d="- a (commit abc123456, 4 passed).", b="- Nothing."):
        return top.format(d=d, b=b)
    real = {"abc123456", "0123456789abcdef0123456789abcdef01234567"}
    ex = lambda cid: cid in real  # noqa: E731
    figs = ["the file is 1234567890 bytes", "size 12345678 bytes", "size 100000000 bytes", "4294967296 bytes",
            "epoch 1733644800", "epoch 1234567890123", "stamp 202612081030", "phone 9876543210",
            "phone 08123456789", "count 99999999", "uuid 123e4567-e89b-12d3-a456-426614174000",
            "took 12345678 ms", "took 12345678s", "size 12345678 KB"]
    for i, f in enumerate(figs):
        expect_ids(f"i4h-fig-{i}", doc(d=f"- a (commit abc123456, 4 passed); {f}."), set(), ex)
    expect_ids("i4h-invented-merge", doc(d="- a (commit abc123456); merge 318274659."), {"ids"}, ex)
    expect_ids("i4h-hex-bytes-skipped", doc(d="- a (commit abc123456); 9e8d7c6b5 bytes."), set(), ex)
    msg = [w for _, c, w in lint(HEAD + doc(d="- a (commit 9e8d7c6b5, 4 passed)."), ex) if c == "ids"]
    want = "id 9e8d7c6b5 not found: if it is a commit, check it with `git cat-file -e 9e8d7c6b5^{commit}`; if it is a figure"
    expect_ids("i4h-new-wording", doc() if msg and msg[0].startswith(want) else "- x\n", set(), ex)
    # small gaps
    expect_ids("i4h-stays-open-nothing", doc(b="- Q1 owner (#8); stays open: nothing."), {"blocked"}, ex)
    expect_ids("i4h-stays-open-none", doc(b="- Q1 owner (#8); stays open: none."), {"blocked"}, ex)
    for pre in "/-.,":
        expect_ids(f"i4h-prefix-{pre}", doc(d=f"- a (commit abc123456); see x{pre}9e8d7c6b5 here."), {"ids"}, ex)
    expect_ids("i4h-url-skipped", doc(d="- a (commit abc123456); see https://x.io/c/9e8d7c6b5 here."), set(), ex)
    expect_ids("i4h-done-bare-fraction", doc(d="- built it, step 3/5."), {"done"}, ex)
    expect_ids("i4h-done-fraction-passed", doc(d="- built it, 3/5 passed."), set(), ex)
    expect_ids("i4h-done-checks-passed", doc(d="- built it, checks passed."), set(), ex)
    expect_ids("i4h-done-exit-status", doc(d="- built it, exit status 0."), set(), ex)
    expect_ids("i4h-done-all-checks", doc(d="- built it, All checks passed."), set(), ex)
    expect_ids("i4h-from-list", doc(d="- a (commit abc123456); b 9e8d7c6b5 (from ids.txt)."), set(), ex)
    expect_ids("i4h-no-from-list", doc(d="- a (commit abc123456); b 9e8d7c6b5."), {"ids"}, ex)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "h.md"
        f.write_text(HEAD + doc(), encoding="utf-8")
        real_r = globals()["git_resolver"]
        globals()["git_resolver"] = lambda repo: (lambda cid: True, True)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = main([str(f), "--repo", d])
        finally:
            globals()["git_resolver"] = real_r
        if rc == 2:
            expect_ids("i4h-repo-after-file", "- x\n", set(), ex)


def i4i_rows(expect_ids) -> None:
    """Rows for the second check of skill 4 (sl): cue words, 8+ character tokens, URLs, dates, empty stays open."""
    top = "## DONE\n{d}\n## PENDING\n- p (#3).\n## BLOCKED\n{b}\n## PARKED\n- Nothing.\n## NEXT\n1. Run `git status`.\n"

    def doc(d="- a (commit abc123456, 4 passed).", b="- Nothing."):
        return top.format(d=d, b=b)
    real = {"abc123456", "0123456789abcdef0123456789abcdef01234567"}
    ex = lambda cid: cid in real  # noqa: E731
    # 4a: cue "at" dropped; "is"/"of"/"was" between cue and token allowed
    for i, f in enumerate(["the commit is 99999999", "commits 99999999", "merge of 318274659", "the sha was 123456789"]):
        expect_ids(f"sl-4a-fail-{i}", doc(d=f"- a (commit abc123456, 4 passed); {f}."), {"ids"}, ex)
    expect_ids("sl-4a-at-ok", doc(d="- a (commit abc123456, 4 passed); started at 1733644800."), set(), ex)
    # 4b: the id cue counts; the FAIL text names the limitation
    msg = [w for _, c, w in lint(HEAD + doc(d="- a (commit abc123456); user id 1234567890."), ex) if c == "ids"]
    ok_msg = bool(msg) and "if it is a figure, write it with its unit or drop the word id" in msg[0]
    expect_ids("sl-4b-id-limitation-text", doc() if ok_msg else "- x\n", set(), ex)
    # 4c: 8+ characters right after a cue word are checked without the digit lookahead
    expect_ids("sl-4c-fix-deadbeef", doc(d="- a (commit abc123456); fix deadbeef."), {"ids"}, ex)
    expect_ids("sl-4c-commit-abcdefab", doc(d="- a (commit abc123456); commit abcdefab."), {"ids"}, ex)
    expect_ids("sl-4c-cueless-ok", doc(d="- a (commit abc123456); see deadbeef here."), set(), ex)
    expect_ids("sl-4c-short-ok", doc(d="- a (commit abc123456); fix deadbee."), set(), ex)
    # 4d: the segment after /commit/ in an https URL is checked
    expect_ids("sl-4d-url-commit-bad", doc(d="- a (commit abc123456); https://github.com/o/r/commit/9e8d7c6b5 here."), {"ids"}, ex)
    expect_ids("sl-4d-url-commit-ok", doc(d="- a (commit abc123456); https://github.com/o/r/commit/abc123456 here."), set(), ex)
    expect_ids("sl-4d-url-other-ok", doc(d="- a (commit abc123456); https://x.io/c/9e8d7c6b5 here."), set(), ex)
    # 4e: a date-shaped token right after a cue word is checked
    expect_ids("sl-4e-commit-date", doc(d="- a (commit abc123456); commit 20261208."), {"ids"}, ex)
    expect_ids("sl-4e-date-ok", doc(d="- a (commit abc123456); dated 20261208."), set(), ex)
    # 4f: an empty stays open clause fails blocked, whatever the markup or the heading
    for i, b in enumerate(["- Q1 (#8); stays open: none.", "- Q1 (#8); stays open: Nothing.", "- Q1 (#8); stays open: n/a",
                           "- Q1 (#8); **stays open:** none.", "- Q1 (#8); stays open: `none`.",
                           "- Q1 (#8); stays open: *nothing*."]):
        expect_ids(f"sl-4f-empty-{i}", doc(b=b), {"blocked"}, ex)
    expect_ids("sl-4f-joint-heading", "## DONE\n- a (commit abc123456, 4 passed).\n## PENDING\n- p (#3).\n"
               "## PARKED / BLOCKED\n- Q1 (#8); stays open: none.\n## NEXT\n1. Run `git status`.\n", {"blocked"}, ex)
    expect_ids("sl-4f-real-clause-ok", doc(b="- Q1 (#8); stays open: none of the pushes."), set(), ex)


def self_test() -> int:
    ok = True

    def expect_ids(name: str, text: str, want: set[str], resolve) -> None:
        nonlocal ok
        got = {c for _, c, _ in lint(HEAD + text, resolve)}
        if got != want:
            ok = False
            print(f"self-test {name}: want {sorted(want)} got {sorted(got)}")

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
    expect("inline-form", "- DONE: a (commit abc123456).\n- PENDING: b (#3).\n- BLOCKED: c (#3), stays open: d.\n- PARKED: z, see #9; y (issue 4).\n- NEXT: run `git status`.\n", set())
    expect("inline-parked-bad", "- DONE: a (commit abc123456).\n- PENDING: b (#3).\n- BLOCKED: c (#3), stays open: d.\n- PARKED: z, see #9; y later.\n- NEXT: run `git status`.\n", {"parked"})
    expect("variant-headings", GOOD.replace("## BLOCKED", "## BLOCKED / WAITING ON THE OWNER").replace("## PARKED", "## PARKED (follow-ups)"), set())
    expect("empty", "", {"headings"})
    expect("numbered-and-joint", "## 1. DONE\n- a (commit abc123456).\n## 2. PARKED / BLOCKED\n- z, see #9.\n## PENDING\n- p (#3).\n## 3. NEXT (in order)\n1. Run `git status`.\n", set())
    expect("joint-parked-bad", "## DONE\n- a (commit abc123456).\n## PENDING\n- p (#3).\n## 2. PARKED / BLOCKED\n- z later.\n## 3. NEXT (in order)\n1. Run `git status`.\n", {"parked"})
    expect("heading-names-issue-does-not-cover", GOOD.replace("see #12", "later").replace("## PARKED", "## PARKED (issue 709; stored-data changes)"), {"parked"})
    expect("one-line-lettered-list", GOOD.replace("- Z not built, see #12.\n  more words about it.\n- Nothing else.", "(a) one thing; (b) another thing, see #12; (c) a third"), set())
    expect("one-line-lettered-list-no-issue", GOOD.replace("- Z not built, see #12.\n  more words about it.\n- Nothing else.", "(a) one thing; (b) another thing; (c) a third"), {"parked"})
    expect("no-issue-yet-filer-in-item", GOOD.replace("see #12", "no issue yet, the owner files it"), set())
    expect("lead-in-filer-does-not-cover", GOOD.replace("- Z not built, see #12.", "The next session files them with gh.\n- Z not built, no issue yet."), {"parked"})
    expect("no-issue-yet-filed-by", GOOD.replace("see #12", "no issue yet; to be filed by the coordinator"), set())
    expect("no-issue-yet-nobody", GOOD.replace("see #12", "no issue yet, one is to be filed"), {"parked"})
    expect("neither-issue-nor-filer", GOOD.replace("see #12", "left for later; it files itself"), {"parked"})
    expect("next-prose-only", GOOD.replace("`python scripts/x.py`", "scripts/x.py"), {"next"})
    new_rows(expect)
    i4g_rows(expect_ids)
    i4h_rows(expect_ids)
    i4i_rows(expect_ids)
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
        real = globals()["git_resolver"]
        globals()["git_resolver"] = lambda repo: (lambda cid: True, True)
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = main([str(f)])
        finally:
            globals()["git_resolver"] = real
        if "checks failed: 1 of 9" not in out.getvalue():
            ok = False
            print("self-test file run: expected the count line")
        if rc != 1 or f.read_bytes() != before:
            ok = False
            print("self-test file run: expected exit 1 and an unchanged file")
    print("self-test: PASS" if ok else "self-test: FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
