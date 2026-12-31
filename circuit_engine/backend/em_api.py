"""Kubara EM API (v0.14): magnetostatics, lines/Touchstone, bounce, xmodal, antenna, SI, EMC."""
from __future__ import annotations

import cmath
import math

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from kubara.core.errors import KubaraError

router = APIRouter(prefix="/api/em", tags=["em"])


def _guard(action):
    try:
        return action()
    except (KubaraError, ValueError, KeyError, ZeroDivisionError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health() -> dict:
    return {"ok": True, "capability": "em",
            "modules": ["magnetostatics(rosa/neumann-checked)", "touchstone S1P rw",
                        "bounce exact ladder", "coupled-line modal (TEM identity)",
                        "antennas(published constants)", "si budgets", "emc forms"],
            "open": ["xtalk FDTD directional calibration", "absolute Bethe SE",
                     "lossy S-Parameter sweeps beyond exponential attenuation"]}


class Loop(BaseModel):
    radius_m: float = Field(gt=0, le=1)
    wire_radius_m: float = Field(gt=0, le=0.05)
    current_a: float = Field(default=1.0, ge=-1000, le=1000)


@router.post("/loop")
def route_loop(b: Loop) -> dict:
    from kubara.rf.magnetic import loop_inductance, loop_field_axis
    return _guard(lambda: {**loop_inductance(b.radius_m, b.wire_radius_m),
                           "b_centre_t": loop_field_axis(b.current_a, b.radius_m, 0.0)})


class Coil(BaseModel):
    turns: float = Field(gt=0, le=1e6)
    length_m: float = Field(gt=1e-4, le=2)
    radius_m: float = Field(gt=1e-4, le=0.5)


@router.post("/solenoid")
def route_solenoid(b: Coil) -> dict:
    from kubara.rf.magnetic import solenoid_field, solenoid_inductance
    area = math.pi * b.radius_m ** 2
    return _guard(lambda: {"b_t_per_a": solenoid_field(b.turns / b.length_m, 1.0),
                           **solenoid_inductance(b.turns, b.length_m, area)})


class Line(BaseModel):
    z0: float = Field(50.0, gt=1, lt=1000)
    length_m: float = Field(0.1, gt=0, le=1000)
    vp: float = Field(2e8, gt=1e6, le=3e8)
    zload: float = Field(75.0, gt=0, le=5000)
    start_hz: float = Field(1e8, gt=0)
    stop_hz: float = Field(2e9, gt=0)
    points: int = Field(64, ge=4, le=512)


@router.post("/line-s1p")
def route_line_s1p(b: Line) -> dict:
    from kubara.rf.bounce import rho
    from kubara.rf.network import transmission_line as tline
    from kubara.rf.touchstone import parse, write_s1p
    def action():
        if not b.start_hz < b.stop_hz:
            raise ValueError("start < stop")
        g = rho(b.zload, b.z0)
        vf = b.vp / 299792458.0
        lo, hi = math.log10(b.start_hz), math.log10(b.stop_hz)
        freqs = [10 ** (lo + (hi - lo) * i / (b.points - 1)) for i in range(b.points)]
        vals = [g * cmath.exp(-2 * tline(b.z0, b.length_m, f, velocity_factor=vf))
                for f in freqs]
        doc = write_s1p(freqs, vals)
        back = parse(doc)                      # self-audit: re-read what was written
        return {"touchstone": doc, "points": len(back["sweep"]),
                "readback_matches": all(abs(a[1][0] - c) < 2e-9 for a, c in
                                        zip(back["sweep"], vals)),
                "gamma": g}
    return _guard(action)


class Bounce(BaseModel):
    vs: float = Field(1.0, ge=-100, le=100)
    source_z: float = Field(25.0, gt=0)
    line_z0: float = Field(50.0, gt=1, lt=1000)
    load_open: bool = True
    load_z: float = Field(75.0, gt=0)
    t_delay_s: float = Field(1e-9, gt=0)
    t_end_s: float = Field(8e-9, gt=0)


@router.post("/bounce")
def route_bounce(b: Bounce) -> dict:
    from kubara.rf.bounce import step_response
    def action():
        load = float("inf") if b.load_open else b.load_z
        r = step_response(b.vs, b.source_z, b.line_z0, load, b.t_delay_s,
                          t_end=b.t_end_s, samples=800)
        return {"rho_source": r["events"]["rho_source"], "rho_load": r["events"]["rho_load"],
                "steady_v": r["steady_load_v"], "theory_v": r["theory_steady_v"],
                "samples_t_s": r["time_s"][:120], "v_load": r["v_load"][:120]}
    return _guard(action)


class XModes(BaseModel):
    l0: float = Field(2.5e-7, gt=0)
    l_m: float = Field(1e-7)
    c0: float = Field(1e-10, gt=0)
    c_m: float = Field(4e-11)
    length_m: float = Field(0.1, gt=0, le=1000)


@router.post("/coupled-modes")
def route_xmodes(b: XModes) -> dict:
    from kubara.rf.xtalk import coupled_line_modes
    return _guard(lambda: coupled_line_modes(l0=b.l0, l_m=b.l_m, c0=b.c0, c_m=b.c_m,
                                             length=b.length_m))


class Antenna(BaseModel):
    freq_hz: float = Field(2.45e9, gt=1e4, lt=1e11)


@router.post("/antenna")
def route_antenna(b: Antenna) -> dict:
    from kubara.rf.antenna import (dipole_half_length, fspl_db, half_wave_pattern,
                                   half_wave_beamwidth_deg)
    def action():
        half = dipole_half_length(b.freq_hz)
        pattern = [(th, half_wave_pattern(th)) for th in range(1, 180, 2)]
        return {**half, "fspl_1m_db": fspl_db(1.0, b.freq_hz),
                "beamwidth_deg": half_wave_beamwidth_deg(), "pattern": pattern[:40]}
    return _guard(action)
