"""BWIYANDO APEC — Autonomous Programming Engineering Core.

The layer that turns PIE from "find an example and change it" into "understand, plan, write,
test, diagnose, repair, judge, remember". It reuses what PIE already has: the language adapters,
the checker process, the namespace jail, the example library and the optional model provider.

    from pie.apec import solve
    answer = solve("write a python program that calculates the average of five students' marks "
                   "and identifies those who passed")
    print(answer["claim"])        # what was really proved
    print(answer["short"])        # syntax | compiled | ran | answer | bad input | unsafe calls

Nothing here claims a program works because it looks right. A verdict comes from the gate.
"""
from pie.apec.orchestration.controller import Apec

VERSION = "0.1.0"
__all__ = ["Apec", "solve", "VERSION"]

_core = None


def core(**kwargs):
    """One shared APEC (and therefore one knowledge store) per process."""
    global _core
    if _core is None:
        _core = Apec(**kwargs)
    return _core


def solve(prompt="", code="", language=None, mode="assume", run=True, **kwargs):
    return core(**{k: v for k, v in kwargs.items() if k in ("allow_local", "max_attempts", "use_model")}).solve(
        prompt=prompt, code=code, language=language, mode=mode, run=run)
