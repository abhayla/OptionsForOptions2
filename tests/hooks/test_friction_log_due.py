"""friction_log_due (Stop) and workflow_scan_start (SessionStart): when each speaks, once-only, fail-open with a
recorded error, and the did-not-run line."""
# ruff: noqa: S603, S607, PLR2004  (tests run git and python by fixed argument lists; small literal counts)
import json
import os
import pathlib
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
HOOKS = REPO / "scripts" / "hooks"
sys.path.insert(0, str(HOOKS))
import friction_log_due as fld  # noqa: E402
import workflow_scan_start as wss  # noqa: E402

pytestmark = pytest.mark.repo_scan  # the file runs the hooks against the real repo and globs trees

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
START = NOW - timedelta(minutes=90)
HEAD = "| Date | Who | What | How | Cost | Class | Status |\n|---|---|---|---|---|---|---|\n"


def r(date, status="new", cls="wait"):
    return f"| {date} | me | x | 1 | 1 | {cls} | {status} |\n"


@pytest.fixture
def proj(tmp_path):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "docs" / "process").mkdir(parents=True)
    return tmp_path


def write_log(proj, text, mtime=None):
    f = proj / "docs" / "process" / "friction-log.md"
    f.write_text(text, encoding="utf-8")
    t = (mtime or START - timedelta(hours=5)).timestamp()
    os.utime(f, (t, t))


def transcript(proj, start=START):
    f = proj / "t.jsonl"
    f.write_text(json.dumps({"timestamp": start.isoformat()}) + "\n", encoding="utf-8")
    return f


def payload(proj, **kw):
    return {"session_id": "s1", "transcript_path": str(transcript(proj)), **kw}


def make_draft(proj):
    d = proj / "docs" / "process" / "skill-drafts" / "x"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: x\ndescription: d\n---\n")


def baseline(proj, count, total=None, session="s1"):
    d = proj / ".git" / "ofo-friction"
    d.mkdir(exist_ok=True)
    (d / f"{session}.start").write_text(json.dumps({"unprocessed": count, "total": total}), encoding="utf-8")


def due_text(proj, **kw):
    return fld.decide(payload(proj, **kw), proj, NOW)


def test_both_conditions_one_reminder_naming_both(proj):
    write_log(proj, HEAD + r("2026-11-01"))
    text = due_text(proj)
    assert text.startswith("Due by (A) and (B).")
    assert "Friction log due:" in text and "Workflow scan: 1 log rows unprocessed (oldest 35 days;" in text
    assert "sort each: remove the step / hook or script / skill" in text
    assert "or state in one line why not" in text
    assert due_text(proj) is None  # one reminder per session


def test_condition_a_alone_young_rows(proj):
    write_log(proj, HEAD + r("2026-12-05"))
    text = due_text(proj)
    assert text.startswith("Due by (A).") and "(B)" not in text and "Workflow scan" not in text


def test_draft_awaiting_owner_is_condition_b(proj):
    write_log(proj, HEAD + r("2026-12-05", status="done") + r("2026-12-06", status="done"), mtime=NOW)
    make_draft(proj)
    text = due_text(proj)
    assert text.startswith("Due by (B).") and "1 drafts awaiting the owner" in text


def test_adding_a_row_does_not_silence_the_backlog(proj):
    """Session adds ONE row (log changed, row dated today) while 1 old `new` row stays: due by (B)."""
    baseline(proj, 1)
    write_log(proj, HEAD + r("2026-11-01") + r("2026-12-06"), mtime=NOW - timedelta(minutes=5))
    text = due_text(proj)
    assert text.startswith("Due by (B).") and "(A)" not in text


def test_lowering_the_new_count_silences_b(proj):
    baseline(proj, 3)
    write_log(proj, HEAD + r("2026-11-01") + r("2026-11-02") + r("2026-12-06", status="done"),
              mtime=NOW - timedelta(minutes=5))
    assert due_text(proj) is None


def test_no_old_rows_means_no_b(proj):
    baseline(proj, 1)
    write_log(proj, HEAD + r("2026-12-05") + r("2026-12-06"), mtime=NOW - timedelta(minutes=5))
    assert due_text(proj) is None


def test_missing_baseline_counts_as_not_lower(proj):
    write_log(proj, HEAD + r("2026-11-01") + r("2026-12-06"), mtime=NOW - timedelta(minutes=5))
    assert due_text(proj).startswith("Due by (B).")


def test_baseline_garbage_counts_as_unknown(proj):
    d = proj / ".git" / "ofo-friction"
    d.mkdir()
    (d / "s1.start").write_text("abc")
    write_log(proj, HEAD + r("2026-11-01") + r("2026-12-06"), mtime=NOW - timedelta(minutes=5))
    assert due_text(proj).startswith("Due by (B).")


