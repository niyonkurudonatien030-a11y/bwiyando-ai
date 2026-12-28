"""project.py - the Studio song (channel rack, patterns, playlist, mixer) and its rendering.

A project is a plain dict in exactly the JSON shape of cpp/core/project.cpp, so the
browser, the Python server and the C++ program all read the same files.
"""
import struct

import numpy as np

from .audio import SR, mix_in, read_wav
from . import dsp, instruments, analysis

MIXER_KEYS = dict(vol=0.8, pan=0.0, eq=[0, 0, 0], reverb=0.0, delay=0.0, mute=False, solo=False, comp=False)


def track(name, **kw):
    t = dict(name=name, **MIXER_KEYS)
    t["eq"] = [0, 0, 0]
    t.update(kw)
    return t


def channel(name, type_, **kw):
    c = dict(name=name, type=type_, drum="kick", preset="Lead", sample="", patch=0, root=60, mixer=1, vol=0.8, pan=0.0)
    c.update(kw)
    return c


def fix_shapes(p):
    p.setdefault("mixer", [track("Master")])
    n = len(p["channels"])
    for pt in p["patterns"]:
        steps = pt.setdefault("steps", [])
        notes = pt.setdefault("notes", [])
        while len(steps) < n:
            steps.append([])
        while len(notes) < n:
            notes.append([])
        del steps[n:], notes[n:]
        for row in steps:
            row[:] = (row + [0] * pt["length"])[:pt["length"]]
    for c in p["channels"]:
        c["mixer"] = max(0, min(len(p["mixer"]) - 1, int(c.get("mixer", 1))))
    p.setdefault("master", {"limiter": True, "ceiling": -1})
    return p


def demo_project():
    p = dict(app="Ingoma Studio", format=1, id="", title="Ingoma", owner="Niyonkuru Donatien", parent="", bpm=96, swing=0.12)
    p["mixer"] = [track("Master"), track("Drums", comp=True), track("808"), track("Keys", reverb=0.25),
                  track("Lead", delay=0.2, reverb=0.15), track("Vocals", reverb=0.2)]
    p["channels"] = [channel("Kick", "drum", drum="kick"), channel("Snare", "drum", drum="snare"), channel("Clap", "drum", drum="clap"),
                     channel("Hat", "drum", drum="hat", vol=0.45), channel("Open hat", "drum", drum="openhat", vol=0.4),
                     channel("Shaker", "drum", drum="shaker", vol=0.5),
                     channel("808", "synth", preset="808", mixer=2, vol=0.9), channel("Keys", "p61", patch=2, mixer=3, vol=0.7),
                     channel("Lead", "synth", preset="Pluck", mixer=4, vol=0.55)]
    p["patterns"] = [dict(name="Beat", length=16), dict(name="Full", length=32)]
    fix_shapes(p)
    for pt in p["patterns"]:
        L = pt["length"]
        st = pt["steps"]
        for o in range(0, L, 16):
            for s in (0, 7, 10): st[0][o + s] = 1.0
            for s in (4, 12): st[1][o + s] = 1.0
            st[2][o + 12] = 0.7
            for s in range(0, 16, 2): st[3][o + s] = 0.55 if s % 4 else 0.9
            st[4][o + 14] = 0.6
            for s in range(1, 16, 2): st[5][o + s] = 0.5
    full = p["patterns"][1]
    roots = [45, 41, 48, 43]
    chords = [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]]
    for b in range(4):
        full["notes"][6].append(dict(start=b * 8, len=6, key=roots[b] - 12, vel=1.0))
        for k in chords[b]:
            full["notes"][7].append(dict(start=b * 8, len=7.5, key=k, vel=0.6))
    mel = [76, 74, 72, 74, 76, 79, 76, 74, 72, 69, 72, 74, 72, 71, 67, 69]
    for i, k in enumerate(mel):
        full["notes"][8].append(dict(start=i * 2, len=1.5, key=k, vel=0.9 if i % 4 == 0 else 0.7))
    p["playlist"] = [dict(type="pattern", pattern=0, lane=0, mixer=1, start=0, length=2, hash="", offset=0, gain=1),
                     dict(type="pattern", pattern=1, lane=1, mixer=1, start=2, length=8, hash="", offset=0, gain=1)]
    return p


