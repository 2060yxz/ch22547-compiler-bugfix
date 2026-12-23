"""A miniature compiler/interpreter with an allocation-site escape analysis.

Pipeline: source -> lexer -> parser -> escape analysis -> tree-walking runtime.

``heap_allocs`` in :class:`miniesc.interp.Stats` is the GC-pressure metric the
performance tests assert on.
"""
from .escape import HEAP, STACK, analyze
from .interp import Interp, MiniError, DanglingReference, Stats, run_source
from .parser import parse

__all__ = [
    "HEAP",
    "STACK",
    "analyze",
    "Interp",
    "MiniError",
    "DanglingReference",
    "Stats",
    "run_source",
    "parse",
]

__version__ = "0.3.0"
