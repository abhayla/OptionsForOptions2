#!/usr/bin/env python3
"""group_failures.py <log file>: group the failing tests of a saved CI log and place infrastructure lines.

Reads a text file (a job log saved with `gh api .../jobs/<id>/logs`). Fetches nothing.
Understands pytest (`FAILED path::test - error`, or the traceback line `path.py:82: AssertionError`), Playwright
(`1) [project] > file.spec.js:12:5 > name`, then an `Error:` line, and the closing "N failed" / "N flaky" summary)
and vitest (`FAIL  file.test.js`). Failures are grouped by test file and normalised error text.
For every group and every infrastructure line it prints the log line number, the workflow step it sits in and,
for infrastructure lines, whether it lies before or after the last test-summary line. When Playwright's summary is
present, tests that failed after retry are told apart from tests that passed on retry.
Exit 0 when the log was read, 2 on a bad input, 1 when --self-test fails.
Usage: python group_failures.py <log file> | --self-test
"""
import re
import sys
from collections import defaultdict

ARROW = chr(0x203A)  # the separator Playwright prints between project, file and test name
STAMP = re.compile(r"^(?:.*?\t)*\d{4}-\d\d-\d\dT[\d:.]+Z\s?")  # gh log prefix: job, step, timestamp
PYTEST = re.compile(r"FAILED\s+(\S+?\.py)(?:::\S+)?(?:\s+-\s+(.*))?$")
PYTEST_LOC = re.compile(r"^((?:tests|tests_app)/\S+\.py):\d+: (\w*(?:Error|Exception)\b.*)$")  # CI log without -rf
ANSI = re.compile(r"\x1b?\[\d+(?:;\d+)*m")  # the runner log may have lost the ESC byte
PLAYWRIGHT = re.compile(r"^\s*\d+\)\s+(?:\[[^\]]+\]\s+\S+\s+)?(\S+\.(?:spec|test)\.\w+):\d+")
PW_SECTION = re.compile(r"^\s*(\d+) (failed|flaky|skipped|passed|did not run|interrupted)\s*(?:\(.*\))?$")
PW_TEST = re.compile(rf"^\s*\[([^\]]+)\]\s+{ARROW}\s+(\S+\.(?:spec|test)\.\w+):(\d+)")
VITEST = re.compile(r"\bFAIL\s+(\S+\.test\.\w+)")
ERROR_LINE = re.compile(r"^\s*(?:Error|AssertionError|expect\()")
SUMMARY = re.compile(r"(?:\b\d+ (?:passed|failed)\b.*(?:\bin \d|\(\d)|\bTests\s+.*\bpassed\b)")  # test summary
STEP = re.compile(r"##\[group\](.*)")
INFRA = re.compile(
    r"(\bE: Failed to fetch|Unable to locate package|mirror (?:sync|error|unavailable)|Could not resolve|"
    r"Temporary failure|ETIMEDOUT|ECONNRESET|Connection (?:reset|timed out)|timed? ?out (?:while )?fetching|"
    r"Service Unavailable|rate limit|runner .*(?:lost|shutdown))", re.IGNORECASE)
ERR_MAX = 100  # characters of error text kept per group; longer text only hides that two errors are the same


def norm(text):
    return re.sub(r"\d+", "N", (text or "no error text").strip())[:ERR_MAX]


