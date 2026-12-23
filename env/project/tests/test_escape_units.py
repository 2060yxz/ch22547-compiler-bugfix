"""Unit tests for the escape analysis decisions themselves.

Precision is specified per site, not only per program: for programs whose
objects never leave their frame, *every* site must be ``stack``.
"""
from conftest import load

from miniesc.escape import HEAP, STACK, analyze
from miniesc.parser import parse

LOCAL_ONLY = ("local_bag.mini", "field_chain.mini", "field_bag.mini")


def test_local_only_programs_are_all_stack():
    for name in LOCAL_ONLY:
        decisions = analyze(parse(load(name)))
        heap = {site: kind for site, kind in decisions.items() if kind == HEAP}
        assert not heap, f"{name}: sites promoted to heap {sorted(heap)}"
        assert all(kind == STACK for kind in decisions.values())


def test_returning_site_is_heap():
    decisions = analyze(parse(load("returned.mini")))
    assert HEAP in decisions.values()


def test_closure_capture_keeps_cell_on_heap():
    program = parse(load("closure_capture.mini"))
    decisions = analyze(program)
    heap_sites = sorted(site for site, kind in decisions.items() if kind == HEAP)
    assert len(heap_sites) == 2, f"expected cell + closure on heap, got {heap_sites}"
