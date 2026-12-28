"""omr.py - Optical Music Recognition: a picture or PDF of printed music -> Score.

This is a *teaching* OMR for clean, printed, single-voice music (one note or one chord
at a time per staff): staff lines, filled and hollow noteheads, stems, beams and
barlines.  It does not read rests, accidentals, key signatures, ties, text or
handwriting.  For full scores, use Audiveris (free, open source) to make MusicXML
and open that file in Inganzo Studio.

Methods (all from image processing):
  1. Otsu threshold                     -> black ink = 1
  2. horizontal projection profile      -> staff line rows, staff spacing `sp`
  3. staff-line removal                 -> keep only pixels that continue vertically
  4. morphological opening with shapes  -> noteheads (ellipse), stems (vertical), beams (horizontal)
  5. connected components               -> objects with position and size
  6. y position / (sp/2)                -> pitch;  head type + stem + beams -> duration
"""
import subprocess
import tempfile
import os
import numpy as np
import cv2
from .score import Score, Part, Measure, Event, Pitch, fill_rests, DIVISIONS


# ------------------------------------------------------------------ input
def pdf_pages(path, dpi=200):
    """Render each PDF page to a grey image. Uses PyMuPDF if installed, else pdftoppm."""
    try:
        import fitz                       # pip install pymupdf
        doc = fitz.open(path)
        out = []
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
            out.append(np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width).copy())
        return out
    except ImportError:
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", path, os.path.join(d, "p")], check=True)
            files = sorted(f for f in os.listdir(d) if f.endswith(".png"))
            return [cv2.imread(os.path.join(d, f), cv2.IMREAD_GRAYSCALE) for f in files]


