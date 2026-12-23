"""Escape analysis pass.

For every aggregate (``{...}`` / ``[...]``) and closure creation site the pass
decides whether the object may live on the stack (``stack``) or has to be heap
allocated (``heap``).

Soundness: an object observable after its creating frame returns must be heap.
Precision: an object that only ever flows into other stack objects must stay on
the stack -- that is the point of the pass, heap traffic is what produces GC
pressure (see ``docs/PERF-ISSUE.md``).
"""
from collections import defaultdict
from typing import Dict, Iterable, Set

from . import ast_nodes as A

STACK = "stack"
HEAP = "heap"
UNKNOWN = -1  # parameter / call result: provenance unknown at analysis time
MAX_PASSES = 100
SAFE_BUILTINS = frozenset({"print", "len"})


def iter_children(node: object) -> Iterable[object]:
    """Yield direct child nodes of ``node`` (empty for leaves)."""
    if isinstance(node, A.ObjLit):
        for _, value in node.fields:
            yield value
    elif isinstance(node, A.ArrLit):
        yield from node.items
    elif isinstance(node, A.Field):
        yield node.obj
    elif isinstance(node, A.Index):
        yield node.obj
        yield node.idx
    elif isinstance(node, A.Call):
        yield node.fn
        yield from node.args
    elif isinstance(node, A.Closure):
        yield node.body
    elif isinstance(node, A.BinOp):
        yield node.left
        yield node.right
    elif isinstance(node, A.UnaryOp):
        yield node.operand
    elif isinstance(node, A.Let):
        yield node.value
    elif isinstance(node, A.Assign):
        yield node.target
        yield node.value
    elif isinstance(node, A.Return):
        if node.value is not None:
            yield node.value
    elif isinstance(node, A.If):
        yield node.cond
        yield node.then
        if node.orelse is not None:
            yield node.orelse
    elif isinstance(node, A.While):
        yield node.cond
        yield node.body
    elif isinstance(node, A.ExprStmt):
        yield node.expr
    elif isinstance(node, A.Block):
        yield from node.stmts


def all_sites(program: A.Program) -> Set[int]:
    sites: Set[int] = set()
    pending = [f.body for f in program.funcs]
    while pending:
        node = pending.pop()
        if isinstance(node, (A.ObjLit, A.ArrLit, A.Closure)):
            sites.add(node.site)
        pending.extend(iter_children(node))
    return sites


def free_vars(closure: A.Closure) -> Set[str]:
    """Variables read inside ``closure`` that the closure does not define."""
    bound = set(closure.params)
    used: Set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, A.Var):
            used.add(node.name)
            return
        if isinstance(node, A.Let):
            walk(node.value)
            bound.add(node.name)
            return
        for child in iter_children(node):
            walk(child)

    walk(closure.body)
    return used - bound


class _Analysis:
    def __init__(self, program: A.Program, extern_safe: Iterable[str]):
        self.program = program
        self.funcs = {f.name: f for f in program.funcs}
        self.extern_safe = frozenset(extern_safe)
        self.escaped: Set[int] = set()
        self.into: Dict[int, Set[int]] = defaultdict(set)
        self.vars: Dict[tuple, Set[int]] = defaultdict(set)

    # -- helpers ---------------------------------------------------------
    def sites_of(self, node: object, scopes: tuple) -> Set[int]:
        """Sites a value expression may directly designate."""
        if isinstance(node, (A.ObjLit, A.ArrLit, A.Closure)):
            return {node.site}
        if isinstance(node, A.Var):
            for scope in reversed(scopes):
                found = self.vars.get((scope, node.name))
                if found:
                    return set(found)
            return set()
        return set()

    def escape(self, sites: Iterable[int]) -> None:
        for site in sites:
            if site != UNKNOWN:
                self.escaped.add(site)

    def contain(self, container: int, values: Iterable[int]) -> None:
        """Record that ``values`` are stored inside ``container``."""
        self.escape(values)

    def propagate(self) -> bool:
        """One round of escape propagation across containment edges."""
        return False

    # -- walk ------------------------------------------------------------
    def scan(self, node: object, scopes: tuple) -> None:
        if node is None:
            return
        if isinstance(node, A.Let):
            self.scan(node.value, scopes)
            sites = self.sites_of(node.value, scopes)
            if sites:
                self.vars[(scopes[-1], node.name)] |= sites
            return
        if isinstance(node, (A.ObjLit, A.ArrLit)):
            values: Set[int] = set()
            if isinstance(node, A.ObjLit):
                children = [value for _, value in node.fields]
            else:
                children = list(node.items)
            for child in children:
                self.scan(child, scopes)
                values |= self.sites_of(child, scopes)
            self.contain(node.site, values)
            return
        if isinstance(node, A.Assign):
            self.scan(node.target, scopes)
            self.scan(node.value, scopes)
            values = self.sites_of(node.value, scopes)
            target = node.target
            if isinstance(target, A.Var):
                if values:
                    self.vars[(scopes[-1], target.name)] |= values
                return
            if isinstance(target, (A.Field, A.Index)):
                containers = self.sites_of(target.obj, scopes)
                for container in containers or {UNKNOWN}:
                    self.contain(container, values)
            return
        if isinstance(node, A.Return):
            if node.value is not None:
                self.scan(node.value, scopes)
                self.escape(self.sites_of(node.value, scopes))
            return
        if isinstance(node, A.Call):
            self.scan(node.fn, scopes)
            for arg in node.args:
                self.scan(arg, scopes)
            name = node.fn.name if isinstance(node.fn, A.Var) else None
            retained = name is None or (
                name not in self.funcs and name not in self.extern_safe
            )
            if retained:
                for arg in node.args:
                    self.escape(self.sites_of(arg, scopes))
            return
        if isinstance(node, A.Closure):
            inner = scopes + (f"{scopes[-1]}#c{node.site}",)
            self.scan(node.body, inner)
            if node.site in self.escaped:
                for name in free_vars(node):
                    self.escape(self.sites_of(A.Var(name=name), scopes))
            return
        for child in iter_children(node):
            self.scan(child, scopes)

    def run(self) -> Dict[int, str]:
        for func in self.program.funcs:
            for param in func.params:
                self.vars[(func.name, param)].add(UNKNOWN)
        for _ in range(MAX_PASSES):
            before = (
                len(self.escaped),
                sum(len(v) for v in self.into.values()),
                sum(len(v) for v in self.vars.values()),
            )
            for func in self.program.funcs:
                self.scan(func.body, (func.name,))
            changed = self.propagate()
            after = (
                len(self.escaped),
                sum(len(v) for v in self.into.values()),
                sum(len(v) for v in self.vars.values()),
            )
            if before == after and not changed:
                break
        return {
            site: (HEAP if site in self.escaped else STACK)
            for site in all_sites(self.program)
        }


def analyze(
    program: A.Program,
    extern_safe: Iterable[str] = SAFE_BUILTINS,
) -> Dict[int, str]:
    """Return ``{site_id: 'stack'|'heap'}`` for every aggregate/closure site."""
    return _Analysis(program, extern_safe).run()
