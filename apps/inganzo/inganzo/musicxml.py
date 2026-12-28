"""musicxml.py - read and write MusicXML 4.0 (partwise) and compressed .mxl.

MusicXML is the exchange format that MuseScore, Finale, Sibelius, Dorico and
Audiveris all understand, so it is how Inganzo talks to the rest of the music world.
"""
import io
import zipfile
import xml.etree.ElementTree as ET
from .score import Score, Part, Measure, Event, Pitch, DIVISIONS, STEPS, fill_rests

TYPE_NAME = {1: "whole", 2: "half", 4: "quarter", 8: "eighth", 16: "16th", 32: "32nd"}
NAME_TYPE = {v: k for k, v in TYPE_NAME.items()}


def _sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, {k: str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def to_musicxml(score: Score) -> bytes:
    root = ET.Element("score-partwise", version="4.0")
    work = _sub(root, "work")
    _sub(work, "work-title", score.title)
    ident = _sub(root, "identification")
    if score.composer:
        _sub(ident, "creator", score.composer, type="composer")
    if score.lyricist:
        _sub(ident, "creator", score.lyricist, type="lyricist")
    enc = _sub(ident, "encoding")
    _sub(enc, "software", "Inganzo Studio 1.0")
    plist = _sub(root, "part-list")
    for i, p in enumerate(score.parts, 1):
        sp = _sub(plist, "score-part", id=f"P{i}")
        _sub(sp, "part-name", p.name)
    for i, p in enumerate(score.parts, 1):
        pel = _sub(root, "part", id=f"P{i}")
        in_word = False                  # was the last syllable followed by a hyphen?
        for mi, m in enumerate(p.measures, 1):
            mel = _sub(pel, "measure", number=mi)
            if mi == 1:
                attr = _sub(mel, "attributes")
                _sub(attr, "divisions", DIVISIONS)
                k = _sub(attr, "key")
                _sub(k, "fifths", score.key)
                t = _sub(attr, "time")
                _sub(t, "beats", score.beats)
                _sub(t, "beat-type", score.beat_type)
                c = _sub(attr, "clef")
                _sub(c, "sign", "G" if p.clef == "treble" else "F")
                _sub(c, "line", 2 if p.clef == "treble" else 4)
                if i == 1:
                    d = _sub(mel, "direction", placement="above")
                    dt = _sub(d, "direction-type")
                    mt = _sub(dt, "metronome")
                    _sub(mt, "beat-unit", "quarter")
                    _sub(mt, "per-minute", score.tempo)
                    _sub(d, "sound", tempo=score.tempo)
            for ev in m.events:
                pitches = ev.pitches if ev.kind == "note" else [None]
                for j, pit in enumerate(pitches):
                    n = _sub(mel, "note")
                    if j > 0:
                        _sub(n, "chord")
                    if pit is None:
                        _sub(n, "rest")
                    else:
                        pe = _sub(n, "pitch")
                        _sub(pe, "step", STEPS[pit.step])
                        if pit.alter:
                            _sub(pe, "alter", pit.alter)
                        _sub(pe, "octave", pit.octave)
                    _sub(n, "duration", ev.ticks())
                    if ev.tie and pit is not None:
                        _sub(n, "tie", type="start")
                    _sub(n, "type", TYPE_NAME[ev.type])
                    for _ in range(ev.dots):
                        _sub(n, "dot")
                    if ev.tie and pit is not None:
                        no = _sub(n, "notations")
                        _sub(no, "tied", type="start")
                    if ev.lyric and j == 0:
                        ly = _sub(n, "lyric", number=1)
                        txt = ev.lyric
                        hyphen = txt.endswith("-")
                        if hyphen:
                            txt = txt[:-1]
                        # begin In- / middle ga- / end nzo / single yanjye
                        syl = ("middle" if hyphen else "end") if in_word else ("begin" if hyphen else "single")
                        in_word = hyphen
                        _sub(ly, "syllabic", syl)
                        _sub(ly, "text", txt)
        # final barline
        if p.measures:
            bl = _sub(mel, "barline", location="right")
            _sub(bl, "bar-style", "light-heavy")
    ET.indent(root)
    body = ET.tostring(root, encoding="unicode")
    head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
            '"http://www.musicxml.org/dtds/partwise.dtd">\n')
    return (head + body + "\n").encode("utf-8")


