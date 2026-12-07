"""Class test: every frontend reader of the strategy outcome state names every OutcomeState value, or is a listed
live-only gate. Place as tests/test_outcome_state_readers.py (run from repo root)."""
import pathlib
import re
import sys

import pytest

sys.path.insert(0, "backend")
from ofo.outcome.service import OutcomeState  # noqa: E402

SRC = pathlib.Path("frontend/src")
# a file is a reader when it names a strategy-outcome state literal that only this answer uses
READER = re.compile(r"'(COMPUTED|REFUSED|FROM_ENTRIES)'")
# live-only gates: they ask "is this a live COMPUTED answer?"; every other state is, by design, not live (REQ-049 AC-4)
LIVE_ONLY_GATES = {"frontend/src/lib/execute.js"}


def readers():
    return sorted(str(p) for p in SRC.rglob("*") if p.suffix in {".vue", ".js", ".ts"} and READER.search(p.read_text()))


@pytest.mark.parametrize("path", readers())
def test_reader_names_every_outcome_state(path):
    if path in LIVE_ONLY_GATES:
        pytest.skip("live-only gate, listed with its reason")
    text = pathlib.Path(path).read_text()
    missing = [s.value for s in OutcomeState if f"'{s.value}'" not in text]
    assert not missing, f"{path} reads the outcome state but never names {missing}"
