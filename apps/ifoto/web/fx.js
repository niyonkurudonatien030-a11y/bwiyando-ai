/* fx.js: the mathematics of the pictures. No screen code here, so the page, the worker and the tests all use it.
   A picture is {d, w, h}: d holds red, green, blue, alpha for each pixel, from 0 to 255. */
(function (root) {
'use strict';
const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
const lum = (r, g, b) => .2126 * r + .7152 * g + .0722 * b;
/** Seeded random numbers: the same seed always gives the same picture. */
function rng(seed) { let s = (seed >>> 0) || 1; return () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function rgb2hsl(r, g, b) {
  r /= 255; g /= 255; b /= 255; const M = Math.max(r, g, b), m = Math.min(r, g, b), c = M - m, l = (M + m) / 2; if (!c) return [0, 0, l];
  const h = M === r ? ((g - b) / c + 6) % 6 : M === g ? (b - r) / c + 2 : (r - g) / c + 4; return [h * 60, c / (1 - Math.abs(2 * l - 1)), l];
}
function hsl2rgb(h, s, l) { const f = n => { const k = (n + h / 30) % 12; return (l - s * Math.min(l, 1 - l) * Math.max(-1, Math.min(k - 3, 9 - k, 1))) * 255; }; return [f(0), f(8), f(4)]; }
const hex = c => { const n = parseInt(c.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };

/* ---------- one table for each colour channel ---------- */
const table = f => { const t = new Uint8ClampedArray(256); for (let i = 0; i < 256; i++) t[i] = Math.round(f(i / 255) * 255); return t; };
function useTables(d, r, g, b) { for (let i = 0; i < d.length; i += 4) { d[i] = r[d[i]]; d[i + 1] = g[d[i + 1]]; d[i + 2] = b[d[i + 2]]; } }
/** A smooth curve through points [x, y] (0 to 255) that never overshoots (Fritsch-Carlson). */
function curveTable(pts) {
  const p = [...pts].sort((a, b) => a[0] - b[0]), n = p.length, t = new Uint8ClampedArray(256);
  if (n < 2) { for (let i = 0; i < 256; i++) t[i] = i; return t; }
  const dx = [], m = [], c = []; for (let i = 0; i < n - 1; i++) { dx[i] = Math.max(1e-6, p[i + 1][0] - p[i][0]); m[i] = (p[i + 1][1] - p[i][1]) / dx[i]; }
  c[0] = m[0]; for (let i = 1; i < n - 1; i++) c[i] = m[i - 1] * m[i] <= 0 ? 0 : 3 * (dx[i - 1] + dx[i]) / ((2 * dx[i] + dx[i - 1]) / m[i - 1] + (dx[i] + 2 * dx[i - 1]) / m[i]); c[n - 1] = m[n - 2];
  for (let x = 0, i = 0; x < 256; x++) {
    if (x <= p[0][0]) { t[x] = p[0][1]; continue; } if (x >= p[n - 1][0]) { t[x] = p[n - 1][1]; continue; }
    while (x > p[i + 1][0]) i++; const h = dx[i], u = (x - p[i][0]) / h, u2 = u * u, u3 = u2 * u;
    t[x] = Math.round((2 * u3 - 3 * u2 + 1) * p[i][1] + (u3 - 2 * u2 + u) * h * c[i] + (-2 * u3 + 3 * u2) * p[i + 1][1] + (u3 - u2) * h * c[i + 1]);
  } return t;
}

/* ---------- adjustments: each pixel on its own ----------
   p: [id, label, smallest, largest, start] */
const ADJ = {
  light: { name: 'Light', p: [['exposure', 'Exposure', -100, 100, 0], ['contrast', 'Contrast', -100, 100, 0], ['highlights', 'Highlights', -100, 100, 0], ['shadows', 'Shadows', -100, 100, 0], ['whites', 'Whites', -100, 100, 0], ['blacks', 'Blacks', -100, 100, 0]],
    fn(d, p) {
      const e = 2 ** (p.exposure / 50), k = Math.tan((p.contrast / 100 * .9 + 1) * Math.PI / 4), s = p.shadows / 100 * .35, h = p.highlights / 100 * .35, w = p.whites / 100 * .2, b = p.blacks / 100 * .2;
      const t = table(x => { x = Math.min(1.6, x * e); x += s * 4 * x * (1 - x) ** 3 * 1.6 * (x < 1 ? 1 : 0) + h * 4 * x ** 3 * Math.max(0, 1 - x) * 1.6; x += w * x ** 4 + b * Math.max(0, 1 - x) ** 4; return (x - .5) * k + .5; }); useTables(d, t, t, t);
    } },
  color: { name: 'Colour', p: [['temp', 'Warmth', -100, 100, 0], ['tint', 'Tint', -100, 100, 0], ['vibrance', 'Vibrance', -100, 100, 0], ['saturation', 'Saturation', -100, 100, 0]],
    fn(d, p) {
      const T = p.temp / 100 * .28, G = p.tint / 100 * .16, a = table(x => x * (1 + T + G / 2)), g = table(x => x * (1 - G)), b = table(x => x * (1 - T + G / 2)); useTables(d, a, g, b);
      const S = p.saturation / 100, V = p.vibrance / 100; if (!S && !V) return;
      for (let i = 0; i < d.length; i += 4) { const r = d[i], q = d[i + 1], c = d[i + 2], M = Math.max(r, q, c), m = Math.min(r, q, c), y = lum(r, q, c), k = 1 + S + V * (1 - (M - m) / 255) ** 2; d[i] = y + (r - y) * k; d[i + 1] = y + (q - y) * k; d[i + 2] = y + (c - y) * k; }
    } },
  hsl: { name: 'Hue', p: [['hue', 'Hue', -180, 180, 0], ['sat', 'Saturation', -100, 100, 0], ['lig', 'Lightness', -100, 100, 0]],
    fn(d, p) { const s = p.sat / 100, l = p.lig / 100; for (let i = 0; i < d.length; i += 4) { const c = rgb2hsl(d[i], d[i + 1], d[i + 2]), q = hsl2rgb((c[0] + p.hue + 360) % 360, clamp(s < 0 ? c[1] * (1 + s) : c[1] + (1 - c[1]) * s * c[1], 0, 1), clamp(l < 0 ? c[2] * (1 + l) : c[2] + (1 - c[2]) * l, 0, 1)); d[i] = q[0]; d[i + 1] = q[1]; d[i + 2] = q[2]; } } },
  levels: { name: 'Levels', p: [['lo', 'Dark point', 0, 250, 0], ['mid', 'Middle', 10, 300, 100], ['hi', 'Bright point', 5, 255, 255], ['olo', 'Output dark', 0, 255, 0], ['ohi', 'Output bright', 0, 255, 255]],
    fn(d, p) { const hi = Math.max(p.hi, p.lo + 1), t = table(x => (p.olo + clamp((x * 255 - p.lo) / (hi - p.lo), 0, 1) ** (100 / p.mid) * (p.ohi - p.olo)) / 255); useTables(d, t, t, t); } },
  curves: { name: 'Curves', p: [], curve: 1, start: () => ({ rgb: [[0, 0], [255, 255]], r: [[0, 0], [255, 255]], g: [[0, 0], [255, 255]], b: [[0, 0], [255, 255]] }),
    fn(d, p) { const a = curveTable(p.rgb), j = c => { const t = curveTable(c); return a.map(v => t[v]); }; useTables(d, j(p.r), j(p.g), j(p.b)); } },
  balance: { name: 'Colour balance', p: [['sr', 'Shadows: red', -100, 100, 0], ['sg', 'Shadows: green', -100, 100, 0], ['sb', 'Shadows: blue', -100, 100, 0], ['hr', 'Highlights: red', -100, 100, 0], ['hg', 'Highlights: green', -100, 100, 0], ['hb', 'Highlights: blue', -100, 100, 0]],
    fn(d, p) { const f = (s, h) => table(x => x + s / 100 * .3 * (1 - x) ** 2 + h / 100 * .3 * x ** 2); useTables(d, f(p.sr, p.hr), f(p.sg, p.hg), f(p.sb, p.hb)); } },
  bw: { name: 'Black and white', p: [['r', 'Reds', -100, 200, 30], ['g', 'Greens', -100, 200, 59], ['b', 'Blues', -100, 200, 11], ['tone', 'Brown tone', 0, 100, 0]],
    fn(d, p) { const s = (p.r + p.g + p.b) / 100 || 1, t = p.tone / 100; for (let i = 0; i < d.length; i += 4) { const y = (d[i] * p.r + d[i + 1] * p.g + d[i + 2] * p.b) / 100 / (s > .3 ? s : 1); d[i] = y + 38 * t; d[i + 1] = y + 12 * t; d[i + 2] = y - 26 * t; } } },
  duotone: { name: 'Two colours', p: [], colors: [['a', 'Dark parts', '#12304f'], ['b', 'Light parts', '#ffd98a']], start: () => ({ a: '#12304f', b: '#ffd98a' }),
    fn(d, p) { const a = hex(p.a), b = hex(p.b); for (let i = 0; i < d.length; i += 4) { const y = lum(d[i], d[i + 1], d[i + 2]) / 255; for (let k = 0; k < 3; k++) d[i + k] = a[k] + (b[k] - a[k]) * y; } } },
  threshold: { name: 'Threshold', p: [['at', 'Level', 1, 254, 128]], fn(d, p) { for (let i = 0; i < d.length; i += 4) d[i] = d[i + 1] = d[i + 2] = lum(d[i], d[i + 1], d[i + 2]) >= p.at ? 255 : 0; } },
  posterize: { name: 'Posterise', p: [['n', 'Steps', 2, 16, 5]], fn(d, p) { const t = table(x => Math.round(x * (p.n - 1)) / (p.n - 1)); useTables(d, t, t, t); } },
  invert: { name: 'Invert', p: [], fn(d) { const t = table(x => 1 - x); useTables(d, t, t, t); } }
};
const startOf = k => ADJ[k].start ? ADJ[k].start() : Object.fromEntries(ADJ[k].p.map(q => [q[0], q[4]]));

/* ---------- blurs and neighbours ---------- */
/** Mean of a (2r+1) square, for one channel of floats. The time does not depend on r. */
function box(a, w, h, r) {
  const t = new Float32Array(a.length), o = new Float32Array(a.length), n = 2 * r + 1;
  for (let y = 0; y < h; y++) { const q = y * w; let s = 0; for (let x = -r; x <= r; x++) s += a[q + clamp(x, 0, w - 1)]; for (let x = 0; x < w; x++) { t[q + x] = s / n; s += a[q + Math.min(w - 1, x + r + 1)] - a[q + Math.max(0, x - r)]; } }
  for (let x = 0; x < w; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[clamp(y, 0, h - 1) * w + x]; for (let y = 0; y < h; y++) { o[y * w + x] = s / n; s += t[Math.min(h - 1, y + r + 1) * w + x] - t[Math.max(0, y - r) * w + x]; } }
  return o;
}
const chan = (d, k) => { const o = new Float32Array(d.length / 4); for (let i = 0, j = k; j < d.length; i++, j += 4) o[i] = d[j]; return o; };
/** Three box blurs are close to a Gaussian blur. Colours are weighted by alpha, so clear edges stay clean. */
function blur(im, sigma) {
  const { d, w, h } = im; if (sigma < .3) return im; const r = Math.max(1, Math.round(sigma * .94)), a = chan(d, 3), A = [0, 1, 2].map(k => { const c = chan(d, k); for (let i = 0; i < c.length; i++) c[i] *= a[i] / 255; return c; });
  const b3 = c => box(box(box(c, w, h, r), w, h, r), w, h, r), B = b3(a), C = A.map(b3); for (let i = 0, j = 0; i < B.length; i++, j += 4) { const q = B[i] > .01 ? 255 / B[i] : 0; d[j] = C[0][i] * q; d[j + 1] = C[1][i] * q; d[j + 2] = C[2][i] * q; d[j + 3] = B[i]; } return im;
}
const copy = im => ({ d: new Uint8ClampedArray(im.d), w: im.w, h: im.h });
function unsharp(im, sigma, k, limit = 0) { const b = blur(copy(im), sigma).d, d = im.d; for (let i = 0; i < d.length; i++) if (i % 4 !== 3) { const v = d[i] - b[i]; if (Math.abs(v) > limit) d[i] += v * k; } return im; }
/** Guided filter: smooths a map p but keeps the edges of the guide I (both 0 to 1). */
function guided(I, p, w, h, r, eps) {
  const n = I.length, m = a => box(a, w, h, r), Ip = new Float32Array(n), II = new Float32Array(n); for (let i = 0; i < n; i++) { Ip[i] = I[i] * p[i]; II[i] = I[i] * I[i]; }
  const mI = m(I), mp = m(p), c = m(Ip), v = m(II), a = new Float32Array(n), b = new Float32Array(n); for (let i = 0; i < n; i++) { a[i] = (c[i] - mI[i] * mp[i]) / (v[i] - mI[i] * mI[i] + eps); b[i] = mp[i] - a[i] * mI[i]; }
  const A = m(a), B = m(b), o = new Float32Array(n); for (let i = 0; i < n; i++) o[i] = A[i] * I[i] + B[i]; return o;
}
function sample(d, w, h, x, y, o, j) { x = clamp(x, 0, w - 1.001); y = clamp(y, 0, h - 1.001); const a = x | 0, b = y | 0, u = x - a, v = y - b, q = (b * w + a) * 4, r = q + w * 4; for (let k = 0; k < 4; k++) o[j + k] = (d[q + k] * (1 - u) + d[q + 4 + k] * u) * (1 - v) + (d[r + k] * (1 - u) + d[r + 4 + k] * u) * v; }
function warp(im, f) { const s = new Uint8ClampedArray(im.d), { w, h, d } = im; for (let y = 0, j = 0; y < h; y++) for (let x = 0; x < w; x++, j += 4) { const [a, b] = f(x, y); sample(s, w, h, a, b, d, j); } return im; }

/* ---------- filters: they look at neighbours ----------
   Sizes are given for a picture 1000 pixels wide and grow with the picture. */
const S = im => Math.max(im.w, im.h) / 1000;
const FIL = {
  blur: { name: 'Blur', p: [['r', 'Amount', 1, 60, 8]], fn: (im, p) => blur(im, p.r * S(im)) },
  sharpen: { name: 'Sharpen', p: [['k', 'Amount', 0, 300, 90], ['r', 'Width', 5, 50, 12]], fn: (im, p) => unsharp(im, Math.max(.6, p.r / 10 * S(im)), p.k / 100, 2) },
  clarity: { name: 'Clarity', p: [['k', 'Amount', -100, 150, 50]], fn: (im, p) => unsharp(im, 22 * S(im), p.k / 180) },
  denoise: { name: 'Reduce noise', p: [['k', 'Amount', 1, 100, 35]], fn(im, p) { const { d, w, h } = im, r = Math.max(1, Math.round(3 * S(im))), e = (p.k / 100 * .22) ** 2; for (let k = 0; k < 3; k++) { const c = chan(d, k).map(v => v / 255), o = guided(c, c, w, h, r, e); for (let i = 0, j = k; i < o.length; i++, j += 4) d[j] = o[i] * 255; } return im; } },
  tilt: { name: 'Tilt blur', p: [['r', 'Blur', 1, 40, 14], ['y', 'Sharp line', 0, 100, 60], ['s', 'Sharp width', 2, 60, 18]], fn(im, p) { const { d, w, h } = im, b = blur(copy(im), p.r * S(im)).d; for (let y = 0, j = 0; y < h; y++) { const t = clamp((Math.abs(y / h * 100 - p.y) - p.s / 2) / 18, 0, 1); for (let x = 0; x < w; x++) for (let k = 0; k < 4; k++, j++) d[j] += (b[j] - d[j]) * t; } return im; } },
  motion: { name: 'Motion blur', p: [['r', 'Length', 2, 120, 30], ['a', 'Angle', 0, 180, 0]], fn(im, p) { const { d, w, h } = im, s = new Uint8ClampedArray(d), n = Math.max(2, Math.min(48, Math.round(p.r * S(im)))), L = p.r * S(im), c = Math.cos(p.a * Math.PI / 180), q = Math.sin(p.a * Math.PI / 180); for (let y = 0, j = 0; y < h; y++) for (let x = 0; x < w; x++, j += 4) { let r = 0, g = 0, b = 0, a = 0; for (let i = 0; i < n; i++) { const t = (i / (n - 1) - .5) * L, k = (clamp(Math.round(y + q * t), 0, h - 1) * w + clamp(Math.round(x + c * t), 0, w - 1)) * 4; r += s[k]; g += s[k + 1]; b += s[k + 2]; a += s[k + 3]; } d[j] = r / n; d[j + 1] = g / n; d[j + 2] = b / n; d[j + 3] = a / n; } return im; } },
  glow: { name: 'Glow', p: [['k', 'Amount', 0, 100, 45], ['r', 'Width', 4, 60, 22]], fn(im, p) { const b = blur(copy(im), p.r * S(im)).d, d = im.d, k = p.k / 100; for (let i = 0; i < d.length; i++) if (i % 4 !== 3) d[i] += (255 - (255 - d[i]) * (255 - b[i] * .8) / 255 - d[i]) * k; return im; } },
  vignette: { name: 'Vignette', p: [['k', 'Amount', -100, 100, 45], ['s', 'Size', 10, 100, 50]], fn(im, p) { const { d, w, h } = im, k = p.k / 100, s = p.s / 100 * 1.1; for (let y = 0, j = 0; y < h; y++) for (let x = 0; x < w; x++, j += 4) { const r = Math.hypot(x / w - .5, y / h - .5) / .707, t = clamp((r - s * .55) / (1.05 - s * .55), 0, 1), m = t * t * (3 - 2 * t) * k; for (let q = 0; q < 3; q++) d[j + q] = m > 0 ? d[j + q] * (1 - m) : d[j + q] + (255 - d[j + q]) * -m; } return im; } },
  grain: { name: 'Film grain', p: [['k', 'Amount', 1, 100, 25], ['c', 'Colour', 0, 1, 0]], fn(im, p) { const d = im.d, R = rng(7), k = p.k * .9; for (let i = 0; i < d.length; i += 4) { const n = (R() + R() - 1) * k; if (p.c) { d[i] += n; d[i + 1] += (R() + R() - 1) * k; d[i + 2] += (R() + R() - 1) * k; } else { d[i] += n; d[i + 1] += n; d[i + 2] += n; } } return im; } },
  pixel: { name: 'Pixels', p: [['n', 'Size', 2, 80, 14]], fn(im, p) { const { d, w, h } = im, n = Math.max(2, Math.round(p.n * S(im))); for (let y = 0; y < h; y += n) for (let x = 0; x < w; x += n) { const X = Math.min(w, x + n), Y = Math.min(h, y + n), s = [0, 0, 0, 0]; for (let b = y; b < Y; b++) for (let a = x; a < X; a++) for (let k = 0; k < 4; k++) s[k] += d[(b * w + a) * 4 + k]; const c = (X - x) * (Y - y); for (let b = y; b < Y; b++) for (let a = x; a < X; a++) for (let k = 0; k < 4; k++) d[(b * w + a) * 4 + k] = s[k] / c; } return im; } },
  halftone: { name: 'Print dots', p: [['n', 'Dot size', 4, 30, 9]], fn(im, p) { const { d, w, h } = im, n = Math.max(3, p.n * S(im)), b = blur(copy(im), n / 3).d, c = Math.SQRT1_2; for (let y = 0, j = 0; y < h; y++) for (let x = 0; x < w; x++, j += 4) { const u = (x + y) * c, v = (y - x) * c, cu = (Math.floor(u / n) + .5) * n, cv = (Math.floor(v / n) + .5) * n, X = clamp(Math.round((cu - cv) * c), 0, w - 1), Y = clamp(Math.round((cu + cv) * c), 0, h - 1), q = (Y * w + X) * 4, y_ = lum(b[q], b[q + 1], b[q + 2]) / 255, r = Math.hypot(u - cu, v - cv) / n, on = clamp((Math.sqrt(1 - y_) * .72 - r) * n + .5, 0, 1); for (let k = 0; k < 3; k++) d[j + k] = 250 + (b[q + k] * .75 - 250) * on; } return im; } },
  sketch: { name: 'Pencil', p: [['r', 'Line width', 2, 30, 9], ['c', 'Keep colour', 0, 100, 0]], fn(im, p) { const { d, w, h } = im, n = w * h, g = new Float32Array(n); for (let i = 0, j = 0; i < n; i++, j += 4) g[i] = 255 - lum(d[j], d[j + 1], d[j + 2]); const r = Math.max(1, Math.round(p.r * S(im) * .7)), b = box(box(g, w, h, r), w, h, r), k = p.c / 100; for (let i = 0, j = 0; i < n; i++, j += 4) { const y = clamp((255 - g[i]) * 255 / Math.max(1, 255 - b[i]), 0, 255), z = (y / 255) ** 2.2; for (let q = 0; q < 3; q++) d[j + q] = 255 * z * (1 - k) + (255 - (255 - d[j + q]) * .8) * z * k; } return im; } },
  oil: { name: 'Oil paint', p: [['r', 'Brush', 1, 8, 3]], fn(im, p) { /* Kuwahara: take the calmest of four squares */
    const { d, w, h } = im, r = Math.max(1, Math.round(p.r * Math.max(.7, S(im)))), n = w * h, R = Math.max(1, r >> 1), L = new Float32Array(n); for (let i = 0, j = 0; i < n; i++, j += 4) L[i] = lum(d[j], d[j + 1], d[j + 2]); const m = box(L, w, h, R), v = box(L.map(x => x * x), w, h, R), C = [0, 1, 2].map(k => box(chan(d, k), w, h, R)), D = [[-R, -R], [R, -R], [-R, R], [R, R]];
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) { let best = 1e9, q = i; for (const [a, b] of D) { const k = clamp(y + b, 0, h - 1) * w + clamp(x + a, 0, w - 1), s = v[k] - m[k] * m[k]; if (s < best) { best = s; q = k; } } for (let k = 0; k < 3; k++) d[i * 4 + k] = C[k][q]; } return im; } },
  emboss: { name: 'Relief', p: [['k', 'Depth', 1, 10, 3]], fn(im, p) { const { d, w, h } = im, s = new Uint8ClampedArray(d), o = Math.max(1, Math.round(S(im))); for (let y = 0, j = 0; y < h; y++) for (let x = 0; x < w; x++, j += 4) { const a = (clamp(y - o, 0, h - 1) * w + clamp(x - o, 0, w - 1)) * 4, b = (clamp(y + o, 0, h - 1) * w + clamp(x + o, 0, w - 1)) * 4, v = 128 + (lum(s[b], s[b + 1], s[b + 2]) - lum(s[a], s[a + 1], s[a + 2])) * p.k * .5; d[j] = d[j + 1] = d[j + 2] = v; } return im; } },
  edges: { name: 'Edges', p: [['k', 'Strength', 1, 10, 4]], fn(im, p) { const { d, w, h } = im, L = new Float32Array(w * h); for (let i = 0, j = 0; j < d.length; i++, j += 4) L[i] = lum(d[j], d[j + 1], d[j + 2]); const g = (x, y) => L[clamp(y, 0, h - 1) * w + clamp(x, 0, w - 1)]; for (let y = 0, j = 0; y < h; y++) for (let x = 0; x < w; x++, j += 4) { const a = g(x + 1, y - 1) + 2 * g(x + 1, y) + g(x + 1, y + 1) - g(x - 1, y - 1) - 2 * g(x - 1, y) - g(x - 1, y + 1), b = g(x - 1, y + 1) + 2 * g(x, y + 1) + g(x + 1, y + 1) - g(x - 1, y - 1) - 2 * g(x, y - 1) - g(x + 1, y - 1); d[j] = d[j + 1] = d[j + 2] = Math.hypot(a, b) * p.k / 4; } return im; } },
  twirl: { name: 'Twirl', p: [['a', 'Angle', -360, 360, 120], ['r', 'Size', 10, 100, 70]], fn(im, p) { const cx = im.w / 2, cy = im.h / 2, R = Math.min(cx, cy) * p.r / 50; return warp(im, (x, y) => { const X = x - cx, Y = y - cy, r = Math.hypot(X, Y); if (r >= R) return [x, y]; const t = p.a * Math.PI / 180 * (1 - r / R) ** 2, c = Math.cos(t), s = Math.sin(t); return [cx + X * c - Y * s, cy + X * s + Y * c]; }); } },
  bulge: { name: 'Bulge', p: [['k', 'Amount', -90, 90, 45], ['r', 'Size', 10, 100, 70]], fn(im, p) { const cx = im.w / 2, cy = im.h / 2, R = Math.min(cx, cy) * p.r / 50; return warp(im, (x, y) => { const X = x - cx, Y = y - cy, r = Math.hypot(X, Y) / R; if (r >= 1 || !r) return [x, y]; const f = r ** (p.k / 100); return [cx + X * f, cy + Y * f]; }); } }
};

/* ---------- looks: several steps in one tap ---------- */
const LOOKS = [
  ['Kivu evening', [['light', { contrast: 14, highlights: -18, shadows: 12 }], ['color', { temp: 34, vibrance: 28 }], ['balance', { sb: 22, hr: 14, hb: -16 }]]],
  ['Volcano mist', [['light', { contrast: -18, blacks: 48, highlights: -12 }], ['color', { temp: -16, saturation: -26 }], ['balance', { sb: 16, sg: 6 }]]],
  ['Tea hills', [['light', { exposure: 6, contrast: 12 }], ['color', { vibrance: 46, tint: -14, temp: 8 }]]],
  ['Clean and bright', [['light', { exposure: 16, contrast: 8, shadows: 26, whites: 20 }], ['color', { vibrance: 14 }]]],
  ['Strong', [['light', { contrast: 40, blacks: -20, shadows: 10 }], ['color', { vibrance: 24 }]]],
  ['Soft film', [['levels', { olo: 22, ohi: 244 }], ['color', { temp: 12, saturation: -14 }], ['balance', { sg: 8, sb: 12, hr: 10 }]]],
  ['Old photo', [['bw', { tone: 72 }], ['levels', { olo: 26, ohi: 238 }]]],
  ['Black and white', [['bw', { r: 40, g: 50, b: 10 }], ['light', { contrast: 26 }]]],
  ['Silver', [['bw', { r: 60, g: 40, b: 0 }], ['light', { contrast: 8, blacks: 30, highlights: 14 }]]],
  ['Night blue', [['light', { exposure: -30, contrast: 14 }], ['color', { temp: -52, saturation: -10 }]]],
  ['Clay', [['duotone', { a: '#2b120b', b: '#f6c79a' }]]],
  ['Blueprint', [['duotone', { a: '#0d2f6b', b: '#eaf3ff' }]]]
].map(([name, s]) => ({ name, steps: s.map(([k, p]) => [k, { ...startOf(k), ...p }]) }));
const look = (d, L) => { for (const [k, p] of L.steps) ADJ[k].fn(d, p); };

/* ---------- selections ---------- */
/** Pixels like the one at (x, y). near: only those that touch each other. */
function wand(d, w, h, x, y, tol, near) {
  const m = new Uint8Array(w * h), q = (y * w + x) * 4, R = d[q], G = d[q + 1], B = d[q + 2], A = d[q + 3], t = (tol * 2.2) ** 2 + 1, ok = i => { const j = i * 4, r = d[j] - R, g = d[j + 1] - G, b = d[j + 2] - B, a = d[j + 3] - A; return r * r + g * g + b * b + a * a <= t; };
  if (!near) { for (let i = 0; i < m.length; i++) if (ok(i)) m[i] = 255; return m; }
  const st = new Int32Array(w * h); let n = 0; st[n++] = y * w + x; m[y * w + x] = 255;
  while (n) { const i = st[--n], X = i % w; if (X && !m[i - 1] && ok(i - 1)) { m[i - 1] = 255; st[n++] = i - 1; } if (X < w - 1 && !m[i + 1] && ok(i + 1)) { m[i + 1] = 255; st[n++] = i + 1; } if (i >= w && !m[i - w] && ok(i - w)) { m[i - w] = 255; st[n++] = i - w; } if (i < w * (h - 1) && !m[i + w] && ok(i + w)) { m[i + w] = 255; st[n++] = i + w; } }
  return m;
}
/** Grow (r > 0) or shrink (r < 0) a mask. */
function grow(m, w, h, r) { const n = Math.abs(r); if (!n) return m; const b = box(Float32Array.from(m, v => v / 255), w, h, n), e = .5 / (2 * n + 1) ** 2, o = new Uint8Array(m.length); for (let i = 0; i < o.length; i++) o[i] = r > 0 ? b[i] > e ? 255 : 0 : b[i] > 1 - e ? 255 : 0; return o; }
function feather(m, w, h, r) { const b = box(box(Float32Array.from(m), w, h, r), w, h, r); return Uint8Array.from(b, v => Math.round(clamp(v, 0, 255))); }
function shrinkTo(d, w, h, W, H) { const o = new Float32Array(W * H * 4); for (let y = 0; y < H; y++) { const a = Math.floor(y * h / H), b = Math.max(a + 1, Math.floor((y + 1) * h / H)); for (let x = 0; x < W; x++) { const c = Math.floor(x * w / W), e = Math.max(c + 1, Math.floor((x + 1) * w / W)), j = (y * W + x) * 4; let n = 0; for (let v = a; v < b; v++) for (let u = c; u < e; u++, n++) for (let k = 0; k < 4; k++) o[j + k] += d[(v * w + u) * 4 + k]; for (let k = 0; k < 4; k++) o[j + k] /= n; } } return o; }
function kmeans(P, k, R) { /* P: [r,g,b, r,g,b, ...] -> centres with weight and spread */
  const n = P.length / 3; if (!n) return []; k = Math.min(k, n); const C = []; for (let i = 0; i < k; i++) { const q = Math.floor((i + R()) / k * n) * 3; C.push([P[q], P[q + 1], P[q + 2]]); } const at = new Uint8Array(n);
  for (let it = 0; it < 8; it++) { const s = C.map(() => [0, 0, 0, 0]); for (let i = 0; i < n; i++) { let b = 1e9, z = 0; for (let c = 0; c < C.length; c++) { const e = (P[i * 3] - C[c][0]) ** 2 + (P[i * 3 + 1] - C[c][1]) ** 2 + (P[i * 3 + 2] - C[c][2]) ** 2; if (e < b) { b = e; z = c; } } at[i] = z; s[z][0] += P[i * 3]; s[z][1] += P[i * 3 + 1]; s[z][2] += P[i * 3 + 2]; s[z][3]++; } s.forEach((q, c) => { if (q[3]) C[c] = [q[0] / q[3], q[1] / q[3], q[2] / q[3]]; }); }
  const v = C.map(() => [0, 0]); for (let i = 0; i < n; i++) { const c = C[at[i]]; v[at[i]][0] += (P[i * 3] - c[0]) ** 2 + (P[i * 3 + 1] - c[1]) ** 2 + (P[i * 3 + 2] - c[2]) ** 2; v[at[i]][1]++; } return C.map((c, i) => ({ c, w: v[i][1] / n, s: v[i][0] / Math.max(1, v[i][1]) / 3 + 40 })).filter(c => c.w);
}
/** Find the main subject. Colours at the edge (or outside the box r = [x0,y0,x1,y1]) are background; the rest is decided by
    colour and by edges. Works best when the subject has other colours than its surroundings. Returns a soft mask. */
function subject(d, w, h, r) {
  const k = Math.min(1, 320 / Math.max(w, h)), W = Math.max(8, Math.round(w * k)), H = Math.max(8, Math.round(h * k)), s = shrinkTo(d, w, h, W, H), n = W * H, R = rng(3), b = r ? [r[0] * k, r[1] * k, r[2] * k, r[3] * k] : [W * .05, H * .05, W * .95, H * 1.01];
  const out = i => { const x = i % W, y = i / W | 0; return x < b[0] || y < b[1] || x > b[2] || y > b[3]; }, I = new Float32Array(n); let q = new Float32Array(n);
  for (let i = 0; i < n; i++) { I[i] = lum(s[i * 4], s[i * 4 + 1], s[i * 4 + 2]) / 255; const x = ((i % W) - (b[0] + b[2]) / 2) / (b[2] - b[0]), y = ((i / W | 0) - (b[1] + b[3]) / 2) / (b[3] - b[1]); q[i] = out(i) ? 0 : x * x + y * y < .06 ? .9 : .5; }
  const like = (G, i) => { let p = 1e-9; for (const g of G) { const e = (s[i * 4] - g.c[0]) ** 2 + (s[i * 4 + 1] - g.c[1]) ** 2 + (s[i * 4 + 2] - g.c[2]) ** 2; p += g.w * Math.exp(-e / (2 * g.s)) / g.s ** 1.5; } return p; };
  for (let it = 0; it < 6; it++) {
    const F = [], B = []; for (let i = 0; i < n; i++) { if (s[i * 4 + 3] < 20) continue; if (q[i] > (it ? .55 : .8)) F.push(s[i * 4], s[i * 4 + 1], s[i * 4 + 2]); if (it ? q[i] < .45 : out(i)) B.push(s[i * 4], s[i * 4 + 1], s[i * 4 + 2]); } if (F.length < 30 || B.length < 30) break;
    const gf = kmeans(F, 6, R), gb = kmeans(B, 8, R), u = new Float32Array(n); for (let i = 0; i < n; i++) u[i] = out(i) || s[i * 4 + 3] < 20 ? -9 : clamp(Math.log(like(gf, i) / like(gb, i)), -6, 6) * .55;
    let z = Float32Array.from(u, v => 1 / (1 + Math.exp(-v))); for (let j = 0; j < 8; j++) { const g = guided(I, z, W, H, 4, .0012); for (let i = 0; i < n; i++) z[i] = 1 / (1 + Math.exp(-(u[i] + 5 * (2 * clamp(g[i], 0, 1) - 1)))); } q = z;
  }
  // keep the large pieces, fill small holes
  const tidy = (on, small) => { const seen = new Uint8Array(n), st = new Int32Array(n); let parts = []; for (let i = 0; i < n; i++) if (!seen[i] && on(i)) { let c = 0, a = 0, e = 0; st[c++] = i; seen[i] = 1; const L = []; while (c) { const j = st[--c]; L.push(j); const x = j % W, y = j / W | 0; if (!x || !y || x === W - 1 || y === H - 1) e = 1; for (const t of [x ? j - 1 : -1, x < W - 1 ? j + 1 : -1, y ? j - W : -1, y < H - 1 ? j + W : -1]) if (t >= 0 && !seen[t] && on(t)) { seen[t] = 1; st[c++] = t; } } parts.push({ L, e }); } small(parts); };
  tidy(i => q[i] >= .5, P => { const M = Math.max(0, ...P.map(p => p.L.length)); P.forEach(p => { if (p.L.length < M * .12) p.L.forEach(i => q[i] = 0); }); }); tidy(i => q[i] < .5, P => P.forEach(p => { if (!p.e && p.L.length < n * .01) p.L.forEach(i => q[i] = 1); }));
  // back to full size, following the real edges
  const m = new Float32Array(w * h), g = new Float32Array(w * h); for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i++) { const X = clamp((x + .5) * W / w - .5, 0, W - 1.001), Y = clamp((y + .5) * H / h - .5, 0, H - 1.001), a = X | 0, c = Y | 0, u = X - a, v = Y - c, j = c * W + a; m[i] = (q[j] * (1 - u) + q[j + 1] * u) * (1 - v) + (q[j + W] * (1 - u) + q[j + W + 1] * u) * v; g[i] = lum(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]) / 255; }
  const o = k < 1 ? guided(g, m, w, h, Math.max(2, Math.round(1.6 / k)), 4e-4) : m; return Uint8Array.from(o, v => Math.round(clamp((v - .3) / .4, 0, 1) * 255));
}

/* ---------- fill a hole with parts of the same picture (PatchMatch, Barnes and others, 2009) ---------- */
function fillHole(im, mask, tell) {
  const { d, w, h } = im, R = rng(11), half = 3; let x0 = w, y0 = h, x1 = -1, y1 = -1; for (let i = 0; i < mask.length; i++) if (mask[i] > 20) { const x = i % w, y = i / w | 0; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } if (x1 < 0) return im;
  // work around the hole only
  const pad = Math.max(40, Math.round(Math.max(x1 - x0, y1 - y0) * 1.1)); x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(w, x1 + pad + 1); y1 = Math.min(h, y1 + pad + 1); const cw = x1 - x0, ch = y1 - y0, crop = new Uint8ClampedArray(cw * ch * 4), cm = new Uint8Array(cw * ch);
  for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) { const a = ((y + y0) * w + x + x0), b = y * cw + x; cm[b] = mask[a] > 20 || d[a * 4 + 3] < 8 ? 1 : 0; for (let k = 0; k < 4; k++) crop[b * 4 + k] = d[a * 4 + k]; }
  const K = Math.min(1, 340 / Math.max(cw, ch)), levels = []; { let W = Math.max(8, Math.round(cw * K)), H = Math.max(8, Math.round(ch * K)); for (;;) { levels.unshift([W, H]); if (Math.min(W, H) <= 28 || levels.length > 6) break; W = Math.max(8, Math.round(W / 2)); H = Math.max(8, Math.round(H / 2)); } }
  let prev = null;
  levels.forEach(([W, H], L) => {
    const n = W * H, c = shrinkTo(crop, cw, ch, W, H), M = new Uint8Array(n); { const t = new Float32Array(cw * ch * 4); for (let i = 0; i < cm.length; i++) t[i * 4] = cm[i]; const s = shrinkTo(t, cw, ch, W, H); for (let i = 0; i < n; i++) M[i] = s[i * 4] > .001 ? 1 : 0; }
    // which patches are whole and real; which touch the hole
    const S_ = new Int32Array((W + 1) * (H + 1)); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) S_[(y + 1) * (W + 1) + x + 1] = M[y * W + x] + S_[y * (W + 1) + x + 1] + S_[(y + 1) * (W + 1) + x] - S_[y * (W + 1) + x];
    const sum = (x, y) => { const a = Math.max(0, x - half), b = Math.max(0, y - half), e = Math.min(W, x + half + 1), f = Math.min(H, y + half + 1); return S_[f * (W + 1) + e] - S_[b * (W + 1) + e] - S_[f * (W + 1) + a] + S_[b * (W + 1) + a]; };
    const good = new Uint8Array(n), src = [], T = []; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const s = sum(x, y), i = y * W + x; if (!s && x >= half && y >= half && x < W - half && y < H - half) { good[i] = 1; src.push(i); } if (s) T.push(i); } if (!src.length || !T.length) return;
    const nn = new Int32Array(n).fill(-1), cost = new Float32Array(n);
    if (prev) { for (let i = 0; i < n; i++) if (M[i]) { const X = Math.min(prev.W - 1, (i % W) * prev.W / W | 0), Y = Math.min(prev.H - 1, (i / W | 0) * prev.H / H | 0), j = Y * prev.W + X; for (let k = 0; k < 4; k++) c[i * 4 + k] = prev.c[j * 4 + k]; } }
    else { // first guess: spread the border inwards
      const ok = Uint8Array.from(M, v => 1 - v); for (let left = 1, g = 0; left && g < W + H; g++) { left = 0; const add = []; for (let i = 0; i < n; i++) if (!ok[i]) { const x = i % W, y = i / W | 0; let q = 0; const s = [0, 0, 0]; for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const X = x + a, Y = y + b, j = Y * W + X; if (X >= 0 && Y >= 0 && X < W && Y < H && ok[j]) { q++; for (let k = 0; k < 3; k++) s[k] += c[j * 4 + k]; } } if (q) { add.push(i); for (let k = 0; k < 3; k++) c[i * 4 + k] = s[k] / q; c[i * 4 + 3] = 255; } else left = 1; } add.forEach(i => ok[i] = 1); }
    }
    const dist = (a, b, lim) => { const ax = a % W, ay = a / W | 0; let s = 0, q = 0; for (let v = -half; v <= half; v++) { const y = ay + v; if (y < 0 || y >= H) continue; for (let u = -half; u <= half; u++) { const x = ax + u; if (x < 0 || x >= W) continue; const i = (y * W + x) * 4, j = (b + v * W + u) * 4, e = c[i] - c[j], f = c[i + 1] - c[j + 1], g = c[i + 2] - c[j + 2]; s += (e * e + f * f + g * g) * (M[y * W + x] ? 1 : 2.5); q += M[y * W + x] ? 1 : 2.5; } if (s > lim * 160) return 1e12; } return s / q; };
    const attempt = (i, b) => { if (b < 0 || b >= n || !good[b]) return; const e = dist(i, b, cost[i]); if (e < cost[i]) { cost[i] = e; nn[i] = b; } };
    for (const i of T) { nn[i] = src[R() * src.length | 0]; if (prev && prev.nn) { const X = Math.min(prev.W - 1, (i % W) * prev.W / W | 0), Y = Math.min(prev.H - 1, (i / W | 0) * prev.H / H | 0), j = prev.nn[Y * prev.W + X]; if (j >= 0) { const a = clamp(Math.round((i % W) + ((j % prev.W) - X) * W / prev.W), half, W - half - 1), b = clamp(Math.round((i / W | 0) + ((j / prev.W | 0) - Y) * H / prev.H), half, H - half - 1); if (good[b * W + a]) nn[i] = b * W + a; } } }
    const rounds = L === levels.length - 1 ? 4 : 7;
    for (let it = 0; it < rounds; it++) {
      for (const i of T) cost[i] = dist(i, nn[i], 1e9);
      for (let pass = 0; pass < 2; pass++) { const back = (pass + it) & 1; for (let z = 0; z < T.length; z++) { const i = T[back ? T.length - 1 - z : z], x = i % W, e = back ? 1 : -1; if (x + e >= 0 && x + e < W && nn[i + e] >= 0) attempt(i, nn[i + e] - e); const j = i + e * W; if (j >= 0 && j < n && nn[j] >= 0) attempt(i, nn[j] - e * W); for (let r = Math.max(W, H); r > 1; r >>= 1) { const X = (nn[i] % W) + Math.round((R() * 2 - 1) * r), Y = (nn[i] / W | 0) + Math.round((R() * 2 - 1) * r); if (X >= half && Y >= half && X < W - half && Y < H - half) attempt(i, Y * W + X); } } }
      const o = new Float32Array(n * 4); for (const i of T) { const x = i % W, y = i / W | 0, b = nn[i], g = Math.exp(-cost[i] / 900) + 1e-4; for (let v = -half; v <= half; v++) for (let u = -half; u <= half; u++) { const X = x + u, Y = y + v; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; const q = Y * W + X; if (!M[q]) continue; const j = (b + v * W + u) * 4, f = g / (1 + u * u + v * v); o[q * 4] += c[j] * f; o[q * 4 + 1] += c[j + 1] * f; o[q * 4 + 2] += c[j + 2] * f; o[q * 4 + 3] += f; } }
      for (let i = 0; i < n; i++) if (M[i] && o[i * 4 + 3]) { for (let k = 0; k < 3; k++) c[i * 4 + k] = o[i * 4 + k] / o[i * 4 + 3]; c[i * 4 + 3] = 255; }
    }
    prev = { W, H, c, nn }; if (tell) tell((L + 1) / levels.length);
  });
  if (!prev) return im;
  // full size: the calm colours come from the small result, the fine detail from the place that was matched
  const { W, H, c, nn } = prev, sx = cw / W, sy = ch / H, up = (X, Y, k) => { const x = clamp((X + .5) / sx - .5, 0, W - 1.001), y = clamp((Y + .5) / sy - .5, 0, H - 1.001), a = x | 0, b = y | 0, u = x - a, v = y - b, j = b * W + a; return (c[j * 4 + k] * (1 - u) + c[j * 4 + 4 + k] * u) * (1 - v) + (c[(j + W) * 4 + k] * (1 - u) + c[(j + W) * 4 + 4 + k] * u) * v; };
  for (let y = 0; y < ch; y++) for (let x = 0; x < cw; x++) { const b = y * cw + x; if (!cm[b]) continue; const lx = Math.min(W - 1, x / sx | 0), ly = Math.min(H - 1, y / sy | 0), j = nn[ly * W + lx], a = ((y + y0) * w + x + x0) * 4, X = j < 0 ? x : clamp(Math.round(x + ((j % W) - lx) * sx), 0, cw - 1), Y = j < 0 ? y : clamp(Math.round(y + ((j / W | 0) - ly) * sy), 0, ch - 1), q = Y * cw + X, fine = K < 1 && j >= 0 && !cm[q]; for (let k = 0; k < 3; k++) d[a + k] = up(x, y, k) + (fine ? crop[q * 4 + k] - up(X, Y, k) : 0); d[a + 3] = 255; }
  return im;
}

root.FX = { ADJ, FIL, LOOKS, look, startOf, curveTable, blur, unsharp, box, guided, wand, grow, feather, subject, fillHole, rng, hex, rgb2hsl, hsl2rgb, clamp, lum };
if (typeof module !== 'undefined') module.exports = root.FX;
})(typeof self !== 'undefined' ? self : globalThis);