def length_bars(p):
    return max((c["start"] + c["length"] for c in p["playlist"]), default=0)


def render(p, load=None, tail=2.0):
    """Returns (mix, stems). `load(hash)` must return a (frames, 2) array for audio clips."""
    p = fix_shapes(dict(p))
    sps = 60.0 / p["bpm"] / 4
    spb = 16 * sps
    frames = int((length_bars(p) * spb + tail) * SR)
    hits = [[] for _ in p["channels"]]
    for c in p["playlist"]:
        if c["type"] != "pattern" or not (0 <= c["pattern"] < len(p["patterns"])):
            continue
        pt = p["patterns"][c["pattern"]]
        clip_steps = int(round(c["length"] * 16))
        for s0 in range(0, clip_steps, pt["length"]):
            base = c["start"] * spb + s0 * sps
            for ch, chan in enumerate(p["channels"]):
                for s, v in enumerate(pt["steps"][ch]):
                    if v > 0 and s0 + s < clip_steps:
                        sw = p.get("swing", 0) * sps if s % 2 == 1 else 0
                        hits[ch].append((base + s * sps + sw, chan["root"], sps * 0.9, v))
                for n in pt["notes"][ch]:
                    if s0 + n["start"] < clip_steps:
                        hits[ch].append((base + n["start"] * sps, n["key"], n["len"] * sps, n["vel"]))
    tracks = [np.zeros((frames, 2), np.float32) for _ in p["mixer"]]
    cache = {}
    for ch, c in enumerate(p["channels"]):
        buf = np.zeros((frames, 2), np.float32)
        one = instruments.drum(c["drum"], 1.0, ch + 1) if c["type"] == "drum" else None
        sample = None
        if c["type"] == "sample" and c.get("sample") and load:
            sample = cache.setdefault(c["sample"], load(c["sample"]))
        for (t, key, ln, v) in hits[ch]:
            at = int(t * SR)
            if c["type"] == "drum":
                y = one * v
            elif c["type"] == "synth":
                y = instruments.synth_note(c["preset"], key, ln, v)
            elif c["type"] == "p61":
                y = instruments.p61_note(c["patch"], key, ln, v)
            elif sample is not None:
                y = instruments.sample_note(sample, key - c["root"], max(ln, 0.05) + 1.0, v)
            else:
                continue
            buf = mix_in(buf, y, at)
        gl, gr = dsp.pan_gains(c["pan"])
        buf = buf[:frames]
        tracks[c["mixer"]][:len(buf)] += buf * np.array([gl, gr], np.float32) * c["vol"]
    for c in p["playlist"]:
        if c["type"] != "audio" or not c.get("hash") or not load:
            continue
        a = load(c["hash"])
        i0 = int(c.get("offset", 0) * SR)
        seg = a[max(0, i0): max(0, i0) + int(c["length"] * spb * SR)] * c.get("gain", 1)
        at = int(c["start"] * spb * SR)
        m = max(0, min(len(tracks) - 1, int(c.get("mixer", 1))))
        n = max(0, min(len(seg), frames - at))
        tracks[m][at:at + n] += seg[:n]
    any_solo = any(t.get("solo") for t in p["mixer"][1:])
    out = np.zeros((frames, 2), np.float32)
    rev_bus = np.zeros_like(out)
    dly_bus = np.zeros_like(out)
    stems = []
    for t, x in zip(p["mixer"][1:], tracks[1:]):
        on = not t.get("mute") and (not any_solo or t.get("solo"))
        x = dsp.eq3(x, *t.get("eq", [0, 0, 0]))
        if t.get("comp"):
            x = dsp.compress(x, -16, 3.5, makeup_db=3)
        gl, gr = dsp.pan_gains(t.get("pan", 0))
        x = x * np.array([gl, gr], np.float32) * t.get("vol", 0.8)
        if not on:
            x = np.zeros_like(x)
        stems.append(x)
        out += x
        rev_bus += t.get("reverb", 0) * x
        dly_bus += t.get("delay", 0) * x
    if np.any(rev_bus):
        out += dsp.reverb(rev_bus)
    if np.any(dly_bus):
        out += dsp.delay(dly_bus, sps * 3, 0.4)
    out *= p["mixer"][0].get("vol", 0.8)
    if p["master"].get("limiter", True):
        out = dsp.limit(out, p["master"].get("ceiling", -1))
    return out.astype(np.float32), stems


