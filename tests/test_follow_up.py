import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from follow_up import state  # noqa: E402


def test_states():
    assert state("2026-12-28", False, True) == "still shown"
    assert state("2026-12-26", False, True) == "not shown since"
    assert state(None, False, False) == "gone"
    # A removed ad counts as removed even if the live table still lists it.
    assert state("2026-12-28", True, True) == "removed"
