#!/usr/bin/env python3
"""audit_unmerged.py: read-only audit of remote branches that are not merged into origin/main.

For each remote branch whose tip is not an ancestor of main it runs two checks and prints one line:
  1. cherry: how many of its commits have no patch-equivalent on main (`git cherry`);
  2. content: for the files those commits touch, is the branch's version already on main (same file content,
     or an older version that main's own history for that path went through)? So work that landed by squash,
     copy or a bundled commit is not called unmerged work.
Classes: ALL-ON-MAIN, PART-ON-MAIN, NOT-ON-MAIN, CANNOT-TELL. The audit reports; it never removes, pushes, fetches
or changes a branch (only `git` read commands are run). Remote refs may be stale: fetch first, yourself.

Usage: python audit_unmerged.py [--repo DIR] [--remote origin] [--main origin/main] [--record FILE] [--self-test]
  --record FILE  also print "NOT IN RECORD" for each branch with work not fully on main whose name FILE lacks.
Exit 0 when the audit ran, 2 on a bad repository, 1 when --self-test fails.
"""
import argparse
import io
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

HIST_MAX = 400  # commits of a path's history on main searched for the branch's version


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


def blob(repo, rev, path):
    rc, out = git(repo, "rev-parse", "--verify", "-q", f"{rev}:{path}")
    return out.strip() if rc == 0 else None


def file_state(repo, main, tip, path):
    """same | gone-both | older-on-main | missing-on-main | differs | cannot-tell"""
    b, m = blob(repo, tip, path), blob(repo, main, path)
    if b == m:
        return "same" if b else "gone-both"
    rc, out = git(repo, "log", main, f"-n{HIST_MAX}", "--format=%H", "--", path)
    if rc != 0:
        return "cannot-tell"
    seen = {blob(repo, h, path) for h in out.split()}
    if b in seen:  # a version main's own history went through (b None: main removed the file later)
        return "older-on-main"
    return "missing-on-main" if m is None else "differs"


def audit_branch(repo, main, ref):
    rc, out = git(repo, "cherry", main, ref)
    if rc != 0:
        return "CANNOT-TELL", "git cherry failed (no common history?)"
    rows = [ln.split() for ln in out.splitlines() if ln.strip()]
    unique = [r[1] for r in rows if r[0] == "+"]
    total = len(rows)
    if not unique:
        return "ALL-ON-MAIN", f"0 of {total} commits lack a patch-equivalent on main"
    files = []
    for sha in unique:
        rc, o = git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "-m", sha)
        files += [f for f in o.splitlines() if f]
    files = sorted(set(files))
    head = f"{len(unique)} of {total} commits have no patch-equivalent on main"
    if not files:
        return "CANNOT-TELL", f"{head}; they touch no file (empty or merge commits)"
    counts, first_bad = {}, None
    for f in files:
        st = file_state(repo, main, ref, f)
        counts[st] = counts.get(st, 0) + 1
        if st in ("missing-on-main", "differs", "cannot-tell") and first_bad is None:
            first_bad = f"{f} ({st})"
    if counts.get("cannot-tell"):
        cls = "CANNOT-TELL"
    else:
        on = sum(counts.get(k, 0) for k in ("same", "gone-both", "older-on-main"))
        cls = "ALL-ON-MAIN" if on == len(files) else ("NOT-ON-MAIN" if on == 0 else "PART-ON-MAIN")
    detail = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    return cls, f"{head}; {len(files)} files: {detail}" + (f"; e.g. {first_bad}" if first_bad else "")


