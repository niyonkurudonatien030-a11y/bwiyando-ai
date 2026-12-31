"""kubara.pcb.footprints — a small, honest footprint library (mil dimensions).

A footprint is pads + courtyard + drill tools.  Shapes: "rect" (w x h, drill optional) or
"round" (w = copper diameter, drill hole).  Dimensions follow published conventions:
IPC-SM-782-style rect chips for 0402/0603/0805/1206, 2.54 mm (100 mil) THT pitch with
1.6 mm drill ≈ 63 mil copper, SOIC 1.27 mm (50 mil) pitch with 22-mil gull-wing leads.
The table below IS the library — tests assert its pad counts, pitches and drills, and
every export re-uses these exact numbers.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Pad:
    x: int
    y: int
    shape: str            # "rect" or "round"
    w: int                # rect width OR round copper diameter (mil)
    h: int                # rect height (0 for round)
    drill: int = 0        # drill diameter; 0 = SMD


@dataclass(frozen=True)
class Footprint:
    name: str
    pads: tuple
    courtyard: tuple      # (w, h) centred on origin


def _row(count: int, pitch: int, w: int, h: int, drill: int = 0) -> tuple:
    start = -(count - 1) * pitch // 2
    return tuple(Pad(start + i * pitch, 0, "rect", w, h, drill) for i in range(count))


SOIC8 = Footprint("SOIC8", (
    Pad(-75, -117, "rect", 22, 60), Pad(-25, -117, "rect", 22, 60),
    Pad(25, -117, "rect", 22, 60), Pad(75, -117, "rect", 22, 60),
    Pad(75, 117, "rect", 22, 60), Pad(25, 117, "rect", 22, 60),
    Pad(-25, 117, "rect", 22, 60), Pad(-75, 117, "rect", 22, 60),
), (240, 240))

SOIC14 = Footprint("SOIC14", tuple(
    [Pad(-150 + 50 * i, -117, "rect", 22, 60) for i in range(7)]
    + [Pad(150 - 50 * i, 117, "rect", 22, 60) for i in range(7)]
), (240, 380))

LIBRARY: dict[str, Footprint] = {}
for fp in (
    Footprint("R0402", _row(2, 48, 24, 30), (60, 40)),
    Footprint("R0603", _row(2, 62, 35, 40), (80, 55)),
    Footprint("R0805", _row(2, 78, 47, 52), (100, 70)),
    Footprint("R1206", _row(2, 126, 71, 66), (130, 85)),
    Footprint("C0402", _row(2, 48, 24, 30), (60, 40)),
    Footprint("C0603", _row(2, 62, 35, 40), (80, 55)),
    Footprint("C0805", _row(2, 78, 47, 52), (100, 70)),
    Footprint("SOD123", _row(2, 102, 43, 50), (110, 65)),
    Footprint("SOT23", ((Pad(-71, -60, "rect", 40, 45), Pad(71, -60, "rect", 40, 45),
                         Pad(0, 60, "rect", 40, 45))), (140, 130)),
    Footprint("THT-100", ((Pad(-50, 0, "round", 63, 0, 40), Pad(50, 0, "round", 63, 0, 40))),
                (130, 80)),
    Footprint("THT-300", ((Pad(-150, 0, "round", 70, 0, 40), Pad(150, 0, "round", 70, 0, 40))),
                (360, 90)),
    Footprint("ELECTROLYTIC_100", ((Pad(-50, 0, "round", 66, 0, 32),
                                    Pad(50, 0, "round", 66, 0, 32))), (140, 90)),
    Footprint("TO92", ((Pad(-100, 0, "round", 62, 0, 35), Pad(0, 0, "round", 62, 0, 35),
                        Pad(100, 0, "round", 62, 0, 35))), (260, 100)),
    Footprint("HDR2", ((Pad(-50, 0, "round", 70, 0, 40), Pad(50, 0, "round", 70, 0, 40))),
                (140, 80)),
    SOIC8, SOIC14,
):
    LIBRARY[fp.name] = fp

KIND_DEFAULT = {          # reference-letter -> footprint
    "R": "R0805", "C": "C0805", "L": "R1206", "D": "SOD123", "Q": "SOT23",
    "U": "SOIC8", "J": "HDR2", "V": "HDR2", "X": "SOIC8", "T": "TO92", "M": "SOT23",
}


def default_for(ref: str) -> str:
    return KIND_DEFAULT.get((ref or "?")[0].upper(), "THT-100")


def resolve(name: str) -> Footprint:
    if name not in LIBRARY:
        raise KeyError(f"no footprint '{name}'; library: {', '.join(sorted(LIBRARY))}")
    return LIBRARY[name]
