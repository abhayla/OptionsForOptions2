#!/usr/bin/env python3
"""SessionStart hook: print the workflow scan's one-line summary when anything is unprocessed (owner, 6 Dec 2026).

Prints `Workflow scan: CHECK DID NOT RUN (<reason>)` when the scan fails or the Stop hook left a line in
`<git-common-dir>/ofo-friction/last-error` (the file is then cleared); prints nothing when all is clean.
Always exits 0. Shares its code with the Stop hook (`friction_log_due.py`) and `scripts/process/workflow_scan.py`.
"""
from __future__ import annotations

import contextlib
import importlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_fld():
    """Import the sibling module inside a try: a partial tree must give the DID NOT RUN line, not a traceback."""
    sys.path.insert(0, str(HERE))
    return importlib.import_module("friction_log_due")


def lines(root: Path, now: datetime) -> list[str]:
    out: list[str] = []
    try:
        fld = load_fld()
    except Exception as e:  # noqa: BLE001
        return [f"Workflow scan: CHECK DID NOT RUN ({type(e).__name__}: {e})".replace("\n", " ")]
    try:
        for err in fld.error_paths(root):
            if err.is_file():
                reason = " ".join(err.read_text(encoding="utf-8", errors="replace").split()) or "unknown error"
                out.append(f"Workflow scan: CHECK DID NOT RUN ({reason})")
                err.unlink()
    except Exception as e:  # noqa: BLE001
        out.append(f"Workflow scan: CHECK DID NOT RUN (last-error unreadable: {type(e).__name__})")
    try:
        ws = fld.load_scan(root)
        rep = ws.scan(root, now)
        if rep["unprocessed"]:
            out.append(ws.summary_line(rep))
    except Exception as e:  # noqa: BLE001
        out.append(f"Workflow scan: CHECK DID NOT RUN ({type(e).__name__}: {e})".replace("\n", " "))
    return out


def read_session_id() -> str | None:
    """session_id from the hook's stdin JSON; None with no stdin, bad JSON or no id."""
    if sys.stdin is None or sys.stdin.isatty():
        return None
    try:
        sid = json.loads(sys.stdin.read() or "{}").get("session_id")
    except (ValueError, AttributeError, OSError):
        return None
    return sid if isinstance(sid, str) and sid.strip() else None


def write_baseline(root: Path, session: str | None, now: datetime) -> None:
    """Record the unprocessed and total row counts at session start (first start wins). Never raises."""
    if not session:
        return
    try:
        fld = load_fld()
        f = fld.baseline_path(root, session)
        if f is None or f.exists():
            return
        log = fld.load_scan(root).parse_log(root, now)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"unprocessed": log["unprocessed"], "total": log["rows"]}), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        with contextlib.suppress(Exception):
            load_fld().record_error(root, e, now)


def main() -> int:
    try:
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        raw = os.environ.get("FRICTION_NOW")
        now = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else datetime.now(UTC)
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        write_baseline(root, read_session_id(), now)
        for ln in lines(root, now):
            print(ln)
    except Exception as e:  # noqa: BLE001
        print(f"Workflow scan: CHECK DID NOT RUN ({type(e).__name__}: {e})".replace("\n", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
