"""midi.py - Standard MIDI File (SMF) writer and reader, no libraries needed.

A MIDI file is a header chunk 'MThd' and track chunks 'MTrk'. Each event is a
variable-length delta time (7 bits per byte, top bit = more bytes follow) and a message.
"""
import struct
from .score import Score, Part, Measure, Event, Pitch, DIVISIONS, fill_rests


def vlq(n: int) -> bytes:
    """Variable-length quantity: 7 bits per byte, high bit set on all but the last."""
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def read_vlq(data: bytes, i: int):
    n = 0
    while True:
        b = data[i]
        i += 1
        n = (n << 7) | (b & 0x7F)
        if not b & 0x80:
            return n, i


def score_events(score: Score):
    """(tick, channel, note, velocity) list; velocity 0 = note off. Ties merge notes."""
    out = []
    for ch, part in enumerate(score.parts):
        t = 0
        hold = {}                                   # midi -> start tick, for ties
        for m in part.measures:
            for ev in m.events:
                d = ev.ticks()
                if ev.kind == "note":
                    for p in ev.pitches:
                        k = p.midi()
                        if k not in hold:
                            out.append((t, ch, k, 80))
                            hold[k] = t
                        if not ev.tie:
                            out.append((t + d, ch, k, 0))
                            hold.pop(k, None)
                t += d
    out.sort(key=lambda e: (e[0], e[3] != 0))     # note-offs before note-ons at the same tick
    return out


def to_midi(score: Score) -> bytes:
    tracks = []
    # track 0: tempo and time signature
    us = int(60_000_000 / max(1, score.tempo))
    t0 = vlq(0) + b"\xFF\x51\x03" + us.to_bytes(3, "big")
    dd = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4}.get(score.beat_type, 2)
    t0 += vlq(0) + bytes([0xFF, 0x58, 0x04, score.beats, dd, 24, 8])
    t0 += vlq(0) + bytes([0xFF, 0x59, 0x02, score.key & 0xFF, 0])
    name = score.title.encode("utf-8")[:120]
    t0 += vlq(0) + b"\xFF\x03" + vlq(len(name)) + name
    t0 += vlq(0) + b"\xFF\x2F\x00"
    tracks.append(t0)
    evs = score_events(score)
    for ch, part in enumerate(score.parts):
        trk, last = b"", 0
        pname = part.name.encode("utf-8")[:120]
        trk += vlq(0) + b"\xFF\x03" + vlq(len(pname)) + pname
        trk += vlq(0) + bytes([0xC0 | ch, 0])           # program 0: acoustic grand
        for (t, c, k, v) in evs:
            if c != ch:
                continue
            trk += vlq(t - last) + bytes([(0x90 if v else 0x80) | ch, k, v if v else 64])
            last = t
        trk += vlq(0) + b"\xFF\x2F\x00"
        tracks.append(trk)
    out = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), DIVISIONS)
    for t in tracks:
        out += b"MTrk" + struct.pack(">I", len(t)) + t
    return out


def from_midi(data: bytes, title="Imported MIDI") -> Score:
    """Read note-ons and note-offs, quantise to sixteenths, build one part per track with notes."""
    if data[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    _, fmt, ntrk, div = struct.unpack(">IHHH", data[4:14])
    if div & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    i = 14
    sc = Score(title=title, parts=[])
    tracks = []
    for _ in range(ntrk):
        assert data[i:i + 4] == b"MTrk"
        ln = struct.unpack(">I", data[i + 4:i + 8])[0]
        tr = data[i + 8:i + 8 + ln]
        i += 8 + ln
        t, j, status, notes, on = 0, 0, 0, [], {}
        name = None
        while j < len(tr):
            d, j = read_vlq(tr, j)
            t += d
            b = tr[j]
            if b & 0x80:
                status = b
                j += 1
            if status == 0xFF:
                typ = tr[j]
                ln2, j = read_vlq(tr, j + 1)
                payload = tr[j:j + ln2]
                j += ln2
                if typ == 0x51:
                    sc.tempo = round(60_000_000 / int.from_bytes(payload, "big"))
                elif typ == 0x58:
                    sc.beats, sc.beat_type = payload[0], 2 ** payload[1]
                elif typ == 0x59:
                    sc.key = int.from_bytes(payload[:1], "big", signed=True)
                elif typ == 0x03:
                    name = payload.decode("utf-8", "replace")
                continue
            if status in (0xF0, 0xF7):
                ln2, j = read_vlq(tr, j)
                j += ln2
                continue
            hi = status & 0xF0
            if hi in (0xC0, 0xD0):
                j += 1
                continue
            a, v = tr[j], tr[j + 1]
            j += 2
            if hi == 0x90 and v > 0:
                on[a] = t
            elif hi in (0x80, 0x90) and a in on:
                notes.append((on.pop(a), t, a))
        if notes:
            tracks.append((name or f"Track {len(tracks) + 1}", notes))
    q = div // 4                                       # sixteenth-note grid
    mt = sc.measure_ticks()
    for name, notes in tracks:
        notes.sort()
        part = Part(name, "bass" if sum(n[2] for n in notes) / len(notes) < 60 else "treble")
        # group simultaneous starts into chords, keep a monophonic line
        groups = {}
        for s, e, k in notes:
            s_q = round(s / q) * q
            groups.setdefault(s_q, []).append((max(q, round((e - s) / q) * q), k))
        starts = sorted(groups)
        line = []
        for idx, s in enumerate(starts):
            nxt = starts[idx + 1] if idx + 1 < len(starts) else s + max(d for d, _ in groups[s])
            dur = min(max(d for d, _ in groups[s]), nxt - s)
            line.append((s * DIVISIONS // div, dur * DIVISIONS // div, sorted({k for _, k in groups[s]})))
        part.measures = _line_to_measures(line, mt)
        sc.parts.append(part)
    return sc


def _split_ticks(ticks):
    """Largest standard (possibly dotted) durations that add up to ticks."""
    out = []
    for t in (1, 2, 4, 8, 16, 32):
        base = DIVISIONS * 4 // t
        for dots, mul in ((1, 1.5), (0, 1)):
            size = int(base * mul)
            if t == 32 and dots:
                continue
            while ticks >= size:
                out.append((t, dots))
                ticks -= size
    return out


def _line_to_measures(line, mt):
    measures, cur, pos = [], Measure(), 0
    def put(kind, ticks, keys):
        nonlocal cur, pos
        while ticks > 0:
            room = mt - pos
            take = min(ticks, room)
            pieces = _split_ticks(take)
            for n, (t, dots) in enumerate(pieces):
                last = n == len(pieces) - 1
                tie = kind == "note" and not (last and take == ticks)
                cur.events.append(Event(kind, t, dots, [Pitch.from_midi(k) for k in keys] if kind == "note" else [], tie=tie))
            pos += take
            ticks -= take
            if pos >= mt:
                measures.append(cur)
                cur, pos = Measure(), 0
    t = 0
    for s, d, keys in line:
        if s > t:
            put("rest", s - t, [])
            t = s
        put("note", d, keys)
        t += d
    if cur.events:
        put("rest", mt - pos, [])
    return measures
