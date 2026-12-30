/* Kubara Lab — smartphone subsystem modelling API
 * ------------------------------------------------------------------
 * Design and analysis tools for the subsystems of a handheld device:
 * battery, power management, display, camera, audio, sensors, RF front end,
 * PCB power distribution, thermal envelope and the system power budget.
 *
 * These are engineering models built from the same kernels used elsewhere in
 * Kubara. Simulating a subsystem is not the same as manufacturing a phone: this
 * module tells you what the numbers must be, not that they are.
 */
(function () {
  'use strict';
  var rv = function (v) { return M(v).d.slice(); };
  var opto = function (v) {
    var o = {};
    if (v && v.t === 'struct') {
      v.d[0].forEach(function (e) { var x = e[1]; o[e[0]] = (x && x.t === 'm' && x.d && x.d.length) ? x.d[0] : x; });
    }
    return o;
  };
  function rk4(f, t0, t1, y0, steps) {
    var h = (t1 - t0) / steps, t = t0, y = y0.slice(), out = [[t, y.slice()]];
    for (var k = 0; k < steps; k++) {
      var k1 = f(t, y);
      var k2 = f(t + h / 2, y.map(function (v, i) { return v + (h / 2) * k1[i]; }));
      var k3 = f(t + h / 2, y.map(function (v, i) { return v + (h / 2) * k2[i]; }));
      var k4 = f(t + h, y.map(function (v, i) { return v + h * k3[i]; }));
      y = y.map(function (v, i) { return v + (h / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]); });
      t = t0 + (k + 1) * h;
      for (var q = 0; q < y.length; q++) { if (!Number.isFinite(y[q])) { err('The battery simulation became non-finite at t = ' + t.toExponential(3) + ' s.'); } }
      out.push([t, y.slice()]);
    }
    return out;
  }

  var KMAX = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] > m) m = a[i]; } return m; };
  var KMIN = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] < m) m = a[i]; } return m; };
  def({
    /* ===== Li-ion cell: Thevenin equivalent (R0 + one RC) with SOC ===== */
    kubara_battery: function (a) {
      var o = opto(a[0]);
      var capAh = o.capacity_ah === undefined ? 4000 : o.capacity_ah;
      var v0 = o.v_full === undefined ? 4.35 : o.v_full;
      var vmin = o.v_empty === undefined ? 3.2 : o.v_empty;
      var R0 = o.r0 === undefined ? 0.05 : o.r0;
      var R1 = o.r1 === undefined ? 0.02 : o.r1;
      var C1 = o.c1 === undefined ? 2000 : o.c1;
      var profile = o.profile ? rv(o.profile) : null;      /* load current array (A) */
      var dtProf = o.dt === undefined ? 1 : o.dt;          /* seconds per profile sample */
      var I = o.current === undefined ? 1.5 : o.current;   /* constant load if no profile */
      if (!(capAh > 0)) { err('The battery capacity must be positive (capacity_ah).'); }
      if (!(R0 > 0 && R1 >= 0 && C1 > 0)) { err('R0 must be positive and R1, C1 non-negative.'); }
      var Q = capAh * 3600;                                 /* coulomb */
      /* open-circuit voltage: smooth 5-parameter fit shape used by cell models */
      var ocv = function (soc) {
        soc = Math.max(0.001, Math.min(1, soc));
        return vmin + (v0 - vmin) * (0.06 + 0.94 * Math.pow(soc, 0.75));
      };
      var soc = o.soc === undefined ? 1 : o.soc;
      var v1 = 0, t = 0, dt = o.dt_step === undefined ? 1 : o.dt_step;
      var rows = [], energyJ = 0, endAt = null, peaks = [];
      var maxT = o.max_time === undefined ? 3600 * 24 * 2 : o.max_time;
      var step = 0;
      var loadAt = function (s) {
        if (!profile) { return I; }
        var i = Math.min(profile.length - 1, Math.floor(s / dtProf));
        return profile[i];
      };
      while (soc > 0.0005 && t < maxT) {
        var iL = loadAt(t);
        var vt = ocv(soc) - iL * R0 - v1;
        peaks.push(vt);
        rows.push([t, soc * 100, vt, iL]);
        if (vt <= vmin) { endAt = t; break; }
        var tau = R1 * C1;
        v1 = v1 + dt * (iL * (1 - Math.exp(-dt / tau)) / C1) * (tau > 0 ? 1 : 0) * 0 + (tau > 0 ? (iL - v1 / R1) * (dt / (R1 * C1)) * (R1 / R1) : 0);
        v1 = v1 * Math.exp(-dt / tau) + R1 * iL * (1 - Math.exp(-dt / tau));
        soc = soc - (iL * dt) / Q;
        energyJ += vt * iL * dt;
        t += dt; step++;
        if (step > 200000) { err('The battery simulation exceeded 200000 samples; use a coarser dt.'); }
      }
      var eDis = 0;
      for (var i = 1; i < rows.length; i++) { eDis += 0.5 * (rows[i][2] + rows[i - 1][2]) * (rows[i][3] + rows[i - 1][3]) * (rows[i][0] - rows[i - 1][0]) / 2; }
      void eDis;
      var ts = rows.map(function (r) { return r[0]; });
      return struct({
        time_s: row(ts),
        soc_percent: row(rows.map(function (r) { return r[1]; })),
        terminal_v: row(rows.map(function (r) { return r[2]; })),
        current_a: row(rows.map(function (r) { return r[3]; })),
        runtime_s: endAt === null ? ts[ts.length - 1] : endAt,
        runtime_hours: (endAt === null ? ts[ts.length - 1] : endAt) / 3600,
        cutoff_reached: endAt !== null,
        nominal_energy_wh: capAh * ((v0 + vmin) / 2),
        delivered_energy_wh: energyJ / 3600,
        efficiency_percent: capAh * ((v0 + vmin) / 2) > 0 ? (100 * (energyJ / 3600)) / (capAh * ((v0 + vmin) / 2)) : 0,
        min_terminal_v: KMIN( peaks.length ? peaks : [0]),
        capacity_ah: capAh, r0_ohm: R0, r1_ohm: R1, c1_farad: C1,
        c_rate: I / capAh,
        ocv_curve: str('piecewise smooth open-circuit function, v(soc)', true)
      });
    },

    /* ===== charger + PMIC efficiency chain, and the resulting battery life ===== */
    kubara_power_tree: function (a) {
      var o = opto(a[0]);
      var vbatt = o.battery_v === undefined ? 3.85 : o.battery_v;
      var rails = o.rails ? M(o.rails) : null;             /* [current_a, voltage, efficiency] */
      var dR = [0.35, 0.12, 0.08, 0.02, 0.05], dV = [1.0, 1.8, 1.2, 2.8, 1.8], dE = [0.88, 0.90, 0.92, 0.85, 0.90];
      var table = rails ? rails : { r: dR.length, c: 3, d: dR.concat(dV, dE) };
      if (table.c !== 3) { err('The rail table needs three columns: current (A), voltage (V), converter efficiency.'); }
      var pOut = 0, pIn = 0, worst = Infinity, names = [];
      for (var i = 0; i < table.r; i++) {
        var cur = table.d[i], vol = table.d[i + table.r], eff = table.d[i + 2 * table.r];
        if (!(eff > 0 && eff <= 1)) { err('Rail ' + (i + 1) + ': efficiency must be between 0 and 1.'); }
        var po = cur * vol, pi = po / eff;
        pOut += po; pIn += pi;
        if (eff < worst) worst = eff;
        names.push('rail' + (i + 1) + ': ' + vol.toFixed(2) + 'V ' + (cur * 1000).toFixed(0) + 'mA ' + (100 * eff).toFixed(0) + '% ' + po.toFixed(3) + 'W');
      }
      var capacityAh = o.capacity_ah === undefined ? 4000 : o.capacity_ah;
      var idle = o.idle_mw === undefined ? 45 : o.idle_mw / 1000;
      var totalIn = pIn + idle;
      return struct({
        rail_count: table.r,
        total_load_power_w: pOut,
        total_battery_power_w: totalIn,
        converter_loss_w: pIn - pOut,
        chain_efficiency_percent: 100 * pOut / totalIn,
        worst_rail_efficiency: worst,
        battery_current_a: totalIn / vbatt,
        hours_to_drain: (capacityAh / 1000) / (totalIn / vbatt),
        standby_hours: (capacityAh / 1000) / ((vbatt <= 0 ? 1 : vbatt) ? idle / vbatt : 1),
        detail: strCellOf(names),
        battery_v: vbatt, idle_power_w: idle
      });
    },

    /* ===== display subsystem power ===== */
    kubara_display: function (a) {
      var o = opto(a[0]);
      var w = o.width === undefined ? 1080 : o.width;
      var h = o.height === undefined ? 2400 : o.height;
      var fps = o.fps === undefined ? 60 : o.fps;
      var bpp = o.bits === undefined ? 24 : o.bits;
      var bw = o.link_overhead === undefined ? 1.2 : o.link_overhead;
      var backlight = o.backlight_mw === undefined ? 900 : o.backlight_mw / 1000;
      var driverPower = o.driver_mw === undefined ? 120 : o.driver_mw / 1000;
      var ifW = w * h * fps * bpp * bw;                    /* interface bit rate */
      var railCur = o.rail_current === undefined ? 0.06 : o.rail_current;
      var railV = o.rail_voltage === undefined ? 1.8 : o.rail_voltage;
      var oled = o.self_emissing !== undefined ? !!o.self_emissing : false;
      var total = (oled ? driverPower * 1.6 : backlight) + driverPower + railCur * railV;
      return struct({
        pixels: w * h,
        interface_bitrate_bps: ifW,
        interface_bitrate_gbps: ifW / 1e9,
        per_pixel_bits: bpp,
        refresh_hz: fps,
        power_w: total,
        backlight_w: oled ? 0 : backlight,
        logic_w: driverPower,
        rail_w: railCur * railV,
        screen_diagonal_in: o.diagonal === undefined ? 6.4 : o.diagonal,
        pixel_density_ppi: o.diagonal ? Math.sqrt(w * w + h * h) / o.diagonal : NaN,
        technology: str(oled ? 'OLED (self-emissive: no backlight)' : 'LCD with backlight', true),
        note: str('MIPI-style DSI payload estimate = width*height*fps*bits_per_pixel*overhead', true)
      });
    },

    /* ===== camera: well capacity, read noise, dynamic range, SNR ===== */
    kubara_camera: function (a) {
      var o = opto(a[0]);
      var px = o.pixel_um === undefined ? 1.0 : o.pixel_um;
      var full = o.full_well_e === undefined ? 6000 : o.full_well_e;
      var rd = o.read_noise_e === undefined ? 2.0 : o.read_noise_e;
      var dark = o.dark_current_e_s === undefined ? 1.0 : o.dark_current_e_s;
      var QE = o.quantum_efficiency === undefined ? 0.6 : o.quantum_efficiency;
      var lux = o.illuminance_lux === undefined ? 100 : o.illuminance_lux;
      var expt = o.exposure_s === undefined ? 0.01 : o.exposure_s;
      var gain = o.gain_db === undefined ? 0 : o.gain_db;
      var area = Math.pow(px * 1e-6, 2);
      /* photon flux at 550 nm: 1 lux ~= 3.4e12 photons/(s m^2) for a broad spectrum */
      var phi = 3.4e12 * lux * area * QE * expt;
      var signal = Math.min(full, phi);
      var shot = Math.sqrt(Math.max(signal, 0) + dark * expt);
      var snr = (signal / Math.sqrt(shot * shot + rd * rd)) * Math.pow(10, gain / 20);
      var dr = 20 * Math.log10(Math.max(1e-9, full / Math.max(1e-9, rd)));
      return struct({
        signal_electrons: signal,
        noise_electrons: Math.sqrt(shot * shot + rd * rd),
        snr_db: 20 * Math.log10(Math.max(1e-9, snr)),
        dynamic_range_db: dr,
        dynamic_range_stops: dr / 6.0206,
        saturation_exposure_lux: full / Math.max(1e-12, 3.4e12 * area * QE * expt),
        resolution_megapixel: o.megapixel === undefined ? NaN : o.megapixel,
        pixel_pitch_um: px, exposure_s: expt,
        limiting_factor: str(signal < rd * rd ? 'read-noise limited (low light)' : 'shot-noise limited (well exposed)', true),
        quantum_efficiency: QE
      });
    },

    /* ===== audio chain: amplifier, load, sound pressure ===== */
    kubara_audio: function (a) {
      var o = opto(a[0]);
      var sens = o.sensitivity_db_spl_w === undefined ? 92 : o.sensitivity_db_spl_w;
      var target = o.target_spl_db === undefined ? 95 : o.target_spl_db;
      var z = o.impedance_ohm === undefined ? 8 : o.impedance_ohm;
      var ampEff = o.amp_efficiency === undefined ? 0.75 : o.amp_efficiency;
      var head = o.headroom_db === undefined ? 6 : o.headroom_db;
      if (!(z > 0)) { err('The loudload impedance must be positive.'); }
      var pNeeded = Math.pow(10, (target + head - sens) / 10);
      var vRms = Math.sqrt(pNeeded * z);
      var vPeak = Math.SQRT2 * vRms;
      var iRms = vRms / z;
      return struct({
        acoustic_power_w: pNeeded,
        battery_power_w: pNeeded / ampEff,
        output_vrms: vRms,
        output_vpeak: vPeak,
        output_current_rms: iRms,
        required_supply_rail: 2 * vPeak + 1,
        clip_level_db: sens + 10 * Math.log10(Math.max(1e-9, Math.pow(o.rail === undefined ? 5 : o.rail, 2) / (8 * z * 2))),
        load_ohm: z, efficiency: ampEff, headroom_db: head,
        note: str('Class-AB style estimate: rail must exceed 2*Vpeak for a sine at full swing', true)
      });
    },

    /* ===== RF front end cascade and receiver sensitivity ===== */
    kubara_rf_frontend: function (a) {
      var o = opto(a[0]);
      var stages = o.stages ? M(o.stages) : null;
      var dg = [14, 1.0, -2.0, 10], dn = [1.2, 8.0, 6.0, 3.5];
      var tbl = stages || { r: dg.length, c: 2, d: dg.concat(dn) };
      if (tbl.c !== 2) { err('Each RF stage needs [gain_dB, noise_figure_dB].'); }
      var rep = B.kubara_noise_cascade([mat(tbl.r, 2, tbl.d)], 0, null);
      var f = o.noise_figure === undefined ? rep.total_noise_figure_db : o.noise_figure;
      var bw = o.bandwidth_hz === undefined ? 20e6 : o.bandwidth_hz;
      var nfTot = rep.total_noise_figure_db;
      var temp = o.temperature === undefined ? 290 : o.temperature;
      var noiseDbm = 10 * Math.log10(1.380649e-23 * temp * bw) + 30 + nfTot;
      var snrReq = o.required_snr_db === undefined ? 10 : o.required_snr_db;
      var sens = noiseDbm + snrReq;
      var ip3in = o.ip3_in_dbm === undefined ? -12 : o.ip3_in_dbm;
      var gain = rep.total_gain_db;
      return struct({
        total_gain_db: gain,
        total_noise_figure_db: nfTot,
        noise_floor_dbm: noiseDbm,
        receiver_sensitivity_dbm: sens,
        ip3_input_dbm: ip3in,
        ip3_output_dbm: ip3in + gain,
        sfip3_db: ip3in - sens,
        dynamic_range_db: ip3in - sens,
        bandwidth_hz: bw,
        stages: tbl.r,
        spurious_free_range_note: str('SFDR = IIP3 - sensitivity (both in dBm)', true)
      });
    },

    /* ===== PCB copper trace: resistance, current capacity, temperature rise ===== */
    kubara_pcb_trace: function (a) {
      need(a, 2, 'kubara_pcb_trace');
      var widthMm = N(a[0]), thickOz = N(a[1]);
      var o = a[2] ? opto(a[2]) : {};
      var len = o.length_mm === undefined ? 50 : o.length_mm;
      var rise = o.temp_rise_c === undefined ? 10 : o.temp_rise_c;
      var layer = o.layer === undefined ? 'external' : S(o.layer);
      var resist = 1.7241e-8;                               /* copper ohm-m at 20 C */
      var tM = thickOz * 3.5e-5;                            /* 1 oz = 35 um */
      var wM = widthMm * 1e-3;
      if (!(tM > 0 && wM > 0)) { err('Trace width and copper weight must be positive.'); }
      var areaM2 = tM * wM;
      var r = (resist * (len * 1e-3)) / areaM2;
      var kc = layer === 'internal' ? 0.024 : 0.048;
      var x = layer === 'internal' ? 0.44 : 0.44;
      var areaMil2 = (widthMm * 39.3701) * (thickOz * 1.378);
      var amps = kc * Math.pow(rise, x) * Math.pow(areaMil2, 0.725);
      var current = o.current === undefined ? 1 : o.current;
      var dissip = r * current * current;
      return struct({
        resistance_ohm: r,
        resistance_mohm: r * 1000,
        cross_section_mm2: areaM2 * 1e6,
        ipc_2221_current_capacity_a: amps,
        conductor_loss_w: dissip,
        drop_volts: r * current,
        drop_percent_of_3v3: (100 * r * current) / 3.3,
        layer: str(layer, true),
        temperature_rise_c: rise,
        fusing_estimate_a: amps * 2.8,
        note: str('IPC-2221 external conductor: I = 0.048 * dT^0.44 * A^0.725 (A in mil^2)', true)
      });
    },

    /* ===== thermal envelope of the whole device ===== */
    kubara_device_thermal: function (a) {
      var o = opto(a[0]);
      var p = o.power_w === undefined ? 3.2 : o.power_w;
      var theta = o.theta_ja === undefined ? 18 : o.theta_ja;
      var amb = o.ambient_c === undefined ? 25 : o.ambient_c;
      var limit = o.junction_limit_c === undefined ? 85 : o.junction_limit_c;
      var skin = o.skin_limit_c === undefined ? 41 : o.skin_limit_c;
      var mass = o.mass_g === undefined ? 190 : o.mass_g;
      var cp = o.specific_heat === undefined ? 900 : o.specific_heat;
      var area = o.surface_m2 === undefined ? 0.0135 : o.surface_m2;
      var hconv = o.h === undefined ? 8 : o.h;
      var tauBody = (mass * 1e-3 * cp) / (hconv * area);
      var tj = amb + p * theta;
      var sim = B.kubara_thermal([theta / 4 > 0 ? theta : 1, tauBody * (theta > 0 ? 1 : 1) * (hconv * area) / (mass * 1e-3 * cp) * (mass * 1e-3 * cp) / (hconv * area) * (theta > 0 ? theta : 1) , p], 0, null);
      void sim;
      return struct({
        junction_temperature_c: tj,
        temperature_rise_c: p * theta,
        headroom_c: limit - tj,
        safe: tj <= limit,
        power_for_limit_w: (limit - amb) / theta,
        body_time_constant_s: tauBody,
        surface_steady_c: amb + p / (hconv * area),
        skin_touch_compliant: amb + p / (hconv * area) <= skin,
        thermal_resistance_K_per_W: theta,
        ambient_c: amb,
        junction_limit_c: limit,
        dissipation_area_m2: area
      });
    },

    /* ===== usage scenario -> endurance ===== */
    kubara_endurance: function (a) {
      var o = opto(a[0]);
      var cap = o.capacity_ah === undefined ? 4500 : o.capacity_ah;
      var vb = o.battery_v === undefined ? 3.85 : o.battery_v;
      var acts = o.activities ? M(o.activities) : null;
      /* rows: [power_w, minutes] */
      var actsG = [2.8, 0.45, 0.9, 1.6, 0.06], actsM = [40, 120, 60, 30, 600];
      var tbl = acts || { r: actsG.length, c: 2, d: actsG.concat(actsM) };
      if (tbl.c !== 2) { err('Each activity row is [average_power_w, minutes].'); }
      var wh = 0, mins = 0, det = [];
      for (var i = 0; i < tbl.r; i++) {
        var pw = tbl.d[i], mm = tbl.d[i + tbl.r];
        if (!(pw >= 0 && mm >= 0)) { err('Activity ' + (i + 1) + ' has a negative power or duration.'); }
        wh += pw * (mm / 60);
        mins += mm;
        det.push('activity ' + (i + 1) + ': ' + pw.toFixed(2) + 'W for ' + mm.toFixed(0) + ' min = ' + (pw * mm / 60).toFixed(2) + ' Wh');
      }
      var avail = (cap / 1000) * vb * (o.depth_of_discharge === undefined ? 0.95 : o.depth_of_discharge);
      var avgP = mins > 0 ? wh / (mins / 60) : 0;
      return struct({
        scenario_energy_wh: wh,
        scenario_minutes: mins,
        average_power_w: avgP,
        available_energy_wh: avail,
        usage_cycles: avail > 0 ? wh / avail : Infinity,
        endurance_hours: avgP > 0 ? avail / avgP : 0,
        battery_life_percent: wh > 0 ? Math.min(100, (100 * avail) / (wh * (mins / (o.daily_minutes === undefined ? mins : o.daily_minutes)))) : 100,
        detail: strCellOf(det),
        capacity_wh: avail,
        note: str('endurance = usable energy / average scenario power', true)
      });
    }
  });
  function strCellOf(arr) { return cellv(1, arr.length, arr.map(function (s) { return str(s, true); })); }
})();
