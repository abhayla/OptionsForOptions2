# Draft: REST fallback for scripts/orchestrator/gh_issue.py

Draft only. Not applied. Written against 641e64618. The `rest_cmd` argument list was checked in a scratch run; no
GitHub call was made. A reviewer applies it and adds a test.

Change 1, in `main`, after the `gh issue create` call:

```python
    r = subprocess.run(create_cmd(key, label, title, body, stage), capture_output=True, text=True)
    if r.returncode != 0 and "403" in r.stderr:  # cloud sessions refuse the GraphQL route (friction log 7 Dec 2026)
        r = subprocess.run(rest_cmd(key, label, title, body, stage), capture_output=True, text=True)
    print(r.stdout, r.stderr)
```

Change 2, a new function above `main`:

```python
def rest_cmd(key, label, title, body, stage=None):
    """The REST route (`gh api`) for the same issue; prints the issue URL so the --stage step reads the number."""
    labels = [label, *(["staged"] if stage else [])]
    cmd = ["gh", "api", f"repos/{repos[key]}/issues", "-f", f"title={title}", "-F", f"body=@{body}"]
    for name in labels:
        cmd += ["-f", f"labels[]={name}"]
    return [*cmd, "--jq", ".html_url"]
```

Checked output for `rest_cmd('app', 'deferred', 'T', 'b.md', 's')`:
`gh api repos/abhayla/OptionsForOptions2/issues -f title=T -F body=@b.md -f labels[]=deferred -f labels[]=staged --jq .html_url`
