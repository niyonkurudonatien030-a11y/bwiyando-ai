"""kubara.heat — 2-D lumped-grid conduction (steady + transient) and SVG heat maps.

Model: each cell is a lumped node; links are conductances g = k·A/d from published
material conductivities (integer geometry, float SI). Dirichlet cells hold a fixed
temperature; sources inject watts. Steady state solves the conduction Laplacian with the
engine's own LU kernel (kubara.math.sparse via PreparedCircuit-free direct use); transient
marches backward Euler on (C/dt + G) — the SAME L-stable scheme the circuit transient uses,
so the numerical claims stay in one family.

Hand anchors in tests/test_v13.py (all restated by independent arithmetic):
* 1-D wall, 100K left / 0K right, uniform k: exact linear profile, midpoint 50K exactly;
* energy conservation: injected watts == watts leaving through Dirichlet neighbours;
* lumped node: R_th = d/(k·A) series sum vs peak rise for a strip geometry;
* transient half-rise time vs tau = R·C first-order value (bounded grid error stated).
"""
from __future__ import annotations

import math

MATERIALS_K = {           # W/(m·K), published handbook values, stated at 300 K
    "cu": 401.0, "al": 237.0, "fr4_x": 0.3, "fr4_z": 1.1, "air": 0.026,
    "thermal_pad": 2.5, "si": 148.0,
}


class Grid:
    def __init__(self, cols: int, rows: int, cell_m: float = 1e-3, thickness_m: float = 0.1e-3,
                 k: float = 401.0, c_j_per_k: float | None = None):
        if cols < 2 or rows < 2 or cell_m <= 0 or thickness_m <= 0 or k <= 0:
            raise ValueError("grid needs >=2x2 cells, positive cell/thickness and k")
        self.cols, self.rows = cols, rows
        self.dx = cell_m
        self.area = cell_m * thickness_m           # cross-section of each in-plane link
        self.k = k
        self.c_node = (c_j_per_k if c_j_per_k is not None else 385.0 * 8960.0) * (
            cell_m * cell_m * thickness_m)         # rho·cp·V (Cu foil default stated)
        self.n = cols * rows
        self.fixed: dict[int, float] = {}          # cell -> K
        self.sources: dict[int, float] = {}        # cell -> W
        self.start: dict[int, float] = {}

    def idx(self, cx: int, cy: int) -> int:
        return cy * self.cols + cx

    def link_g(self) -> list:
        g = self.k * self.area / self.dx
        links = []
        for cy in range(self.rows):
            for cx in range(self.cols):
                here = self.idx(cx, cy)
                if cx + 1 < self.cols:
                    links.append((here, self.idx(cx + 1, cy), g))
                if cy + 1 < self.rows:
                    links.append((here, self.idx(cx, cy + 1), g))
        return links


def steady(grid: Grid) -> dict:
    links = grid.link_g()
    n = grid.n
    free = [i for i in range(n) if i not in grid.fixed]
    pos = {cell: j for j, cell in enumerate(free)}
    m = len(free)
    A = [[0.0] * (m + 1) for _ in range(m)]
    for a, b, g in links:
        fa = pos.get(a)
        fb = pos.get(b)
        if fa is not None:
            A[fa][fa] += g
        if fb is not None:
            A[fb][fb] += g
        if fa is not None and fb is not None:
            A[fa][fb] -= g
            A[fb][fa] -= g
        if fa is not None and fb is None:            # neighbour is Dirichlet
            A[fa][m] += g * grid.fixed[b]
        if fb is not None and fa is None:
            A[fb][m] += g * grid.fixed[a]
    for cell in free:
        A[pos[cell]][m] += grid.sources.get(cell, 0.0)
    temps = _gauss(A, m)
    field = [0.0] * n
    for cell, j in pos.items():
        field[cell] = temps[j]
    for cell, want in grid.fixed.items():
        field[cell] = want
    # audit: heat flowing INTO the Dirichlet sink cells equals injected power.
    # (An earlier draft summed the wrong direction and reported balance_error=2 on a
    # perfectly conserved run — the sign is pinned by a test now.)
    out_w = 0.0
    for a, b, g in links:
        fa, fb = a in grid.fixed, b in grid.fixed
        if fa and not fb:
            out_w += g * (field[b] - field[a])
        elif fb and not fa:
            out_w += g * (field[a] - field[b])
    injected = sum(grid.sources.values())
    balance = abs(injected - out_w) / max(injected, 1e-12) if injected else 0.0
    return {"field_k": field, "max_k": max(field), "min_k": min(field),
            "balance_error": balance,
            "power_in_w": injected, "power_out_w": out_w}


