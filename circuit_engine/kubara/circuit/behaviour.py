"""Behavioural (macro-model) devices: op-amp, NE555 timer, CMOS logic gate, DC motor.

One base class does the MNA work for all four.  A device states two functions of its
terminal voltages ``v`` and internal states ``s``:

    currents(v, s)  current leaving each node into the device  [A]
    rates(v, s)     ds/dt

Internal states are extra MNA unknowns, so they are solved together with the network:
``rates = 0`` at DC, an implicit integration rule in transient and ``j*w*s`` in AC.
The Jacobian is taken by central differences.  Its accuracy only affects how fast
Newton converges: the stamped residual is exactly the device equations.

These are typical-value teaching models.  They are not vendor SPICE macromodels.
"""
from __future__ import annotations

import math

from .devices import Element

__all__ = ["BehaviouralElement", "OpAmp", "Timer555", "LogicGate", "DCMotor"]


def _soft(x: float, d: float) -> float:
    """Smooth max(x, 0)."""
    root = math.sqrt(x * x + d * d)
    return 0.5 * (x + root) if x >= 0 else 0.5 * d * d / (root - x)


def _sig(x: float) -> float:
    """Logistic function that cannot overflow."""
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-min(x, 700.0)))
    e = math.exp(max(x, -700.0))
    return e / (1.0 + e)


def _limit(volts: float, r_out: float, i_max: float) -> float:
    """Output current of a source with series resistance and a current limit."""
    u = volts / (r_out * i_max)
    return i_max * (math.tanh(u) + 1e-4 * u)


