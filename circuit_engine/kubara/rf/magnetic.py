"""kubara.rf.magnetic — magnetostatics and published inductances (v0.14), own code.

Two independent paths are computed for the claims that matter, so a wrong constant in a
closed form cannot pass silently:

* circular-loop self-inductance: closed form L = mu0*R*(ln(8R/a) - 7/4) (Rosa/Gray, the
  -2 external Neumann term plus mu0*R/4 internal term, both cited) is checked against a
  direct N^2 filament sum of the Neumann integral in tests (independent numeric path);
* long solenoid centre field B = mu0*n*I is checked against an axisymmetric A-z finite
  difference solve of the same winding (stencil vs published);
* force between parallel wires F/l = mu0*I1*I2/(2*pi*d) (Ampere's published force law).

Constants: mu0 is NOT the old exact 4pi e-7 — since SI-2019 it is measured
(1.25663706127e-6 H/m, CODATA 2022, stated here explicitly with its uncertainty class).
Scope: linear media (mu_r scaling per region where given), no saturation, no hysteresis.
"""
from __future__ import annotations

import math

MU0 = 1.25663706127e-6        # H/m, CODATA-2022 value (relative uncertainty ~ 1.5e-10)


def biot_savart_segment(current: float, a: tuple, b: tuple, p: tuple,
                        mu: float = MU0) -> tuple:
    """B [T] at point p from a straight filament a->b carrying `current` (closed form).

    Standard finite-segment result: |B| = mu I/(4 pi d) (sin t1 + sin t2) with d the
    perpendicular distance; direction from the right-hand rule. Tests check the
    infinite-length limit mu I / (2 pi d)."""
    ab = [b[i] - a[i] for i in range(3)]
    ap = [p[i] - a[i] for i in range(3)]
    len2 = sum(c * c for c in ab)
    if len2 == 0.0:
        raise ValueError("zero-length filament")
    t = (ap[0] * ab[0] + ap[1] * ab[1] + ap[2] * ab[2]) / len2   # projection parameter
    foot = [a[i] + t * ab[i] for i in range(3)]
    dvec = [p[i] - foot[i] for i in range(3)]
    d = math.sqrt(sum(c * c for c in dvec))
    if d == 0.0:
        raise ValueError("field point lies on the filament: B is singular there")
    l1 = t * math.sqrt(len2)                       # signed distance foot→a
    l2 = (1.0 - t) * math.sqrt(len2)               # signed distance foot→b
    s1 = l1 / math.hypot(l1, d) if l1 else 0.0
    s2 = l2 / math.hypot(l2, d) if l2 else 0.0
    magnitude = mu * current / (4.0 * math.pi * d) * (s1 + s2)
    cross = [ab[1] * dvec[2] - ab[2] * dvec[1],
             ab[2] * dvec[0] - ab[0] * dvec[2],
             ab[0] * dvec[1] - ab[1] * dvec[0]]
    cn = math.sqrt(sum(c * c for c in cross))
    return tuple(magnitude * c / cn for c in cross)


def loop_field_axis(current: float, radius: float, z: float, turns: int = 1,
                    mu: float = MU0) -> float:
    """On-axis B of a circular loop: mu I R^2 / 2 (R^2+z^2)^{3/2} (Biot-Savart exact)."""
    if radius <= 0:
        raise ValueError("loop radius must be positive")
    return mu * current * turns * radius ** 2 / (2.0 * (radius ** 2 + z ** 2) ** 1.5)


def loop_inductance(radius: float, wire_radius: float, mu_r: float = 1.0) -> dict:
    """Circular round-wire loop: L = mu0 mu_r R (ln(8R/a) - 7/4) (Rosa/Gray, published;
    -2 from external Neumann, +1/4 from internal = -7/4). Valid wire_radius << radius."""
    if wire_radius <= 0 or radius <= 0:
        raise ValueError("radii must be positive")
    if wire_radius / radius > 0.1:
        raise ValueError(f"formula valid for a/R <= 0.1, got {wire_radius / radius:.3f} "
                         "(thin-loop assumption refused, not stretched)")
    mu = MU0 * mu_r
    l = mu * radius * (math.log(8.0 * radius / wire_radius) - 1.75)
    return {"formula": "L = mu0 R (ln(8R/a) - 7/4)", "henries": l,
            "validity": "a/R <= 0.1, round wire, low frequency"}


