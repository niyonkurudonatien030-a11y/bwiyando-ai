"""engrave.py - music engraving: turns a Score into drawing commands.

The layout is drawn through a small Canvas interface, so the same code produces
SVG for the screen and vector PDF for printing.  All sizes are multiples of the
staff space `sp` (the gap between two staff lines).

Maths used: logarithmic note spacing (log2), proportional stretching (linear
scaling), and Bezier curves for clefs, ties and flags.
"""
import math
from html import escape
from .score import Score, Event, Pitch, DIVISIONS, key_alters, SHARP_ORDER, FLAT_ORDER

INK = "#1d1a17"
SELECT = "#e63946"
CURSOR = "#3a86ff"
PLAYING = "#2a9d8f"


# ====================================================================== canvases
class SvgCanvas:
    def __init__(self, w, h):
        self.w, self.h, self.out = w, h, []

    def line(self, x1, y1, x2, y2, w=1.0, color=INK, cap="butt"):
        self.out.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                        f'stroke="{color}" stroke-width="{w:.2f}" stroke-linecap="{cap}"/>')

    def rect(self, x, y, w, h, fill=INK, attrs=""):
        self.out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" {attrs}/>')

    def ellipse(self, cx, cy, rx, ry, angle=0, fill=INK, stroke=None, sw=0):
        st = f' stroke="{stroke}" stroke-width="{sw:.2f}"' if stroke else ""
        self.out.append(f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" fill="{fill}"{st} '
                        f'transform="rotate({angle:.1f} {cx:.2f} {cy:.2f})"/>')

    def path(self, cmds, fill="none", stroke=INK, sw=1.0):
        d = " ".join(c[0] + " " + " ".join(f"{v:.2f}" for v in c[1:]) for c in cmds)
        self.out.append(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw:.2f}" '
                        f'stroke-linecap="round" stroke-linejoin="round"/>')

    def text(self, x, y, s, size=12, anchor="middle", bold=False, italic=False, color=INK, family="serif"):
        a = {"middle": "middle", "left": "start", "right": "end"}[anchor]
        self.out.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size:.1f}" text-anchor="{a}" '
                        f'font-family="{family}" fill="{color}"{" font-weight=\"bold\"" if bold else ""}'
                        f'{" font-style=\"italic\"" if italic else ""}>{escape(s)}</text>')

    def hit(self, x, y, w, h, key):
        self.out.append(f'<rect class="hit" data-key="{key}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" '
                        f'height="{h:.1f}" fill="transparent"/>')

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}"><rect width="100%" height="100%" fill="white"/>'
                + "".join(self.out) + "</svg>")


class PdfCanvas:
    """Same interface, drawing on a ReportLab canvas (y axis flipped to point down)."""
    def __init__(self, rl_canvas, page_h):
        self.c, self.H = rl_canvas, page_h

    def _col(self, color):
        from reportlab.lib.colors import HexColor
        return HexColor(color)

    def line(self, x1, y1, x2, y2, w=1.0, color=INK, cap="butt"):
        self.c.setStrokeColor(self._col(color)); self.c.setLineWidth(w)
        self.c.setLineCap({"butt": 0, "round": 1}[cap])
        self.c.line(x1, self.H - y1, x2, self.H - y2)

    def rect(self, x, y, w, h, fill=INK, attrs=""):
        self.c.setFillColor(self._col(fill))
        self.c.rect(x, self.H - y - h, w, h, stroke=0, fill=1)

    def ellipse(self, cx, cy, rx, ry, angle=0, fill=INK, stroke=None, sw=0):
        c = self.c
        c.saveState()
        c.translate(cx, self.H - cy); c.rotate(-angle)
        if fill != "none":
            c.setFillColor(self._col(fill))
        if stroke:
            c.setStrokeColor(self._col(stroke)); c.setLineWidth(sw)
        c.ellipse(-rx, -ry, rx, ry, stroke=1 if stroke else 0, fill=0 if fill == "none" else 1)
        c.restoreState()

    def path(self, cmds, fill="none", stroke=INK, sw=1.0):
        p = self.c.beginPath()
        cur = (0, 0)
        for cmd in cmds:
            op, v = cmd[0], cmd[1:]
            if op == "M":
                p.moveTo(v[0], self.H - v[1]); cur = (v[0], v[1])
            elif op == "L":
                p.lineTo(v[0], self.H - v[1]); cur = (v[0], v[1])
            elif op == "C":
                p.curveTo(v[0], self.H - v[1], v[2], self.H - v[3], v[4], self.H - v[5]); cur = (v[4], v[5])
            elif op == "Z":
                p.close()
        self.c.setStrokeColor(self._col(stroke)); self.c.setLineWidth(sw)
        self.c.setLineCap(1); self.c.setLineJoin(1)
        if fill != "none":
            self.c.setFillColor(self._col(fill))
        self.c.drawPath(p, stroke=1, fill=0 if fill == "none" else 1)

    def text(self, x, y, s, size=12, anchor="middle", bold=False, italic=False, color=INK, family="serif"):
        font = "Times-" + ("BoldItalic" if bold and italic else "Bold" if bold else "Italic" if italic else "Roman")
        self.c.setFillColor(self._col(color)); self.c.setFont(font, size)
        f = {"middle": self.c.drawCentredString, "left": self.c.drawString, "right": self.c.drawRightString}[anchor]
        f(x, self.H - y, s)

    def hit(self, *a):
        pass


