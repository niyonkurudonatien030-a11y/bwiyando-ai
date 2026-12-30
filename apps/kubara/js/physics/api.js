/* Kubara Lab — physical and multidomain system modelling API
 * ------------------------------------------------------------------
 * Mechanical, thermal, electromechanical, sensor and vehicle models. They use the
 * same RK4 core as the rest of Kubara and can be coupled to circuits through the
 * behavioural (W) device of the MNA engine.
 */
(function () {
  'use strict';
  var rv = function (v) { return M(v).d.slice(); };
  var opto = function (v) {
    var o = {};
    if (v && v.t === 'struct') {
      v.d[0].forEach(function (e) {
        var k = e[0], x = e[1];
        o[k] = (x && x.t === 'm' && x.d && x.d.length) ? x.d[0] : x;
      });
    }
    return o;
  };

  function rk4(f, t0, t1, y0, steps) {
    if (!(steps >= 4)) { err('The integration needs at least 4 steps.'); }
    if (!(t1 > t0)) { err('The end time must be larger than the start time.'); }
    var h = (t1 - t0) / steps;
    var t = t0, y = y0.slice();
    var out = [[t, y.slice()]];
    for (var k = 0; k < steps; k++) {
      var k1 = f(t, y);
      var k2 = f(t + h / 2, y.map(function (v, i) { return v + (h / 2) * k1[i]; }));
      var k3 = f(t + h / 2, y.map(function (v, i) { return v + (h / 2) * k2[i]; }));
      var k4 = f(t + h, y.map(function (v, i) { return v + h * k3[i]; }));
      y = y.map(function (v, i) { return v + (h / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]); });
      t = t0 + (k + 1) * h;
      for (var q = 0; q < y.length; q++) { if (!Number.isFinite(y[q])) { err('The simulation became non-finite at t = ' + t.toExponential(3) + ' s. Reduce the step size or check the parameters.'); } }
      out.push([t, y.slice()]);
    }
    return out;
  }
  var maxOf = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (a[i] > m) m = a[i]; } return m; };
  var minOf = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (a[i] < m) m = a[i]; } return m; };

  var KMAX = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] > m) m = a[i]; } return m; };
  var KMIN = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] < m) m = a[i]; } return m; };
  def({
    /* ========== mass - spring - damper ========== */
    kubara_mechanic: function (a) {
      need(a, 2, 'kubara_mechanic');
      var m = N(a[0]), k = N(a[1]);
      var o = a[2] ? opto(a[2]) : {};
      var c = o.c === undefined ? 0 : o.c;
      var F = o.F === undefined ? 0 : o.F;
      var x0 = o.x0 === undefined ? 1 : o.x0;
      var v0 = o.v0 === undefined ? 0 : o.v0;
      var tEnd = o.tEnd === undefined ? 6 : o.tEnd;
      var steps = Math.max(60, Math.round(o.steps || 3000));
      if (!(m > 0)) { err('kubara_mechanic needs a positive mass.'); }
      if (!(k >= 0)) { err('kubara_mechanic needs a non-negative stiffness.'); }
      if (c < 0) { err('A damper with c < 0 would inject energy; use c >= 0.'); }
      var wn = Math.sqrt(k / m);
      var zeta = c / (2 * Math.sqrt(k * m));
      var xeq = k > 0 ? F / k : null;
      var sim = rk4(function (t, y) { return [y[1], (F - k * y[0] - c * y[1]) / m]; }, 0, tEnd, [x0, v0], steps);
      var pos = sim.map(function (r) { return r[1][0]; });
      var vel = sim.map(function (r) { return r[1][1]; });
      var settle = 0;
      if (xeq !== null) {
        for (var i = sim.length - 1; i >= 0; i--) {
          if (Math.abs(pos[i] - xeq) > 0.02 * Math.abs(xeq) + 1e-9) { settle = sim[i][0]; break; }
        }
      }
      var e0 = 0.5 * m * v0 * v0 + 0.5 * k * Math.pow(x0 - (xeq === null ? 0 : xeq), 2);
      var e1 = 0.5 * m * vel[vel.length - 1] * vel[vel.length - 1] + (xeq === null ? 0 : 0.5 * k * Math.pow(pos[pos.length - 1] - xeq, 2));
      return struct({
        time: row(sim.map(function (r) { return r[0]; })),
        position: row(pos), velocity: row(vel),
        natural_frequency_hz: wn / (2 * Math.PI),
        damping_ratio: zeta,
        regime: str(c === 0 ? 'undamped' : zeta < 1 ? 'underdamped' : zeta === 1 ? 'critically damped' : 'overdamped', true),
        damped_frequency_hz: zeta < 1 ? (wn * Math.sqrt(1 - zeta * zeta)) / (2 * Math.PI) : 0,
        steady_state_position: xeq === null ? NaN : xeq,
        settling_time_2percent: settle,
        peak_position: maxOf(pos),
        overshoot_percent: xeq !== null && xeq !== 0 ? (100 * (maxOf(pos) - xeq)) / Math.abs(xeq) : NaN,
        energy_initial_joule: e0, energy_final_joule: e1, energy_dissipated_joule: e0 - e1,
        equation: str("m*x'' + c*x' + k*x = F", true)
      });
    },

    /* ========== pendulum (nonlinear vs small angle) ========== */
    kubara_pendulum: function (a) {
      need(a, 1, 'kubara_pendulum');
      var L = N(a[0]);
      var o = a[1] ? opto(a[1]) : {};
      var g = o.g === undefined ? 9.80665 : o.g;
      var deg = o.deg === undefined ? 15 : o.deg;
      var tEnd = o.tEnd === undefined ? 6 : o.tEnd;
      var steps = Math.max(200, Math.round(o.steps || 4000));
      var d = o.damping === undefined ? 0 : o.damping;
      if (!(L > 0 && g > 0)) { err('kubara_pendulum needs a positive length and gravity.'); }
      var th0 = (deg * Math.PI) / 180;
      var nl = rk4(function (t, y) { return [y[1], -(g / L) * Math.sin(y[0]) - d * y[1]]; }, 0, tEnd, [th0, 0], steps);
      var ln = rk4(function (t, y) { return [y[1], -(g / L) * y[0] - d * y[1]]; }, 0, tEnd, [th0, 0], steps);
      var maxD = 0;
      for (var i = 0; i < nl.length; i++) { maxD = Math.max(maxD, Math.abs(nl[i][1][0] - ln[i][1][0])); }
      var w0 = Math.sqrt(g / L);
      var T0 = (2 * Math.PI) / w0;
      return struct({
        time: row(nl.map(function (r) { return r[0]; })),
        nonlinear_rad: row(nl.map(function (r) { return r[1][0]; })),
        linear_rad: row(ln.map(function (r) { return r[1][0]; })),
        small_angle_period_s: T0,
        amplitude_corrected_period_s: T0 * (1 + (th0 * th0) / 16),
        max_nonlinear_deviation_rad: maxD,
        small_angle_valid: Math.abs(th0) < 0.175,
        amplitude_deg: deg, length_m: L, gravity: g,
        equation: str("theta'' + (g/L) sin(theta) = 0", true)
      });
    },

    /* ========== lumped thermal node ========== */
    kubara_thermal: function (a) {
      need(a, 3, 'kubara_thermal');
      var R = N(a[0]), C = N(a[1]), P = N(a[2]);
      var o = a[3] ? opto(a[3]) : {};
      var Tamb = o.ambient === undefined ? 25 : o.ambient;
      var tEnd = o.tEnd === undefined ? 600 : o.tEnd;
      var steps = Math.max(50, Math.round(o.steps || 2000));
      var T0 = o.initial === undefined ? Tamb : o.initial;
      if (!(R > 0 && C > 0)) { err('kubara_thermal needs a positive thermal resistance and heat capacity.'); }
      var tau = R * C;
      var Tss = Tamb + P * R;
      var sim = rk4(function (t, y) { return [(P - (y[0] - Tamb)) / tau]; }, 0, tEnd, [T0], steps);
      var T = sim.map(function (r) { return r[1][0]; });
      var t90 = NaN;
      for (var i = 0; i < sim.length; i++) { if (T[i] - T0 >= 0.9 * (Tss - T0)) { t90 = sim[i][0]; break; } }
      return struct({
        time: row(sim.map(function (r) { return r[0]; })),
        temperature: row(T),
        temperature_rise: row(T.map(function (v) { return v - Tamb; })),
        steady_state_temperature: Tss,
        peak_temperature: maxOf(T),
        time_to_90_percent: t90,
        thermal_time_constant_s: tau,
        thermal_resistance_K_per_W: R,
        heat_capacity_J_per_K: C,
        dissipated_power_W: P,
        ambient_temperature: Tamb,
        energy_stored_J: C * (T[T.length - 1] - Tamb),
        equation: str('C*dT/dt = P - (T - Tamb)/R', true)
      });
    },

    /* ========== thermal ladder (package + heatsink + ambient) ========== */
    kubara_thermal_ladder: function (a) {
      need(a, 2, 'kubara_thermal_ladder');
      var R = rv(a[0]), C = rv(a[1]);
      var o = a[2] ? opto(a[2]) : {};
      if (R.length !== C.length || R.length < 2) { err('kubara_thermal_ladder needs equal-length R and C vectors with at least 2 nodes.'); }
      for (var i = 0; i < R.length; i++) { if (!(R[i] > 0 && C[i] > 0)) { err('Node ' + (i + 1) + ' has a non-positive resistance or capacitance.'); } }
      var P = o.power === undefined ? 1 : o.power;
      var Tamb = o.ambient === undefined ? 25 : o.ambient;
      var tEnd = o.tEnd === undefined ? 200 : o.tEnd;
      var steps = Math.max(200, Math.round(o.steps || 4000));
      var n = R.length;
      var f = function (t, y) {
        var d = new Array(n).fill(0);
        for (var j = 0; j < n; j++) {
          var left = j === 0 ? P : (y[j - 1] - y[j]) / R[j - 1];
          var rightNode = j === n - 1 ? Tamb : y[j + 1];
          var right = (y[j] - rightNode) / R[j];
          d[j] = (left - right) / C[j];
        }
        return d;
      };
      var sim = rk4(f, 0, tEnd, new Array(n).fill(Tamb), steps);
      var cols = [];
      for (var j = 0; j < n; j++) { cols.push(sim.map(function (r) { return r[1][j]; })); }
      var flat = [];
      for (var r2 = 0; r2 < sim.length; r2++) { for (var c2 = 0; c2 < n; c2++) { flat.push(cols[c2][r2]); } }
      return struct({
        time: row(sim.map(function (r) { return r[0]; })),
        node_temperature: mat(n, sim.length, flat),
        final_junction_temperature: cols[0][cols[0].length - 1],
        total_thermal_resistance: R.reduce(function (x, y) { return x + y; }, 0),
        slowest_time_constant: maxOf(R.map(function (r, i) { return r * C[i]; })),
        nodes: n,
        equation: str('C_i dT_i/dt = (T_(i-1)-T_i)/R_(i-1) - (T_i-T_(i+1))/R_i', true)
      });
    },

    /* ========== DC motor (electrical -> mechanical) ========== */
    kubara_motor: function (a) {
      need(a, 4, 'kubara_motor');
      var V = N(a[0]), Ra = N(a[1]), La = N(a[2]), Ke = N(a[3]);
      var o = a[4] ? opto(a[4]) : {};
      if (!(La > 0)) { err('kubara_motor needs a positive armature inductance.'); }
      if (!(Ke > 0)) { err('kubara_motor needs a positive back-EMF constant.'); }
      if (!(Ra > 0)) { err('The armature resistance must be positive.'); }
      var Kt = o.Kt === undefined ? Ke : o.Kt;
      var J = o.J === undefined ? 1e-4 : o.J;
      var B = o.B === undefined ? 1e-5 : o.B;
      var TL = o.load === undefined ? 0 : o.load;
      var tEnd = o.tEnd === undefined ? 1 : o.tEnd;
      var steps = Math.max(200, Math.round(o.steps || 6000));
      if (!(J > 0)) { err('The inertia J must be positive.'); }
      var f = function (t, y) {
        return [(V - Ke * y[1] - Ra * y[0]) / La, (Kt * y[0] - TL - B * y[1]) / J];
      };
      var sim = rk4(f, 0, tEnd, [0, 0], steps);
      var cur = sim.map(function (s) { return s[1][0]; });
      var spd = sim.map(function (s) { return s[1][1]; });
      var wFinal = spd[spd.length - 1];
      var tSet = NaN;
      for (var i = 0; i < sim.length; i++) { if (Math.abs(spd[i] - wFinal) < 0.02 * Math.abs(wFinal || 1)) { tSet = sim[i][0]; break; } }
      var pIn = V * cur[cur.length - 1];
      var pOut = Kt * cur[cur.length - 1] * wFinal;
      return struct({
        time: row(sim.map(function (s) { return s[0]; })),
        current: row(cur),
        speed_rad_s: row(spd),
        speed_rpm: row(spd.map(function (w) { return (w * 60) / (2 * Math.PI); })),
        torque: row(cur.map(function (i2) { return Kt * i2; })),
        back_emf: row(spd.map(function (w) { return Ke * w; })),
        input_power_watt: row(cur.map(function (i2) { return V * i2; })),
        mechanical_power_watt: row(cur.map(function (i2, j) { return Kt * i2 * spd[j]; })),
        copper_loss_watt: row(cur.map(function (i2) { return Ra * i2 * i2; })),
        efficiency_percent: pIn > 0 ? (100 * pOut) / pIn : 0,
        starting_current: V / Ra,
        no_load_speed_rpm: ((V - Ra * (TL / Kt)) / Ke) * 60 / (2 * Math.PI),
        settling_time: tSet,
        electrical_time_constant_s: La / Ra,
        mechanical_time_constant_s: (J * Ra) / (Kt * Ke),
        equation: str('V = Ra*i + La*di/dt + Ke*w ; J dw/dt = Kt*i - B*w - TL', true)
      });
    },

    /* ========== sensors ========== */
    kubara_thermistor: function (a) {
      need(a, 1, 'kubara_thermistor');
      var T = rv(a[0]);
      var o = a[1] ? opto(a[1]) : {};
      var R0 = o.R0 === undefined ? 10000 : o.R0;
      var B = o.B === undefined ? 3950 : o.B;
      var T0 = o.T0 === undefined ? 25 : o.T0;
      var kelv = function (t) { return 273.15 + t; };
      var R = T.map(function (t) { return R0 * Math.exp(B * (1 / kelv(t) - 1 / kelv(T0))); });
      var sens = T.map(function (t) {
        var d = 0.5;
        var rp = R0 * Math.exp(B * (1 / kelv(t + d) - 1 / kelv(T0)));
        var rm = R0 * Math.exp(B * (1 / kelv(t - d) - 1 / kelv(T0)));
        return (rp - rm) / (2 * d);
      });
      var l0 = R[0], l1 = R[R.length - 1], worst = 0;
      for (var i = 0; i < R.length; i++) {
        var li = l0 + ((l1 - l0) * i) / Math.max(1, R.length - 1);
        worst = Math.max(worst, Math.abs(R[i] - li));
      }
      return struct({
        temperature_c: row(T), resistance: row(R),
        sensitivity_ohm_per_c: row(sens),
        resistance_at_25c: R0 * Math.exp(B * (1 / kelv(25) - 1 / kelv(T0))),
        beta: B, R_reference: R0, T_reference_c: T0,
        linear_deviation_percent: (100 * worst) / Math.max(1e-9, maxOf(R)),
        equation: str('R(T) = R0*exp(B*(1/T - 1/T0)), T in kelvin', true)
      });
    },
    kubara_bridge: function (a) {
      need(a, 1, 'kubara_bridge');
      var dR = rv(a[0]);
      var o = a[1] ? opto(a[1]) : {};
      var Vex = o.Vex === undefined ? 5 : o.Vex;
      var R = o.R === undefined ? 1000 : o.R;
      if (!(R > 0)) { err('The bridge arm resistance must be positive.'); }
      var out = dR.map(function (x) { return Vex * (R + x) / (2 * R + x) - Vex / 2; });
      var lin = dR.map(function (x) { return (Vex * x) / (4 * R); });
      var e2 = 0;
      for (var i = 0; i < out.length; i++) { e2 = Math.max(e2, Math.abs(out[i] - lin[i])); }
      return struct({
        output: row(out), linear_approximation: row(lin),
        nonlinearity_volts: e2,
        sensitivity_volts_per_ohm: Vex / (4 * R),
        excitation: Vex, arm_ohm: R,
        equation: str('quarter bridge: Vout = Vex*(R+dR)/(2R+dR) - Vex/2', true)
      });
    },

    /* ========== kinematics with quadratic drag ========== */
    kubara_projectile: function (a) {
      need(a, 2, 'kubara_projectile');
      var v0 = N(a[0]), ang = N(a[1]);
      var o = a[2] ? opto(a[2]) : {};
      var g = o.g === undefined ? 9.80665 : o.g;
      var k = o.drag === undefined ? 0 : o.drag;
      var h0 = o.height === undefined ? 0 : o.height;
      var steps = Math.max(1000, Math.round(o.steps || 20000));
      var tMax = o.tEnd === undefined ? 60 : o.tEnd;
      var th = (ang * Math.PI) / 180;
      var vx = v0 * Math.cos(th), vy = v0 * Math.sin(th);
      var f = function (t, y) {
        var sp = Math.hypot(y[0], y[1]);
        return [-k * y[0] * sp, -g - k * y[1] * sp];
      };
      var sim = rk4(f, 0, tMax, [vx, vy], steps);
      /* integrate positions from the velocity history (trapezoidal) */
      var x = 0, y = h0, xs = [0], ys = [h0], ts = [0];
      for (var i = 1; i < sim.length; i++) {
        var dt = sim[i][0] - sim[i - 1][0];
        x += (dt / 2) * (sim[i - 1][1][0] + sim[i][1][0]);
        y += (dt / 2) * (sim[i - 1][1][1] + sim[i][1][1]);
        xs.push(x); ys.push(y); ts.push(sim[i][0]);
        if (i > 4 && y < 0) { break; }
      }
      var apex = maxOf(ys);
      var range = xs[ys.indexOf(apex)] * 0 + xs[xs.length - 1];
      var tApex = ts[ys.indexOf(apex)];
      var idealRange = (v0 * v0 * Math.sin(2 * th)) / g;
      var idealApex = (v0 * v0 * Math.pow(Math.sin(th), 2)) / (2 * g);
      return struct({
        time: row(ts), x: row(xs), y: row(ys),
        vx: row(sim.map(function (s) { return s[1][0]; }).slice(0, ts.length)),
        vy: row(sim.map(function (s) { return s[1][1]; }).slice(0, ts.length)),
        apex_height_m: apex, flight_time_s: ts[ts.length - 1], range_m: range,
        drag_free_range_m: idealRange, drag_free_apex_m: idealApex,
        range_loss_percent: idealRange > 0 ? (100 * (idealRange - range)) / idealRange : 0,
        time_to_apex_s: tApex,
        parameters: row([v0, ang, g, k]),
        has_drag: k > 0
      });
    },

    /* ========== coupled multidomain: motor driving a load ========== */
    kubara_actuator: function (a) {
      need(a, 1, 'kubara_actuator');
      var o = opto(a[0]);
      var V = o.V === undefined ? 24 : o.V;
      var Ra = o.Ra === undefined ? 0.8 : o.Ra;
      var La = o.La === undefined ? 0.005 : o.La;
      var Ke = o.Ke === undefined ? 0.05 : o.Ke;
      var Kt = o.Kt === undefined ? Ke : o.Kt;
      var J = o.J === undefined ? 5e-4 : o.J;
      var B = o.B === undefined ? 2e-5 : o.B;
      var ratio = o.gear === undefined ? 1 : o.gear;
      var m = o.mass === undefined ? 20 : o.mass;
      var r = o.radius === undefined ? 0.05 : o.radius;
      var tEnd = o.tEnd === undefined ? 3 : o.tEnd;
      var steps = Math.max(1000, Math.round(o.steps || 8000));
      /* lift a mass through a gearbox: load torque = m*g*r/gear reflected */
      var f = function (t, y) {
        var load = (m * 9.80665 * r) / Math.max(0.1, ratio);
        return [(V - Ke * y[1] - Ra * y[0]) / La, (Kt * y[0] - load - B * y[1]) / J];
      };
      var sim = rk4(f, 0, tEnd, [0, 0], steps);
      var spd = sim.map(function (s) { return s[1][1]; });
      var lift = 0, lts = [0], lys = [0];
      for (var i = 1; i < sim.length; i++) {
        var dt = sim[i][0] - sim[i - 1][0];
        lift += dt * (spd[i] + spd[i - 1]) / 2 * (r / Math.max(0.1, ratio));
        lts.push(sim[i][0]); lys.push(lift);
      }
      return struct({
        time: row(sim.map(function (s) { return s[0]; })),
        current: row(sim.map(function (s) { return s[1][0]; })),
        motor_speed_rpm: row(spd.map(function (w) { return (w * 60) / (2 * Math.PI); })),
        load_speed_rpm: row(spd.map(function (w) { return (w * 60 / (2 * Math.PI)) / Math.max(0.1, ratio); })),
        lifted_height_m: row(lys), lift_time_s: row(lts),
        final_height_m: lift,
        motor_torque_Nm: row(sim.map(function (s) { return Kt * s[1][0]; })),
        electrical_power_w: row(sim.map(function (s) { return V * s[1][0]; })),
        mechanical_power_w: row(sim.map(function (s) { return Kt * s[1][0] * s[1][1]; })),
        loss_in_copper_w: row(sim.map(function (s) { return Ra * s[1][0] * s[1][0]; })),
        gear_ratio: ratio, payload_kg: m,
        domains_cell: str('electrical + rotational + translation', true)
      });
    }
  });
})();