def test_not_due_for_a_short_session(proj):
    write_log(proj, HEAD + r("2026-11-01"))
    p = payload(proj)
    (proj / "t.jsonl").write_text(json.dumps({"timestamp": (NOW - timedelta(minutes=30)).isoformat()}) + "\n")
    assert fld.decide(p, proj, NOW) is None


def test_once_only_and_stop_hook_active(proj):
    write_log(proj, HEAD + r("2026-11-01"))
    assert due_text(proj, stop_hook_active=True) is None
    assert due_text(proj) is not None
    assert due_text(proj) is None


def run_hook(script, proj, stdin="", extra=None, hooks=HOOKS):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "FRICTION_NOW": NOW.isoformat(), **(extra or {})}
    return subprocess.run([sys.executable, str(hooks / script)], input=stdin, capture_output=True, text=True,
                          env=env, check=False)


def test_stop_hook_process_exit_codes(proj):
    write_log(proj, HEAD + r("2026-11-01"))
    p = run_hook("friction_log_due.py", proj, json.dumps(payload(proj)))
    assert p.returncode == 2 and "Workflow scan:" in p.stderr and len(p.stderr.strip().split("\n")) == 1
    p = run_hook("friction_log_due.py", proj, json.dumps(payload(proj, stop_hook_active=True)))
    assert (p.returncode, p.stderr) == (0, "")


def test_failure_writes_last_error_and_exits_0(proj, monkeypatch):
    write_log(proj, HEAD + r("2026-11-01"))
    (proj / "scripts" / "process").mkdir(parents=True)
    # garbage JSON on stdin is a failure: exit 0 and one line in last-error
    p = run_hook("friction_log_due.py", proj, "{not json")
    assert p.returncode == 0
    err = (proj / ".git" / "ofo-friction" / "last-error").read_text(encoding="utf-8")
    assert len(err.strip().split("\n")) == 1 and "friction_log_due" in err and err.startswith("2026-")


def test_broken_scan_is_recorded_and_old_reminder_still_works(proj, monkeypatch):
    write_log(proj, HEAD + r("2026-11-01"))

    def boom(*_a):
        raise RuntimeError("scan broke")
    monkeypatch.setattr(fld, "scan_due", boom)
    assert fld.decide(payload(proj), proj, NOW).startswith("Due by (A). Friction log due:")
    assert "scan broke" in (proj / ".git" / "ofo-friction" / "last-error").read_text(encoding="utf-8")


def test_session_start_prints_summary(proj):
    write_log(proj, HEAD + r("2026-12-05"))
    p = run_hook("workflow_scan_start.py", proj)
    assert p.returncode == 0
    assert p.stdout.startswith("Workflow scan: 1 log rows unprocessed") and len(p.stdout.strip().split("\n")) == 1


def test_session_start_nothing_when_clean(proj):
    write_log(proj, HEAD + r("2026-12-05", status="done"))
    subprocess.run(["git", "-C", str(proj), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                    "--allow-empty", "-m", "x"], check=True)
    p = run_hook("workflow_scan_start.py", proj)
    assert (p.returncode, p.stdout) == (0, "")


def test_session_start_did_not_run_from_last_error_then_cleared(proj):
    write_log(proj, HEAD + r("2026-12-05", status="done"))
    subprocess.run(["git", "-C", str(proj), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                    "--allow-empty", "-m", "x"], check=True)
    d = proj / ".git" / "ofo-friction"
    d.mkdir()
    (d / "last-error").write_text("2026-12-05T10:00:00+00:00 friction_log_due: OSError: disk\n")
    p = run_hook("workflow_scan_start.py", proj)
    assert p.returncode == 0
    assert p.stdout.strip() == ("Workflow scan: CHECK DID NOT RUN (2026-12-05T10:00:00+00:00 friction_log_due: "
                                "OSError: disk)")
    assert not (d / "last-error").exists()
    assert run_hook("workflow_scan_start.py", proj).stdout == ""


def test_session_start_did_not_run_when_scan_fails(proj, monkeypatch):
    def boom(*_a):
        raise RuntimeError("no scan")
    monkeypatch.setattr(fld, "load_scan", boom)
    out = wss.lines(proj, NOW)
    assert out == ["Workflow scan: CHECK DID NOT RUN (RuntimeError: no scan)"]


def test_exactly_60_minutes_is_not_due_61_is(proj):
    write_log(proj, HEAD + r("2026-11-01"))
    for minutes, due in ((60, False), (61, True)):
        (proj / "t.jsonl").write_text(json.dumps({"timestamp": (NOW - timedelta(minutes=minutes)).isoformat()}) + "\n")
        p = {"session_id": f"m{minutes}", "transcript_path": str(proj / "t.jsonl")}
        assert (fld.decide(p, proj, NOW) is not None) is due


def test_count_equal_to_baseline_fires_b(proj):
    baseline(proj, 1, total=2)
    write_log(proj, HEAD + r("2026-11-01") + r("2026-12-06", status="done"), mtime=NOW - timedelta(minutes=5))
    assert due_text(proj).startswith("Due by (B).")