# ====================================================================== glyphs
def _scale(cmds, ox, oy, s, sx=1.0, sy=1.0):
    out = []
    for c in cmds:
        v = list(c[1:])
        for i in range(0, len(v), 2):
            v[i] = ox + v[i] * s * sx
            v[i + 1] = oy + v[i + 1] * s * sy
        out.append((c[0], *v))
    return out


TREBLE = [("M", 0.2, 0.1), ("C", -0.5, 0.1, -0.6, -0.9, 0.2, -1.0), ("C", 1.1, -1.0, 1.2, 0.6, 0.2, 0.9),
          ("C", -1.0, 1.1, -1.4, -0.6, -0.6, -1.6), ("C", 0.2, -2.6, 0.9, -3.6, 0.7, -4.6),
          ("C", 0.6, -5.3, 0.0, -5.2, -0.1, -4.4), ("L", 0.45, 2.2), ("C", 0.55, 2.9, -0.1, 3.2, -0.5, 2.8)]
BASS = [("M", -0.6, 0.0), ("C", -0.6, -1.0, 1.4, -1.3, 1.4, 0.2), ("C", 1.4, 1.6, 0.2, 2.6, -0.8, 3.0)]
QUARTER_REST = [("M", 0.0, -1.5), ("L", 0.55, -0.8), ("L", -0.05, -0.1), ("L", 0.55, 0.6),
                ("C", -0.05, 0.35, -0.15, 1.0, 0.35, 1.5)]


def draw_clef(cv, kind, x, staff_top, sp):
    if kind == "treble":
        oy = staff_top + 3 * sp                                  # G line
        cv.path(_scale(TREBLE, x + 0.8 * sp, oy, sp, 0.95, 0.82), sw=0.24 * sp)
        cv.ellipse(x + 0.8 * sp - 0.42 * sp, oy + 2.25 * sp, 0.24 * sp, 0.24 * sp)
    else:
        oy = staff_top + sp                                      # F line
        cv.path(_scale(BASS, x + 0.9 * sp, oy, sp), sw=0.26 * sp)
        cv.ellipse(x + 0.9 * sp - 0.35 * sp, oy, 0.36 * sp, 0.36 * sp)
        cv.ellipse(x + 0.9 * sp + 2.0 * sp, oy - 0.5 * sp, 0.16 * sp, 0.16 * sp)
        cv.ellipse(x + 0.9 * sp + 2.0 * sp, oy + 0.5 * sp, 0.16 * sp, 0.16 * sp)