def master(x, preset="Balanced", target=-14.0):
    report = {"lufsBefore": round(analysis.lufs(x), 2), "peakBefore": round(float(dsp.db(np.abs(x).max())), 2)}
    low, high, ratio, thr = {"Warm": (2, -1.5, 2, -18), "Bright": (-0.5, 2.5, 2, -18), "Loud": (1, 1, 4, -20)}.get(preset, (0, 0, 2, -18))
    y = dsp.filt(x, dsp.biquad("lowshelf", 100, 0.7, low))
    y = dsp.filt(y, dsp.biquad("highshelf", 9000, 0.7, high))
    y = dsp.compress(y, thr, ratio, 25, 200)
    gain = target - analysis.lufs(y)
    for _ in range(3):                                    # the limiter steals loudness: measure again and correct
        out = dsp.limit(y * 10 ** (gain / 20), -1.0)
        now = analysis.lufs(out)
        if abs(now - target) < 0.1:
            break
        gain += target - now
    report.update(lufsAfter=round(now, 2), peakAfter=round(float(dsp.db(np.abs(out).max())), 2), gainDb=round(gain, 2))
    return out, report


def _vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.insert(0, 0x80 | (n & 0x7F))
        n >>= 7
    return bytes(out)


GM = {"kick": 36, "snare": 38, "clap": 39, "hat": 42, "openhat": 46, "tom": 45, "rim": 37, "shaker": 70}


def to_midi(p):
    p = fix_shapes(dict(p))
    ppq, per = 96, 24
    us = int(60000000 / p["bpm"])
    tracks = [_vlq(0) + b"\xff\x51\x03" + us.to_bytes(3, "big") + _vlq(0) + b"\xff\x2f\x00"]
    melodic = 0
    for ch, c in enumerate(p["channels"]):
        drum = c["type"] == "drum"
        mch = 9 if drum else melodic % 9
        if not drum:
            melodic += 1
        ev = []
        for cl in p["playlist"]:
            if cl["type"] != "pattern":
                continue
            pt = p["patterns"][cl["pattern"]]
            clip_steps = int(round(cl["length"] * 16))
            for s0 in range(0, clip_steps, pt["length"]):
                base = int((cl["start"] * 16 + s0) * per)
                for s, v in enumerate(pt["steps"][ch]):
                    if v > 0 and s0 + s < clip_steps:
                        k = GM.get(c["drum"], 36) if drum else c["root"]
                        ev += [(base + s * per, 1, k, int(v * 120)), (base + s * per + per // 2, 0, k, 0)]
                for n in pt["notes"][ch]:
                    if s0 + n["start"] < clip_steps:
                        ev += [(base + int(n["start"] * per), 1, n["key"], int(n["vel"] * 120)),
                               (base + int((n["start"] + n["len"]) * per), 0, n["key"], 0)]
        if not ev:
            continue
        ev.sort(key=lambda e: (e[0], e[1]))
        name = c["name"].encode("utf-8")
        tr = _vlq(0) + b"\xff\x03" + _vlq(len(name)) + name
        last = 0
        for t, on, k, v in ev:
            tr += _vlq(t - last) + bytes([(0x90 if on else 0x80) | mch, k & 0x7F, max(1, min(127, v)) if on else 64])
            last = t
        tracks.append(tr + _vlq(0) + b"\xff\x2f\x00")
    out = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), ppq)
    for t in tracks:
        out += b"MTrk" + struct.pack(">I", len(t)) + t
    return out