# ------------------------------------------------------------------ staves
def find_staves(ink):
    """Return list of staves: dict(lines=[y0..y4], sp, thick, x0, x1)."""
    h, w = ink.shape
    # keep only long horizontal strokes, then count them row by row
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (max(10, w // 12), 1))
    horiz = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_OPEN, k)
    rows = horiz.sum(axis=1)
    cand = np.where(rows > 0.12 * w)[0] if rows.max() else []
    # merge consecutive rows into lines
    lines = []
    for y in cand:
        if lines and y - lines[-1][-1] <= 1:
            lines[-1].append(y)
        else:
            lines.append([y])
    centers = [(l[0] + l[-1]) / 2 for l in lines]
    thick = int(np.median([len(l) for l in lines])) if lines else 1
    staves, i = [], 0
    while i + 4 < len(centers):
        group = centers[i:i + 5]
        gaps = np.diff(group)
        if gaps.max() - gaps.min() <= max(2, 0.2 * gaps.mean()):
            row_ink = np.where(horiz[int(round(group[2]))] > 0)[0]
            staves.append({"lines": group, "sp": float(gaps.mean()), "thick": thick,
                           "x0": int(row_ink.min()), "x1": int(row_ink.max())})
            i += 5
        else:
            i += 1
    return staves


def remove_staff_lines(ink, staves):
    """Erase staff-line pixels, except where another symbol crosses the line.
    For every column we measure the vertical run of ink through the line: a bare line
    is only `thick` pixels tall; a notehead, stem or clef makes the run longer."""
    out = ink.copy()
    H = ink.shape[0]
    for st in staves:
        t = st["thick"]
        for y in st["lines"]:
            y0, y1 = int(round(y - t / 2)), int(round(y + t / 2))
            band = ink[max(0, y0 - 1):min(H, y1 + 2)].max(axis=0) > 0
            up = np.zeros(ink.shape[1], int)
            dn = np.zeros(ink.shape[1], int)
            for k in range(1, 4):                    # ink just above / below the line
                if y0 - 1 - k >= 0:
                    up += ink[y0 - 1 - k] > 0
                if y1 + 1 + k < H:
                    dn += ink[y1 + 1 + k] > 0
            erase = band & (up < 2) & (dn < 2)       # nothing continues past the line
            for yy in range(max(0, y0 - 1), min(H, y1 + 2)):
                out[yy] = np.where(erase, 0, out[yy])
    return out


# ------------------------------------------------------------------ objects
def _components(img, min_area):
    n, lab, stats, cent = cv2.connectedComponentsWithStats(img.astype(np.uint8), 8)
    return [(stats[i], cent[i]) for i in range(1, n) if stats[i][cv2.CC_STAT_AREA] >= min_area]


def detect(ink_nolines, sp, ink_full=None):
    """Find filled heads, hollow heads, stems, beams and barline candidates."""
    k_head = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(3, int(0.95 * sp)), max(3, int(0.7 * sp))))
    filled = cv2.morphologyEx(ink_nolines, cv2.MORPH_OPEN, k_head)
    heads = []
    for st, c in _components(filled, 0.25 * sp * sp):
        w, h = st[cv2.CC_STAT_WIDTH], st[cv2.CC_STAT_HEIGHT]
        if 0.8 * sp <= w <= 2.2 * sp and 0.6 * sp <= h <= 1.5 * sp:
            heads.append({"x": c[0], "y": c[1], "filled": True})
        elif h > 1.5 * sp and w <= 2.2 * sp:          # two heads touching (a second in a chord)
            heads.append({"x": c[0], "y": st[cv2.CC_STAT_TOP] + 0.5 * sp, "filled": True})
            heads.append({"x": c[0], "y": st[cv2.CC_STAT_TOP] + h - 0.5 * sp, "filled": True})
    # hollow heads: holes shaped like the inside of a notehead.  Heads on a line are
    # found in the cleaned image; heads in a space touch two lines and lose their
    # outline when lines are erased, so those are found in the original image.
    for img in (ink_nolines, ink_full if ink_full is not None else ink_nolines):
        cnts, hier = cv2.findContours(img.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if hier is None:
            continue
        for i, hcur in enumerate(hier[0]):
            if hcur[3] < 0:
                continue                                  # not a hole
            x, y, w, h = cv2.boundingRect(cnts[i])
            # about 1 x 0.7 spaces, wider than tall, and oval (not a rectangle between lines)
            if not (0.6 * sp <= w <= 1.5 * sp and 0.35 * sp <= h <= 1.0 * sp and w > 1.1 * h):
                continue
            fill = cv2.contourArea(cnts[i]) / float(w * h)
            if fill > 0.88:
                continue
            cx, cy = x + w / 2, y + h / 2
            if not any(abs(cx - hd["x"]) < 0.6 * sp and abs(cy - hd["y"]) < 0.6 * sp for hd in heads):
                heads.append({"x": cx, "y": cy, "filled": False, "w": w})
    # one hollow head can leave two holes (its inside, or crescents beside a line): merge them
    merged = []
    for hd in heads:
        if hd["filled"]:
            merged.append(hd)
            continue
        twin = next((m for m in merged if not m["filled"] and abs(m["x"] - hd["x"]) < 1.4 * sp
                     and abs(m["y"] - hd["y"]) < 0.5 * sp), None)
        if twin:
            twin["x"] = (twin["x"] + hd["x"]) / 2
        else:
            merged.append(hd)
    heads = merged
    k_stem = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(3, int(2.5 * sp))))
    stems = []
    for st, c in _components(cv2.morphologyEx(ink_nolines, cv2.MORPH_OPEN, k_stem), 2):
        stems.append({"x": st[0] + st[2] / 2, "y0": st[1], "y1": st[1] + st[3]})
    k_beam = cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(1.4 * sp)), max(2, int(0.35 * sp))))
    beams = []
    for st, c in _components(cv2.morphologyEx(ink_nolines, cv2.MORPH_OPEN, k_beam), sp):
        if st[3] <= 1.2 * sp:
            beams.append({"x0": st[0], "x1": st[0] + st[2], "y0": st[1], "y1": st[1] + st[3]})
    return heads, stems, beams