def draw_accidental(cv, alter, x, y, sp, color=INK):
    if alter in (1, 2):
        for dx in (-0.22, 0.22):
            cv.line(x + dx * sp, y - 1.2 * sp + dx * 0.4 * sp, x + dx * sp, y + 1.2 * sp + dx * 0.4 * sp, 0.12 * sp, color)
        for dy in (-0.4, 0.4):
            cv.line(x - 0.5 * sp, y + (dy + 0.15) * sp, x + 0.5 * sp, y + (dy - 0.15) * sp, 0.3 * sp, color)
    elif alter in (-1, -2):
        cv.line(x - 0.3 * sp, y - 1.9 * sp, x - 0.3 * sp, y + 0.5 * sp, 0.13 * sp, color)
        cv.path([("M", x - 0.3 * sp, y + 0.5 * sp), ("C", x + 0.7 * sp, y - 0.05 * sp, x + 0.45 * sp, y - 0.75 * sp, x - 0.3 * sp, y - 0.25 * sp)],
                stroke=color, sw=0.22 * sp)
    else:  # natural
        cv.line(x - 0.25 * sp, y - 1.3 * sp, x - 0.25 * sp, y + 0.5 * sp, 0.12 * sp, color)
        cv.line(x + 0.25 * sp, y - 0.5 * sp, x + 0.25 * sp, y + 1.3 * sp, 0.12 * sp, color)
        for dy in (-0.35, 0.35):
            cv.line(x - 0.25 * sp, y + (dy + 0.12) * sp, x + 0.25 * sp, y + (dy - 0.12) * sp, 0.28 * sp, color)


def draw_rest(cv, ev, x, staff_top, sp, color=INK):
    mid = staff_top + 2 * sp
    t = ev.type
    if t == 1:
        cv.rect(x - 0.6 * sp, staff_top + sp, 1.2 * sp, 0.5 * sp, color)
    elif t == 2:
        cv.rect(x - 0.6 * sp, mid - 0.5 * sp, 1.2 * sp, 0.5 * sp, color)
    elif t == 4:
        cv.path(_scale(QUARTER_REST, x - 0.25 * sp, mid, sp), stroke=color, sw=0.32 * sp)
    else:
        n = {8: 1, 16: 2, 32: 3}[t]
        for k in range(n):
            yy = mid - 0.5 * sp + k * sp
            cv.ellipse(x - 0.3 * sp - k * 0.25 * sp, yy, 0.25 * sp, 0.25 * sp, fill=color)
            cv.path([("M", x - 0.3 * sp - k * 0.25 * sp, yy + 0.1 * sp), ("C", x, yy + 0.3 * sp, x + 0.3 * sp, yy, x + 0.45 * sp, yy - 0.3 * sp)],
                    stroke=color, sw=0.16 * sp)
        cv.line(x + 0.45 * sp, mid - 0.8 * sp, x - 0.2 * sp - (n - 1) * 0.25 * sp, mid + 1.2 * sp + (n - 1) * sp, 0.16 * sp, color)
    for d in range(ev.dots):
        cv.ellipse(x + (0.9 + 0.5 * d) * sp, mid - 0.5 * sp, 0.14 * sp, 0.14 * sp, fill=color)


# ====================================================================== layout
def staff_pos(p: Pitch, clef: str) -> int:
    """0 = bottom line, 2 = second line ... 8 = top line."""
    return p.diatonic() - (30 if clef == "treble" else 18)   # E4 or G2 on the bottom line


def col_width(dt, sp):
    """Width after an event that lasts dt ticks: grows with log2 of the duration."""
    return sp * (1.2 + 1.5 * math.log2(1 + dt / (DIVISIONS / 4)))


KEY_POS = {"treble": {1: [8, 5, 9, 6, 3, 7, 4], -1: [4, 7, 3, 6, 2, 5, 1]},
           "bass": {1: [6, 3, 7, 4, 1, 5, 2], -1: [2, 5, 1, 4, 0, 3, -1]}}


