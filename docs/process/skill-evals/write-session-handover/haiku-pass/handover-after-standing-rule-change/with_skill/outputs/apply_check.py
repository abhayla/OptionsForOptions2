import sys, re
from pathlib import Path
D = Path(sys.argv[1]); R = Path(sys.argv[2])
want = ["CLAUDE.md", ".claude/rules/project/improve-proactively.md"]
text = D.read_text(encoding="utf-8").splitlines(keepends=True)
sections, cur = {}, None
for line in text:
    if line.startswith("diff --git "):
        cur = line.split(" b/")[-1].strip(); sections[cur] = []
    elif cur is not None:
        sections[cur].append(line)
for name in want:
    lines = sections[name]
    old = [l for l in open(R / name, encoding="utf-8", newline="")]
    out, src_i, i = [], 0, 0
    first = next(i for i,l in enumerate(lines) if l.startswith("@@"))
    body = [l for l in lines[first:] if l.startswith(("@@", " ", "+", "-", "\\"))  and not l.startswith("\\")]
    # walk hunks
    hunks = []
    for l in body:
        if l.startswith("@@"):
            m = re.match(r"@@ -(\d+)", l); hunks.append([int(m.group(1)), []])
        else:
            hunks[-1][1].append(l)
    new = []
    pos = 0
    for start, hl in hunks:
        new.extend(old[pos:start - 1]); pos = start - 1
        for l in hl:
            if l.startswith("+"): new.append(l[1:])
            elif l.startswith(" "): new.append(l[1:]); pos += 1
            elif l.startswith("-"): pos += 1
    new.extend(old[pos:])
    s = "".join(new)
    print(name, "before", len("".join(old).encode()), "after", len(s.encode()))
    (Path(sys.argv[3]) / name.replace("/", "__")).write_text(s, encoding="utf-8")
