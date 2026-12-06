"""friction_log_due (Stop) and workflow_scan_start (SessionStart): when each speaks, once-only, fail-open with a
recorded error, and the did-not-run line."""
# ruff: noqa: S603, S607, PLR2004  (tests run git and python by fixed argument lists; small literal counts)
import json
import os
import pathlib
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
HOOKS = REPO / "scripts" / "hooks"
sys.path.insert(0, str(HOOKS))
import friction_log_due as fld  # noqa: E402
import workflow_scan_start as wss  # noqa: E402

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


def baseline(proj, count, session="s1"):
    d = proj / ".git" / "ofo-friction"
    d.mkdir(exist_ok=True)
    (d / f"{session}.start").write_text(str(count), encoding="utf-8")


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


def run_hook(script, proj, stdin="", now=NOW):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "FRICTION_NOW": now.isoformat()}
    return subprocess.run([sys.executable, str(HOOKS / script)], input=stdin, capture_output=True, text=True,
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


def test_hook_is_fast_on_real_repo():
    t = time.time()
    p = run_hook("workflow_scan_start.py", REPO)
    assert p.returncode == 0 and time.time() - t < 2


def start_run(proj, stdin):
    return run_hook("workflow_scan_start.py", proj, stdin)


def test_session_start_writes_baseline_marker(proj):
    write_log(proj, HEAD + r("2026-12-05") + r("2026-11-01") + r("2026-11-02", status="done"))
    p = start_run(proj, json.dumps({"session_id": "abc/1", "source": "startup"}))
    assert p.returncode == 0
    assert (proj / ".git" / "ofo-friction" / "abc_1.start").read_text(encoding="utf-8").strip() == "2"
    # a second start (resume) keeps the first baseline
    write_log(proj, HEAD + r("2026-12-05"))
    start_run(proj, json.dumps({"session_id": "abc/1"}))
    assert (proj / ".git" / "ofo-friction" / "abc_1.start").read_text(encoding="utf-8").strip() == "2"


@pytest.mark.parametrize("stdin", ["", "{not json", json.dumps({"source": "startup"}), json.dumps({"session_id": ""})])
def test_session_start_no_stdin_or_id_no_marker(proj, stdin):
    write_log(proj, HEAD + r("2026-12-05"))
    p = start_run(proj, stdin)
    assert p.returncode == 0
    assert not list((proj / ".git").glob("ofo-friction/*.start"))
