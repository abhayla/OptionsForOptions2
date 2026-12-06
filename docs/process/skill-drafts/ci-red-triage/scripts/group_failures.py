#!/usr/bin/env python3
"""group_failures.py <log file>: group the failing tests of a saved CI log and flag infrastructure lines.

Reads a text file (for example the output of `gh run view <id> --log-failed` saved to disk). Fetches nothing.
Understands pytest (`FAILED path::test - error`, or the traceback line `path.py:82: AssertionError`), Playwright (`1) [project] > file.spec.js:12:5 > name`, then an
`Error:` line) and vitest (`FAIL  file.test.js`). Failures are grouped by test file and normalised error text.
Exit 0 when the log was read, 2 on a bad input.
Usage: python group_failures.py <log file> | --self-test
"""
import re
import sys
from collections import defaultdict

STAMP = re.compile(r"^(?:.*?\t)*\d{4}-\d\d-\d\dT[\d:.]+Z\s?")  # gh log prefix: job, step, timestamp
PYTEST = re.compile(r"FAILED\s+(\S+?\.py)(?:::\S+)?(?:\s+-\s+(.*))?$")
PYTEST_LOC = re.compile(r"^((?:tests|tests_app)/\S+\.py):\d+: (\w*(?:Error|Exception)\b.*)$")  # CI log without -rf
ANSI = re.compile(r"\x1b\[[0-9;]*m")
PLAYWRIGHT = re.compile(r"^\s*\d+\)\s+(?:\[[^\]]+\]\s+\S+\s+)?(\S+\.(?:spec|test)\.\w+):\d+")
VITEST = re.compile(r"\bFAIL\s+(\S+\.test\.\w+)")
ERROR_LINE = re.compile(r"^\s*(?:Error|AssertionError|expect\()")
INFRA = re.compile(
    r"(\bE: Failed to fetch|Unable to locate package|mirror (?:sync|error|unavailable)|Could not resolve|Temporary failure|"
    r"ETIMEDOUT|ECONNRESET|Connection (?:reset|timed out)|timed? ?out (?:while )?fetching|"
    r"Service Unavailable|rate limit|runner .*(?:lost|shutdown))", re.IGNORECASE)
ERR_MAX = 100  # characters of error text kept per group; longer text only hides that two errors are the same


def norm(text):
    return re.sub(r"\d+", "N", (text or "no error text").strip())[:ERR_MAX]


def parse(text):
    groups = defaultdict(int)
    infra = defaultdict(int)
    pending = None  # a Playwright header waits for its Error: line
    for raw in text.splitlines():
        line = STAMP.sub("", ANSI.sub("", raw))
        m = PYTEST_LOC.match(line)
        if m:
            groups[(m.group(1), norm(m.group(2)))] += 1
            continue
        if pending and ERROR_LINE.match(line):
            groups[(pending, norm(line))] += 1
            pending = None
            continue
        m = PYTEST.search(line)
        if m:
            groups[(m.group(1), norm(m.group(2)))] += 1
            continue
        m = PLAYWRIGHT.match(line)
        if m:
            if pending:
                groups[(pending, norm(None))] += 1
            pending = m.group(1)
            continue
        m = VITEST.search(line)
        if m:
            groups[(m.group(1), norm(None))] += 1
            continue
        if INFRA.search(line):
            infra[line.strip()[:160]] += 1
    if pending:
        groups[(pending, norm(None))] += 1
    return groups, infra


def report(groups, infra):
    total = sum(groups.values())
    print(f"failing tests: {total} in {len({f for f, _ in groups})} files, {len(groups)} distinct errors")
    for (name, err), n in sorted(groups.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {n:3d}  {name}  |  {err}")
    print(f"infrastructure lines: {sum(infra.values())} ({len(infra)} distinct)")
    for line, n in sorted(infra.items(), key=lambda kv: -kv[1])[:10]:
        print(f"  INFRA  x{n}  {line}")
    if infra and not groups:
        print("verdict hint: no test failed and infrastructure lines exist: infrastructure red, re-run the job once")
    elif infra:
        print("verdict hint: test failures AND infrastructure lines: fix the tests first, the job may also need one re-run")


def self_test():
    log = "\n".join([
        "test\trun\t2026-11-29T02:55:01.1Z FAILED tests_app/test_a.py::test_one - AssertionError: expected 12 got 13",
        "test\trun\t2026-11-29T02:55:02.1Z FAILED tests_app/test_a.py::test_two - AssertionError: expected 7 got 8",
        "  1) [desktop-1280] › e2e/list.spec.js:12:5 › shows label",
        "     Error: expect(received).toHaveText(expected)",
        " FAIL  src/x.test.js",
        "E: Failed to fetch http://archive.ubuntu.com/pool/x.deb  Temporary failure resolving",
    ])
    groups, infra = parse(log)
    assert groups[("tests_app/test_a.py", "AssertionError: expected N got N")] == 2, dict(groups)
    assert ("e2e/list.spec.js", "Error: expect(received).toHaveText(expected)") in groups, dict(groups)
    assert ("src/x.test.js", "no error text") in groups, dict(groups)
    assert len(infra) == 1, infra
    real = parse("2026-12-03T18:40:23.7Z \x1b[31mtests_app/test_c.py:82: AssertionError\x1b[0m\n/opt/x/site-packages/y.py:5: Error")[0]
    assert list(real) == [("tests_app/test_c.py", "AssertionError")], dict(real)
    only_infra, infra2 = parse("E: Failed to fetch http://mirror.example/x")
    assert not only_infra and len(infra2) == 1
    print("self-test: PASS")


def main(argv):
    if argv == ["--self-test"]:
        self_test()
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
    report(*parse(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
