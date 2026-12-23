"""Program output must not change when the allocator changes.

These tests pass on the shipped (over-conservative) analysis and must keep
passing after the fix: precision work is allowed to move objects off the heap,
never to change what a program prints.
"""
from conftest import load

from miniesc.interp import run_source

EXPECTED = {
    "local_bag.mini": ["5", "5", "5", "5"],
    "field_chain.mini": ["3"],
    "field_bag.mini": ["15"],
    "returned.mini": ["9"],
    "closure_capture.mini": ["15", "22"],
    "extern_sink.mini": ["1"],
    "nested_return.mini": ["1"],
}


def _run(name):
    interp, result = run_source(load(name))
    return interp, result


def test_expected_outputs():
    for name, expected in EXPECTED.items():
        interp, _ = _run(name)
        assert interp.printed == expected, f"{name}: printed {interp.printed}, expected {expected}"


def test_every_fixture_runs():
    for name in EXPECTED:
        interp, result = _run(name)
        assert isinstance(interp.printed, list)
        assert result is None or isinstance(result, int)