def run(repo, remote, main, record):
    if git(repo, "rev-parse", "--git-dir")[0] != 0:
        print(f"not a git repository: {repo}", file=sys.stderr)
        return 2
    if git(repo, "rev-parse", "--verify", "-q", main)[0] != 0:
        print(f"no such ref: {main}", file=sys.stderr)
        return 2
    shallow = git(repo, "rev-parse", "--is-shallow-repository")[1].strip() == "true"
    out = git(repo, "for-each-ref", "--format=%(refname:short)", f"refs/remotes/{remote}/")[1]
    refs = [r for r in out.split() if r not in (main, f"{remote}/HEAD") and r != remote]
    print(f"main = {main} at {git(repo, 'rev-parse', '--short', main)[1].strip()}; "
          f"{len(refs)} remote branches; read-only; run `git fetch` first if the refs may be stale"
          + ("; SHALLOW clone: results may be wrong" if shallow else ""))
    rows = []
    for ref in refs:
        if git(repo, "merge-base", "--is-ancestor", ref, main)[0] == 0:
            continue  # merged: nothing to audit
        cls, ev = audit_branch(repo, main, ref)
        if shallow and cls != "ALL-ON-MAIN":
            cls = "CANNOT-TELL"
        rows.append((ref, cls, ev))
        print(f"{ref} | {cls} | {ev}")
    print(f"{len(rows)} branches not merged into {main}; "
          + ", ".join(f"{c} {sum(1 for r in rows if r[1] == c)}" for c in
                      ("ALL-ON-MAIN", "PART-ON-MAIN", "NOT-ON-MAIN", "CANNOT-TELL")))
    if record:
        try:
            with open(record, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError as e:
            print(f"cannot read record {record}: {e}", file=sys.stderr)
            return 2
        for ref, cls, _ in rows:
            short = ref.split("/", 1)[1] if "/" in ref else ref
            if cls != "ALL-ON-MAIN" and short not in text:
                print(f"NOT IN RECORD | {ref} | {cls}")
    return 0


def _rm_readonly(func, path, _exc):
    os.chmod(path, 0o700)
    func(path)


def self_test():
    d = tempfile.mkdtemp(prefix="audit-unmerged-selftest-")
    try:
        return _self_test(d)
    finally:
        shutil.rmtree(d, onerror=_rm_readonly)


def _self_test(d):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)

    def g(*a):
        r = subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, env=env)
        if r.returncode:
            raise SystemExit(f"self-test: FAIL (git {' '.join(a)}: {r.stderr.strip()})")
        return r.stdout.strip()

    def commit(msg, *files):
        for name, text in files:
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        g("add", "-A")
        g("commit", "-q", "-m", msg)
        return g("rev-parse", "HEAD")

    g("init", "-q", "-b", "trunk")
    base = commit("base", ("base.txt", "base\n"))
    tips = {}
    for name, files in (("merged", [("m.txt", "m\n")]), ("squashed", [("a.txt", "a\n")]),
                        ("copied", [("b.txt", "b\n")]), ("older", [("d.txt", "v1\n")]),
                        ("part", [("e.txt", "e\n"), ("f.txt", "f\n")]), ("none", [("g.txt", "g\n")])):
        g("checkout", "-q", "-b", name, base)
        tips[name] = commit(f"{name} work", *files)
    g("checkout", "-q", "-b", "empty", base)
    g("commit", "-q", "--allow-empty", "-m", "empty work")
    tips["empty"] = g("rev-parse", "HEAD")
    g("checkout", "-q", "trunk")
    g("merge", "-q", "--no-ff", "-m", "land merged", "merged")
    g("cherry-pick", tips["squashed"])  # same patch, new commit
    commit("bundle", ("b.txt", "b\n"), ("c.txt", "c\n"), ("d.txt", "v1\n"), ("e.txt", "e\n"))
    commit("newer", ("d.txt", "v2\n"))
    for name in ("trunk", *tips):
        g("update-ref", f"refs/remotes/origin/{'main' if name == 'trunk' else name}", g("rev-parse", name))
    before = g("for-each-ref")
    rec = os.path.join(d, ".git", "record.md")
    with open(rec, "w", encoding="utf-8") as f:
        f.write("| `none` | listed |\n")
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = run(d, "origin", "origin/main", rec)
    out = buf.getvalue()
    got = {ln.split(" | ")[0]: ln.split(" | ")[1] for ln in out.splitlines() if ln.startswith("origin/")}
    want = {"origin/squashed": "ALL-ON-MAIN", "origin/copied": "ALL-ON-MAIN", "origin/older": "ALL-ON-MAIN",
            "origin/part": "PART-ON-MAIN", "origin/none": "NOT-ON-MAIN", "origin/empty": "CANNOT-TELL"}
    problems = [f"{k}: got {got.get(k)} want {v}" for k, v in want.items() if got.get(k) != v]
    if "origin/merged" in got:
        problems.append("merged branch was audited")
    if code != 0:
        problems.append(f"exit {code}")
    if "NOT IN RECORD | origin/part | PART-ON-MAIN" not in out or "NOT IN RECORD | origin/none" in out:
        problems.append("record check wrong")
    if "NOT IN RECORD | origin/empty | CANNOT-TELL" not in out:
        problems.append("record check missed the CANNOT-TELL branch")
    if g("for-each-ref") != before:
        problems.append("refs changed")
    if problems:
        print(out)
        print("self-test: FAIL " + "; ".join(problems))
        return 1
    print("self-test: PASS")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--remote", default="origin")
    ap.add_argument("--main", default="origin/main")
    ap.add_argument("--record")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    return self_test() if a.self_test else run(a.repo, a.remote, a.main, a.record)


if __name__ == "__main__":
    sys.exit(main())
