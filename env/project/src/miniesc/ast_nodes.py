"""AST definitions for the mini language.

Every aggregate-creation node carries a unique ``site`` id assigned by the
parser.  Allocation sites are the unit of the escape analysis: a site is either
stack-promoted (no heap traffic) or heap-allocated.
"""
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple


@dataclass
class Num:
    value: int
    line: int = 0


@dataclass
class Var:
    name: str
    line: int = 0


@dataclass
class ObjLit:
    fields: List[Tuple[str, Any]]
    site: int = 0
    line: int = 0


@dataclass
class ArrLit:
    items: List[Any]
    site: int = 0
    line: int = 0


@dataclass
class Field:
    obj: Any
    name: str
    line: int = 0


@dataclass
class Index:
    obj: Any
    idx: Any
    line: int = 0


@dataclass
class Call:
    fn: Any
    args: List[Any]
    line: int = 0


@dataclass
class Closure:
    params: List[str]
    body: Any
    site: int = 0
    line: int = 0


@dataclass
class BinOp:
    op: str
    left: Any
    right: Any
    line: int = 0


@dataclass
class UnaryOp:
    op: str
    operand: Any
    line: int = 0


@dataclass
class Let:
    name: str
    value: Any
    line: int = 0


@dataclass
class Assign:
    target: Any
    value: Any
    line: int = 0


@dataclass
class Return:
    value: Any
    line: int = 0


@dataclass
class If:
    cond: Any
    then: Any
    orelse: Any
    line: int = 0


@dataclass
class While:
    cond: Any
    body: Any
    line: int = 0


@dataclass
class ExprStmt:
    expr: Any
    line: int = 0


@dataclass
class Block:
    stmts: List[Any]
    line: int = 0


@dataclass
class FuncDef:
    name: str
    params: List[str]
    body: Any
    line: int = 0


@dataclass
class Program:
    funcs: List[FuncDef] = field(default_factory=list)
    entry: str = "main"
