#!/usr/bin/env python3
"""Stop hook: remind ONCE, at the end of a long session, to log friction (rule improve-proactively).

Reads the hook's JSON from stdin ({session_id, transcript_path, stop_hook_active, ...}). Exits 0 silently unless ALL:
  1. the session lasted more than 60 minutes (first timestamp in the transcript to now);
  2. docs/process/friction-log.md has no row dated today (IST) that was written in this session (the file changed
     after the session started);
  3. this session has not been reminded yet (marker under the git common dir: <common-dir>/ofo-friction/<session>).
Also due (condition B, 6 Dec 2026): the workflow scan (`scripts/process/workflow_scan.py`) reports `new` rows older
than 7 days or a skill draft awaiting the owner, AND the count of `new` rows is not lower than the session-start
baseline (`<session>.start`, written by `workflow_scan_start.py`; a missing baseline counts as not lower). Adding rows
never silences it; only processing them does. The reminder names the condition(s) that fired and carries the summary.
Then it writes the marker, prints ONE reminder to stderr and exits 2 (the session continues once).
Never blocks twice; exits 0 when `stop_hook_active` is true; fails open (exit 0) on any error, but a failure writes
one line (time and error) to `<git-common-dir>/ofo-friction/last-error`, else `<root>/.git/ofo-friction/last-error`,
else a file in the temp dir; the session-start hook reads all three. A missing transcript, a transcript without a
timestamp and an invalid FRICTION_NOW are errors too. Needs no network and reads only the first lines of the
transcript, so it finishes in well under a second.
Test hooks: FRICTION_NOW (ISO time) replaces the clock; CLAUDE_PROJECT_DIR is the repository root.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

MINUTES = 60
HEAD_LINES = 200
IST = timezone(timedelta(hours=5, minutes=30))
LOG = Path("docs/process/friction-log.md")
REMINDER = (
    "Friction log due: this session ran over 60 minutes and added no row to docs/process/friction-log.md today. "
    "If anything cost time (a wait, a repeat by hand, the same mistake twice, a missing tool or feature, an unclear "
    "rule), add one row now (see .claude/skills/improve/SKILL.md); if nothing did, say so in one line and stop. "
    "This reminder is shown once."
)
SCAN_REMINDER = (
    "{summary} Process the rows with the improve skill (sort each: remove the step / hook or script / skill), "
    "or state in one line why not. This reminder is shown once."
)


def parse_time(s: str) -> datetime | None:
    try:
        t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def session_start(transcript: Path) -> datetime | None:
    with transcript.open(encoding="utf-8", errors="replace") as fh:
        for n, line in enumerate(fh):
            if n >= HEAD_LINES:
                break
            m = re.search(r'"timestamp"\s*:\s*"([^"]+)"', line)
            if m and (t := parse_time(m.group(1))):
                return t
    return None


def marker_path(root: Path, session: str) -> Path | None:
    cmd = ["git", "-C", str(root), "rev-parse", "--git-common-dir"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3, check=False)  # noqa: S603
    if r.returncode != 0:
        return None
    common = Path(r.stdout.strip())
    common = common if common.is_absolute() else root / common
    return common / "ofo-friction" / re.sub(r"[^A-Za-z0-9_.-]", "_", session)


def row_today_in_session(root: Path, start: datetime, today: str) -> bool:
    f = root / LOG
    if not f.is_file():
        return False
    if datetime.fromtimestamp(f.stat().st_mtime, UTC) < start:
        return False  # the log was not touched since the session began
    return any(ln.startswith(f"| {today} |") for ln in f.read_text(encoding="utf-8", errors="replace").split("\n"))


def common_dir(root: Path) -> Path | None:
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-common-dir"],  # noqa: S603, S607
                       capture_output=True, text=True, timeout=3, check=False)
    if r.returncode != 0:
        return None
    common = Path(r.stdout.strip())
    return common if common.is_absolute() else root / common


def error_paths(root: Path) -> list[Path]:
    """Where a failure line goes, in order: the git common dir, `<root>/.git`, then the system temp dir. The
    session-start hook reads every one of them."""
    out: list[Path] = []
    try:
        common = common_dir(root)
        if common is not None:
            out.append(common / "ofo-friction" / "last-error")
    except (OSError, subprocess.SubprocessError):
        pass
    if (root / ".git").is_dir():
        out.append(root / ".git" / "ofo-friction" / "last-error")
    digest = hashlib.sha1(str(root.resolve()).encode("utf-8"), usedforsecurity=False).hexdigest()[:12]
    out.append(Path(tempfile.gettempdir()) / f"ofo-friction-last-error-{digest}")
    return list(dict.fromkeys(out))


def record_error(root: Path, err: BaseException, now: datetime) -> None:
    """One line (time + error) in the first writable place of `error_paths`; never raises."""
    text = f"{now.isoformat()} friction_log_due: {type(err).__name__}: {err}".replace("\n", " ")
    try:
        for f in error_paths(root):
            try:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text + "\n", encoding="utf-8")
                return
            except OSError:
                continue
    except Exception:  # noqa: BLE001
        return


def load_scan(root: Path):
    f = Path(__file__).resolve().parents[1] / "process" / "workflow_scan.py"
    if not f.is_file():
        f = root / "scripts" / "process" / "workflow_scan.py"
    spec = importlib.util.spec_from_file_location("workflow_scan", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def baseline_path(root: Path, session: str) -> Path | None:
    m = marker_path(root, session)
    return None if m is None else m.with_name(m.name + ".start")


def read_baseline(root: Path, session: str) -> dict | None:
    """`{"unprocessed": n, "total": rows or None}` recorded at session start; None when missing or unreadable."""
    f = baseline_path(root, session)
    try:
        if f is None or not f.is_file():
            return None
        text = f.read_text(encoding="utf-8").strip()
        if text.isdigit():
            return {"unprocessed": int(text), "total": None}
        data = json.loads(text)
        total = data.get("total")
        return {"unprocessed": int(data["unprocessed"]), "total": None if total is None else int(total)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def scan_due(root: Path, now: datetime, base: dict | None) -> str | None:
    """Condition B: the scan's summary line when the rows vanished from the append-only log since session start, or
    when it reports old unprocessed rows or a draft awaiting the owner AND the unprocessed count is not lower than
    the baseline (unknown baseline = not lower); else None."""
    ws = load_scan(root)
    rep = ws.scan(root, now)
    log = rep["log"]
    if base is not None and base["total"] is not None and log["rows"] < base["total"]:
        return (f"{ws.summary_line(rep)} Rows vanished from the append-only friction log "
                f"({base['total']} at session start, {log['rows']} now).")
    if not (rep["old_new_rows"] or rep["skills"]["drafts"]):
        return None
    if base is not None and log["unprocessed"] < base["unprocessed"]:
        return None  # the backlog shrank in this session
    return ws.summary_line(rep)


def decide(payload: dict, root: Path, now: datetime) -> str | None:
    """The reminder text when it is due (and the marker has been written), else None.

    (A) no row dated today was written in this session; (B) old `new` rows or a draft await, and the `new` count has
    not fallen below the session-start baseline. Either makes it due; the text names which fired."""
    if payload.get("stop_hook_active"):
        return None
    tp = payload.get("transcript_path")
    if not tp or not Path(tp).is_file():
        raise ValueError(f"transcript_path is missing or not a file: {tp!r}")
    start = session_start(Path(tp))
    if start is None:
        raise ValueError("the transcript holds no timestamp")
    if now - start <= timedelta(minutes=MINUTES):
        return None
    session = str(payload.get("session_id") or Path(tp).stem)
    cond_a = not row_today_in_session(root, start, now.astimezone(IST).strftime("%Y-%m-%d"))
    summary = None
    try:
        summary = scan_due(root, now, read_baseline(root, session))
    except Exception as e:  # noqa: BLE001  (a broken scan is recorded; condition A still works)
        record_error(root, e, now)
    if not cond_a and summary is None:
        return None
    marker = marker_path(root, session)
    if marker is None or marker.exists():
        return None
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(now.isoformat(), encoding="utf-8")
    fired = ("A" if cond_a else "") + (" and " if cond_a and summary else "") + ("B" if summary else "")
    label = " and ".join(f"({c})" for c in fired.split(" and "))
    first = REMINDER.removesuffix(" This reminder is shown once.") if cond_a and summary else REMINDER
    parts = ([first] if cond_a else []) + ([SCAN_REMINDER.format(summary=summary)] if summary else [])
    return f"Due by {label}. " + " ".join(parts)


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        raw = os.environ.get("FRICTION_NOW")
        now = parse_time(raw) if raw else datetime.now(UTC)
        if now is None:
            raise ValueError(f"FRICTION_NOW is not an ISO time: {raw!r}")
        text = decide(payload, root, now)
        if text:
            print(text, file=sys.stderr)
            return 2
    except Exception as e:  # noqa: BLE001  (fail open: a broken reminder must never stop a session)
        record_error(Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()), e, datetime.now(UTC))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