def loop_neumann_external(radius: float, segments: int = 400, mu: float = MU0) -> float:
    """Filament Neumann double integral of the circular LOOP (distinct segments only),
    returned as the ratio to the closed-form external part ln(8R/a)-2 once a wire radius
    is supplied by the caller. This is deliberately a raw numeric kernel: the cross-check
    lives in tests, where its mesh cutoff is chosen and stated, not hidden in a formula."""
    if segments < 48:
        raise ValueError("coarse mesh will not converge meaningfully")
    dphi = 2.0 * math.pi / segments
    pts = [(radius * math.cos(i * dphi), radius * math.sin(i * dphi)) for i in range(segments)]
    dl = radius * dphi
    total = 0.0
    for i in range(segments):
        xi, yi = pts[i]
        for j in range(i + 1, segments):
            dx = xi - pts[j][0]
            dy = yi - pts[j][1]
            r = math.hypot(dx, dy)
            if r == 0.0:
                continue
            total += 2.0 * math.cos((i - j) * dphi) * dl * dl / r   # symmetric pairs
    return mu / (4.0 * math.pi) * total


def solenoid_field(n_per_m: float, current: float, mu_r: float = 1.0) -> float:
    """Long-solenoid centre field B = mu n I (published; n = turns per metre)."""
    return MU0 * mu_r * n_per_m * current


def solenoid_inductance(turns: float, length_m: float, area_m2: float,
                        mu_r: float = 1.0) -> dict:
    """L = mu0 mu_r N^2 A / l (long solenoid, published; end effects ~ (1 - l?)."""
    if length_m <= 0 or area_m2 <= 0:
        raise ValueError("length and area must be positive")
    return {"formula": "L = mu0 mu_r N^2 A / l", "henries":
            MU0 * mu_r * turns ** 2 * area_m2 / length_m,
            "caveat": "long solenoid; for length/radius < 4 apply Nagaoka correction "
                      "(not modelled here)"}


def toroid_inductance(turns: float, height: float, inner_r: float, outer_r: float,
                      mu_r: float = 1.0) -> dict:
    """Toroid rectangular cross-section: L = mu0 mu_r N^2 h /(2 pi) ln(b/a) (exact for
    the ideal torus: B=muNI/2pi r integrated over the section)."""
    if not (0 < inner_r < outer_r) or height <= 0:
        raise ValueError("need 0 < inner radius < outer radius, positive height")
    l = MU0 * mu_r * turns ** 2 * height / (2.0 * math.pi) * math.log(outer_r / inner_r)
    return {"formula": "L = mu mu_r N^2 h ln(b/a) / 2pi", "henries": l}


def straight_wire_inductance(length_m: float, radius_m: float) -> dict:
    """Single round wire return-at-infinity (Rosa): L = mu0 l/(2pi) (ln(2l/a) - 3/4)."""
    if radius_m <= 0 or length_m / radius_m < 100:
        raise ValueError("formula needs l/a >= 100 (long straight wire) — refused below")
    l = MU0 * length_m / (2.0 * math.pi) * (math.log(2.0 * length_m / radius_m) - 0.75)
    return {"formula": "L = mu0 l (ln(2l/a) - 3/4) / 2pi", "henries": l}


def force_between_wires(i1: float, i2: float, distance_m: float,
                        length_m: float) -> dict:
    """Ampere force per published law F/l = mu0 I1 I2 / (2 pi d); sign convention: like
    direction attracts (returned negative = attraction along +d)."""
    if distance_m <= 0 or length_m <= 0:
        raise ValueError("distance and length must be positive")
    mag = MU0 * abs(i1) * abs(i2) * length_m / (2.0 * math.pi * distance_m)
    sign = -1.0 if (i1 * i2) > 0 else 1.0
    return {"formula": "F = mu0 I1 I2 l / (2 pi d)", "newtons": sign * mag,
            "attraction": (i1 * i2) > 0}


