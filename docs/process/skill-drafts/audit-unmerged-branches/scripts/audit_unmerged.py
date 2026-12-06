#!/usr/bin/env python3
"""audit_unmerged.py: read-only audit of remote branches that are not merged into origin/main.

For each remote branch whose tip is not an ancestor of main it runs two checks and prints one line:
  1. cherry: how many of its commits have no patch-equivalent on main (`git cherry`);
  2. content: for the files those commits touch, is the branch's version already on main (same file content,
     or an older version that main's own history for that path went through)? So work that landed by squash,
     copy or a bundled commit is not called unmerged work.
Classes: ALL-ON-MAIN, PART-ON-MAIN, NOT-ON-MAIN, CANNOT-TELL. The audit reports; it never removes, pushes, fetches
or changes a branch (only `git` read commands are run). Remote refs may be stale: fetch first, yourself.

Usage: python audit_unmerged.py [--repo DIR] [--remote origin] [--main origin/main] [--record FILE]
                                [--tags PREFIX] [--self-test]
  --record FILE  also print "NOT IN RECORD" for each branch with work not fully on main whose name FILE lacks, and,
                 for each table row of FILE that names a tag (a backticked ref, a sha, and tag `name`), one
                 "RECORD TAG" line saying whether that tag really holds the row's sha (OK-POINTS-AT, OK-CONTAINS,
                 WRONG-TAG, TAG-MISSING, SHA-UNKNOWN) and one "SHARED TAG" line for a tag cited by rows with
                 different shas.
  --tags PREFIX  also audit every tag under refs/tags/PREFIX (e.g. archive/) as if it were a branch: a deleted branch
                 often survives only as an archive tag.
Exit 0 when the audit ran, 2 on a bad repository, 3 when there is nothing to audit (no remote branches and no tags
matched: an empty audit is not a clean one), 1 when --self-test fails.
"""
import argparse
import io
import os
import re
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


ROW = re.compile(r"^\|[^|]*\|\s*`([^`]+)`\s*\|\s*([0-9a-f]{7,40})\s*\|[^`]*tag `([^`]+)`")


def tag_commit(repo, tag):
    rc, out = git(repo, "rev-parse", "--verify", "-q", f"refs/tags/{tag}^{{commit}}")
    return out.strip() if rc == 0 else None