def test_unknown_status_counts_as_unprocessed_and_does_not_lower(proj):
    baseline(proj, 1, total=1)
    write_log(proj, HEAD + r("2026-11-01", status="paused") + r("2026-12-06", status="done"),
              mtime=NOW - timedelta(minutes=5))
    text = due_text(proj)
    assert text.startswith("Due by (B).") and "1 unknown status" in text


def test_vanished_rows_keep_b_firing_even_when_unprocessed_fell(proj):
    baseline(proj, 3, total=5)
    write_log(proj, HEAD + r("2026-12-05") + r("2026-12-06", status="done") + r("2026-12-06", status="done"),
              mtime=NOW - timedelta(minutes=5))
    text = due_text(proj)
    assert text.startswith("Due by (B).") and "vanished" in text and "5 at session start, 3 now" in text


def error_text(proj, tmp=None):
    f = proj / ".git" / "ofo-friction" / "last-error"
    return f.read_text(encoding="utf-8") if f.is_file() else ""


@pytest.mark.parametrize("make", ["missing", "directory", "no_timestamp"])
def test_bad_transcript_is_an_error_not_silence(proj, make):
    tp = proj / "tx"
    if make == "directory":
        tp.mkdir()
    elif make == "no_timestamp":
        tp.write_text('{"x": 1}\n')
    p = run_hook("friction_log_due.py", proj, json.dumps({"session_id": "e", "transcript_path": str(tp)}))
    assert p.returncode == 0 and "friction_log_due" in error_text(proj)


def test_invalid_friction_now_is_an_error(proj):
    p = run_hook("friction_log_due.py", proj, json.dumps(payload(proj)), extra={"FRICTION_NOW": "not-a-time"})
    assert p.returncode == 0 and "FRICTION_NOW" in error_text(proj)


def test_stop_hook_active_without_transcript_is_still_silent(proj):
    p = run_hook("friction_log_due.py", proj, json.dumps({"session_id": "e", "stop_hook_active": True}))
    assert (p.returncode, p.stderr, error_text(proj)) == (0, "", "")


def test_error_falls_back_to_project_git_then_temp(tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    tmpdir = tmp_path / "tmp"
    tmpdir.mkdir()
    extra = {"TMPDIR": str(tmpdir)}
    p = run_hook("friction_log_due.py", plain, "{bad", extra=extra)  # no git, no .git folder: system temp
    assert p.returncode == 0
    written = list(tmpdir.glob("ofo-friction-last-error-*"))
    assert len(written) == 1 and "friction_log_due" in written[0].read_text()
    out = run_hook("workflow_scan_start.py", plain, extra=extra).stdout
    assert out.startswith("Workflow scan: CHECK DID NOT RUN (") and "friction_log_due" in out
    assert not list(tmpdir.glob("ofo-friction-last-error-*"))  # cleared
    (plain / ".git").mkdir()  # a bare .git folder that git does not accept: the project fallback
    run_hook("friction_log_due.py", plain, "{bad", extra=extra)
    assert (plain / ".git" / "ofo-friction" / "last-error").is_file() or list(tmpdir.glob("ofo-friction-last-*"))


def test_session_start_survives_a_partial_tree(proj, tmp_path):
    lonely = tmp_path / "hooks"
    lonely.mkdir()
    (lonely / "workflow_scan_start.py").write_text((HOOKS / "workflow_scan_start.py").read_text(encoding="utf-8"))
    p = run_hook("workflow_scan_start.py", proj, hooks=lonely)
    assert p.returncode == 0 and p.stdout.startswith("Workflow scan: CHECK DID NOT RUN (")
    sib = tmp_path / "hooks2"
    sib.mkdir()
    for f in ("workflow_scan_start.py", "friction_log_due.py"):
        (sib / f).write_text((HOOKS / f).read_text(encoding="utf-8"))
    p = run_hook("workflow_scan_start.py", proj, hooks=sib)  # no scripts/process next to it, none in the project
    assert p.returncode == 0 and "CHECK DID NOT RUN" in p.stdout


def test_session_start_quiet_with_only_reviewed_shapes_and_no_rows(proj):
    write_log(proj, HEAD + r("2026-12-05", status="done"))
    (proj / "docs" / "process" / "workflow-scan-reviewed.md").write_text(
        "| shape | kind | verdict | date |\n|---|---|---|---|\n| bump pin | commit | not a workflow | 2026-12-06 |\n")
    env = ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m"]
    for i in range(3):
        subprocess.run(["git", "-C", str(proj), *env, f"Bump pin #{i}"], check=True)
    assert run_hook("workflow_scan_start.py", proj).stdout == ""
    (proj / "docs" / "process" / "workflow-scan-reviewed.md").unlink()
    assert "2 commit shapes" not in run_hook("workflow_scan_start.py", proj).stdout
    assert "1 commit shapes repeated 3+ times" in run_hook("workflow_scan_start.py", proj).stdout