class Scan:
    """One pass over the log. Tables map a key to [count, first line number, step name]."""

    def __init__(self):
        self.groups, self.infra = {}, {}
        self.pw = defaultdict(list)
        self.pending = None  # a Playwright header (file, line number) waits for its Error: line
        self.step = "(before the first step)"
        self.section = None  # which Playwright summary block we are inside
        self.last_summary = 0

    def add(self, table, key, no):
        if key in table:
            table[key][0] += 1
        else:
            table[key] = [1, no, self.step]

    def summary_block(self, line):
        """True when the line belongs to Playwright's closing summary and was consumed."""
        sec = PW_SECTION.match(line)
        if sec:
            self.section = sec.group(2)
            return True
        if self.section not in ("failed", "flaky"):
            return False
        t = PW_TEST.match(line)
        if t:
            self.pw[self.section].append(f"[{t.group(1)}] {t.group(2)}:{t.group(3)}")
            return True
        if line.strip():
            self.section = None
        return False

    def failure(self, line, no):
        """True when the line named a failing test and was consumed."""
        m = PYTEST_LOC.match(line) or PYTEST.search(line)
        if m:
            self.add(self.groups, (m.group(1), norm(m.group(2))), no)
            return True
        if self.pending and ERROR_LINE.match(line):
            self.add(self.groups, (self.pending[0], norm(line)), self.pending[1])
            self.pending = None
            return True
        m = PLAYWRIGHT.match(line)
        if m:
            self.flush_pending()
            self.pending = (m.group(1), no)
            return True
        m = VITEST.search(line)
        if m:
            self.add(self.groups, (m.group(1), norm(None)), no)
            return True
        return False

    def flush_pending(self):
        if self.pending:
            self.add(self.groups, (self.pending[0], norm(None)), self.pending[1])
            self.pending = None

    def feed(self, no, raw):
        line = STAMP.sub("", ANSI.sub("", raw))
        s = STEP.search(line)
        if s:
            self.step, self.section = s.group(1).strip()[:70], None
            return
        if SUMMARY.search(line):
            self.last_summary = no
        if self.summary_block(line) or self.failure(line, no):
            return
        if INFRA.search(line):
            self.add(self.infra, line.strip()[:160], no)


def parse(text):
    scan = Scan()
    for no, raw in enumerate(text.splitlines(), 1):
        scan.feed(no, raw)
    scan.flush_pending()
    return {"groups": scan.groups, "infra": scan.infra, "last_summary": scan.last_summary, "pw": dict(scan.pw)}


def status(file, pw):
    """Playwright only: is this spec file in the failed-after-retry list, the passed-on-retry list, or both."""
    failed = any(f" {file}:" in t for t in pw.get("failed", []))
    flaky = any(f" {file}:" in t for t in pw.get("flaky", []))
    if failed and flaky:
        return "mixed (see summary)"
    if failed:
        return "FAILED AFTER RETRY"
    if flaky:
        return "PASSED ON RETRY"
    return ""


def where(first, last):
    if not last:
        return "no summary line"
    return "BEFORE the last summary" if first < last else "AFTER the last summary"


def report(res):
    groups, infra, pw, last = res["groups"], res["infra"], res["pw"], res["last_summary"]
    total = sum(g[0] for g in groups.values())
    if pw:
        print(f"playwright summary: {len(pw.get('failed', []))} failed after retry, "
              f"{len(pw.get('flaky', []))} passed on retry (flaky)")
        for kind, label in (("failed", "failed after retry"), ("flaky", "passed on retry")):
            for t in pw.get(kind, []):
                print(f"  {label}: {t}")
    print(f"failing test results: {total} in {len({f for f, _ in groups})} files, {len(groups)} distinct errors"
          + (" (a retried test counts once per attempt that failed)" if pw else ""))
    for (name, err), (n, first, step) in sorted(groups.items(), key=lambda kv: (-kv[1][0], kv[0])):
        st = status(name, pw) if pw else ""
        print(f"  {n:3d}  {name}  |  {err}  |  line {first}, step: {step}" + (f"  [{st}]" if st else ""))
    print(f"last test-summary line: {last or 'none found'}")
    print(f"infrastructure lines: {sum(v[0] for v in infra.values())} ({len(infra)} distinct)")
    for line, (n, first, step) in sorted(infra.items(), key=lambda kv: -kv[1][0])[:10]:
        print(f"  INFRA  x{n}  first at line {first}, {where(first, last)}, step: {step}  |  {line}")
    if infra and not groups:
        print("verdict hint: no test failed and infrastructure lines exist: infrastructure red, re-run the job once")
    elif infra:
        print("verdict hint: tests failed AND infrastructure lines exist: read each infrastructure line in its step "
              "before blaming it; a line in a passed step, or after the summary, did not fail the tests")
    skeleton(groups, infra, pw, last)


def skeleton(groups, infra, pw, last):
    """Print the answer table with one row per group; the class is left as ? for the reader to fill with one word."""
    print("table skeleton (fill the class with one bare word, put every qualifier in the evidence cell):")
    print("| Group | Class | Evidence (line, quote) | Next step |")
    print("|---|---|---|---|")
    for (name, err), (n, first, _step) in sorted(groups.items(), key=lambda kv: kv[1][1]):
        st = status(name, pw) if pw else ""
        print(f"| {name}, x{n} | ? | line {first}: {err}" + (f"; {st}" if st else "") + " | ? |")
    if infra:
        print("noise lines (not table rows; list them under their own heading with the verdict):")
        for line, (_n, first, _step) in sorted(infra.items(), key=lambda kv: kv[1][1])[:10]:
            print(f"  line {first}, {where(first, last)}: {line}")


