"""kubara.hdl.vcd -- standard Value Change Dump writer and a small reader.

The writer emits the classic LEL/SW sections with per-scope hierarchy; the reader exists so
the tests can *parse what the simulator produced* and compare event-by-event, rather than
trusting a substring of the file.  A bus value is dumped as ``x`` where the value carries
x/z (the format has no z for vectors wider than 1, and inventing a 0 would lie).
"""
from __future__ import annotations


_HEADER = """$timescale {scale} $end
"""


def _code(index: int) -> str:
    """VCD ids: printable ASCII, '!'-based sequence (single char then two)."""
    alphabet = [chr(c) for c in range(33, 127) if c not in (ord(" "),)]
    if index < len(alphabet):
        return alphabet[index]
    a, b = index // len(alphabet), index % len(alphabet)
    return alphabet[a] + alphabet[b]


def _word(value) -> str:
    if value.w == 1:
        return ("z" if value.z else "x" if value.x else str(value.bits & 1))
    return "".join("z" if (value.z >> i) & 1 else "x" if (value.x >> i) & 1
                   else str((value.bits >> i) & 1) for i in range(value.w - 1, -1, -1))


def to_vcd(sim) -> str:
    lines = [f"$timescale {sim.timescale_text} $end"]
    index = 0
    ids = {}
    scopes = {}

    def emit_signal(sig):
        nonlocal index
        code = _code(index)
        index += 1
        ids[sig.path] = code
        var = (".str" if sig.spec.kind == "mem" else "wire" if sig.spec.kind == "wire"
               else "reg"), code, sig.spec.width, sig.spec.path.split(".")[-1]
        scopes.setdefault(".".join(sig.spec.path.split(".")[:-1]) or "top", []).append(var)

    for sig in sim.siglist:
        emit_signal(sig)
    for path, vars_ in scopes.items():
        # one flat module scope per instance path; memories are not dumped (no VCD type)
        lines.append("$scope module %s $end" % path.split(".")[-1])
        for kind, code, width, name in vars_:
            if kind == ".str":
                continue
            lines.append(f"$var {kind} {width} {code} {name} $end")
        lines.append("$upscope $end")
    lines.append("$enddefinitions $end")
    # initial values at 0
    lines.append("#0")
    for sig in sim.siglist:
        code = ids[sig.path]
        if sig.spec.kind == "mem":
            continue
        lines.append(f"{_word(sig.val)}{code}" if sig.val.w == 1 else
                     f"b{_word(sig.val)} {code}")
    changes: dict = {}
    for sig in sim.siglist:
        if sig.spec.kind == "mem":
            continue
        last = None
        for t, value in sig.events:
            if t == 0:
                continue
            if last is not None and last.strict_eq(value):
                continue
            changes.setdefault(t, []).append((ids[sig.path], value))
            last = value
    for t in sorted(changes):
        lines.append(f"#{t}")
        for code, value in changes[t]:
            lines.append(f"{_word(value)}{code}" if value.w == 1 else
                         f"b{_word(value)} {code}")
    lines.append("$end")
    return "\n".join(lines) + "\n"


def vcd_events(vcd_text: str) -> dict:
    """Reader: ``{id: [(time, word), ...]}`` -- used by tests to verify the writer."""
    out: dict = {}
    time = 0
    in_defs = True
    for line in vcd_text.splitlines():
        line = line.strip()
        if line.startswith("$enddefinitions"):
            in_defs = False
            continue
        if in_defs or not line:
            continue
        if line.startswith("#"):
            time = int(line[1:])
        elif line.startswith("b"):
            parts = line.split()
            if len(parts) == 2 and parts[1] not in out:
                out.setdefault(parts[1], [])
            if len(parts) == 2:
                out[parts[1]].append((time, parts[0][1:]))
        elif line and line[0] in "01xzXZ":
            value, code = line[0], line[1:]
            out.setdefault(code, []).append((time, value))
    return out
