"""Tree-walking interpreter with an allocation-site aware runtime.

The interpreter honours the escape analysis decisions:

* ``stack`` sites are served from the current frame's arena and never touch the
  heap; they are released when the frame returns and any surviving reference
  raises :class:`DanglingReference` (that is how an unsound analysis shows up).
* ``heap`` sites allocate normally and are counted as GC pressure.

``heap_allocs`` is the metric the performance tests assert on: fewer heap
objects means less tracing work per collection.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import ast_nodes as A
from .escape import HEAP, SAFE_BUILTINS, STACK, analyze

# Built-ins that stand in for an opaque external call (may retain arguments).
EXTERN_SINKS = frozenset({"sink", "store"})


class MiniError(Exception):
    pass


class DanglingReference(MiniError):
    """A stack object survived its frame -- the analysis was unsound."""

    def __init__(self, site: int, frame: int):
        super().__init__(f"stack object from site #{site} outlived frame {frame}")
        self.site = site
        self.frame = frame


class Obj:
    __slots__ = ("fields", "site", "frame")

    def __init__(self, fields: Dict[str, Any], site: int, frame: int):
        self.fields = fields
        self.site = site
        self.frame = frame


class Arr:
    __slots__ = ("items", "site", "frame")

    def __init__(self, items: List[Any], site: int, frame: int):
        self.items = items
        self.site = site
        self.frame = frame


class Closure:
    __slots__ = ("params", "body", "env", "site", "frame")

    def __init__(self, params, body, env, site, frame):
        self.params = params
        self.body = body
        self.env = env
        self.site = site
        self.frame = frame


@dataclass
class Stats:
    heap_allocs: int = 0
    stack_allocs: int = 0
    heap_sites: Dict[int, int] = field(default_factory=dict)
    stack_sites: Dict[int, int] = field(default_factory=dict)
    calls: int = 0

    @property
    def gc_pressure(self) -> int:
        """Number of live heap objects the collector has to trace."""
        return self.heap_allocs


class Interp:
    def __init__(self, program: A.Program, decisions: Dict[int, str], extern_safe=SAFE_BUILTINS):
        self.program = program
        self.decisions = decisions
        self.extern_safe = frozenset(extern_safe)
        self.funcs = {f.name: f for f in program.funcs}
        self.stats = Stats()
        self.roots: List[Any] = []          # values observable after a return
        self.frame_objects: Dict[int, List[Any]] = {}
        self._next_frame = 0
        self.printed: List[str] = []

    # -- allocation ------------------------------------------------------
    def _decide(self, site: int) -> str:
        return self.decisions.get(site, HEAP)

    def _alloc(self, value: Any, site: int, frame: int) -> Any:
        if self._decide(site) == STACK:
            self.stats.stack_allocs += 1
            self.stats.stack_sites[site] = self.stats.stack_sites.get(site, 0) + 1
            value.frame = frame
            self.frame_objects.setdefault(frame, []).append(value)
        else:
            self.stats.heap_allocs += 1
            self.stats.heap_sites[site] = self.stats.heap_sites.get(site, 0) + 1
            value.frame = None
        return value

    # -- frame lifecycle -------------------------------------------------
    def _dangling_check(self, frame: int) -> None:
        for obj in self.frame_objects.get(frame, ()):
            if self._reachable_from_roots(obj):
                raise DanglingReference(obj.site, frame)
        self.frame_objects.pop(frame, None)

    def _reachable_from_roots(self, target: Any) -> bool:
        seen = set()
        stack = list(self.roots)
        while stack:
            value = stack.pop()
            if id(value) in seen:
                continue
            seen.add(id(value))
            if value is target:
                return True
            if isinstance(value, Obj):
                stack.extend(value.fields.values())
            elif isinstance(value, Arr):
                stack.extend(value.items)
            elif isinstance(value, Closure):
                stack.extend(value.env.values())
        return False

    def _root(self, value: Any) -> None:
        if value is not None:
            self.roots.append(value)

    # -- execution -------------------------------------------------------
    def run(self, entry: str = "main") -> Any:
        if entry not in self.funcs:
            raise MiniError(f"no function named {entry!r}")
        return self.call(self.funcs[entry], [], None)

    def call(self, func: A.FuncDef, args: List[Any], parent_env: Optional[Dict[str, Any]]) -> Any:
        self.stats.calls += 1
        frame = self._next_frame
        self._next_frame += 1
        env: Dict[str, Any] = dict(parent_env or {})
        if len(args) != len(func.params):
            raise MiniError(f"{func.name}: expected {len(func.params)} args, got {len(args)}")
        env.update(dict(zip(func.params, args)))
        try:
            self.exec_block(func.body, env, frame)
        except _Return as ret:
            return ret.value
        finally:
            self._dangling_check(frame)
        return None

    def exec_block(self, block: A.Block, env: Dict[str, Any], frame: int) -> None:
        for stmt in block.stmts:
            self.exec_stmt(stmt, env, frame)

    def exec_stmt(self, stmt: Any, env: Dict[str, Any], frame: int) -> None:
        if isinstance(stmt, A.Let):
            env[stmt.name] = self.eval(stmt.value, env, frame)
            return
        if isinstance(stmt, A.Return):
            value = None if stmt.value is None else self.eval(stmt.value, env, frame)
            self._root(value)
            raise _Return(value)
        if isinstance(stmt, A.If):
            if self.truthy(self.eval(stmt.cond, env, frame)):
                self.exec_block(stmt.then, env, frame)
            elif stmt.orelse is not None:
                self.exec_block(stmt.orelse, env, frame)
            return
        if isinstance(stmt, A.While):
            guard = 0
            while self.truthy(self.eval(stmt.cond, env, frame)):
                self.exec_block(stmt.body, env, frame)
                guard += 1
                if guard > 100000:
                    raise MiniError("loop guard exceeded")
            return
        if isinstance(stmt, A.ExprStmt):
            self.eval(stmt.expr, env, frame)
            return
        if isinstance(stmt, A.Block):
            self.exec_block(stmt, env, frame)
            return
        if isinstance(stmt, A.Assign):
            self._assign(stmt, env, frame)
            return
        raise MiniError(f"cannot execute {type(stmt).__name__}")

    def _assign(self, node: A.Assign, env: Dict[str, Any], frame: int) -> None:
        value = self.eval(node.value, env, frame)
        target = node.target
        if isinstance(target, A.Var):
            env[target.name] = value
            return
        if isinstance(target, A.Field):
            holder = self.eval(target.obj, env, frame)
            if not isinstance(holder, Obj):
                raise MiniError("field store on non-object")
            holder.fields[target.name] = value
            return
        if isinstance(target, A.Index):
            holder = self.eval(target.obj, env, frame)
            index = self.eval(target.idx, env, frame)
            if not isinstance(holder, Arr):
                raise MiniError("index store on non-array")
            idx = int(index)
            while len(holder.items) <= idx:
                holder.items.append(None)
            holder.items[idx] = value
            return
        raise MiniError("invalid assignment target")

    def truthy(self, value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, (int, float)):
            return value != 0
        return True

    def eval(self, node: Any, env: Dict[str, Any], frame: int) -> Any:
        if isinstance(node, A.Num):
            return node.value
        if isinstance(node, A.Var):
            if node.name in env:
                return env[node.name]
            if node.name in self.funcs:
                return ("func", node.name)
            if node.name in self.extern_safe or node.name in EXTERN_SINKS:
                return ("builtin", node.name)
            raise MiniError(f"undefined variable {node.name!r}")
        if isinstance(node, A.ObjLit):
            obj = Obj({}, node.site, frame)
            for name, expr in node.fields:
                obj.fields[name] = self.eval(expr, env, frame)
            return self._alloc(obj, node.site, frame)
        if isinstance(node, A.ArrLit):
            arr = Arr([], node.site, frame)
            for item in node.items:
                arr.items.append(self.eval(item, env, frame))
            return self._alloc(arr, node.site, frame)
        if isinstance(node, A.Closure):
            closure = Closure(node.params, node.body, dict(env), node.site, frame)
            if self._decide(node.site) == STACK:
                self.stats.stack_allocs += 1
                self.stats.stack_sites[node.site] = self.stats.stack_sites.get(node.site, 0) + 1
            else:
                self.stats.heap_allocs += 1
                self.stats.heap_sites[node.site] = self.stats.heap_sites.get(node.site, 0) + 1
            return closure
        if isinstance(node, A.Field):
            holder = self.eval(node.obj, env, frame)
            if not isinstance(holder, Obj):
                raise MiniError("field read on non-object")
            return holder.fields.get(node.name)
        if isinstance(node, A.Index):
            holder = self.eval(node.obj, env, frame)
            index = int(self.eval(node.idx, env, frame))
            if not isinstance(holder, Arr):
                raise MiniError("index read on non-array")
            return holder.items[index]
        if isinstance(node, A.BinOp):
            return self._binop(node, env, frame)
        if isinstance(node, A.UnaryOp):
            value = self.eval(node.operand, env, frame)
            if node.op == "-":
                return -value
            return 0 if self.truthy(value) else 1
        if isinstance(node, A.Call):
            return self._call(node, env, frame)
        if isinstance(node, A.Assign):
            self._assign(node, env, frame)
            return None
        raise MiniError(f"cannot evaluate {type(node).__name__}")

    def _binop(self, node: A.BinOp, env: Dict[str, Any], frame: int) -> Any:
        op = node.op
        if op == "&&":
            left = self.eval(node.left, env, frame)
            return 1 if self.truthy(left) and self.truthy(self.eval(node.right, env, frame)) else 0
        if op == "||":
            left = self.eval(node.left, env, frame)
            return 1 if self.truthy(left) or self.truthy(self.eval(node.right, env, frame)) else 0
        left = self.eval(node.left, env, frame)
        right = self.eval(node.right, env, frame)
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            return int(left / right) if right else 0
        if op == "%":
            return left % right if right else 0
        if op == "==":
            return 1 if left == right else 0
        if op == "!=":
            return 1 if left != right else 0
        if op == "<":
            return 1 if left < right else 0
        if op == "<=":
            return 1 if left <= right else 0
        if op == ">":
            return 1 if left > right else 0
        if op == ">=":
            return 1 if left >= right else 0
        raise MiniError(f"unknown operator {op}")

    def _call(self, node: A.Call, env: Dict[str, Any], frame: int) -> Any:
        callee = self.eval(node.fn, env, frame)
        args = [self.eval(arg, env, frame) for arg in node.args]
        if isinstance(callee, Closure):
            return self._call_closure(callee, args)
        if isinstance(callee, tuple) and callee[0] == "func":
            return self.call(self.funcs[callee[1]], args, None)
        if isinstance(callee, tuple) and callee[0] == "builtin":
            return self._builtin(callee[1], args)
        # Unknown target: the callee may retain its arguments.
        for arg in args:
            if isinstance(arg, (Obj, Arr, Closure)):
                self._root(arg)
        raise MiniError("call on non-callable")

    def _call_closure(self, closure: Closure, args: List[Any]) -> Any:
        self.stats.calls += 1
        frame = self._next_frame
        self._next_frame += 1
        env = dict(closure.env)
        env.update(dict(zip(closure.params, args)))
        try:
            self.exec_block(closure.body, env, frame)
        except _Return as ret:
            return ret.value
        finally:
            self._dangling_check(frame)
        return None

    def _builtin(self, name: str, args: List[Any]) -> Any:
        if name in EXTERN_SINKS:
            # Unknown external call: it may retain everything it is given.
            for arg in args:
                if isinstance(arg, (Obj, Arr, Closure)):
                    self._root(arg)
            return len(args)
        if name == "print":
            text = " ".join(self.format(a) for a in args)
            self.printed.append(text)
            return None
        if name == "len":
            if isinstance(args[0], Arr):
                return len(args[0].items)
            if isinstance(args[0], Obj):
                return len(args[0].fields)
            return 0
        raise MiniError(f"unknown builtin {name}")

    @staticmethod
    def format(value: Any) -> str:
        if isinstance(value, Obj):
            body = ", ".join(f"{k}: {Interp.format(v)}" for k, v in sorted(value.fields.items()))
            return "{" + body + "}"
        if isinstance(value, Arr):
            return "[" + ", ".join(Interp.format(v) for v in value.items) + "]"
        if isinstance(value, Closure):
            return f"<fn/{len(value.params)}>"
        if isinstance(value, tuple):
            return f"<{value[1]}>"
        return str(value)


class _Return(Exception):
    def __init__(self, value: Any):
        self.value = value


def run_source(src: str, entry: str = "main", decisions: Optional[Dict[int, str]] = None):
    """Parse + analyse + execute ``src``; returns (interp, result)."""
    from .parser import parse

    program = parse(src)
    if decisions is None:
        decisions = analyze(program)
    interp = Interp(program, decisions)
    result = interp.run(entry)
    return interp, result
