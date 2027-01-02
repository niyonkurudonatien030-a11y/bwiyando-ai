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
    number: str = ""      # datasheet pad number (stage 3: pins bind by NUMBER, not index)


@dataclass(frozen=True)
class Footprint:
    name: str
    pads: tuple
    courtyard: tuple      # (w, h) centred on origin

    def pad_index(self, number: str) -> int:
        """Index of the pad carrying ``number``; -1 when the footprint has no such pad.

        Unnumbered legacy pads answer positionally (pad *i* is number ``i+1``), because the
        published pad-list order IS the numbering for the small footprints above.
        """
        for i, pad in enumerate(self.pads):
            if (pad.number or str(i + 1)) == str(number):
                return i
        return -1


def _row(count: int, pitch: int, w: int, h: int, drill: int = 0) -> tuple:
    start = -(count - 1) * pitch // 2
    return tuple(Pad(start + i * pitch, 0, "rect", w, h, drill, str(i + 1))
                 for i in range(count))


#: 100 mil DIP rows (2.54 mm pitch, 300 mil row span), pad numbers following the package
#: convention the symbol tables use: left column top->bottom 1..n, right column
#: bottom->top n+1..2n (pin 1 at the top-left, the notch end).  Coordinates are mils.
def _dip(count: int, pitch: int = 100) -> tuple:
    side = count // 2
    ys = [((2 * i - (side - 1)) * pitch) // 2 for i in range(side)]   # top -> bottom
    left = [Pad(-150, ys[i], "round", 62, 0, 35, str(i + 1)) for i in range(side)]
    right = [Pad(150, ys[side - 1 - i], "round", 62, 0, 35, str(side + i + 1))
             for i in range(side)]
    return tuple(left + right)


SOIC8 = Footprint("SOIC8", tuple(
    (
        Pad(-75, -117, "rect", 22, 60, 0, "1"), Pad(-25, -117, "rect", 22, 60, 0, "2"),
        Pad(25, -117, "rect", 22, 60, 0, "3"), Pad(75, -117, "rect", 22, 60, 0, "4"),
        Pad(75, 117, "rect", 22, 60, 0, "5"), Pad(25, 117, "rect", 22, 60, 0, "6"),
        Pad(-25, 117, "rect", 22, 60, 0, "7"), Pad(-75, 117, "rect", 22, 60, 0, "8"),
    )),
    (240, 240))

SOIC14 = Footprint("SOIC14", tuple(
    [Pad(-150 + 50 * i, -117, "rect", 22, 60, 0, str(i + 1)) for i in range(7)]
    + [Pad(150 - 50 * i, 117, "rect", 22, 60, 0, str(8 + i)) for i in range(7)]
), (240, 380))

DIP08 = Footprint("DIP08", _dip(8), (360, 460))
DIP14 = Footprint("DIP14", _dip(14), (360, 860))
DIP16 = Footprint("DIP16", _dip(16), (360, 960))
SIP4 = Footprint("SIP4", _row(4, 100, 62, 62, 35), (480, 100))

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
    Footprint("SOT23", ((Pad(-71, -60, "rect", 40, 45, 0, "1"),
                         Pad(71, -60, "rect", 40, 45, 0, "2"),
                         Pad(0, 60, "rect", 40, 45, 0, "3"))), (140, 130)),
    Footprint("THT-100", ((Pad(-50, 0, "round", 63, 0, 40, "1"),
                           Pad(50, 0, "round", 63, 0, 40, "2"))),
                (130, 80)),
    Footprint("THT-300", ((Pad(-150, 0, "round", 70, 0, 40, "1"),
                           Pad(150, 0, "round", 70, 0, 40, "2"))),
                (360, 90)),
    Footprint("ELECTROLYTIC_100", ((Pad(-50, 0, "round", 66, 0, 32, "1"),
                                    Pad(50, 0, "round", 66, 0, 32, "2"))), (140, 90)),
    Footprint("TO92", ((Pad(-100, 0, "round", 62, 0, 35, "1"),
                        Pad(0, 0, "round", 62, 0, 35, "2"),
                        Pad(100, 0, "round", 62, 0, 35, "3"))), (260, 100)),
    Footprint("HDR2", ((Pad(-50, 0, "round", 70, 0, 40, "1"),
                        Pad(50, 0, "round", 70, 0, 40, "2"))),
                (140, 80)),
    SOIC8, SOIC14, DIP08, DIP14, DIP16, SIP4,
):
    LIBRARY[fp.name] = fp

KIND_DEFAULT = {          # reference-letter -> footprint
    "R": "R0805", "C": "C0805", "L": "R1206", "D": "SOD123", "Q": "SOT23",
    "U": "SOIC8", "N": "HDR2", "J": "HDR2", "V": "HDR2", "X": "SOIC8", "T": "TO92",
}

#: symbol id -> the footprint a THT-first board wants for it lives in ``kubara.core.symbols``
#: (stage 3: the pin model makes the datasheet NUMBER the binding, so the package choice is a
#: lookup with the pins, not a guess).  PCB keeps its own kind defaults in ``KIND_DEFAULT``.


#: 3-lead preference for semiconductor reference letters: a TO-92 is the package those parts
#: are actually bought in, and SOT23 is its SMD twin.  Order matters (first match wins): a
#: device line written with 3 nodes needs a 3-pad footprint, and v0.15 handed M->THT-100 (2 pads),
#: which made every MOS part unlayable.
_LEAD_PREFERENCE = {
    "D": ["SOD123", "THT-300", "THT-100"],
    "Q": ["TO92", "SOT23"],
    "M": ["TO92", "SOT23"],
    "L": ["THT-300", "R1206", "THT-100"],
}


def default_for(ref: str, leads: int | None = None) -> str:
    """The package a reference designator is assumed to arrive in.

    ``leads`` (when the caller knows it from the netlist line) is honoured first: a footprint
    whose pad count disagrees with the part's terminal count is not a default, it is a refusal
    at build time, and refusing late is worse than choosing well here.
    """
    head = (ref or "?")[0].upper()
    if leads:
        for name in _LEAD_PREFERENCE.get(head, []):
            if len(LIBRARY[name].pads) == leads:
                return name
    return KIND_DEFAULT.get(head, "THT-100")


def resolve(name: str) -> Footprint:
    if name not in LIBRARY:
        raise KeyError(f"no footprint '{name}'; library: {', '.join(sorted(LIBRARY))}")
    return LIBRARY[name]
