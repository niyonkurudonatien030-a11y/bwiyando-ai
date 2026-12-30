/* Kubara Lab — Semiconductor device physics (level-1 compact models)
 * ------------------------------------------------------------------
 * Pure functions: given terminal potentials they return terminal currents and
 * the Jacobian, so one Newton loop in js/circuit/mna.js serves diodes, BJTs,
 * MOSFETs and passive devices alike.
 *
 * SIGN CONVENTION (used by the whole circuit engine)
 *   y    : node potentials in device-terminal order
 *   I[u] : current flowing OUT OF node u INTO the device.  For a device whose
 *          terminals only exchange charge, sum(u I[u]) = 0.
 *   J[u][w] = d I[u] / d y[w]
 *
 * POLARITY TRICK (one implementation per device family)
 *   sg = +1 for the reference polarity (NPN, NMOS), -1 for the complement.
 *   Evaluate the reference model in y -> (Iy, Jy); the physical device has
 *        I = sg * Iy      J = Jy
 *   i.e. a PNP is an NPN with every voltage and current reversed. A regression
 *   test asserts this antisymmetry numerically.
 *
 * MODELS (transparent teaching models, NOT manufacturer-qualified)
 *   BJT    level-1 transport/injection: Is, BF, BR, Nc, Ne, Va, rb, re, rc,
 *          Cje, Cjc, Tf, Tr.
 *   MOSFET level-1 Shichman-Hodges in a unified C1 form: Kp, Vt0, lambda,
 *          gamma/phi body effect, weak inversion, Cgs/Cgd/Cbd/Cbs, Rds, Rg.
 *   Diode  Shockley with series resistance and grading-aware junction charge.
 */
