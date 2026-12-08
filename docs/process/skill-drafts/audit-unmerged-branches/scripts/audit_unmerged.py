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
Also printed: "RECORD ROWS" (rows per label and proof, "could not parse" when the table differs), "RECORD TAGS" (rows
per tag), "OWN TAG" (another tag sits exactly at a row's sha), "tag is N commits beyond the row's sha" (OK-CONTAINS),
and "SHARED PATCHES | a | b | K" (K commits with no patch-equivalent on main that both audited refs carry, so their
patch counts must not be added). A ref with no merge base with main, or more than MAX_UNIQUE commits not on main, is
CANNOT-TELL "no common history" at once.
Exit codes: 0 the audit ran; 1 --self-test failed; 2 bad repository or unreadable record; 3 nothing to audit (no remote
branches and no tags matched: an empty audit is not a clean one); 4 partial: main is missing, so no branch was
audited, but the record checks (RECORD TAG, SHARED TAG, RECORD ROWS, RECORD TAGS) still ran.
"""
import argparse
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout

MAX_UNIQUE = 2000  # more unique commits than this: no useful comparison, answer CANNOT-TELL
EXIT_BAD = 2
EXIT_PARTIAL = 4
TEXT_EXT = (".md", ".txt", ".rst", ".csv")  # a branch with only these holds text, not code (.json, .html are product code)
MEDIA_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".pdf")  # images and documents, not code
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


def content_kind(files):
    """Content line: code A of M files, text B, images C; wording for the no-code cases."""
    low = [f.lower() for f in files]
    text = sum(1 for f in low if f.endswith(TEXT_EXT))
    img = sum(1 for f in low if f.endswith(MEDIA_EXT))
    a, m = len(files) - text - img, len(files)
    noun = "1 file" if m == 1 else f"{m} files"
    tail = f"text {text}, images {img}"
    if a:
        return f"content: code {a} of {noun}, {tail}"
    if img == 0:
        return f"content: text only, no product code ({noun}, {tail})"
    if text == 0:
        return f"content: images only ({noun}, {tail})"
    return f"content: text and images, no product code ({noun}, {tail})"


def audit_branch(repo, main, ref):
    """(class, evidence, set of commits with no patch-equivalent on main)"""
    nohist = f"no common history with main (no merge base, or more than {MAX_UNIQUE} commits not on main)"
    if git(repo, "merge-base", main, ref)[0] != 0:
        return "CANNOT-TELL", nohist, set()
    rc, out = git(repo, "rev-list", "--count", f"{main}..{ref}")
    if rc != 0 or int(out.strip() or 0) > MAX_UNIQUE:
        return "CANNOT-TELL", nohist, set()
    rc, out = git(repo, "cherry", main, ref)
    if rc != 0:
        return "CANNOT-TELL", "git cherry failed", set()
    rows = [ln.split() for ln in out.splitlines() if ln.strip()]
    unique = [r[1] for r in rows if r[0] == "+"]
    total = len(rows)
    if not unique:
        return "ALL-ON-MAIN", f"0 of {total} commits lack a patch-equivalent on main", set()
    files = []
    for sha in unique:
        rc, o = git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", "-m", sha)
        files += [f for f in o.splitlines() if f]
    files = sorted(set(files))
    head = f"{len(unique)} of {total} commits have no patch-equivalent on main"
    if not files:
        return "CANNOT-TELL", f"{head}; they touch no file (empty or merge commits)", set(unique)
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
    kind = content_kind(files)
    return cls, f"{head}; {len(files)} {'file' if len(files) == 1 else 'files'}: {detail}; {kind}" + (f"; e.g. {first_bad}" if first_bad else ""), set(unique)


ROW = re.compile(r"^\|[^|]*\|\s*`([^`]+)`\s*\|\s*([0-9a-f]{7,40})\s*\|[^`]*tag `([^`]+)`")


def tag_commit(repo, tag):
    rc, out = git(repo, "rev-parse", "--verify", "-q", f"refs/tags/{tag}^{{commit}}")
    return out.strip() if rc == 0 else None


def tag_facts(repo, main, tag, tip):
    """One mechanical line per cited tag: its sha, whether it is an ancestor of main, and the cherry count."""
    if tip is None:
        return f"TAG FACTS | {tag} | tag missing"
    if main is None:
        return f"TAG FACTS | {tag} | {tip[:12]} | main not available: ancestry and cherry not checked"
    anc = "yes" if git(repo, "merge-base", "--is-ancestor", tip, main)[0] == 0 else "no"
    rc, out = git(repo, "cherry", main, tip)
    marks = [ln.split()[0] for ln in out.splitlines() if ln.strip()] if rc == 0 else []
    cherry = f"cherry count {marks.count('+')} of {len(marks)}" if rc == 0 else "cherry failed"
    return f"TAG FACTS | {tag} | {tip[:12]} | ancestor of {main}: {anc} | {cherry}"


def check_record_tags(repo, text, main=None):
    """One line per record row that cites a tag: does the tag hold the row's sha? Then tags shared by different shas.
    Returns the set of tags that sit exactly at some row's sha (a restore route under the branch's own sha)."""
    rows = [m.groups() for m in (ROW.match(ln) for ln in text.splitlines()) if m]
    counts, by_tag, own, refs_of, facts, sha_of = {}, {}, set(), {}, set(), {}
    for ref, sha, tag in rows:
        by_tag.setdefault(tag, set()).add(sha)
        refs_of.setdefault(tag, set()).add(ref)
        sha_of.setdefault((tag, ref), set()).add(sha)
        tip = tag_commit(repo, tag)
        if tag not in facts:
            facts.add(tag)
            print(tag_facts(repo, main, tag, tip))
        full, extra = None, ""
        rc, o = git(repo, "rev-parse", "--verify", "-q", f"{sha}^{{commit}}")
        if rc == 0:
            full = o.strip()
        if tip is None:
            st = "TAG-MISSING"
        elif tip.startswith(sha):
            st = "OK-POINTS-AT"
        elif full is None:
            st = "SHA-UNKNOWN"
        elif git(repo, "merge-base", "--is-ancestor", full, tip)[0] == 0:
            st = "OK-CONTAINS"
            n = git(repo, "rev-list", "--count", f"{full}..{tip}")[1].strip()
            extra = f" (tag is {n} commits beyond the row's sha)"
        else:
            st = "WRONG-TAG"
            extra = f" (tag is at {tip[:12]})"
        counts[st] = counts.get(st, 0) + 1
        print(f"RECORD TAG | {ref} | {sha} | {tag} | {st}{extra}")
        owned = []
        if full and st != "OK-POINTS-AT":
            for other in git(repo, "tag", "--points-at", full)[1].split():
                if other != tag:
                    own.add(other)
                    owned.append(other)
                    print(f"OWN TAG | {ref} | {other}")
        if st in ("WRONG-TAG", "TAG-MISSING", "SHA-UNKNOWN") and not owned:
            print(f"RESTORE FAILS | {ref} | {sha} | tag {tag} does not give the branch its own tip, and no other tag sits at it")
    for tag, shas in sorted(by_tag.items()):
        if len(shas) > 1:
            print(f"SHARED TAG | {tag} | cited with {len(shas)} different shas: {', '.join(sorted(shas))}")
    for tag, refs in sorted(refs_of.items()):
        # one branch under a local and a remote name (the remote name is "<remote>/<local>") with one sha is not a duplicate
        canon = {(r.split("/", 1)[1] if "/" in r and r.split("/", 1)[1] in refs else r) for r in refs}
        shas = {x[:7] for r in refs for x in sha_of[(tag, r)]}
        if len(canon) == 1 and len(shas) == 1:
            continue
        if len(refs) > 1:
            print(f"DUPLICATE TAG | {tag} | cited by {len(refs)} branches: {', '.join(sorted(refs))}; one tip cannot be each branch's own")
    summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "none"
    print(f"{len(rows)} record rows cite a tag; {summary}")
    return own


GENERIC = re.compile(r"^\|[^|]*\|\s*`[^`]+`\s*\|\s*[0-9a-f]{7,40}\s*\|\s*([^|]*?)\s*\|[^|]*\|\s*(.*?)\s*\|?\s*$")


def summarize_record(text):
    """Rows per label and proof, rows per tag. Says so when the table does not have the expected columns."""
    by, tags, bad = {}, {}, 0
    for ln in text.splitlines():
        if not ln.startswith("|") or "`" not in ln:
            continue
        m = GENERIC.match(ln)
        if not m:
            bad += 1
            continue
        label, proof = m.groups()
        t = re.search(r"tag `([^`]+)`", proof)
        kind = "tag" if t else ("ancestor" if "ancestor" in proof else (proof[:30] or "no proof"))
        by[f"{label}/{kind}"] = by.get(f"{label}/{kind}", 0) + 1
        if t:
            tags[t.group(1)] = tags.get(t.group(1), 0) + 1
    n = sum(by.values())
    if not n:
        print("RECORD ROWS | could not parse: no table rows of the form | kind | `ref` | sha | label | action | proof |"
              + (f" ({bad} table lines did not parse)" if bad else ""))
        return
    print(f"RECORD ROWS | {n} rows | " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())))
    if bad:
        print(f"RECORD ROWS | {bad} table lines did not parse")
    print("RECORD TAGS | " + (", ".join(f"{k} {v}" for k, v in sorted(tags.items())) or "no row cites a tag"))


def run(repo, remote, main, record, tags=None, evidence_tip=None):
    if git(repo, "rev-parse", "--git-dir")[0] != 0:
        print(f"not a git repository: {repo}", file=sys.stderr)
        return 2
    if git(repo, "rev-parse", "--verify", "-q", main)[0] != 0:
        print(f"MAIN MISSING: no such ref: {main}. No branch was audited; fetch it, or answer from the inputs and say "
              "they were not re-checked here. The record checks below do not need main.")
        if record and check_record(repo, record, []) == EXIT_BAD:
            return EXIT_BAD
        return EXIT_PARTIAL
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
        cls, ev, uniq = audit_branch(repo, main, f"{ref}^{{commit}}")
        if shallow and cls != "ALL-ON-MAIN":
            cls = "CANNOT-TELL"
        label = "tag:" + ref[len("refs/tags/"):] if ref.startswith("refs/tags/") else ref[len("refs/remotes/"):]
        rows.append((label, cls, ev, uniq))
        print(f"{label} | {cls} | {ev}")
    print(f"{len(rows)} refs not merged into {main}; "
          + ", ".join(f"{c} {sum(1 for r in rows if r[1] == c)}" for c in
                      ("ALL-ON-MAIN", "PART-ON-MAIN", "NOT-ON-MAIN", "CANNOT-TELL")))
    ordered = sorted(rows)
    for i, (a, _, _, ua) in enumerate(ordered):
        for b, _, _, ub in ordered[i + 1:]:
            if ua & ub:
                print(f"SHARED PATCHES | {a} | {b} | {len(ua & ub)}")
    if record and check_record(repo, record, rows, main) == EXIT_BAD:
        return EXIT_BAD
    here = git(repo, 'rev-parse', '--short', main)[1].strip()
    if evidence_tip is not None:
        rc, full = git(repo, "rev-parse", "--verify", "-q", "--end-of-options", f"{evidence_tip}^{{commit}}")
        state = (f"commit {full.strip()[:9]} found in this checkout" if rc == 0 and evidence_tip.strip()
                 else "NOT VERIFIED: not a commit in this checkout; taken from the inputs as stated")
        print(f"Script check against {main} at {here} (checkout, not the evidence tip)")
        print(f"Evidence tip {evidence_tip!r}: {state}")
        print(f"Verdicts hold for {evidence_tip}; re-run when main moves.")
    else:
        print(f"Verdicts hold for {main} at {here}; re-run when main moves.")
    return 3 if not refs and not tagrefs else 0


def check_record(repo, record, rows, main=None):
    """Record checks; they need no main. Returns 2 when the record cannot be read."""
    try:
        with open(record, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        print(f"cannot read record {record}: {e}", file=sys.stderr)
        return 2
    summarize_record(text)
    own = check_record_tags(repo, text, main)
    for label, cls, _, _ in rows:
        short = label[len("tag:"):] if label.startswith("tag:") else (label.split("/", 1)[1] if "/" in label else label)
        if cls != "ALL-ON-MAIN" and short not in text and short not in own:
            print(f"NOT IN RECORD | {label} | {cls}")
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
    g("checkout", "-q", "-b", "child", tips["part"])  # cut from "part": repeats its commit
    tips["child"] = commit("child work", ("child.txt", "c\n"))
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
    g("tag", "archive/z/own", gone)  # a second tag exactly at the sha of a record row, named in no record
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
        f.write(row.format("dupb", gone[:12], "archive/z/own").replace("remote", "local"))   # same branch, local name
        f.write(row.format("origin/dupb", gone[:12], "archive/z/own"))   # same branch, remote name, same sha
        f.write(f"| local | `anc` | {base[:12]} | CONTAINED | deleted | ancestor of origin/main |\n")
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
    for line in ("tag is 1 commits beyond the row's sha", "OWN TAG | origin/sub | archive/x/gone"):
        if not any(line in ln for ln in out.splitlines()):
            problems.append(f"record tag line missing: {line}")
    if "NOT IN RECORD | tag:archive/z/own" in out or "NOT IN RECORD | tag:archive/y/lone" not in out:
        problems.append("own tag still called unrecorded, or a lone tag no longer reported")
    for line in ("RECORD ROWS | 8 rows | CONTAINED/ancestor 1, CONTAINED/tag 7",
                 "RECORD TAGS | archive/x/gone 3, archive/x/gone2 1, archive/x/nope 1, archive/z/own 2", "1 table lines did not parse"):
        if line not in out:
            problems.append(f"record summary missing: {line}")
    for pat in (r"TAG FACTS \| archive/x/gone \| [0-9a-f]{12} \| ancestor of origin/main: no \| cherry count \d+ of \d+",
                r"RESTORE FAILS \| origin/other \|", r"DUPLICATE TAG \| archive/x/gone \| cited by \d+ branches",
                r"content: text only, no product code", r"Verdicts hold for origin/main at [0-9a-f]+; re-run when main moves\."):
        if not re.search(pat, out):
            problems.append(f"mechanical line missing: {pat}")
    if "DUPLICATE TAG | archive/z/own" in out:
        problems.append("DUPLICATE TAG printed for one branch under a local and a remote name")
    for files, want in ((["a.py"], "content: code 1 of 1 file, text 0, images 0"),
                        (["a.json", "b.html", "c.md"], "content: code 2 of 3 files, text 1, images 0"),
                        (["a.md", "b.csv"], "content: text only, no product code (2 files, text 2, images 0)"),
                        (["a.png"], "content: images only (1 file, text 0, images 1)"),
                        (["a.PNG", "b.pdf", "c.svg"], "content: images only (3 files, text 0, images 3)"),
                        (["a.md", "b.png"], "content: text and images, no product code (2 files, text 1, images 1)"),
                        (["a.py", "b.md", "c.png"], "content: code 1 of 3 files, text 1, images 1")):
        if content_kind(files) != want:
            problems.append(f"content_kind({files}): got {content_kind(files)!r} want {want!r}")
    if "SHARED PATCHES | origin/child | origin/part | 1" not in out:
        problems.append("shared patches not printed")
    bad = io.StringIO()
    odd = os.path.join(d, ".git", "odd.md")
    with open(odd, "w", encoding="utf-8") as f:
        f.write("| a | b |\n| 1 | 2 |\n")
    with redirect_stdout(bad):
        run(d, "origin", "origin/main", odd)
    if "RECORD ROWS | could not parse" not in bad.getvalue():
        problems.append("odd record table not reported as unparsed")
    # a main with no common history must answer at once, not walk thousands of commits
    g("checkout", "-q", "--orphan", "orph")
    g("rm", "-rq", "-f", ".")
    g("commit", "-q", "--allow-empty", "-m", "unrelated main")
    g("update-ref", "refs/remotes/other/main", g("rev-parse", "HEAD"))
    g("checkout", "-q", "-f", "trunk")
    g("branch", "-q", "-D", "orph")
    t0 = time.monotonic()  # (ref removed again below)
    nohist = io.StringIO()
    with redirect_stdout(nohist):
        run(d, "origin", "other/main", None)
    if time.monotonic() - t0 > 5 or "| CANNOT-TELL | no common history" not in nohist.getvalue():
        problems.append("history-less main: not CANNOT-TELL 'no common history' within 5 s")
    g("update-ref", "-d", "refs/remotes/other/main")
    global MAX_UNIQUE
    keep, MAX_UNIQUE = MAX_UNIQUE, 0
    try:
        too = audit_branch(d, "origin/main", "origin/part")
    finally:
        MAX_UNIQUE = keep
    if too[0] != "CANNOT-TELL" or "no common history" not in too[1]:
        problems.append("more than MAX_UNIQUE commits not refused")
    # main missing: say so, still run the record checks, exit with the partial code
    miss = io.StringIO()
    with redirect_stdout(miss):
        code3 = run(d, "origin", "origin/nomain", rec, "archive/")
    text3 = miss.getvalue()
    if code3 != EXIT_PARTIAL or "MAIN MISSING" not in text3 or "RECORD TAG | origin/gone" not in text3:
        problems.append(f"main missing: exit {code3}, record checks not run")
    # evidence tip: the closing line names the inputs' tip; the checkout's main is a separate, labelled line
    ev = io.StringIO()
    with redirect_stdout(ev):
        run(d, "origin", "origin/main", None, evidence_tip="abc1234")
    evl = [ln for ln in ev.getvalue().splitlines() if ln.strip()]
    if evl[-1] != "Verdicts hold for abc1234; re-run when main moves." or not any(
            re.match(r"Script check against origin/main at [0-9a-f]+ \(checkout, not the evidence tip\)", ln) for ln in evl):
        problems.append("evidence tip: closing line not the given tip, or checkout line not separate")
    for tip, want in (("abc1234", "NOT VERIFIED"), ("HEAD", "found in this checkout"), ("", "NOT VERIFIED")):
        tb = io.StringIO()
        with redirect_stdout(tb):
            run(d, "origin", "origin/main", None, evidence_tip=tip)
        tl = [ln for ln in tb.getvalue().splitlines() if ln.strip()]
        tipline = [ln for ln in tl if ln.startswith("Evidence tip ")]
        if len(tipline) != 1 or want not in tipline[0] or (want == "found in this checkout") != ("NOT VERIFIED" not in tipline[0]):
            problems.append(f"evidence tip {tip!r}: tip line does not say {want!r}")
        if not tl[-1].startswith("Verdicts hold for"):
            problems.append(f"evidence tip {tip!r}: closing line not last")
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
    ap.add_argument("--evidence-tip", metavar="SHA",
                    help="the main tip the input files were taken at; the closing line names it, the checkout's main "
                         "is printed as a separate line")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    return self_test() if a.self_test else run(a.repo, a.remote, a.main, a.record, a.tags, a.evidence_tip)


if __name__ == "__main__":
    sys.exit(main())