def to_mxl(score: Score) -> bytes:
    """Compressed MusicXML: a zip with META-INF/container.xml pointing at score.musicxml."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/vnd.recordare.musicxml", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0" encoding="UTF-8"?>\n<container><rootfiles>'
                   '<rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/>'
                   '</rootfiles></container>\n', compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("score.musicxml", to_musicxml(score), compress_type=zipfile.ZIP_DEFLATED)
    return buf.getvalue()


# ---------------------------------------------------------------- reading
def _text(el, path, default=None):
    f = el.find(path)
    return f.text.strip() if f is not None and f.text else default


def from_musicxml(data: bytes) -> Score:
    if data[:2] == b"PK":                               # compressed .mxl
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            name = None
            if "META-INF/container.xml" in z.namelist():
                c = ET.fromstring(z.read("META-INF/container.xml"))
                rf = c.find(".//rootfile")
                name = rf.get("full-path") if rf is not None else None
            if not name:
                name = next(n for n in z.namelist() if n.endswith((".xml", ".musicxml")) and not n.startswith("META"))
            data = z.read(name)
    root = ET.fromstring(data)
    if root.tag == "score-timewise":
        raise ValueError("timewise MusicXML is not supported; export partwise")
    sc = Score(parts=[])
    sc.title = _text(root, "work/work-title") or _text(root, "movement-title") or "Untitled"
    for cr in root.findall("identification/creator"):
        if cr.get("type") == "composer":
            sc.composer = (cr.text or "").strip()
        elif cr.get("type") in ("lyricist", "poet"):
            sc.lyricist = (cr.text or "").strip()
    names = {sp.get("id"): _text(sp, "part-name", "Part") for sp in root.findall("part-list/score-part")}
    first = True
    for pel in root.findall("part"):
        part = Part(names.get(pel.get("id"), "Part"), "treble")
        divisions = DIVISIONS
        for mel in pel.findall("measure"):
            m = Measure()
            for child in mel:
                if child.tag == "attributes":
                    divisions = int(_text(child, "divisions", divisions))
                    if first and child.find("key/fifths") is not None:
                        sc.key = int(_text(child, "key/fifths"))
                    if first and child.find("time/beats") is not None:
                        sc.beats = int(_text(child, "time/beats").split("+")[0])
                        sc.beat_type = int(_text(child, "time/beat-type"))
                    sign = _text(child, "clef/sign")
                    if sign:
                        part.clef = "bass" if sign == "F" else "treble"
                elif child.tag == "direction":
                    snd = child.find("sound")
                    if snd is not None and snd.get("tempo") and first:
                        sc.tempo = int(float(snd.get("tempo")))
                elif child.tag == "note":
                    if child.find("grace") is not None:
                        continue
                    voice = _text(child, "voice", "1")
                    if voice != "1":
                        continue                     # Inganzo keeps one voice per part
                    if child.find("chord") is not None and m.events:
                        p = child.find("pitch")
                        if p is not None:
                            m.events[-1].pitches.append(_pitch(p))
                        continue
                    tname = _text(child, "type")
                    dur = int(_text(child, "duration", "0") or 0)
                    ev = Event()
                    if tname in NAME_TYPE:
                        ev.type = NAME_TYPE[tname]
                    else:                            # guess the type from the duration
                        q = dur / divisions if divisions else 1
                        ev.type = min(NAME_TYPE.values(), key=lambda t: abs(4 / t - q))
                    ev.dots = len(child.findall("dot"))
                    if child.find("rest") is not None:
                        ev.kind = "rest"
                        if child.find("rest").get("measure") == "yes" or tname is None:
                            m.events.extend(fill_rests(int(dur * DIVISIONS / divisions)) or [Event("rest", 1)])
                            continue
                    else:
                        ev.pitches = [_pitch(child.find("pitch"))] if child.find("pitch") is not None else []
                        if not ev.pitches:
                            ev.kind = "rest"
                    for t in child.findall("tie"):
                        if t.get("type") == "start":
                            ev.tie = True
                    ly = child.find("lyric")
                    if ly is not None:
                        txt = _text(ly, "text", "")
                        syl = _text(ly, "syllabic", "single")
                        ev.lyric = txt + ("-" if syl in ("begin", "middle") else "")
                    m.events.append(ev)
            part.measures.append(m)
        sc.parts.append(part)
        first = False
    return sc


def _pitch(p) -> Pitch:
    return Pitch(STEPS.index(_text(p, "step")), int(_text(p, "octave")), int(float(_text(p, "alter", "0"))))