class Engraver:
    def __init__(self, score: Score, page_w=794, sp=10.0, margin=56):
        self.s, self.page_w, self.sp, self.margin = score, page_w, sp, margin
        self.staff_gap = 11 * sp          # top of one staff to the next in a system
        self.system_gap = 4 * sp
        self.geometry = []                # for clicks: systems, staves, measures

    # ---------- measure columns ----------
    def _columns(self, mi):
        """Onset ticks of every event in measure mi across all parts, and the width of each column."""
        sp = self.sp
        onsets = set()
        acc_at = set()
        for p in self.s.parts:
            if mi >= len(p.measures):
                continue
            t = 0
            for ev in p.measures[mi].events:
                onsets.add(t)
                if ev.kind == "note" and any(pt.alter for pt in ev.pitches):
                    acc_at.add(t)
                t += ev.ticks()
        mt = self.s.measure_ticks()
        if not onsets:
            return [0], [8 * sp], acc_at
        cols = sorted(onsets)
        widths = []
        for i, t in enumerate(cols):
            nxt = cols[i + 1] if i + 1 < len(cols) else max(mt, t + 1)
            w = col_width(nxt - t, sp)
            if t in acc_at:
                w += 1.2 * sp
            widths.append(w)
        return cols, widths, acc_at

    def _prefix_width(self, first):
        sp = self.sp
        w = 4.2 * sp + abs(self.s.key) * 1.0 * sp + 1.0 * sp
        if first:
            w += 2.6 * sp
        return w

    def layout_systems(self):
        """Greedy line breaking: put measures on a system until it is full."""
        avail_total = self.page_w - 2 * self.margin
        systems, cur, cur_w = [], [], 0.0
        for mi in range(self.s.n_measures()):
            cols, widths, _ = self._columns(mi)
            mw = sum(widths) + 2.5 * self.sp
            avail = avail_total - self._prefix_width(not systems)
            if cur and cur_w + mw > avail:
                systems.append(cur)
                cur, cur_w = [], 0.0
                avail = avail_total - self._prefix_width(False)
            cur.append((mi, cols, widths, mw))
            cur_w += mw
        if cur:
            systems.append(cur)
        return systems

    # ---------- drawing ----------
    def system_height(self):
        n_staves = max(1, len(self.s.parts))
        return (n_staves - 1) * self.staff_gap + 10 * self.sp + self.system_gap

    def draw(self, cv=None, selected=None, cursor=None, playing=None, page_h=None,
             only=None, header=True, top=None):
        """Draw all systems (screen) or the systems listed in `only` (one PDF page)."""
        s, sp = self.s, self.sp
        systems = self.layout_systems() or [[]]
        n_staves = max(1, len(s.parts))
        sys_h = self.system_height()
        top0 = top if top is not None else (175 if header else 60)
        chosen = list(range(len(systems))) if only is None else list(only)
        height = page_h or int(top0 + len(chosen) * sys_h + 40)
        if cv is None:
            cv = SvgCanvas(self.page_w, height)
        if header:
            cv.text(self.page_w / 2, 64, s.title, 26, bold=True)
            if s.composer:
                cv.text(self.page_w - self.margin, 92, s.composer, 12, "right")
            if s.lyricist:
                cv.text(self.margin, 92, "Words: " + s.lyricist, 12, "left", italic=True)
        self.geometry = []
        events_pos = {}                     # (part, measure, idx) -> (x, y_head_list, stem_up)
        for row, si in enumerate(chosen):
            system = systems[si]
            y0 = top0 + row * sys_h
            x_start = self.margin
            first = si == 0
            prefix = self._prefix_width(first)
            natural = sum(m[3] for m in system)
            avail = self.page_w - 2 * self.margin - prefix
            last_system = si == len(systems) - 1
            stretch = avail / natural if natural and (not last_system or natural > 0.75 * avail) else 1.0
            sys_geo = {"system": si, "staves": [], "measures": []}
            x_end = x_start + prefix + natural * stretch
            for pi, part in enumerate(s.parts):
                st = y0 + pi * self.staff_gap
                sys_geo["staves"].append({"part": pi, "top": st, "sp": sp, "clef": part.clef})
                for k in range(5):
                    cv.line(x_start, st + k * sp, x_end, st + k * sp, 0.09 * sp)
                draw_clef(cv, part.clef, x_start + 0.6 * sp, st, sp)
                kx = x_start + 4.0 * sp
                if s.key:
                    sign = 1 if s.key > 0 else -1
                    for j in range(abs(s.key)):
                        pos = KEY_POS[part.clef][sign][j]
                        draw_accidental(cv, sign, kx + j * 1.0 * sp, st + (8 - pos) * sp / 2, sp)
                if first:
                    tx = kx + abs(s.key) * sp + 1.2 * sp
                    cv.text(tx, st + 1.75 * sp, str(s.beats), 2.6 * sp, bold=True)
                    cv.text(tx, st + 3.75 * sp, str(s.beat_type), 2.6 * sp, bold=True)
            # system bracket line
            if n_staves > 1:
                cv.line(x_start, y0, x_start, y0 + (n_staves - 1) * self.staff_gap + 4 * sp, 0.25 * sp)
            cv.text(x_start, y0 - 1.6 * sp, str(system[0][0] + 1) if system else "", 0.9 * sp, "left", italic=True)
            if first:
                self._tempo_mark(cv, x_start + prefix + 1.0 * sp, y0 - 3.0 * sp)
            x = x_start + prefix
            for (mi, cols, widths, mw) in system:
                mx0 = x
                inner_x = x + 1.5 * sp * stretch
                col_x = {}
                cx = inner_x
                for t, w in zip(cols, widths):
                    col_x[t] = cx
                    cx += w * stretch
                mx1 = x + mw * stretch
                sys_geo["measures"].append({"measure": mi, "x0": mx0, "x1": mx1,
                                            "cols": [[t, col_x[t]] for t in cols]})
                for pi, part in enumerate(s.parts):
                    st = y0 + pi * self.staff_gap
                    if mi < len(part.measures):
                        self._draw_measure(cv, pi, mi, part, col_x, st, selected, playing, events_pos, mx0, mx1)
                    # barline
                    is_last = mi == s.n_measures() - 1
                    if is_last:
                        cv.line(mx1 - 0.8 * sp, st, mx1 - 0.8 * sp, st + 4 * sp, 0.12 * sp)
                        cv.line(mx1 - 0.25 * sp, st, mx1 - 0.25 * sp, st + 4 * sp, 0.5 * sp)
                    else:
                        cv.line(mx1, st, mx1, st + 4 * sp, 0.12 * sp)
                if cursor and cursor[1] == mi:
                    self._draw_cursor(cv, cursor, col_x, mx0, mx1, y0)
                x = mx1
            self.geometry.append(sys_geo)
        self._draw_ties(cv, events_pos)
        return cv

    def _tempo_mark(self, cv, x, y):
        sp = self.sp
        cv.ellipse(x + 0.4 * sp, y, 0.45 * sp, 0.32 * sp, -20)
        cv.line(x + 0.82 * sp, y - 0.1 * sp, x + 0.82 * sp, y - 2.4 * sp, 0.1 * sp)
        cv.text(x + 1.4 * sp, y + 0.35 * sp, f"= {self.s.tempo}", 1.3 * sp, "left", bold=True)

    def _draw_cursor(self, cv, cursor, col_x, mx0, mx1, y0):
        sp = self.sp
        pi, mi, idx = cursor
        part = self.s.parts[pi]
        evs = part.measures[mi].events if mi < len(part.measures) else []
        t = sum(e.ticks() for e in evs[:idx])
        if idx < len(evs) and t in col_x:
            x = col_x[t] - 1.4 * sp
        else:
            x = (max(col_x.values()) + 2.4 * sp) if evs else mx0 + 1.2 * sp
            x = min(x, mx1 - 0.6 * sp)
        st = y0 + pi * self.staff_gap
        cv.rect(x - 0.12 * sp, st - 1.5 * sp, 0.24 * sp, 7 * sp, CURSOR, 'opacity="0.7"')

    def _draw_measure(self, cv, pi, mi, part, col_x, st, selected, playing, events_pos, mx0, mx1):
        s, sp = self.s, self.sp
        evs = part.measures[mi].events
        if not evs:
            draw_rest(cv, Event("rest", 1), (mx0 + mx1) / 2, st, sp)
            cv.hit(mx0, st - 2 * sp, mx1 - mx0, 8 * sp, f"{pi}:{mi}:0")
            return
        state = dict(key_alters(s.key))          # accidentals carry through the bar
        shown = {}
        t = 0
        heads = []                               # per event: x, ys, stem_up, pos list
        for idx, ev in enumerate(evs):
            x = col_x.get(t, mx1 - 2 * sp)
            color = SELECT if selected == (pi, mi, idx) else PLAYING if playing == (pi, mi, idx) else INK
            if ev.kind == "rest" or not ev.pitches:
                draw_rest(cv, ev, x, st, sp, color)
                heads.append(None)
            else:
                poss = [staff_pos(p, part.clef) for p in ev.pitches]
                ys = [st + (8 - q) * sp / 2 for q in poss]
                for p, q, y in zip(ev.pitches, poss, ys):
                    key = (p.step, p.octave)
                    cur = shown.get(key, state.get(p.step, 0))
                    if p.alter != cur:
                        draw_accidental(cv, p.alter, x - 1.6 * sp, y, sp, color)
                        shown[key] = p.alter
                    # ledger lines
                    for L in range(-2, q - 1, -2) if q <= -2 else range(10, q + 1, 2) if q >= 10 else []:
                        ly = st + (8 - L) * sp / 2
                        cv.line(x - 1.1 * sp, ly, x + 1.1 * sp, ly, 0.12 * sp, color)
                    hollow = ev.type <= 2
                    if ev.type == 1:
                        cv.ellipse(x, y, 0.72 * sp, 0.48 * sp, -15, fill="none", stroke=color, sw=0.22 * sp)
                    elif hollow:
                        cv.ellipse(x, y, 0.62 * sp, 0.42 * sp, -22, fill="none", stroke=color, sw=0.18 * sp)
                    else:
                        cv.ellipse(x, y, 0.64 * sp, 0.45 * sp, -22, fill=color)
                    for d in range(ev.dots):
                        dy = y - sp / 2 if q % 2 == 0 else y
                        cv.ellipse(x + (1.15 + 0.5 * d) * sp, dy, 0.14 * sp, 0.14 * sp, fill=color)
                stem_up = sum(poss) / len(poss) < 4
                heads.append((x, ys, stem_up, color, ev))
                events_pos[(pi, mi, idx)] = (x, ys, stem_up, ev)
            if ev.lyric:
                cv.text(x, st + 7.0 * sp, ev.lyric.rstrip("-"), 1.25 * sp, family="sans-serif")
                if ev.lyric.endswith("-") and idx + 1 < len(evs):
                    nx = col_x.get(t + ev.ticks(), x + 3 * sp)
                    cv.text((x + nx) / 2, st + 7.0 * sp, "-", 1.25 * sp, family="sans-serif")
            cv.hit(x - 1.0 * sp, st - 3 * sp, 2.0 * sp, 10 * sp, f"{pi}:{mi}:{idx}")
            t += ev.ticks()
        self._stems_and_beams(cv, heads, evs)

    def _beat_groups(self, evs):
        """Indices of beamable notes grouped by beat (quarter beats, or dotted quarters in 6/8)."""
        compound = self.s.beat_type == 8 and self.s.beats % 3 == 0
        beat = DIVISIONS * 3 // 2 if compound else DIVISIONS * 4 // self.s.beat_type
        if self.s.beat_type == 4 and self.s.beats in (2, 4):
            beat = DIVISIONS                  # beam by quarter beats
        groups, cur, t, cur_beat = [], [], 0, None
        for i, ev in enumerate(evs):
            b = t // beat
            beamable = ev.kind == "note" and ev.pitches and ev.type >= 8
            if not beamable or b != cur_beat:
                if len(cur) > 1:
                    groups.append(cur)
                cur = []
            if beamable:
                cur.append(i)
                cur_beat = b
            t += ev.ticks()
        if len(cur) > 1:
            groups.append(cur)
        return groups

    def _stems_and_beams(self, cv, heads, evs):
        sp = self.sp
        groups = self._beat_groups(evs)
        in_group = {i for g in groups for i in g}
        # stems and flags of single notes
        for i, h in enumerate(heads):
            if h is None or i in in_group:
                continue
            x, ys, up, color, ev = h
            if ev.type == 1:
                continue
            if up:
                sx, y_from, y_to = x + 0.58 * sp, max(ys), min(ys) - 3.5 * sp
            else:
                sx, y_from, y_to = x - 0.58 * sp, min(ys), max(ys) + 3.5 * sp
            cv.line(sx, y_from, sx, y_to, 0.12 * sp, color)
            nflags = {8: 1, 16: 2, 32: 3}.get(ev.type, 0)
            for f in range(nflags):
                d = 1 if up else -1
                fy = y_to + d * f * 0.85 * sp
                cv.path([("M", sx, fy), ("C", sx + 0.2 * sp, fy + d * 1.0 * sp, sx + 1.3 * sp, fy + d * 1.3 * sp, sx + 0.8 * sp, fy + d * 2.6 * sp)],
                        stroke=color, sw=0.24 * sp)
        # beamed groups
        for g in groups:
            hs = [heads[i] for i in g]
            up = sum(1 if h[2] else -1 for h in hs) >= 0
            if up:
                by = min(min(h[1]) for h in hs) - 3.3 * sp
            else:
                by = max(max(h[1]) for h in hs) + 3.3 * sp
            xs = [(h[0] + 0.58 * sp) if up else (h[0] - 0.58 * sp) for h in hs]
            for h, sx in zip(hs, xs):
                y_from = max(h[1]) if up else min(h[1])
                cv.line(sx, y_from, sx, by, 0.12 * sp, h[3])
            th = 0.48 * sp
            cv.rect(xs[0], by - (0 if up else th), xs[-1] - xs[0], th, INK)
            # second beams for 16ths
            d = 0.8 * sp if up else -0.8 * sp
            for k, (h, sx) in enumerate(zip(hs, xs)):
                if h[4].type < 16:
                    continue
                nxt = k + 1 < len(hs) and hs[k + 1][4].type >= 16
                prev = k > 0 and hs[k - 1][4].type >= 16
                if nxt:
                    cv.rect(sx, by + d - (0 if up else th), xs[k + 1] - sx, th, INK)
                elif not prev:
                    x2 = sx + sp if k == 0 else sx - sp
                    cv.rect(min(sx, x2), by + d - (0 if up else th), sp, th, INK)

    def _draw_ties(self, cv, events_pos):
        sp = self.sp
        keys = sorted(events_pos)
        for n, k in enumerate(keys):
            x, ys, up, ev = events_pos[k]
            if not ev.tie:
                continue
            nxt = keys[n + 1] if n + 1 < len(keys) and keys[n + 1][0] == k[0] else None
            x2 = events_pos[nxt][0] if nxt else x + 4 * sp
            if x2 < x:                          # next note on the next system
                x2 = x + 3 * sp
            for y in ys:
                d = 1 if up else -1
                yy = y + d * 0.7 * sp
                cv.path([("M", x + 0.5 * sp, yy), ("C", x + sp, yy + d * 0.9 * sp, x2 - sp, yy + d * 0.9 * sp, x2 - 0.5 * sp, yy)],
                        sw=0.16 * sp)