const KC = (function () {
  'use strict';

  const T_NOM = 25.8564e-3; // Vt = kT/q at 300 K
  const CLAMP = 60;         // keeps exp() finite so Newton can never produce NaN
  /* Junction current with the textbook forward limit. Above VMAX the exponential
   * is replaced by its tangent, exactly as compact models do, so an accidentally
   * over-driven junction gives a large but FINITE current and a finite
   * conductance instead of overflowing the Newton iteration. */
  const expo = x => Math.exp(Math.max(-CLAMP, Math.min(CLAMP, x)));
  const VMAX = 1.2;

  /* Shockley junction current + conductance. The conductance is Is*exp/nn, so an
   * unbiased junction still presents its incremental conductance Is/nn, which
   * keeps the Jacobian nonsingular before the operating point is found. */
  function junction(v, Is, n, vt) {
    const nn = Math.max(1e-12, n * vt);
    const vmax = Math.max(nn, VMAX);
    if (v > vmax) {
      const e = expo(vmax / nn);
      const i0 = Is * (e - 1), g0 = Is * e / nn;
      return { i: i0 + g0 * (v - vmax), g: g0 };
    }
    const e = expo(v / nn);
    return { i: Is * (e - 1), g: Is * e / nn };
  }

  /* SPICE level-1 depletion capacitance with forward linearisation.
   *   V <= fc*Vbi : C = Cjo*(1-V/Vbi)^-MJ
   *   V >  fc*Vbi : C and Q linearly extrapolated so the cap stays finite
   * Returns {q, c} with c = dq/dv. */
  function deplCap(v, Cjo, Vbi, MJ, fc) {
    if (!Cjo || Cjo <= 0) return { q: 0, c: 0 };
    const psi = Vbi > 1e-3 ? Vbi : 0.75;
    const mj = MJ > 0 ? MJ : 0.5;
    const f = fc && fc > 0 && fc < 1 ? fc : 0.5;
    const Vc = f * psi;
    if (v <= Vc) {
      const base = Math.max(1e-9, 1 - v / psi);
      const c = Cjo * Math.pow(base, -mj);
      const q = (Cjo * psi / (1 - mj)) * (1 - Math.pow(base, 1 - mj));
      return { q, c };
    }
    const bf = Math.max(1e-9, 1 - f);
    const c0 = Cjo * Math.pow(bf, -mj);
    const g0 = Cjo * mj * Math.pow(bf, -1 - mj) / psi;
    const q0 = (Cjo * psi / (1 - mj)) * (1 - Math.pow(bf, 1 - mj));
    const dv = v - Vc;
    return { q: q0 + c0 * dv + 0.5 * g0 * dv * dv, c: c0 + g0 * dv };
  }

  // =====================================================================
  // BJT — level-1 transport model.  Terminal order: [C, B, E]
  // =====================================================================
  function bjtResistive(y, p) {
    const [C, B, E] = y;
    const vbe = B - E, vbc = B - C;
    const jF = junction(vbe, p.is, p.nc, p.vt);   // BE junction current
    const jR = junction(vbc, p.is, p.ne, p.vt);   // BC junction current
    // Early effect (base-width modulation): multiplier 1 + vce/Va, clipped at 0
    let af = 1, dafC = 0, dafE = 0;
    if (Number.isFinite(p.va) && p.va !== 0) {
      af = Math.max(0, 1 + (C - E) / p.va);
      if (af > 0) { dafC = 1 / p.va; dafE = -1 / p.va; }
    }
    const aF = p.bf / (p.bf + 1), aR = p.br / (p.br + 1);
    const If = jF.i * af, Ir = jR.i * af;
    // If = jF(vbe)*af(vce): d/dC has no direct term, d/dB = +g, d/dE = -g,
    // each scaled by af, plus the Early-derivative terms.
    const dIf = [jF.i * dafC, jF.g * af, -jF.g * af + jF.i * dafE];      // [d/dC, d/dB, d/dE]
    const dIr = [-jR.g * af + jR.i * dafC, jR.g * af, jR.i * dafE];      // vbc = B - C
    const iC = aF * If - Ir;
    const iB = (1 - aF) * If + (1 - aR) * Ir;
    const iE = aR * Ir - If;
    return {
      I: [iC, iB, iE],
      J: [
        [aF * dIf[0] - dIr[0], aF * dIf[1] - dIr[1], aF * dIf[2] - dIr[2]],
        [(1 - aF) * dIf[0] + (1 - aR) * dIr[0], (1 - aF) * dIf[1] + (1 - aR) * dIr[1], (1 - aF) * dIf[2] + (1 - aR) * dIr[2]],
        [-dIf[0] + aR * dIr[0], -dIf[1] + aR * dIr[1], -dIf[2] + aR * dIr[2]]
      ]
    };
  }
  /* Charge storage: depletion caps Cje(B-E), Cjc(B-C) plus diffusion charge
   * Tf*I_BE and Tr*I_BC.  Node charges (into [C, B, E]) sum to zero. */
  function bjtCharge(y, p) {
    const [C, B, E] = y;
    const vbe = B - E, vbc = B - C;
    const cbe = deplCap(vbe, p.cje, p.vbi, p.mj, p.fc);
    const cbc = deplCap(vbc, p.cjc, p.vbi, p.mj, p.fc);
    const jF = junction(vbe, p.is, p.nc, p.vt);
    const jR = junction(vbc, p.is, p.ne, p.vt);
    const qBE = cbe.q + p.tf * jF.i;
    const qBC = cbc.q + p.tr * jR.i;
    const gBE = cbe.c + p.tf * jF.g;                    // dqBE/dvbe
    const gBC = cbc.c + p.tr * jR.g;                    // dqBC/dvbc
    const Q = [-qBC, qBC + qBE, -qBE];
    const Cm = [
      [gBC, -gBC, 0],
      [-gBC, gBC + gBE, -gBE],
      [0, -gBE, gBE]
    ];
    return { Q, C: Cm };
  }

  // =====================================================================
  // MOSFET — level-1 unified square law.  Terminal order: [D, G, S, B]
  // =====================================================================
  /* Ids = Kp'*(vov*vds - min(vds, vov)^2/2)*(1 + lambda*vds), vov = max(0, vgs-Vth)
   *   vds < vov -> triode;  vds >= vov -> saturation (the min() selects the
   * branch), and gm/gds are continuous across the boundary, which is what makes
   * Newton converge on switching circuits. */
  function mosResistive(y, p) {
    const [D, G, S, B] = y;
    const vgs = G - S, vds = D - S;
    // Body effect. In the oriented frame the physically meaningful bulk bias is
    // VSB = vsource - vbulk (>=0 for a reverse-biased body junction).
    const vsb = Math.max(0, S - B);
    const phi = Math.max(1e-3, p.phi);
    let vth = p.vt0, gVth = 0;
    if (p.gamma > 0) {
      vth = p.vt0 + p.gamma * (Math.sqrt(phi + vsb) - Math.sqrt(phi));
      if (vsb > 0) gVth = 0.5 * p.gamma / Math.sqrt(phi + vsb);   // dVth/dVSB
    }
    const vov = Math.max(0, vgs - vth);
    const kn = p.kp * (p.w / p.l) * p.mult;
    let ids, gm, gds;
    if (vds >= vov) {                       // saturation / active
      ids = 0.5 * kn * vov * vov * (1 + p.lambda * vds);
      gm = kn * vov * (1 + p.lambda * vds);
      gds = 0.5 * kn * vov * vov * p.lambda;
    } else {                                // triode / linear
      const quad = vov * vds - 0.5 * vds * vds;
      ids = kn * quad * (1 + p.lambda * vds);
      gm = kn * vds * (1 + p.lambda * vds);
      gds = kn * (vov - vds) * (1 + p.lambda * vds) + kn * quad * p.lambda;
    }
    // Body transconductance gmb = d(ids)/d(vbulk) = +gm*dVth/dVsb.
    let gmb = gm * gVth;
    if (p.is > 0) {                                              // weak inversion
      const n = Math.max(1, p.n), vt = p.vt;
      const i0 = p.is * expo((vgs - vth) / (n * vt));
      const es = expo(-Math.max(0, vds) / (n * vt));
      ids += i0 * (1 - es);
      const tgm = i0 / (n * vt) * (1 - es);
      const tgds = i0 / (n * vt) * es * (vds > 0 ? 1 : 0);
      gm += tgm; gds += tgds; gmb += tgm * gVth;
    }
    if (Number.isFinite(p.rds) && p.rds > 0) { ids += vds / p.rds; gds += 1 / p.rds; }
    const igl = p.igl || 0;
    return {
      I: [ids, igl, -ids - igl, 0],
      J: [
        [gds, gm, -gds - gm - gmb, gmb],
        [0, 0, 0, 0],
        [-gds, -gm, gds + gm + gmb, -gmb],
        [0, 0, 0, 0]
      ]
    };
  }
  /* Fixed-capacitance network G-S, G-D, D-B, S-B. Node charges [D,G,S,B] and
   * the (constant, symmetric, zero-row-sum) capacitance matrix dQ/dV. */
  function mosCharge(y, p) {
    const [D, G, S, B] = y;
    const a = p.cgs || 0, b = p.cgd || 0, c = p.cbd || 0, d = p.cbs || 0;
    const qgs = a * (G - S), qgd = b * (G - D), qdb = c * (D - B), qsb = d * (S - B);
    const Q = [-qgd + qdb, qgs + qgd, -qgs + qsb, -qdb - qsb];
    const C = [
      [b + c, -b, 0, -c],
      [-b, a + b, -a, 0],
      [0, -a, a + d, -d],
      [-c, 0, -d, c + d]
    ];
    return { Q, C };
  }

  /* Series-resistance solved diode: the internal junction voltage vd satisfies
   * vd = v - Rs*Is*(exp(vd/nVt)-1). Solved by a local Newton step so the stamp
   * stays analytic; guard against the exponential blowing up. */
  function diodeResistive(v, p) {
    const rs = p.rs || 0;
    if (!(rs > 0)) { const j = junction(v, p.is, p.n, p.vt); return { i: j.i, g: j.g }; }
    let vd = Math.min(Math.max(v, -1), 1.2);
    for (let it = 0; it < 80; it++) {
      const j = junction(vd, p.is, p.n, p.vt);
      const f = vd + rs * j.i - v;
      const fp = 1 + rs * j.g;
      const dx = -f / fp;
      vd += dx;
      if (Math.abs(dx) < 1e-13 * (1 + Math.abs(vd))) break;
    }
    if (!Number.isFinite(vd) || vd > CLAMP * p.n * p.vt) { const j = junction(v, p.is, p.n, p.vt); return { i: j.i, g: j.g }; }
    const j = junction(vd, p.is, p.n, p.vt);
    return { i: j.i, g: j.g / (1 + rs * j.g) };
  }

  return { T_NOM, expo, junction, deplCap, bjtResistive, bjtCharge, mosResistive, mosCharge, diodeResistive };
})();
if (typeof module !== 'undefined') module.exports = KC;
