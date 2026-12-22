# Harvest request (Startup-Factory): status page "Needs you" should read dated owner-questions files

Owner decision 9 Dec 2026 (Q6, "Dated file; status page reads it"): open owner questions live in
docs/process/owner-questions-YYYY-MM-DD.md; the status page "Needs you" must list every unanswered question there.

Generator: tools/build_status_page.py (kit path, not edited). Today "Needs you" reads only owner-questions/OQ-*.md
(function near line 161, `glob(root/"owner-questions"/"OQ-*.md")`; summary_answer near line 2454; sec("Needs you") near line 3762);
a project without owner-questions/ shows "not known".

Requested change: also read docs/process/owner-questions-*.md. A question = a "## Q<n>." heading. It is answered when the
file's "## Answers..." section has a line matching "Q<n> Owner:" or "Q<n> void". No Answers section: all listed.
No dated files: nothing, no error (and not "not known" if such files exist but all are answered).
Tests: Q1 answered + Q2 unanswered -> only Q2; no Answers section -> all; no files -> none, no error.
Reference logic: the block below.

```python
import re,sys,glob
def unanswered(text):
    m=re.search(r'^## Answers.*$',text,re.M)
    ans=text[m.end():] if m else ""
    qs=re.findall(r'^## (Q\d+)\.',text,re.M)
    return [q for q in qs if not re.search(rf'\b{q} (Owner:|void)',ans)]
for f in sorted(glob.glob('docs/process/owner-questions-*.md')):
    print(f,unanswered(open(f).read()))
```