class BehaviouralElement(Element):
    nonlinear = True
    dynamic = True
    state_names: tuple = ()
    state_scale: tuple = ()       # time constant used to scale the DC row of each state
    rule = "euler"                # "euler" (L-stable) or "method" (follow the analysis)

    def __init__(self, name, nodes, params: dict):
        super().__init__(name, list(nodes))
        self.p = params
        self.rows: list[int] = []
        self.s0 = [0.0] * len(self.state_names)
        self.f0 = [0.0] * len(self.state_names)
        #: nodes this device biases itself, so a net with only this pin on it is legal
        self.open_ok: set = set()
        self._h, self._method = 1.0, "euler"
        self.resolve_slew = False     # only a transient step short enough can see slewing

    # -- device equations -------------------------------------------------
    def currents(self, v: list, s: list) -> list:
        raise NotImplementedError

    def rates(self, v: list, s: list) -> list:
        return []

    # -- MNA plumbing -----------------------------------------------------
    def allocate(self, system) -> None:
        self.rows = [system.reserve(f"{self.name}:{n}", self) for n in self.state_names]

    def _unpack(self, x: list):
        v = [0.0 if node == 0 else x[node - 1] for node in self.nodes]
        s = [x[row - 1] for row in self.rows]
        return v, s

    def _jacobian(self, func, v: list, s: list):
        z = list(v) + list(s)
        n = len(v)
        columns = []
        for k in range(len(z)):
            d = 1e-7 * max(1.0, abs(z[k]))
            if k < n and self.nodes[k] == 0:
                columns.append(None)
                continue
            up, dn = list(z), list(z)
            up[k] += d
            dn[k] -= d
            hi, lo = func(up[:n], up[n:]), func(dn[:n], dn[n:])
            columns.append([(a - b) / (2.0 * d) for a, b in zip(hi, lo)])
        return columns

    def _stamp_equations(self, system, x: list, func) -> None:
        """Newton companion of ``func(v, s) = [node currents..., state residuals...]``."""
        v, s = self._unpack(x)
        f = func(v, s)
        jac = self._jacobian(func, v, s)
        cols = [node for node in self.nodes] + self.rows
        z = v + s
        targets = [node for node in self.nodes] + self.rows
        for i, row in enumerate(targets):
            if not row:
                continue
            const = f[i]
            for k, col in enumerate(cols):
                if jac[k] is None or not col:
                    continue
                g = jac[k][i]
                if g:
                    system.add(row, col, g)
                    const -= g * z[k]
            system.add_rhs(row, -const)

    def stamp_iterative(self, system, x: list) -> None:
        self.resolve_slew = False

        def f(v, s):
            r = self.rates(v, s)
            return self.currents(v, s) + [-tau * rate for tau, rate in zip(self.state_scale, r)]
        self._stamp_equations(system, x, f)

    def stamp_transient(self, system, x, h, method) -> None:
        self._h, self._method = h, method
        self.resolve_slew = self._slew_visible(h)
        trap = self.rule == "method" and method == "trap"

        def f(v, s):
            r = self.rates(v, s)
            if trap:
                res = [a - a0 - 0.5 * h * (k + k0) for a, a0, k, k0 in zip(s, self.s0, r, self.f0)]
            else:
                res = [a - a0 - h * k for a, a0, k in zip(s, self.s0, r)]
            return self.currents(v, s) + res
        self._stamp_equations(system, x, f)

    def _slew_visible(self, h: float) -> bool:
        return False

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        self.resolve_slew = False
        v, s = self._unpack(bias)

        def f(vv, ss):
            return self.currents(vv, ss) + [-k for k in self.rates(vv, ss)]
        jac = self._jacobian(f, v, s)
        cols = list(self.nodes) + self.rows
        targets = list(self.nodes) + self.rows
        for i, row in enumerate(targets):
            if not row:
                continue
            for k, col in enumerate(cols):
                if jac[k] is not None and col and jac[k][i]:
                    system.add(row, col, jac[k][i])
        for row in self.rows:
            system.add(row, row, 1j * omega)

    # -- history -----------------------------------------------------------
    def begin_transient(self, x: list) -> None:
        v, s = self._unpack(x)
        self.s0, self.f0 = list(s), list(self.rates(v, s))

    def save_state(self, x: list) -> None:
        self.begin_transient(x)

    def configure_step(self, h: float, method: str) -> None:
        self._h, self._method = h, method

    def history(self) -> tuple:
        return (list(self.s0), list(self.f0))

    def restore(self, state: tuple) -> None:
        if state:
            self.s0, self.f0 = list(state[0]), list(state[1])

    # -- reporting ---------------------------------------------------------
    def kcl_terms(self, x: list) -> list:
        v, s = self._unpack(x)
        return list(zip(self.nodes, self.currents(v, s)))

    def dissipation(self, x: list) -> float:
        v, s = self._unpack(x)
        return sum(vv * i for vv, i in zip(v, self.currents(v, s)))

    def terminal_report(self, x: list) -> dict:
        v, s = self._unpack(x)
        i = self.currents(v, s)
        return {"name": self.name, "type": self.kind, "terminal_v": v, "terminal_i": i,
                "v": v[self.main] - v[self.ref], "i": -i[self.main] if self.delivers else i[self.main],
                "p": self.dissipation(x), "state": dict(zip(self.state_names, s))}

    main, ref, delivers = 0, 1, False


