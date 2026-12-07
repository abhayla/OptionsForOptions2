import subprocess, sys
REPO = "/tmp/claude-0/s/959783440651/scratchpad/u-co2/missed-haiku"


def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True).stdout


branches = [l.split()[0] for l in open(sys.argv[1]) if l.startswith("origin/")]
for ref in branches:
    mb = git("merge-base", "origin/main", ref).strip()
    unique = git("rev-list", "--count", "origin/main.." + ref).strip()
    added = [p for p in git("diff", "--name-only", "--diff-filter=A", mb + ".." + ref).splitlines() if p]
    missing = []
    for p in added:
        rc = subprocess.run(["git", "-C", REPO, "cat-file", "-e", "origin/main:" + p], capture_output=True).returncode
        if rc != 0:
            missing.append(p)
    last = git("log", "-1", "--format=%ad %h %s", "--date=short", ref).strip()
    dirs = {}
    for p in missing:
        k = "/".join(p.split("/")[:2])
        dirs[k] = dirs.get(k, 0) + 1
    top = sorted(dirs.items(), key=lambda x: -x[1])[:4]
    print(f"{ref} | merge-base {mb[:9]} | commits not on main {unique} | added files {len(added)} | added and absent on main {len(missing)} | top dirs {top} | last {last}")
