#!/usr/bin/env python3
"""SessionStart hook: print the workflow scan's one-line summary when anything is unprocessed (owner, 6 Dec 2026).

Prints `Workflow scan: CHECK DID NOT RUN (<reason>)` when the scan fails or the Stop hook left a line in
`<git-common-dir>/ofo-friction/last-error` (the file is then cleared); prints nothing when all is clean.
Always exits 0. Shares its code with the Stop hook (`friction_log_due.py`) and `scripts/process/workflow_scan.py`.
"""
from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import friction_log_due as fld


def lines(root: Path, now: datetime) -> list[str]:
    out: list[str] = []
    try:
        common = fld.common_dir(root)
        err = common / "ofo-friction" / "last-error" if common else None
        if err is not None and err.is_file():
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


def main() -> int:
    try:
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
        raw = os.environ.get("FRICTION_NOW")
        now = datetime.fromisoformat(raw.replace("Z", "+00:00")) if raw else datetime.now(UTC)
        if now.tzinfo is None:
            now = now.replace(tzinfo=UTC)
        for ln in lines(root, now):
            print(ln)
    except Exception as e:  # noqa: BLE001
        print(f"Workflow scan: CHECK DID NOT RUN ({type(e).__name__}: {e})".replace("\n", " "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
