"""kubara.hdl.wave -- SVG waveforms from the recorded transition lists.

Same house style as :func:`kubara.automation.plot_svg`: string-built SVG, no charting
library, parsed back by the tests.  Digital traces (square waves per bit) and bus traces
(hex value boxes) both come straight from ``sig.events`` -- this renderer never re-derives
a value the kernel did not record.
"""
from __future__ import annotations

from .val import Val

W, H1 = 760, 26            # per-trace geometry
PAD_L, PAD_T, PAD_B = 64, 28, 26


def _escape(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def waveform_svg(sim, *, signals=None, max_signals: int = 12, width: int = None) -> str:
    """Render up to ``max_signals`` traces. ``signals``: paths, else busiest nets."""
    pool = [s for s in sim.siglist if s.spec.kind != "mem" and len(s.events) > 1
            or (signals and s.path in signals and s.spec.kind != "mem")]
    chosen = ([s for s in sim.siglist if signals and s.path in signals][:max_signals]
              if signals else sorted(pool, key=lambda s: -len(s.events))[:max_signals])
    if not chosen:                      # nothing toggled: draw the real t=0 levels, never raise
        chosen = [s for s in sim.siglist if s.spec.kind != "mem"][:max_signals]
    if not chosen:                      # memory-only design: honest empty-state panel
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width or W}" height="60" '
                f'viewBox="0 0 640 60"><rect width="640" height="60" fill="#0d1520"/>'
                f'<text x="8" y="34" fill="#7f96ad" font-family="monospace">'
                f'no toggleable signals (memories not drawn)</text></svg>')
    tmax = max(sim.time, 1)
    plot_w = (width or W) - PAD_L - 12
    height = PAD_T + PAD_B + H1 * len(chosen)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width or W}" height="{height}" '
             f'viewBox="0 0 {width or W} {height}" font-family="monospace" font-size="10">']
    parts.append(f'<rect width="{width or W}" height="{height}" fill="#0d1520"/>')
    ticks = _ticks(tmax)
    for t in ticks:
        x = PAD_L + plot_w * t / tmax
        parts.append(f'<line x1="{x:.1f}" y1="{PAD_T - 4}" x2="{x:.1f}" '
                     f'y2="{height - PAD_B}" stroke="#25344a" stroke-width="1"/>')
        parts.append(f'<text x="{x:.1f}" y="{height - PAD_B + 12}" fill="#7f96ad" '
                     f'text-anchor="middle">{t}</text>')
    parts.append(f'<text x="{PAD_L}" y="14" fill="#9fb6c9">time (steps of '
                 f'{_escape(sim.timescale_text)})</text>')
    for row, sig in enumerate(chosen):
        y0 = PAD_T + row * H1
        parts.append(f'<text x="4" y="{y0 + 11}" fill="#c9dbe8">{_escape(sig.path.split(".")[-1])}'
                     f'</text>')
        parts.append(f'<text x="4" y="{y0 + 21}" fill="#5d7387" font-size="8">{sig.spec.width}b '
                     f'{sig.spec.kind}</text>')
        _trace(parts, sig, y0, plot_w, tmax)
    parts.append("</svg>")
    return "".join(parts)


def _ticks(tmax: int) -> list:
    step = max(1, 10 ** max(0, len(str(tmax)) - 2))
    return [t for t in range(0, tmax + step, step)][:40]


def _trace(parts: list, sig, y0: int, plot_w: int, tmax: int):
    events = sig.events

    def px(t):
        return 64 + plot_w * t / tmax

    if sig.spec.width == 1:
        hi, lo = y0 + 4, y0 + 18
        d = []
        for i, (t, value) in enumerate(events):
            high = value.bits == 1 and not value.undefined
            x, y = px(t), hi if high else lo
            x_end = px(events[i + 1][0]) if i + 1 < len(events) else px(tmax)
            d.append(f"M{x:.1f},{y:.1f} L{x_end:.1f},{y:.1f}")
            nxt = events[i + 1][1] if i + 1 < len(events) else value
            if nxt.bits != value.bits:
                d.append(f"M{x_end:.1f},{hi if nxt.bits == 1 and not nxt.undefined else lo:.0f}")
        parts.append(f'<path d="{" ".join(d)}" fill="none" stroke="#4dd08a" stroke-width="1.6"/>')
        for t, value in events:
            if value.z:
                x, x_end = px(t), px(_next_time(events, t, tmax))
                parts.append(f'<rect x="{x:.1f}" y="{(hi + lo) / 2 - 1:.0f}" '
                             f'width="{max(x_end - x, 1):.1f}" height="2" fill="#5d7387"/>')
            elif value.x:
                x, x_end = px(t), px(_next_time(events, t, tmax))
                parts.append(f'<rect x="{x:.1f}" y="{lo - 6}" width="{max(x_end - x, 2):.1f}" '
                             f'height="12" fill="#2b4257"/>')
        return
    # bus: value boxes between changes
    for i, (t, value) in enumerate(events):
        x = px(t)
        x_end = px(events[i + 1][0]) if i + 1 < len(events) else px(tmax)
        if x_end - x < 2:
            continue
        label = "x" if value.undefined else f"{value.bits:x}"
        parts.append(f'<rect x="{x:.1f}" y="{y0 + 5}" width="{x_end - x - 1:.1f}" height="12" '
                     f'fill="#173049" stroke="#4dd08a" stroke-width="0.8"/>')
        parts.append(f'<text x="{x + 2:.1f}" y="{y0 + 14}" fill="#c9dbe8" font-size="9">'
                     f'{_escape(label)}</text>')


def _next_time(events, t, tmax):
    for nt, _v in events:
        if nt > t:
            return nt
    return tmax