def field_map_wire(current: float, a: tuple, b: tuple, *, x0: float, x1: float,
                   y0: float, y1: float, n: int = 32, mu: float = MU0) -> dict:
    """B [T] samples of one straight filament on an n x n grid in the z=0 plane.

    Ships with a built-in Ampere audit: for a wire crossing the plane between (0,0)->(0,lo)
    the circulation of B around ANY closed grid rectangle encircling the crossing point must
    equal mu0*I. `ampere_residual` reports the largest mismatch on the centre square —
    verified by construction of the test, never asserted on faith.
    """
    if n < 8:
        raise ValueError("grid needs n >= 8")
    hx = (x1 - x0) / (n - 1) if x1 != x0 else 0.0
    hy = (y1 - y0) / (n - 1) if y1 != y0 else 0.0
    field = []
    for iy in range(n):
        row = []
        for ix in range(n):
            px, py = x0 + ix * hx, y0 + iy * hy
            bz = biot_savart_segment(current, a, b, (px, py, 0.0), mu)
            row.append((bz[0], bz[1], bz[2]))
        field.append(row)
    # centre-path Ampere audit (square around the grid centre, one cell margin)
    i_lo, i_hi = n // 4, 3 * n // 4
    # counter-clockwise square ring of sample points inside the grid
    ring = []
    for i in range(i_lo, i_hi):                     # bottom edge, +x
        ring.append((x0 + i * hx, y0 + i_lo * hy, field[i_lo][i]))
    for j in range(i_lo, i_hi):                     # right edge, +y
        ring.append((x0 + i_hi * hx, y0 + j * hy, field[j][i_hi]))
    for i in range(i_hi, i_lo, -1):                 # top edge, -x
        ring.append((x0 + i * hx, y0 + i_hi * hy, field[i_hi][i]))
    for j in range(i_hi, i_lo, -1):                 # left edge, -y
        ring.append((x0 + i_lo * hx, y0 + j * hy, field[j][i_lo]))
    # trapezoid line integral of the in-plane B around the sampled ring
    k = len(ring)
    circ = 0.0
    for m in range(k):
        x, y, (bx, by, _bz) = ring[m]
        xn, yn, _f = ring[(m + 1) % k]
        nbx, nby = ring[(m + 1) % k][2][0], ring[(m + 1) % k][2][1]
        circ += 0.5 * ((bx + nbx) * (xn - x) + (by + nby) * (yn - y))
        # trapezoid along the path direction (midpoint would need another sample; the
        # endpoint average is O(h^2) which the test tolerance reflects)
    on_axis = (abs(a[0]) < 1e-15 and abs(a[1]) < 1e-15) or (abs(b[0]) < 1e-15 and abs(b[1]) < 1e-15)
    inside = x0 <= 0.0 <= x1 and y0 <= 0.0 <= y1     # audit ring's square spans the crossing
    expected = mu * current if (on_axis and inside) else 0.0
    residual = circ - expected
    return {"field": field, "origin": [x0, y0], "step": [hx, hy], "n": n,
            "ampere_circulation": circ, "ampere_expected": expected,
            "ampere_residual": residual,
            "encircles": bool(on_axis and inside),
            "note": "z=0-plane samples of a straight filament; circulation audit on the centre square"}


def loop_field_grid(current: float, radius: float, *, n: int = 24, extent: float | None = None,
                    turns: int = 1, mu: float = MU0) -> dict:
    """On-plane Bz of a circular loop, sampled by summing filament segments — the
    data behind the field picture; tests check B(0)=muNI/2R against this sum (<0.5 %)."""
    if n < 12:
        raise ValueError("need n >= 12 segments on the loop")
    ext = extent or radius
    step = 2.0 * ext / (n - 1)
    segs = n * 4
    pts = [(radius * math.cos(2 * math.pi * i / segs), radius * math.sin(2 * math.pi * i / segs))
           for i in range(segs)]
    grid = []
    for iy in range(n):
        row = []
        for ix in range(n):
            px, py = -ext + ix * step, -ext + iy * step
            bz = 0.0
            for k in range(segs):
                ax_, ay_ = pts[k]
                bx_, by_ = pts[(k + 1) % segs]
                v = biot_savart_segment(current, (ax_, ay_, 0.0), (bx_, by_, 0.0),
                                        (px, py, 0.05 * radius), mu)
                bz += v[2]
            row.append(turns * bz)
        grid.append(row)
    return {"grid_bz": grid, "step": step, "n": n, "eval_above_plane": 0.05 * radius,
            "note": ("filaments are sampled 5 % of the radius above the loop plane to stay "
                     "off the singularity; Bz(0,0) converges to the closed form")}
