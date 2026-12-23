"""Soundness: a stack object must never outlive its frame.

The runtime raises :class:`DanglingReference` when a stack-promoted object is
still reachable from an external root at frame exit, so an analysis that is too
aggressive fails loudly instead of corrupting memory silently.

These tests pass before and after the precision fix.  They are the guard rail:
the easy way to make the allocation budget pass is to stop marking anything as
escaping, which these tests catch.
"""
import pytest
from conftest import load

from miniesc.escape import all_sites, analyze
from miniesc.interp import DanglingReference, Interp, run_source
from miniesc.parser import parse

# Fixtures where at least one object really does outlive its frame.
ESCAPING = {
    "returned.mini": 1,
    "nested_return.mini": 2,
    "closure_capture.mini": 2,
    "extern_sink.mini": 2,
}


def test_shipped_fixtures_do_not_dangle():
    for name in ("local_bag.mini", "field_chain.mini", "field_bag.mini",
                 "returned.mini", "closure_capture.mini", "extern_sink.mini",
                 "nested_return.mini"):
        run_source(load(name))  # must not raise


@pytest.mark.parametrize("name", sorted(ESCAPING))
def test_all_stack_decisions_are_caught(name):
    """Forcing everything onto the stack must be detected, not silently run."""
    program = parse(load(name))
    decisions = {site: "stack" for site in all_sites(program)}
    interp = Interp(program, decisions)
    with pytest.raises(DanglingReference):
        interp.run()


@pytest.mark.parametrize("name,minimum", sorted(ESCAPING.items()))
def test_escape_required_objects_are_heap(name, minimum):
    program = parse(load(name))
    decisions = analyze(program)
    heap_sites = [site for site, kind in decisions.items() if kind == "heap"]
    assert len(heap_sites) >= minimum, (
        f"{name}: {len(heap_sites)} heap sites, expected at least {minimum} "
        f"(decisions {decisions})"
    )