class OpAmp(BehaviouralElement):
    """``Oxxx in+ in- out v+ v- <model>``.

    One dominant pole with a slew-limited input stage, input offset, bias and offset
    currents, CMRR, supply-dependent output swing, output resistance and current limit.
    """

    kind = "O"
    state_names = ("pole",)
    main, ref, delivers = 2, 4, True

    def __init__(self, name, nodes, params):
        super().__init__(name, nodes, params)
        self.tau = params["AV"] / (2.0 * math.pi * params["GBW"])
        self.state_scale = (self.tau,)
        self.open_ok = {self.nodes[2]}

    def _slew_visible(self, h):
        return bool(self.p["SR"]) and h * self.p["SR"] * 1e6 < 20.0

    def rates(self, v, s):
        p = self.p
        vp_in, vn_in, _out, vcc, vee = v
        pole = s[0]
        vcm = 0.5 * (vp_in + vn_in) - 0.5 * (vcc + vee)
        vd = vp_in - vn_in + p["VOS"] + vcm * 10.0 ** (-p["CMRR"] / 20.0)
        sr = p["SR"] * 1e6
        wu = 2.0 * math.pi * p["GBW"]
        drive = sr * math.tanh(wu * vd / sr) if (sr and self.resolve_slew) else wu * vd
        swing = _soft(0.5 * (vcc - vee) - p["HEADROOM"], 2e-3)
        clamp = 1e10 * (_soft(pole - swing, 2e-3) - _soft(-swing - pole, 2e-3))
        return [drive - pole / self.tau - clamp]

    def currents(self, v, s):
        p = self.p
        vp_in, vn_in, out, vcc, vee = v
        g_in = 1.0 / p["RIN"]
        i_in = g_in * (vp_in - vn_in)
        ib_p, ib_n = p["IB"] + 0.5 * p["IOS"], p["IB"] - 0.5 * p["IOS"]
        powered = _sig((vcc - vee - 2.0 * p["HEADROOM"]) / 0.1)
        emf = 0.5 * (vcc + vee) + s[0]
        i_out = _limit(emf - out, p["ROUT"], p["ISC"]) * powered     # delivered into out
        mag = math.sqrt(i_out * i_out + 1e-12)
        iq = p["IQ"] * math.tanh((vcc - vee) / 2.0)
        return [i_in + ib_p * powered, -i_in + ib_n * powered, -i_out,
                iq + 0.5 * (mag + i_out) - (ib_p + ib_n) * powered, -iq - 0.5 * (mag - i_out)]


class Timer555(BehaviouralElement):
    """``Yxxx gnd trig out reset ctrl thres disch vcc <model>`` (pin order 1..8).

    The internal 3 x 5 kohm divider is real, so CTRL modulation works.  Trigger
    overrides threshold and reset overrides both, as on the datasheet.
    """

    kind = "Y"
    state_names = ("latch",)
    main, ref, delivers = 2, 0, True
    needs_power_up = True

    def __init__(self, name, nodes, params):
        super().__init__(name, nodes, params)
        self.state_scale = (params["TD"],)
        self.open_ok = {self.nodes[i] for i in (2, 3, 4, 6)}

    def rates(self, v, s):
        gnd, trig, _out, reset, ctrl, thres, _dis, vcc = v
        q = s[0]
        supply = vcc - gnd
        powered = _sig((supply - 2.0) / 0.1)
        w = 2e-3
        # RESET tied high or left open (pulled up internally) does not reset
        rst = _sig((0.7 - (reset - gnd)) / 0.02)
        set_ = _sig((0.5 * (ctrl - gnd) - (trig - gnd)) / w) * powered
        clr = _sig(((thres - gnd) - (ctrl - gnd)) / w) * (1.0 - set_)
        set_ *= 1.0 - rst
        clr = clr + rst - clr * rst
        clr = clr + (1.0 - powered) * (1.0 - clr)
        # regeneration: once past half way the latch finishes the flip by itself
        hold = 4.0 * q * (1.0 - q) * (2.0 * q - 1.0)
        return [(set_ * (1.0 - q) - clr * q + hold) / self.p["TD"]]

    def currents(self, v, s):
        p = self.p
        gnd, trig, out, reset, ctrl, thres, dis, vcc = v
        q = min(1.0, max(0.0, s[0]))
        r = p["RDIV"]
        # divider vcc - R - ctrl - R - tap - R - gnd ; with CTRL brought out, the lower two are 2R
        i_top = (vcc - ctrl) / r
        i_bot = (ctrl - gnd) / (2.0 * r)
        supply = vcc - gnd
        powered = _sig((supply - 2.0) / 0.1)
        high = gnd + _soft(supply - p["VDROP"], 0.05)
        target = gnd + p["VOL"] + (high - gnd - p["VOL"]) * q
        i_out = _limit(target - out, p["ROUT"], p["IMAX"]) * powered
        mag = math.sqrt(i_out * i_out + 1e-12)
        g_dis = 1e-9 + powered * _sig((0.3 - q) / 0.03) / p["RDIS"]
        i_dis = _limit(dis - gnd, 1.0 / g_dis, p["IMAX"]) if g_dis > 1e-6 else g_dis * (dis - gnd)
        i_rst = (reset - (vcc - 0.4)) / 100e3
        g_leak = 1e-9
        iq = p["IQ"] * math.tanh(max(supply, 0.0) / 2.0)
        src, snk = 0.5 * (mag + i_out), 0.5 * (mag - i_out)
        i_tr, i_th = g_leak * (trig - gnd), g_leak * (thres - gnd)
        return [-i_bot - i_dis - iq - snk - i_tr - i_th,        # gnd
                i_tr,                                           # trig
                -i_out,                                         # out
                i_rst,                                          # reset
                i_bot - i_top,                                  # ctrl
                i_th,                                           # thres
                i_dis,                                          # disch
                i_top - i_rst + iq + src]                       # vcc