class SelfTestError(Exception):
    pass


def expect(what, got, want):
    if got != want:
        raise SelfTestError(f"{what}: got {got!r}, wanted {want!r}")


SAMPLE = "\n".join([
    "2026-11-29T02:00:00.1Z ##[group]Run pytest",
    "test\trun\t2026-11-29T02:55:01.1Z FAILED tests_app/test_a.py::test_one - AssertionError: expected 12 got 13",
    "test\trun\t2026-11-29T02:55:02.1Z FAILED tests_app/test_a.py::test_two - AssertionError: expected 7 got 8",
    f"  1) [desktop-1280] {ARROW} e2e/list.spec.js:12:5 {ARROW} shows label",
    "     Error: expect(received).toHaveText(expected)",
    f"  2) [desktop-1280] {ARROW} e2e/flaky.spec.js:3:1 {ARROW} sometimes",
    "     Error: expect(received).toBe(expected)",
    " FAIL  src/x.test.js",
    "E: Failed to fetch http://archive.ubuntu.com/pool/x.deb  Temporary failure resolving",
    "  1 failed",
    f"    [desktop-1280] {ARROW} e2e/list.spec.js:12:5 {ARROW} shows label",
    "  1 flaky",
    f"    [desktop-1280] {ARROW} e2e/flaky.spec.js:3:1 {ARROW} sometimes",
    "  20 passed (3.1m)",
    "2026-11-29T02:56:00.1Z ##[group]Run tail server.log",
    "Error: read ECONNRESET",
])
SAMPLE_COLOUR = "2026-12-03T18:40:23.7Z \x1b[31mtests_app/test_c.py:82: AssertionError\x1b[0m\n/opt/y.py:5: Error"


def self_test():
    res = parse(SAMPLE)
    groups, infra, pw = res["groups"], res["infra"], res["pw"]
    pytest_group = groups.get(("tests_app/test_a.py", "AssertionError: expected N got N"), [0, 0, ""])
    expect("pytest group count and first line", pytest_group[:2], [2, 2])
    key = ("e2e/list.spec.js", "Error: expect(received).toHaveText(expected)")
    expect("playwright group present", key in groups, True)
    expect("vitest group present", ("src/x.test.js", "no error text") in groups, True)
    expect("playwright summary", pw, {"failed": ["[desktop-1280] e2e/list.spec.js:12"],
                                      "flaky": ["[desktop-1280] e2e/flaky.spec.js:3"]})
    expect("failed-after-retry label", status("e2e/list.spec.js", pw), "FAILED AFTER RETRY")
    expect("passed-on-retry label", status("e2e/flaky.spec.js", pw), "PASSED ON RETRY")
    last = res["last_summary"]
    expect("last summary line", last, 14)
    expect("distinct infrastructure lines", len(infra), 2)
    early = infra["E: Failed to fetch http://archive.ubuntu.com/pool/x.deb  Temporary failure resolving"]
    late = infra["Error: read ECONNRESET"]
    expect("early line placed", where(early[1], last), "BEFORE the last summary")
    expect("late line placed", where(late[1], last), "AFTER the last summary")
    expect("late line step", late[2], "Run tail server.log")
    expect("colour codes stripped, other-file errors ignored", list(parse(SAMPLE_COLOUR)["groups"]),
           [("tests_app/test_c.py", "AssertionError")])
    only = parse("E: Failed to fetch http://mirror.example/x")
    expect("infrastructure-only log", (len(only["groups"]), len(only["infra"]), only["last_summary"]), (0, 1, 0))
    print("self-test: PASS")


def main(argv):
    if argv == ["--self-test"]:
        try:
            self_test()
        except SelfTestError as err:
            print(f"self-test: FAIL {err}")
            return 1
        return 0
    if len(argv) != 1:
        print("usage: group_failures.py <log file> | --self-test", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as err:
        print(f"cannot read {argv[0]}: {err}", file=sys.stderr)
        return 2
    report(parse(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
