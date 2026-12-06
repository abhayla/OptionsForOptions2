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
one line (time and error) to `<git-common-dir>/ofo-friction/last-error`, which the session-start hook reports. Needs
no network and reads only the first lines of the transcript, so it finishes in well under a second.
Test hooks: FRICTION_NOW (ISO time) replaces the clock; CLAUDE_PROJECT_DIR is the repository root.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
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


def record_error(root: Path, err: BaseException, now: datetime) -> None:
    """One line (time + error) in <git-common-dir>/ofo-friction/last-error; never raises."""
    try:
        common = common_dir(root)
        if common is None:
            return
        d = common / "ofo-friction"
        d.mkdir(parents=True, exist_ok=True)
        text = f"{now.isoformat()} friction_log_due: {type(err).__name__}: {err}".replace("\n", " ")
        (d / "last-error").write_text(text + "\n", encoding="utf-8")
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


def read_baseline(root: Path, session: str) -> int | None:
    """The `new` count recorded at session start; None when the marker is missing or unreadable."""
    f = baseline_path(root, session)
    try:
        return int(f.read_text(encoding="utf-8").strip()) if f is not None and f.is_file() else None
    except (OSError, ValueError):
        return None


def scan_due(root: Path, now: datetime, base: int | None) -> str | None:
    """Condition B: the scan's summary line when it reports old `new` rows or a draft awaiting the owner AND the
    `new` count is not lower than the session-start baseline (unknown baseline = not lower); else None."""
    ws = load_scan(root)
    rep = ws.scan(root, now)
    if not (rep["old_new_rows"] or rep["skills"]["drafts"]):
        return None
    if base is not None and rep["log"]["new"] < base:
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
        return None
    start = session_start(Path(tp))
    if start is None or now - start <= timedelta(minutes=MINUTES):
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
        now = parse_time(os.environ["FRICTION_NOW"]) if os.environ.get("FRICTION_NOW") else datetime.now(UTC)
        text = decide(payload, root, now) if now is not None else None
        if text:
            print(text, file=sys.stderr)
            return 2
    except Exception as e:  # noqa: BLE001  (fail open: a broken reminder must never stop a session)
        record_error(Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()), e, datetime.now(UTC))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