class LogicGate(BehaviouralElement):
    """``Uxxx a b y vcc gnd <model>`` -- one two-input CMOS gate (74HC levels)."""

    kind = "U"
    state_names = ("out",)
    main, ref, delivers = 2, 4, True

    def __init__(self, name, nodes, params):
        super().__init__(name, nodes, params)
        self.tau = params["TPD"] / math.log(2.0)
        self.state_scale = (self.tau,)
        self.open_ok = {self.nodes[2]}

    def rates(self, v, s):
        a, b, _y, vcc, gnd = v
        supply = max(vcc - gnd, 0.0)
        width = max(0.02 * supply, 0.02)
        ha = _sig((a - gnd - self.p["VTH"] * supply) / width)
        hb = _sig((b - gnd - self.p["VTH"] * supply) / width)
        func = int(self.p["FUNC"])
        level = {0: 1.0 - ha * hb,                   # NAND
                 1: ha * hb,                         # AND
                 2: (1.0 - ha) * (1.0 - hb),         # NOR
                 3: ha + hb - ha * hb,               # OR
                 4: ha + hb - 2.0 * ha * hb}[func]   # XOR
        return [(level - s[0]) / self.tau]

    def currents(self, v, s):
        p = self.p
        a, b, y, vcc, gnd = v
        supply = vcc - gnd
        powered = _sig((supply - 1.0) / 0.1)
        target = gnd + supply * s[0]
        i_out = _limit(target - y, p["ROUT"], p["IMAX"]) * powered
        mag = math.sqrt(i_out * i_out + 1e-12)
        g_in = 1e-9
        ia, ib = g_in * (a - gnd), g_in * (b - gnd)
        src, snk = 0.5 * (mag + i_out), 0.5 * (mag - i_out)
        return [ia, ib, -i_out, src, -ia - ib - snk]


class DCMotor(BehaviouralElement):
    """``Nxxx + - <model>``: armature R and L, back-EMF, inertia, friction, load torque."""

    kind = "N"
    state_names = ("current", "speed")
    rule = "method"

    def __init__(self, name, nodes, params):
        super().__init__(name, nodes, params)
        self.state_scale = (params["L"] / params["R"], params["J"] / max(params["B"], 1e-9))

    def rates(self, v, s):
        p = self.p
        i, w = s
        di = (v[0] - v[1] - p["R"] * i - p["KE"] * w) / p["L"]
        friction = p["TLOAD"] * math.tanh(w / 0.5)          # a load opposes motion, never drives it
        dw = (p["KE"] * i - p["B"] * w - friction) / p["J"]
        return [di, dw]

    def currents(self, v, s):
        return [s[0], -s[0]]

    def terminal_report(self, x):
        report = super().terminal_report(x)
        report["speed_rad_s"] = report["state"]["speed"]
        report["speed_rpm"] = report["speed_rad_s"] * 60.0 / (2.0 * math.pi)
        return report
