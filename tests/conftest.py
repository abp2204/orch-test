import os
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
for path in (TESTS.parent, TESTS):  # ascii_art.py at the repo root; helpers here
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from support import ANIMATION_SECONDS, run_animation  # noqa: E402


@pytest.fixture(scope="session")
def hello_run():
    """`python3 ascii_art.py`, stdout piped, "hello" typed, animated for
    ANIMATION_SECONDS after the first frame, then SIGINT."""
    if os.name != "posix":
        pytest.skip("needs POSIX signals")
    return run_animation(["hello"], seconds=ANIMATION_SECONDS)
