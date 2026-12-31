"""kubara.rf.touchstone — read/write .sNp files, and a self-audit by re-parse.

Formats honoured (subset, stated): option line `! ...`, `# GHZ S RI R 50` (MA accepted too),
S1P and S2P, real/imag pairs. Writer output re-read by the parser is checked equal in tests
— a file format nobody can re-read is a field-failure at the fab/measure bench.
"""
from __future__ import annotations

import math


def write_s1p(frequency_hz, s11, *, reference_impedance: float = 50.0,
              unit: str = "GHZ") -> str:
    freqs = list(frequency_hz)
    vals = list(s11)
    if len(freqs) != len(vals) or not freqs:
        raise ValueError("frequency and S lists must match and be non-empty")
    scale = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[unit.upper()]
    lines = [f"! Kubara v0.14 S1P  R={reference_impedance}",
             f"#{unit.upper()} S RI R {reference_impedance:g}"]
    for f, s in zip(freqs, vals):
        lines.append(f"{f / scale:.9g} {s.real:.9g} {s.imag:.9g}")
    return "\n".join(lines) + "\n"


def write_s2p(frequency_hz, s_params, *, reference_impedance: float = 50.0,
              unit: str = "GHZ") -> str:
    """s_params: (S11, S21, S12, S22) each a list aligned with frequency_hz."""
    s11, s21, s12, s22 = [list(v) for v in s_params]
    n = len(frequency_hz)
    if not (len(s11) == len(s21) == len(s12) == len(s22) == n) or n == 0:
        raise ValueError("all S lists and frequencies must be the same non-empty length")
    scale = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[unit.upper()]
    lines = [f"! Kubara v0.14 S2P  R={reference_impedance}",
             f"#{unit.upper()} S RI R {reference_impedance:g}"]
    for i, f in enumerate(frequency_hz):
        cells = []
        for s in (s11[i], s21[i], s12[i], s22[i]):
            cells.append(f"{s.real:.9g} {s.imag:.9g}")
        lines.append(f"{f / scale:.9g} " + " ".join(cells))
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict:
    """Parse back an S1P/S2P file we (or a VNA) wrote: frequencies in Hz, complex pairs."""
    unit_scale = 1.0
    unit = "HZ"
    ref = 50.0
    fmt = "RI"
    rows = []
    ports = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("!"):
            continue
        if line.startswith("#"):
            parts = line[1:].upper().replace(",", " ").split()
            unit = parts[0]
            idx = 2 if parts[1] in ("S", "Z", "Y", "G", "H") else 1
            fmt = parts[idx] if len(parts) > idx else "RI"
            if "R" in parts:
                ref = float(parts[parts.index("R") + 1])
            continue
        nums = [float(t) for t in line.replace(",", " ").split()]
        cells = (len(nums) - 1) // 2
        if ports is None:
            guess = int(round(math.sqrt(cells)))
            if guess * guess != cells or guess < 1:
                raise ValueError(f"row with {cells} complex values does not form n^2 for any "
                                 f"S nP file: {line!r}")
            ports = guess
        if len(nums) - 1 != 2 * ports ** 2:
            raise ValueError(f"row with {len(nums) - 1} values does not fit a {ports}-port file: "
                             f"{line!r}")
        ncells = ports * ports
        if fmt == "MA":
            cvals = [complex(nums[1 + 2 * k]) * complex(math.cos(nums[2 + 2 * k]),
                                                        math.sin(nums[2 + 2 * k]))
                     for k in range(ncells)]
        elif fmt == "DB":
            cvals = [complex(10 ** (nums[1 + 2 * k] / 20.0), 0.0) *
                     complex(math.cos(math.radians(nums[2 + 2 * k])),
                             math.sin(math.radians(nums[2 + 2 * k]))) for k in range(ncells)]
        else:
            cvals = [complex(nums[1 + 2 * k], nums[2 + 2 * k]) for k in range(ncells)]
        cells = cvals
        rows.append((nums[0], cells))
    scale = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}.get(unit, 1.0)
    return {"ports": ports if ports else 1, "reference_ohm": ref, "unit": unit,
            "sweep": [(f * scale, cells) for (f, cells) in rows],
            "format": fmt}