def check_record_tags(repo, text):
    """One line per record row that cites a tag: does the tag hold the row's sha? Then tags shared by different shas."""
    rows = [m.groups() for m in (ROW.match(ln) for ln in text.splitlines()) if m]
    counts, by_tag = {}, {}
    for ref, sha, tag in rows:
        by_tag.setdefault(tag, set()).add(sha)
        tip = tag_commit(repo, tag)
        if tip is None:
            st = "TAG-MISSING"
        elif tip.startswith(sha):
            st = "OK-POINTS-AT"
        else:
            rc, full = git(repo, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}")
            if rc != 0:
                st = "SHA-UNKNOWN"
            elif git(repo, "merge-base", "--is-ancestor", full.strip(), tip)[0] == 0:
                st = "OK-CONTAINS"
            else:
                st = "WRONG-TAG"
        counts[st] = counts.get(st, 0) + 1
        print(f"RECORD TAG | {ref} | {sha} | {tag} | {st}" + (f" (tag is at {tip[:12]})" if tip and st == "WRONG-TAG" else ""))
    for tag, shas in sorted(by_tag.items()):
        if len(shas) > 1:
            print(f"SHARED TAG | {tag} | cited with {len(shas)} different shas: {', '.join(sorted(shas))}")
    print(f"{len(rows)} record rows cite a tag; " + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none"))


def run(repo, remote, main, record, tags=None):
    if git(repo, "rev-parse", "--git-dir")[0] != 0:
        print(f"not a git repository: {repo}", file=sys.stderr)
        return 2
    if git(repo, "rev-parse", "--verify", "-q", main)[0] != 0:
        print(f"no such ref: {main}", file=sys.stderr)
        return 2
    shallow = git(repo, "rev-parse", "--is-shallow-repository")[1].strip() == "true"
    out = git(repo, "for-each-ref", "--format=%(refname)", f"refs/remotes/{remote}/")[1]
    refs = [r for r in out.split() if r not in (f"refs/remotes/{main}", f"refs/remotes/{remote}/HEAD")]
    tagrefs = []
    if tags is not None:
        tagrefs = git(repo, "for-each-ref", "--format=%(refname)", f"refs/tags/{tags}")[1].split()
    print(f"main = {main} at {git(repo, 'rev-parse', '--short', main)[1].strip()}; "
          f"{len(refs)} remote branches" + (f", {len(tagrefs)} tags under {tags}" if tags is not None else "")
          + "; read-only; run `git fetch` first if the refs may be stale"
          + ("; SHALLOW clone: results may be wrong" if shallow else ""))
    if not refs and not tagrefs:
        print(f"NOTHING TO AUDIT: no refs under refs/remotes/{remote}/ (and no tags matched). This is not a clean "
              "result; fetch the branches (or pass --tags for archive tags) and run again.")
    rows = []
    for ref in refs + tagrefs:
        if git(repo, "merge-base", "--is-ancestor", f"{ref}^{{commit}}", main)[0] == 0:
            continue  # merged: nothing to audit
        cls, ev = audit_branch(repo, main, f"{ref}^{{commit}}")
        if shallow and cls != "ALL-ON-MAIN":
            cls = "CANNOT-TELL"
        label = "tag:" + ref[len("refs/tags/"):] if ref.startswith("refs/tags/") else ref[len("refs/remotes/"):]
        rows.append((label, cls, ev))
        print(f"{label} | {cls} | {ev}")
    print(f"{len(rows)} refs not merged into {main}; "
          + ", ".join(f"{c} {sum(1 for r in rows if r[1] == c)}" for c in
                      ("ALL-ON-MAIN", "PART-ON-MAIN", "NOT-ON-MAIN", "CANNOT-TELL")))
    if record:
        try:
            with open(record, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError as e:
            print(f"cannot read record {record}: {e}", file=sys.stderr)
            return 2
        for label, cls, _ in rows:
            short = label[len("tag:"):] if label.startswith("tag:") else (label.split("/", 1)[1] if "/" in label else label)
            if cls != "ALL-ON-MAIN" and short not in text:
                print(f"NOT IN RECORD | {label} | {cls}")
        check_record_tags(repo, text)
    return 3 if not refs and not tagrefs else 0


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
    # branches that survive only as tags: a lightweight tag, an annotated tag one commit further on, one nobody recorded
    g("checkout", "-q", "-b", "side", base)
    gone = commit("gone work", ("gone.txt", "x\n"))
    g("tag", "archive/x/gone", gone)
    gone2 = commit("gone work 2", ("gone2.txt", "y\n"))
    g("tag", "-a", "-m", "annotated", "archive/x/gone2", gone2)
    g("checkout", "-q", "-b", "side2", base)
    commit("lone work", ("lone.txt", "z\n"))
    g("tag", "archive/y/lone")
    g("tag", "archive/x/landed", tips["merged"])  # a tag on a merged tip: nothing to audit
    g("checkout", "-q", "trunk")
    g("branch", "-q", "-D", "side", "side2")
    before = g("for-each-ref")
    rec = os.path.join(d, ".git", "record.md")
    row = "| remote | `origin/{}` | {} | CONTAINED | deleted | tag `{}` on origin |\n"
    with open(rec, "w", encoding="utf-8") as f:
        f.write("| `none` | listed |\n")
        f.write(row.format("gone", gone[:12], "archive/x/gone"))      # tag points at the sha
        f.write(row.format("sub", gone[:12], "archive/x/gone2"))      # tag is further on and holds the sha
        f.write(row.format("miss", gone[:12], "archive/x/nope"))      # tag does not exist
        f.write(row.format("other", tips["none"][:12], "archive/x/gone"))  # tag holds another commit, shared tag
        f.write(row.format("unk", "deadbeefdead", "archive/x/gone"))  # sha not in the repository
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = run(d, "origin", "origin/main", rec, "archive/")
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
    for line in ("tag:archive/x/gone | NOT-ON-MAIN", "tag:archive/x/gone2 | NOT-ON-MAIN", "tag:archive/y/lone | NOT-ON-MAIN",
                 "NOT IN RECORD | tag:archive/y/lone | NOT-ON-MAIN"):
        if line not in out:
            problems.append(f"tag audit missing: {line}")
    if "archive/x/landed |" in out or "NOT IN RECORD | tag:archive/x/gone" in out:
        problems.append("tag audit wrong: merged tag audited or recorded tag called unrecorded")
    for st, who in (("OK-POINTS-AT", "origin/gone"), ("OK-CONTAINS", "origin/sub"), ("TAG-MISSING", "origin/miss"),
                    ("WRONG-TAG", "origin/other"), ("SHA-UNKNOWN", "origin/unk")):
        if not any(ln.startswith(f"RECORD TAG | {who} |") and f"| {st}" in ln for ln in out.splitlines()):
            problems.append(f"record tag check: {who} should be {st}")
    if "SHARED TAG | archive/x/gone | cited with 3 different shas" not in out:
        problems.append("shared tag not flagged")
    nothing = io.StringIO()
    with redirect_stdout(nothing):
        code2 = run(d, "nosuchremote", "origin/main", None)
    if code2 != 3 or "NOTHING TO AUDIT" not in nothing.getvalue():
        problems.append("empty audit was not refused")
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
    ap.add_argument("--tags", metavar="PREFIX", help="also audit tags under refs/tags/PREFIX as if they were branches")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    return self_test() if a.self_test else run(a.repo, a.remote, a.main, a.record, a.tags)


if __name__ == "__main__":
    sys.exit(main())