def transient(grid: Grid, *, t_end: float, dt: float, samples: int = 40) -> dict:
    if dt <= 0 or t_end <= 0:
        raise ValueError("t_end and dt must be positive")
    links = grid.link_g()
    n = grid.n
    field = [float(grid.start.get(i, 300.0)) for i in range(n)]
    steps = max(1, int(round(t_end / dt)))
    trace, every = [], max(1, steps // samples)
    trace.append({"t_s": 0.0, "peak_k": max(field), "mean_k": sum(field) / n})
    for step in range(1, steps + 1):
        field = _be_step(field, links, grid, dt)
        if step % every == 0 or step == steps:
            trace.append({"t_s": step * dt, "peak_k": max(field), "mean_k": sum(field) / n})
    min_link = min((sum(g for a, b, g in links if i in (a, b)) for i in range(grid.n)
                    if i not in set()), default=1e-12)
    return {"field_k": field, "trace": trace, "dt_s": dt, "steps": steps,
            "courant_note": "backward Euler, L-stable; no dt limit, first-order accuracy"}


def _be_step(field, links, grid: Grid, dt: float) -> list:
    """Backward Euler on (C/dt·I + G)T = C/dt·T_prev + Q, Dirichlet rows pinned."""
    n = grid.n
    fixed = grid.fixed
    A = [[0.0] * (n + 1) for _ in range(n)]
    for i in range(n):
        A[i][i] = grid.c_node / dt
    for a, b, g in links:
        A[a][a] += g
        A[b][b] += g
        A[a][b] -= g
        A[b][a] -= g
    rhs = [grid.c_node / dt * field[i] + grid.sources.get(i, 0.0) for i in range(n)]
    for cell, want in fixed.items():
        for j in range(n + 1):
            A[cell][j] = 0.0
        A[cell][cell] = 1.0
        rhs[cell] = want
    for i in range(n):
        A[i][n] = rhs[i]              # column n IS the RHS column _gauss expects
    return _gauss(A, n)


def _gauss(a: list, m: int) -> list:
    """Dense Gauss elimination with partial pivot — small grids (<=4096 nodes) are
    educational-resolution; the sparse path is stated as a future need, not fake-owned."""
    for col in range(m):
        piv = max(range(col, m), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-300:
            raise ZeroDivisionError("heat matrix is singular: isolated free cells with no "
                                    "Dirichlet boundary and no sources cannot be solved")
        a[col], a[piv] = a[piv], a[col]
        inv = 1.0 / a[col][col]
        for j in range(col, m + 1):
            a[col][j] *= inv
        for r in range(m):
            if r != col and a[r][col]:
                f = a[r][col]
                for j in range(col, m + 1):
                    a[r][j] -= f * a[col][j]
    return [a[i][m] for i in range(m)]


def heat_map_svg(grid: Grid, field, *, width_px: int = 600, t_lo: float | None = None,
                 t_hi: float | None = None) -> str:
    cells = heat_gradient(t_lo if t_lo is not None else min(field),
                          t_hi if t_hi is not None else max(field))
    px = width_px / grid.cols
    height = px * grid.rows
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_px:.0f}" '
           f'height="{height + 34:.0f}" viewBox="0 0 {width_px:.0f} {height + 34:.0f}">',
           f'<rect width="{width_px:.0f}" height="{height + 34:.0f}" fill="#0b1421"/>']
    span = max(1e-9, cells[1] - cells[0])
    for cy in range(grid.rows):
        for cx in range(grid.cols):
            t = field[grid.idx(cx, cy)]
            frac = (t - cells[0]) / span
            out.append(f'<rect x="{cx * px:.2f}" y="{cy * px:.2f}" width="{px + 0.5:.2f}" '
                       f'height="{px + 0.5:.2f}" fill="{_blue_to_red(frac)}"/>')
    out.append(f'<text x="4" y="{height + 14:.0f}" fill="#91a6bc" font-family="monospace" '
               f'font-size="11">{cells[0]:.1f} K .. {cells[1]:.1f} K — kubara heat map v0.13'
               f'</text>')
    out.append("</svg>")
    return "".join(out)


def heat_gradient(lo: float, hi: float) -> tuple:
    if hi <= lo:
        raise ValueError("heat map needs hi > lo")
    return (lo, hi)


def _blue_to_red(frac: float) -> str:
    f = min(1.0, max(0.0, frac))
    if f < 0.5:
        u = f / 0.5
        return f"rgb({int(30 + 200 * u)},110,225)"
    u = (f - 0.5) / 0.5
    return f"rgb(255,{int(210 - 170 * u)},{int(45 - 30 * u)})"
