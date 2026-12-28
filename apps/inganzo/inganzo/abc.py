"""abc.py - ABC notation, the plain-text music format used by many folk and choir
collections. Example:  X:1  T:Song  M:4/4  L:1/8  K:G  |G2 AB c2 B2|
"""
import re
from .score import Score, Part, Measure, Event, Pitch, key_alters, fill_rests, DIVISIONS

KEYS = {"Cb": -7, "Gb": -6, "Db": -5, "Ab": -4, "Eb": -3, "Bb": -2, "F": -1, "C": 0,
        "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7}
MINOR_SHIFT = 3                      # A minor has the same signature as C major


def to_abc(score: Score, part_index=0) -> str:
    part = score.parts[part_index]
    key = {v: k for k, v in KEYS.items()}[score.key]
    lines = ["X:1", f"T:{score.title}"]
    if score.composer:
        lines.append(f"C:{score.composer}")
    lines += [f"M:{score.beats}/{score.beat_type}", "L:1/16", f"Q:1/4={score.tempo}", f"K:{key}"]
    ka = key_alters(score.key)
    body, lyr = [], []
    for m in part.measures:
        toks = []
        for ev in m.events:
            n16 = ev.ticks() * 4 // DIVISIONS
            length = "" if n16 == 1 else str(n16)
            if ev.kind == "rest":
                toks.append("z" + length)
                continue
            heads = []
            for p in ev.pitches:
                acc = ""
                if p.alter != ka.get(p.step, 0):
                    acc = {-2: "__", -1: "_", 0: "=", 1: "^", 2: "^^"}[p.alter]
                letter = "CDEFGAB"[p.step]
                if p.octave >= 5:
                    s = letter.lower() + "'" * (p.octave - 5)
                else:
                    s = letter + "," * (4 - p.octave)
                heads.append(acc + s)
            tok = ("[" + "".join(heads) + "]" if len(heads) > 1 else heads[0]) + length
            if ev.tie:
                tok += "-"
            toks.append(tok)
            if ev.lyric:
                lyr.append(ev.lyric if ev.lyric.endswith("-") else ev.lyric)
        body.append(" ".join(toks) + " |")
    lines.append(" ".join(body).rstrip("|") + "|]")
    if lyr:
        lines.append("w:" + " ".join(lyr))
    return "\n".join(lines) + "\n"


NOTE_RE = re.compile(r"(\^\^|\^|__|_|=)?([A-Ga-gz])([,']*)(\d*)(/*)(\d*)(-?)")


def from_abc(text: str) -> Score:
    sc = Score(parts=[Part("Melody", "treble")])
    unit = 8                                    # L:1/8 default
    body = []
    lyrics = []
    for raw in text.splitlines():
        line = raw.split("%")[0].strip()
        if len(line) > 1 and line[1] == ":" and line[0].isalpha() and not body or line[:2] in ("w:", "W:"):
            k, v = line[0], line[2:].strip()
            if k == "T" and sc.title == "Untitled":
                sc.title = v
            elif k == "C":
                sc.composer = v
            elif k == "M" and "/" in v:
                a, b = v.split("/")
                sc.beats, sc.beat_type = int(a), int(b)
            elif k == "M" and v == "C":
                sc.beats, sc.beat_type = 4, 4
            elif k == "L":
                unit = int(v.split("/")[1])
            elif k == "Q" and "=" in v:
                sc.tempo = int(v.split("=")[1])
            elif k == "K":
                name = v.split()[0] if v else "C"
                minor = name.endswith("m") and not name.endswith("maj")
                base = name[:-1] if minor else name
                sc.key = KEYS.get(base, 0) - (MINOR_SHIFT if minor else 0)
            elif k == "w":
                lyrics += v.split()
            continue
        if line:
            body.append(line)
    ka = key_alters(sc.key)
    unit_ticks = DIVISIONS * 4 // unit
    mt = sc.measure_ticks()
    measures, cur = [], Measure()
    li = 0
    music = " ".join(body)
    music = re.sub(r"\[(?=\d)", "", music)         # first and second endings: [1 [2
    for bar in re.split(r"\|+\]?", music):      # "]" alone closes a chord, it is not a bar line
        bar = bar.strip(" :")
        if not bar:
            continue
        cur = Measure()
        i = 0
        while i < len(bar):
            if bar[i] == "[":                    # chord
                j = bar.index("]", i)
                inner = bar[i + 1:j]
                tail = re.match(r"(\d*)(/*)(\d*)(-?)", bar[j + 1:])
                heads = [m for m in NOTE_RE.finditer(inner)]
                pitches = [_abc_pitch(h, ka) for h in heads]
                ticks = _abc_len(tail.group(1), tail.group(2), tail.group(3), unit_ticks)
                for ev in _events(ticks, "note", pitches, tail.group(4) == "-"):
                    cur.events.append(ev)
                i = j + 1 + len(tail.group(0))
                continue
            m = NOTE_RE.match(bar, i)
            if not m or not m.group(0):
                i += 1
                continue
            ticks = _abc_len(m.group(4), m.group(5), m.group(6), unit_ticks)
            if m.group(2) == "z":
                cur.events += _events(ticks, "rest", [], False)
            else:
                evs = _events(ticks, "note", [_abc_pitch(m, ka)], m.group(7) == "-")
                if li < len(lyrics):
                    evs[0].lyric = lyrics[li]
                    li += 1
                cur.events += evs
            i = m.end()
        if cur.events:
            measures.append(cur)
    sc.parts[0].measures = measures
    return sc


def _abc_pitch(m, ka):
    acc, letter, octs = m.group(1), m.group(2), m.group(3)
    step = "CDEFGAB".index(letter.upper())
    octave = 5 if letter.islower() else 4
    octave += octs.count("'") - octs.count(",")
    alter = ka.get(step, 0) if acc is None else {"^^": 2, "^": 1, "__": -2, "_": -1, "=": 0}[acc]
    return Pitch(step, octave, alter)


def _abc_len(num, slashes, den, unit_ticks):
    n = int(num) if num else 1
    d = 1
    if slashes:
        d = int(den) if den else 2 ** len(slashes)
    return unit_ticks * n // d


def _events(ticks, kind, pitches, tie):
    from .midi import _split_ticks
    pieces = _split_ticks(ticks)
    out = []
    for k, (t, dots) in enumerate(pieces):
        last = k == len(pieces) - 1
        out.append(Event(kind, t, dots, list(pitches), tie=(tie if last else kind == "note")))
    return out
