import re, subprocess, sys
R = "/tmp/claude-0/s/959783440651/scratchpad/u-co/cleanup-without"
F = sys.argv[1]
rows = []
for l in open(F):
    if l.startswith("| ") and not l.startswith("| Kind") and not l.startswith("|---"):
        c = [x.strip().strip("`") for x in l.strip().strip("|").split("|")]
        rows.append(c)
print("rows", len(rows))
def g(*a):
    return subprocess.run(["git", "-C", R, *a], capture_output=True, text=True).returncode
anc = na = miss = 0
for kind, ref, sha, cat, act, proof in rows:
    if g("cat-file", "-e", sha + "^{commit}") != 0:
        miss += 1; print("MISSING", kind, ref, sha, cat, proof); continue
    if g("merge-base", "--is-ancestor", sha, "HEAD") == 0:
        anc += 1
    else:
        na += 1; print("NOTANC", kind, ref, sha, cat, proof)
print("ancestor of HEAD", anc, "not ancestor", na, "missing", miss)
