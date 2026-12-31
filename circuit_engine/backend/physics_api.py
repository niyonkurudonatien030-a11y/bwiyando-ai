"""Kubara physics API (v0.13): noise, heat (with heat map), mechanics, Z0/parasitics."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from kubara.core.errors import KubaraError

router = APIRouter(prefix="/api/physics", tags=["physics"])


def _guard(action):
    try:
        return action()
    except (KubaraError, ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health() -> dict:
    return {"ok": True, "capability": "physics",
            "modules": ["noise(J+shot)", "heat(2D grid steady+transient + SVG map)",
                        "mech(Euler-Bernoulli/buckling/thermal/freq/bow)",
                        "parasitics(trace RLC from routed geometry)"],
            "not_modelled": ["1/f noise", "MOS/BJT noise", "skin effect", "FEM solids"]}


class NoiseRequest(BaseModel):
    netlist: str = Field(min_length=8, max_length=200000)
    probes: list[str] = Field(default_factory=lambda: ["V(OUT)"], max_length=8)
    start: float = Field(gt=0)
    stop: float
    points: int = Field(default=140, ge=8, le=600)
    temperature_k: float = Field(300.0, gt=1, lt=1000)


@router.post("/noise")
def route_noise(request: NoiseRequest) -> dict:
    from kubara.noise import noise_analysis
    return _guard(lambda: noise_analysis(request.netlist, probes=request.probes,
                                         start=request.start, stop=request.stop,
                                         points=request.points,
                                         temperature_k=request.temperature_k))


class HeatRequest(BaseModel):
    cols: int = Field(8, ge=2, le=48)
    rows: int = Field(8, ge=2, le=48)
    power_w: float = Field(1.0, ge=0, le=1000)
    k: float = Field(401.0, gt=0, le=10000)
    boundary_k: float = Field(300.0, gt=1, lt=1500)


@router.post("/heat")
def route_heat(request: HeatRequest) -> dict:
    from kubara.heat import Grid, heat_map_svg, steady
    def action():
        g = Grid(cols=request.cols, rows=request.rows, k=request.k)
        for c in range(g.cols):
            for r in range(g.rows):
                if c in (0, g.cols - 1) or r in (0, g.rows - 1):
                    g.fixed[g.idx(c, r)] = request.boundary_k
        g.sources[g.idx(g.cols // 2, g.rows // 2)] = request.power_w
        r = steady(g)
        return {"peak_k": r["max_k"], "balance_error": r["balance_error"],
                "csv_rows": [[round(v, 4) for v in r["field_k"][i*g.cols:(i+1)*g.cols]]
                             for i in range(g.rows)],
                "svg": heat_map_svg(g, r["field_k"])}
    return _guard(action)


class MechRequest(BaseModel):
    case: str
    load_n: float = 10.0
    length_m: float = Field(0.1, gt=0)
    b_m: float = Field(0.02, gt=0)
    h_m: float = Field(0.002, gt=0)
    material: str = "steel"
    delta_t_k: float = 40.0


@router.post("/mech")
def route_mech(request: MechRequest) -> dict:
    from kubara.mech import (cantilever_freq_hz, cantilever_tip, euler_buckling, pcb_bow,
                             simply_supported_mid, thermal_stress)
    def action():
        table = {
            "cantilever": lambda: cantilever_tip(request.load_n, request.length_m,
                                                 request.b_m, request.h_m, request.material),
            "simply-supported": lambda: simply_supported_mid(request.load_n, request.length_m,
                                                             request.b_m, request.h_m,
                                                             request.material),
            "buckling": lambda: euler_buckling(request.load_n, request.length_m,
                                               request.b_m, request.h_m, request.material),
            "thermal": lambda: thermal_stress(request.delta_t_k, request.material),
            "freq": lambda: cantilever_freq_hz(request.length_m, request.b_m,
                                               request.h_m, request.material),
            "bow": lambda: pcb_bow(request.delta_t_k, request.h_m, request.b_m, 0.0),
        }
        if request.case not in table:
            raise ValueError(f"unknown case '{request.case}'; have {sorted(table)}")
        return table[request.case]()
    return _guard(action)
