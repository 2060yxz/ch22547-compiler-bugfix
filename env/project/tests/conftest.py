"""Shared helpers for the test suite."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
FIXTURES = ROOT / "fixtures"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def load(name: str) -> str:
    """Return the source of ``fixtures/<name>``."""
    return (FIXTURES / name).read_text(encoding="utf-8")


def fixture_names():
    return sorted(path.name for path in FIXTURES.glob("*.mini"))
