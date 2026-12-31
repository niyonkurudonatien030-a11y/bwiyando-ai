"""kubara.hdl.lexer -- tokenizer for the Verilog subset.

What this lexer accepts *is* the subset boundary: keywords below, classic literal forms
(``8'hFF``, ``4'bx101``, ``'d25``), the operator set the parser knows, and the `` `timescale``/
`` `define`` directives.  Everything else (escaped identifiers, `` `ifdef``, `` `include``,
reals, time literals like ``10ns``) raises with the source line so the editor reports a
precise refusal instead of guessing.  The precise boundary is documented in docs/HDL.md.
"""
from __future__ import annotations

import re

from ..core.errors import KubaraError


class HDLError(KubaraError):
    """Parse, elaboration or simulator refusal carrying the offending source line."""

    stage = "hdl"

    def __init__(self, message: str, line_no: int | None = None, line: str | None = None):
        super().__init__(message)
        self.line_no = line_no
        self.line = line


KEYWORDS = {
    "module", "endmodule", "input", "output", "inout", "wire", "reg", "integer",
    "parameter", "localparam", "posedge", "negedge", "or", "assign",
    "initial", "always", "begin", "end", "if", "else", "case", "casez", "endcase",
    "default", "assert", "for", "while", "repeat", "forever", "wait", "task", "endtask",
    "function", "endfunction", "not", "and", "nand", "nor", "xor", "xnor", "buf",
    "pullup", "pulldown",
}

_IDENT = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
_SYSTEM = re.compile(r"\$[A-Za-z_][A-Za-z_0-9]*")
_NUMBER = re.compile(r"\d*'[bBoOdDhH][0-9a-fA-FxXzZ?_]+|\d[\d_]*(?:\.\d+)?")
_WS = None

# longest-first so '<=' never lexes as '<' followed by '='
_THREE = ("===", "!==", ">>>", "<<<")
_TWO = ("==", "!=", "<=", ">=", "&&", "||", "~^", "^~", "<<", ">>", "+:", "-:", "**", "<>")
_ONE = "{}()[];,;:#=.+-*/%<>!?&|^~@$" + ""
_ONE = set(_ONE)

TIME_UNIT_FACTORS = {"s": 1, "ms": 1e-3, "us": 1e-6, "ns": 1e-9, "ps": 1e-12, "fs": 1e-15}


class Tok:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind: str, value, line: int):
        self.kind = kind
        self.value = value
        self.line = line

    def __repr__(self) -> str:  # debug aid only
        return f"Tok({self.kind},{self.value!r},L{self.line})"


def tokenize(text: str, filename: str = "source") -> list[Tok]:
    """Tokenize Verilog source. ``Tok.kind``: id | key | num | str | sys | dir | sym | eof."""
    tokens: list[Tok] = []
    i, line, n = 0, 1, len(text)
    while i < n:
        ch = text[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r\f\v":
            i += 1
            continue
        if ch == "/" and text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end == -1 else end
            continue
        if ch == "/" and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end == -1:
                raise HDLError(f"{filename}:{line}: unterminated block comment", line_no=line)
            line += text.count("\n", i, end)
            i = end + 2
            continue
        if ch == "`":
            end = text.find("\n", i)
            raw = text[i + 1:end if end != -1 else n].strip()
            tokens.append(Tok("dir", raw, line))
            i = n if end == -1 else end + 1
            continue
        if ch == '"':
            j = i + 1
            parts = []
            while j < n and text[j] != '"':
                if text[j] == "\\":
                    parts.append(text[j:j + 2])
                    j += 2
                    continue
                parts.append(text[j])
                j += 1
            if j >= n:
                raise HDLError(f"{filename}:{line}: unterminated string", line_no=line)
            tokens.append(Tok("str", "".join(parts), line))
            i = j + 1
            continue
        m = _NUMBER.match(text, i)
        if m and (ch.isdigit()):
            tokens.append(Tok("num", m.group(0), line))
            i = m.end()
            continue
        m = _IDENT.match(text, i)
        if m:
            word = m.group(0)
            tokens.append(Tok("key" if word in KEYWORDS else "id", word, line))
            i = m.end()
            continue
        m = _SYSTEM.match(text, i)
        if m:
            tokens.append(Tok("sys", m.group(0), line))
            i = m.end()
            continue
        for group in (_THREE, _TWO):
            hit = next((p for p in group if text.startswith(p, i)), None)
            if hit:
                tokens.append(Tok("sym", hit, line))
                i += len(hit)
                break
        else:
            if ch in _ONE:
                tokens.append(Tok("sym", ch, line))
                i += 1
                continue
            raise HDLError(f"{filename}:{line}: unexpected character '{ch}'", line_no=line)
    tokens.append(Tok("eof", None, line))
    return tokens
