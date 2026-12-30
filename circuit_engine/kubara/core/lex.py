"""kubara.core.lex -- the shared lexical primitive for text formats.

Tokenising netlist and model-card text belongs in ``core`` so that the device-model layer can
read a ``.model`` line without importing the parser package: the parser builds circuits, while a
model card is vocabulary. Keeping them separate is what makes the import direction in
docs/ARCHITECTURE.md true rather than aspirational.
"""
from __future__ import annotations

import re

from .errors import NetlistError

__all__ = ["normalise_model_tokens","split_tokens"]


def split_tokens(line: str) -> list[str]:
    """Whitespace/comma tokenising that keeps ``(...)`` groups together."""
    out: list[str] = []
    buffer: list[str] = []
    depth = 0
    for char in line:
        if char == "(":
            depth += 1
            buffer.append(char)
        elif char == ")":
            depth = max(0, depth - 1)
            buffer.append(char)
            if depth == 0:
                out.append("".join(buffer).strip())
                buffer = []
        elif char in " \t," and depth == 0:
            if buffer:
                out.append("".join(buffer).strip())
                buffer = []
        else:
            buffer.append(char)
    if buffer:
        out.append("".join(buffer).strip())
    if depth:
        raise NetlistError(f"unbalanced parentheses: {line!r}")
    return [tok for tok in out if tok]




def normalise_model_tokens(tokens: list[str]) -> list[str]:
    """``.model DK D(IS=1e-15 N=1.0)`` -> ``[.model, DK, D, IS=1e-15, N=1.0]``.

    Lives in the tokenizer because both the netlist reader and the model-card reader need it, and
    the circuit layer must not import the netlist layer. SPICE accepts the parameter list either
    inside parentheses or space separated; our tokenizer protects parentheses (which is what keeps
    ``PULSE(0 5 1k)`` whole), so a model card unpacks them here.
    """
    if len(tokens) < 3 or "(" not in tokens[2]:
        return tokens
    kind, _, rest = tokens[2].partition("(")
    body = rest.rstrip(")")
    inner: list[str] = []
    for piece in split_tokens(body):
        if piece:
            inner.append(piece)
    return tokens[:2] + [kind] + inner + tokens[3:]