# ------------------------------------------------------------------ main
def recognise(images, title="Recognised score", grand_staff="auto"):
    """images: list of grey numpy arrays (pages). Returns (Score, report dict)."""
    all_staves = []                     # (page, staff, objects)
    for img in images:
        _, ink = cv2.threshold(img, 0, 1, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        staves = find_staves(ink)
        if not staves:
            continue
        sp = float(np.median([s["sp"] for s in staves]))
        clean = remove_staff_lines(ink, staves)
        heads, stems, beams = detect(clean, sp, ink)
        for si, st in enumerate(staves):
            top, bot = st["lines"][0], st["lines"][-1]
            mine = [h for h in heads if top - 2.7 * sp <= h["y"] <= bot + 2.0 * sp
                    and st["x0"] + 3.5 * sp < h["x"] < st["x1"]]
            # barlines: stems spanning the staff with no head nearby
            bars = []
            for s in stems:
                if s["y0"] <= top + 0.5 * sp and s["y1"] >= bot - 0.5 * sp and (s["y1"] - s["y0"]) < 6 * sp:
                    if not any(abs(s["x"] - h["x"]) < 1.0 * sp for h in mine):
                        bars.append(s["x"])
            joined = False
            if si + 1 < len(staves):
                nxt = staves[si + 1]
                x = st["x0"]
                col = ink[int(bot) + 2:int(nxt["lines"][0]) - 1, max(0, x - 3):x + 4].max(axis=1)
                joined = col.size > 0 and col.mean() > 0.9
            all_staves.append({"st": st, "sp": sp, "heads": mine, "stems": stems, "beams": beams,
                               "bars": sorted(bars), "joined_next": joined})
    if not all_staves:
        return Score(title=title, parts=[Part("Melody")]), {"staves": 0, "notes": 0}
    # grand staff: staves alternate close / far
    pairs = False
    if grand_staff is True:
        pairs = True
    elif grand_staff == "auto" and len(all_staves) >= 2 and len(all_staves) % 2 == 0:
        # a grand staff is joined by a system line at its left edge
        pairs = all(a.get("joined_next") for a in all_staves[0::2])
    n_parts = 2 if pairs else 1
    parts = [Part("Right hand" if pairs else "Melody", "treble"), Part("Left hand", "bass")][:n_parts]
    report = {"staves": len(all_staves), "notes": 0, "sp": all_staves[0]["sp"]}
    for idx, a in enumerate(all_staves):
        pi = idx % n_parts
        part = parts[pi]
        st, sp = a["st"], a["sp"]
        bottom = st["lines"][-1]
        base = 30 if part.clef == "treble" else 18           # E4 / G2 on the bottom line
        # group heads into columns (chords)
        heads = sorted(a["heads"], key=lambda h: h["x"])
        cols = []
        for h in heads:
            if cols and abs(h["x"] - cols[-1][0]["x"]) < 0.7 * sp:
                cols[-1].append(h)
            else:
                cols.append([h])
        bars = a["bars"] + [st["x1"] + 1]
        measure = Measure()
        bi = 0
        for col in cols:
            x = col[0]["x"]
            while bi < len(bars) and x > bars[bi]:
                if measure.events:
                    part.measures.append(measure)
                measure = Measure()
                bi += 1
            pitches = []
            for h in col:
                pos = int(round((bottom - h["y"]) / (sp / 2)))
                d = base + pos
                pitches.append(Pitch(d % 7, d // 7, 0))
            filled = col[0]["filled"]
            ymin, ymax = min(h["y"] for h in col), max(h["y"] for h in col)
            stem = None
            for s in a["stems"]:
                if any(abs(s["x"] - b) < 2 for b in a["bars"]):
                    continue                              # a barline, not a stem
                if abs(s["x"] - x) < 1.0 * sp and s["y0"] < ymax + 0.5 * sp and s["y1"] > ymin - 0.5 * sp \
                        and (s["y1"] - s["y0"]) > 2.4 * sp:
                    stem = s
                    break
            if not filled:
                typ = 2 if stem else 1
            else:
                typ = 4
                if stem:
                    far = stem["y0"] if stem["y0"] < ymin - sp else stem["y1"]
                    nb = sum(1 for b in a["beams"] if b["x0"] - 2 <= stem["x"] <= b["x1"] + 2
                             and b["y0"] - 0.6 * sp <= far <= b["y1"] + 0.6 * sp + (1.0 * sp))
                    typ = {0: 4, 1: 8}.get(nb, 16)
            measure.events.append(Event("note", typ, 0, sorted(pitches, key=lambda p: p.diatonic())))
            report["notes"] += 1
        if measure.events:
            part.measures.append(measure)
    sc = Score(title=title, parts=parts)
    # pad parts to the same length and fill short measures with rests
    n = max(len(p.measures) for p in parts)
    sc.ensure_measures(n)
    mt = sc.measure_ticks()
    for p in parts:
        for m in p.measures:
            gap = mt - m.ticks()
            if gap > 0:
                m.events += fill_rests(gap)
    return sc, report


def recognise_file(path, **kw):
    if path.lower().endswith(".pdf"):
        imgs = pdf_pages(path)
    else:
        imgs = [cv2.imread(path, cv2.IMREAD_GRAYSCALE)]
    return recognise(imgs, title=os.path.splitext(os.path.basename(path))[0], **kw)