def to_svg(score: Score, selected=None, cursor=None, playing=None, page_w=794, sp=10.0):
    eng = Engraver(score, page_w, sp)
    cv = eng.draw(selected=selected, cursor=cursor, playing=playing)
    return cv.svg(), eng.geometry


def to_pdf(score: Score, path_or_file, sp=7.0):
    """Vector PDF on A4 pages (595 x 842 points)."""
    from reportlab.pdfgen import canvas as rlcanvas
    W, H = 595, 842
    c = rlcanvas.Canvas(path_or_file, pagesize=(W, H))
    c.setTitle(score.title)
    c.setAuthor(score.composer)
    eng = Engraver(score, W, sp, margin=42)
    n = len(eng.layout_systems()) or 1
    first_fit = max(1, int((H - 130 - 40) // eng.system_height()))
    other_fit = max(1, int((H - 50 - 40) // eng.system_height()))
    start, page = 0, 0
    while start < n:
        fit = first_fit if page == 0 else other_fit
        idx = range(start, min(n, start + fit))
        eng.draw(PdfCanvas(c, H), page_h=H, only=idx, header=(page == 0), top=(130 if page == 0 else 50))
        c.setFont("Times-Italic", 9)
        c.drawCentredString(W / 2, 24, f"{score.title}  -  page {page + 1}")
        c.showPage()
        start += fit
        page += 1
    c.save()
