"""Tokenizer for the mini language (numbers, identifiers, punctuation)."""
from dataclasses import dataclass
from typing import List

KEYWORDS = {"def", "let", "return", "if", "else", "while", "fn", "true", "false"}
TWO_CHAR = ("==", "!=", "<=", ">=", "&&", "||")
ONE_CHAR = set("+-*/%<>=!(){}[],;:.")


class LexError(Exception):
    pass


@dataclass
class Tok:
    kind: str  # 'num' | 'id' | 'kw' | 'op' | 'eof'
    value: object
    line: int


def tokenize(src: str) -> List[Tok]:
    toks: List[Tok] = []
    i, line, n = 0, 1, len(src)
    while i < n:
        ch = src[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch.isdigit():
            j = i
            while j < n and src[j].isdigit():
                j += 1
            toks.append(Tok("num", int(src[i:j]), line))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            toks.append(Tok("kw" if word in KEYWORDS else "id", word, line))
            i = j
            continue
        pair = src[i:i + 2]
        if pair in TWO_CHAR:
            toks.append(Tok("op", pair, line))
            i += 2
            continue
        if ch in ONE_CHAR:
            toks.append(Tok("op", ch, line))
            i += 1
            continue
        raise LexError(f"line {line}: unexpected character {ch!r}")
    toks.append(Tok("eof", None, line))
    return toks
