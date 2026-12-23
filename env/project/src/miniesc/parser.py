"""Recursive-descent parser for the mini language.

The parser assigns a monotonic ``site`` id to every aggregate literal
(``{...}`` objects and ``[...]`` arrays) and to every closure.  The escape
analysis keys its decisions off these ids.
"""
from typing import Any, List

from . import ast_nodes as A
from .lexer import Tok, tokenize

PRECEDENCE = {
    "=": 0,
    "||": 1,
    "&&": 2,
    "==": 3, "!=": 3,
    "<": 4, "<=": 4, ">": 4, ">=": 4,
    "+": 5, "-": 5,
    "*": 6, "/": 6, "%": 6,
}


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, toks: List[Tok]):
        self.toks = toks
        self.pos = 0
        self.next_site = 1

    # ---- token helpers -------------------------------------------------
    def peek(self) -> Tok:
        return self.toks[self.pos]

    def at(self, kind: str, value: Any = None) -> bool:
        t = self.peek()
        return t.kind == kind and (value is None or t.value == value)

    def take(self) -> Tok:
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def expect(self, kind: str, value: Any = None) -> Tok:
        t = self.peek()
        if not self.at(kind, value):
            raise ParseError(f"line {t.line}: expected {value or kind}, got {t.value!r}")
        return self.take()

    def new_site(self) -> int:
        s = self.next_site
        self.next_site += 1
        return s

    # ---- grammar -------------------------------------------------------
    def parse_program(self) -> A.Program:
        funcs = []
        while not self.at("eof"):
            funcs.append(self.parse_func())
        return A.Program(funcs=funcs, entry="main")

    def parse_func(self) -> A.FuncDef:
        self.expect("kw", "def")
        name = self.expect("id").value
        self.expect("op", "(")
        params = []
        if not self.at("op", ")"):
            params.append(self.expect("id").value)
            while self.at("op", ","):
                self.take()
                params.append(self.expect("id").value)
        self.expect("op", ")")
        body = self.parse_block()
        return A.FuncDef(name=name, params=params, body=body, line=self.peek().line)

    def parse_block(self) -> A.Block:
        line = self.expect("op", "{").line
        stmts = []
        while not self.at("op", "}"):
            stmts.append(self.parse_stmt())
        self.expect("op", "}")
        return A.Block(stmts=stmts, line=line)

    def parse_stmt(self) -> Any:
        t = self.peek()
        if t.kind == "kw" and t.value == "let":
            self.take()
            name = self.expect("id").value
            self.expect("op", "=")
            value = self.parse_expr()
            self.expect("op", ";")
            return A.Let(name=name, value=value, line=t.line)
        if t.kind == "kw" and t.value == "return":
            self.take()
            value = None
            if not self.at("op", ";"):
                value = self.parse_expr()
            self.expect("op", ";")
            return A.Return(value=value, line=t.line)
        if t.kind == "kw" and t.value == "if":
            self.take()
            cond = self.parse_expr()
            then = self.parse_block()
            orelse = None
            if self.at("kw", "else"):
                self.take()
                orelse = self.parse_block()
            return A.If(cond=cond, then=then, orelse=orelse, line=t.line)
        if t.kind == "kw" and t.value == "while":
            self.take()
            cond = self.parse_expr()
            body = self.parse_block()
            return A.While(cond=cond, body=body, line=t.line)
        expr = self.parse_expr()
        self.expect("op", ";")
        return A.ExprStmt(expr=expr, line=t.line)

    def parse_expr(self) -> Any:
        return self.parse_bin(0)

    def parse_bin(self, min_prec: int) -> Any:
        left = self.parse_unary()
        while True:
            t = self.peek()
            if t.kind != "op" or t.value not in PRECEDENCE:
                break
            prec = PRECEDENCE[t.value]
            if prec < min_prec:
                break
            self.take()
            right = self.parse_bin(prec + 1)
            left = A.Assign(target=left, value=right, line=t.line) if t.value == "=" \
                else A.BinOp(op=t.value, left=left, right=right, line=t.line)
        return left

    def parse_unary(self) -> Any:
        if self.at("op", "-"):
            line = self.take().line
            return A.UnaryOp(op="-", operand=self.parse_unary(), line=line)
        if self.at("op", "!"):
            line = self.take().line
            return A.UnaryOp(op="!", operand=self.parse_unary(), line=line)
        return self.parse_postfix()

    def parse_postfix(self) -> Any:
        node = self.parse_primary()
        while True:
            if self.at("op", "."):
                line = self.take().line
                name = self.expect("id").value
                node = A.Field(obj=node, name=name, line=line)
            elif self.at("op", "["):
                line = self.take().line
                idx = self.parse_expr()
                self.expect("op", "]")
                node = A.Index(obj=node, idx=idx, line=line)
            elif self.at("op", "("):
                line = self.take().line
                args = []
                if not self.at("op", ")"):
                    args.append(self.parse_expr())
                    while self.at("op", ","):
                        self.take()
                        args.append(self.parse_expr())
                self.expect("op", ")")
                node = A.Call(fn=node, args=args, line=line)
            else:
                break
        return node

    def parse_primary(self) -> Any:
        t = self.peek()
        if t.kind == "num":
            self.take()
            return A.Num(value=t.value, line=t.line)
        if t.kind == "kw" and t.value in ("true", "false"):
            self.take()
            return A.Num(value=1 if t.value == "true" else 0, line=t.line)
        if t.kind == "id":
            self.take()
            return A.Var(name=t.value, line=t.line)
        if t.kind == "kw" and t.value == "fn":
            self.take()
            self.expect("op", "(")
            params = []
            if not self.at("op", ")"):
                params.append(self.expect("id").value)
                while self.at("op", ","):
                    self.take()
                    params.append(self.expect("id").value)
            self.expect("op", ")")
            body = self.parse_block()
            return A.Closure(params=params, body=body, site=self.new_site(), line=t.line)
        if t.kind == "op" and t.value == "{":
            self.take()
            fields = []
            if not self.at("op", "}"):
                while True:
                    name = self.expect("id").value
                    self.expect("op", ":")
                    fields.append((name, self.parse_expr()))
                    if self.at("op", ","):
                        self.take()
                        continue
                    break
            self.expect("op", "}")
            return A.ObjLit(fields=fields, site=self.new_site(), line=t.line)
        if t.kind == "op" and t.value == "[":
            self.take()
            items = []
            if not self.at("op", "]"):
                items.append(self.parse_expr())
                while self.at("op", ","):
                    self.take()
                    items.append(self.parse_expr())
            self.expect("op", "]")
            return A.ArrLit(items=items, site=self.new_site(), line=t.line)
        if t.kind == "op" and t.value == "(":
            self.take()
            node = self.parse_expr()
            self.expect("op", ")")
            return node
        raise ParseError(f"line {t.line}: unexpected token {t.value!r}")


def parse(src: str) -> A.Program:
    return Parser(tokenize(src)).parse_program()
