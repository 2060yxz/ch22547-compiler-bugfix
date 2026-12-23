"""Allocation budget per fixture.

``heap_allocs`` is the number of objects the garbage collector has to trace;
it is the metric the perf ticket is about.  The numbers below are what a
precise (containment-aware) escape analysis produces for these programs.

The three fixtures whose budget is 0 are the regression: the shipped analysis
promotes every object stored into a container to the heap even when the
container never leaves its frame.
"""
from conftest import load

from miniesc.interp import run_source

# fixture -> (heap_allocs, stack_allocs) with a precise escape analysis
BUDGET = {
    "local_bag.mini": (0, 24),
    "field_chain.mini": (0, 3),
    "field_bag.mini": (0, 8),
    "returned.mini": (1, 0),
    "closure_capture.mini": (2, 0),
    "extern_sink.mini": (2, 0),
    "nested_return.mini": (2, 0),
}


def test_heap_alloc_budget():
    failures = []
    for name, (heap, stack) in BUDGET.items():
        interp, _ = run_source(load(name))
        got = (interp.stats.heap_allocs, interp.stats.stack_allocs)
        if got != (heap, stack):
            failures.append(f"{name}: heap/stack {got}, budget {(heap, stack)}")
    assert not failures, "allocation budget missed:\n  " + "\n  ".join(failures)


def test_no_heap_traffic_for_local_only_programs():
    """The three local-only programs must produce zero heap allocations."""
    for name in ("local_bag.mini", "field_chain.mini", "field_bag.mini"):
        interp, _ = run_source(load(name))
        assert interp.stats.heap_allocs == 0, (
            f"{name}: {interp.stats.heap_allocs} heap allocations, "
            f"heap sites {dict(interp.stats.heap_sites)}"
        )
