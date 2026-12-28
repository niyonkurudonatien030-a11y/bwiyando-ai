"""score.py - the music model shared by every part of Inganzo Studio.

A Score has Parts; a Part has Measures; a Measure has Events (notes, chords, rests).
Durations use note *types* (1 whole, 2 half, 4 quarter, 8 eighth, 16, 32) plus dots,
and convert to ticks with DIVISIONS ticks per quarter note (the MusicXML idea).
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from fractions import Fraction
import json

DIVISIONS = 480                       # ticks per quarter note
STEPS = "CDEFGAB"
STEP_SEMI = [0, 2, 4, 5, 7, 9, 11]    # semitones of C D E F G A B above C
SOLFEGE = ["Do", "Re", "Mi", "Fa", "Sol", "La", "Si"]


@dataclass
class Pitch:
    step: int          # 0..6 for C..B
    octave: int        # scientific: middle C = C4
    alter: int = 0     # -2..+2 (flats / sharps)

    def midi(self) -> int:
        return 12 * (self.octave + 1) + STEP_SEMI[self.step] + self.alter

    def diatonic(self) -> int:
        """Index on the white-key ladder: C4 = 28."""
        return self.octave * 7 + self.step

    def name(self, solfege=False) -> str:
        acc = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "##"}[self.alter]
        base = SOLFEGE[self.step] if solfege else STEPS[self.step]
        return f"{base}{acc}{self.octave}"

    @staticmethod
    def from_midi(m: int, prefer_sharp=True) -> "Pitch":
        octave, pc = m // 12 - 1, m % 12
        table_sharp = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (3, 0), (3, 1), (4, 0), (4, 1), (5, 0), (5, 1), (6, 0)]
        table_flat = [(0, 0), (1, -1), (1, 0), (2, -1), (2, 0), (3, 0), (4, -1), (4, 0), (5, -1), (5, 0), (6, -1), (6, 0)]
        step, alter = (table_sharp if prefer_sharp else table_flat)[pc]
        return Pitch(step, octave, alter)

    @staticmethod
    def parse(text: str) -> "Pitch":
        """'C4', 'F#5', 'Bb3'"""
        step = STEPS.index(text[0].upper())
        rest = text[1:]
        alter = 0
        while rest and rest[0] in "#b":
            alter += 1 if rest[0] == "#" else -1
            rest = rest[1:]
        return Pitch(step, int(rest), alter)


@dataclass
class Event:
    kind: str = "note"                 # "note" or "rest"
    type: int = 4                      # 1, 2, 4, 8, 16, 32
    dots: int = 0
    pitches: list = field(default_factory=list)   # list[Pitch]; >1 = chord
    tie: bool = False                  # tie to the next event
    lyric: str = ""

    def ticks(self) -> int:
        base = DIVISIONS * 4 // self.type
        total, add = base, base
        for _ in range(self.dots):
            add //= 2
            total += add
        return total

    def quarters(self) -> Fraction:
        return Fraction(self.ticks(), DIVISIONS)


@dataclass
class Measure:
    events: list = field(default_factory=list)    # list[Event]

    def ticks(self) -> int:
        return sum(e.ticks() for e in self.events)


@dataclass
class Part:
    name: str = "Piano"
    clef: str = "treble"               # "treble" or "bass"
    instrument: str = "grand"          # voice used for playback
    measures: list = field(default_factory=list)  # list[Measure]


@dataclass
class Score:
    title: str = "Untitled"
    composer: str = ""
    lyricist: str = ""
    tempo: int = 96                    # quarter notes per minute
    key: int = 0                       # fifths: -7..+7 (0 = C major)
    beats: int = 4                     # time signature numerator
    beat_type: int = 4                 # time signature denominator
    parts: list = field(default_factory=list)     # list[Part]

    # ---------- helpers ----------
    def measure_ticks(self) -> int:
        return self.beats * DIVISIONS * 4 // self.beat_type

    def n_measures(self) -> int:
        return max((len(p.measures) for p in self.parts), default=0)

    def ensure_measures(self, n: int):
        for p in self.parts:
            while len(p.measures) < n:
                p.measures.append(Measure())

    # ---------- JSON (used by the web editor and the project file) ----------
    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @staticmethod
    def from_dict(d: dict) -> "Score":
        parts = []
        for pd in d.get("parts", []):
            measures = []
            for md in pd.get("measures", []):
                evs = []
                for ed in md.get("events", []):
                    pitches = [Pitch(**p) for p in ed.get("pitches", [])]
                    evs.append(Event(kind=ed.get("kind", "note"), type=int(ed.get("type", 4)),
                                     dots=int(ed.get("dots", 0)), pitches=pitches,
                                     tie=bool(ed.get("tie", False)), lyric=ed.get("lyric", "")))
                measures.append(Measure(evs))
            parts.append(Part(pd.get("name", "Piano"), pd.get("clef", "treble"),
                              pd.get("instrument", "grand"), measures))
        keys = ("title", "composer", "lyricist", "tempo", "key", "beats", "beat_type")
        return Score(**{k: d[k] for k in keys if k in d}, parts=parts)

    @staticmethod
    def from_json(s: str) -> "Score":
        return Score.from_dict(json.loads(s))


# ---------- key signatures ----------
SHARP_ORDER = [3, 0, 4, 1, 5, 2, 6]   # F C G D A E B
FLAT_ORDER = [6, 2, 5, 1, 4, 0, 3]    # B E A D G C F


def key_alters(fifths: int) -> dict:
    """step -> alter implied by the key signature."""
    alters = {}
    if fifths > 0:
        for s in SHARP_ORDER[:fifths]:
            alters[s] = 1
    elif fifths < 0:
        for s in FLAT_ORDER[:-fifths]:
            alters[s] = -1
    return alters


KEY_NAMES = {-7: "Cb", -6: "Gb", -5: "Db", -4: "Ab", -3: "Eb", -2: "Bb", -1: "F", 0: "C",
             1: "G", 2: "D", 3: "A", 4: "E", 5: "B", 6: "F#", 7: "C#"}


def fill_rests(ticks: int) -> list:
    """Split a gap of `ticks` into the fewest standard rests (whole first)."""
    out = []
    for t in (1, 2, 4, 8, 16, 32):
        size = DIVISIONS * 4 // t
        while ticks >= size:
            out.append(Event(kind="rest", type=t))
            ticks -= size
    return out


def demo_score() -> Score:
    """A short original melody used by the tests and the first screen."""
    sc = Score(title="Inganzo", composer="Niyonkuru Donatien", lyricist="Niyonkuru Donatien",
               tempo=88, key=0, beats=4, beat_type=4)
    mel = Part("Voice", "treble", "grand")
    bass = Part("Piano", "bass", "grand")
    notes = [
        [("C5", 4, "In-"), ("D5", 8, "ga-"), ("E5", 8, "nzo"), ("G5", 2, "yan-")],
        [("E5", 4, "jye"), ("D5", 4, "ndi-"), ("C5", 2, "rimba")],
        [("A4", 4, "mu"), ("C5", 8, "ma-"), ("D5", 8, "no-"), ("E5", 4, "ta"), ("D5", 4, "yan-")],
        [("C5", 1, "jye")],
    ]
    for bar in notes:
        m = Measure()
        for p, t, lyr in bar:
            m.events.append(Event("note", t, 0, [Pitch.parse(p)], lyric=lyr))
        mel.measures.append(m)
    chords = [["C3", "G3"], ["G2", "D3"], ["A2", "E3"], ["C3", "G3"]]
    for ch in chords:
        bass.measures.append(Measure([Event("note", 1, 0, [Pitch.parse(x) for x in ch])]))
    sc.parts = [mel, bass]
    return sc
