"""analysis.py - tempo, beat grid, key, loudness and waveform (twin of cpp/core/analysis.cpp).

Works at any sample rate: the browser sends a mono 22 050 Hz copy of each track, which is
plenty for rhythm and key and four times less data to send.
"""
import numpy as np
from scipy.signal import lfilter

MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
CAM_MAJ = ["8B", "3B", "10B", "5B", "12B", "7B", "2B", "9B", "4B", "11B", "6B", "1B"]
CAM_MIN = ["5A", "12A", "7A", "2A", "9A", "4A", "11A", "6A", "1A", "8A", "3A", "10A"]


def onset_envelope(m, sr, hop=None):
    """Spectral flux: sum of the rises of log-magnitude between frames, then the local mean removed."""
    hop = hop or int(round(512 * sr / 44100))
    n = 2 * hop if sr < 44100 else 1024
    n = 1 << int(np.ceil(np.log2(n)))
    frames = (len(m) - n) // hop
    if frames < 2:
        return np.zeros(0), hop
    idx = np.arange(n)[None, :] + hop * np.arange(frames)[:, None]
    spec = np.abs(np.fft.rfft(m[idx] * np.hanning(n + 1)[:-1], axis=1))[:, 1:]
    mag = np.log1p(100 * spec)
    flux = np.maximum(0, np.diff(mag, axis=0, prepend=mag[:1])).sum(axis=1)
    w = 45
    mean = np.convolve(flux, np.ones(w) / w, mode="same")
    return np.maximum(0, flux - mean), hop


def _grid_score(o, period, phi):
    t = np.arange(phi, len(o) - 1, period)
    i = t.astype(int)
    f = t - i
    return float(np.sum(o[i] * (1 - f) + o[i + 1] * f))


def _best_phase(o, period, steps=96):
    scores = [_grid_score(o, period, period * k / steps) for k in range(steps)]
    k = int(np.argmax(scores))
    return period * k / steps, scores[k]


def estimate_bpm(o, fps, lo=70, hi=180):
    lag_min, lag_max = int(np.floor(60 * fps / hi)), int(np.ceil(60 * fps / lo))
    ac = np.correlate(o, o, mode="full")[len(o) - 1:]
    ac = np.concatenate([ac, np.zeros(max(0, 2 * lag_max + 2 - len(ac)))])
    best, best_s = lag_min, -1
    for L in range(lag_min, lag_max + 1):
        bpm = 60 * fps / L
        prior = np.exp(-0.5 * (np.log2(bpm / 120) / 0.6) ** 2)    # gently prefer tempos near 120
        s = (ac[L] + 0.5 * ac[2 * L]) * prior                   # a true beat repeats at 2L as well
        if s > best_s:
            best, best_s = L, s
    y0, y1, y2 = ac[best - 1], ac[best], ac[best + 1]
    d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0
    conf = float(min(1.0, ac[best] / max(ac[0], 1e-12) * 2.5))
    return 60 * fps / (best + np.clip(d, -0.5, 0.5)), conf


def refine_bpm(o, fps, bpm):
    cands = bpm * (1 + np.arange(-0.015, 0.0151, 0.0005))
    scores = [_best_phase(o, 60 * fps / b, 48)[1] for b in cands]
    return float(cands[int(np.argmax(scores))])


def detect_key(m, sr):
    n = 8192 if sr >= 44100 else 4096
    chroma = np.zeros(12)
    win = np.hanning(n + 1)[:-1]
    f = np.fft.rfftfreq(n, 1 / sr)
    use = (f >= 55) & (f <= 2000)
    pc = (np.round(69 + 12 * np.log2(np.maximum(f[use], 1) / 440)).astype(int)) % 12
    for s in range(0, len(m) - n, n // 2):
        mag = np.abs(np.fft.rfft(m[s:s + n] * win))[use]
        np.add.at(chroma, pc, mag)
    best = (-2, 0, True)
    for t in range(12):
        r = np.roll(chroma, -t)
        for prof, major in ((MAJ, True), (MIN, False)):
            c = np.corrcoef(r, prof)[0, 1] if r.std() > 0 else 0
            if c > best[0]:
                best = (c, t, major)
    _, t, major = best
    return NAMES[t] + (" major" if major else " minor"), (CAM_MAJ if major else CAM_MIN)[t]


def k_weight(x, sr):
    """ITU-R BS.1770 K-weighting, coefficients re-derived for any sample rate."""
    K = np.tan(np.pi * 1681.974450955533 / sr); Q = 0.7071752369554196
    Vh = 10 ** (3.999843853973347 / 20); Vb = Vh ** 0.4996667741545416
    a0 = 1 + K / Q + K * K
    b = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    K2 = np.tan(np.pi * 38.13547087602444 / sr); Q2 = 0.5003270373238773
    a02 = 1 + K2 / Q2 + K2 * K2
    y = lfilter(b, a, x, axis=0)
    return lfilter([1, -2, 1], [1, 2 * (K2 * K2 - 1) / a02, (1 - K2 / Q2 + K2 * K2) / a02], y, axis=0)


def lufs(x, sr=44100):
    if x.ndim == 1:
        x = x[:, None]
    z = k_weight(x.astype(np.float64), sr)
    block, step = int(0.4 * sr), int(0.1 * sr)
    sq = (z ** 2).sum(axis=1)
    cs = np.concatenate([[0], np.cumsum(sq)])
    starts = np.arange(0, len(sq) - block + 1, step)
    if len(starts) == 0:
        return -99.0
    e = (cs[starts + block] - cs[starts]) / block
    L = lambda ms: -0.691 + 10 * np.log10(np.maximum(ms, 1e-12))
    g1 = e[L(e) > -70]                                   # absolute gate
    if len(g1) == 0:
        return -99.0
    rel = L(g1.mean()) - 10                              # relative gate
    g2 = g1[L(g1) > rel]
    return float(L(g2.mean())) if len(g2) else -99.0


def analyse(x, sr=44100, columns=800, stereo_for_lufs=None):
    m = x.mean(axis=1) if x.ndim == 2 else x
    m = m.astype(np.float64)
    info = {"bpm": 0.0, "firstBeat": 0.0, "confidence": 0.0}
    o, hop = onset_envelope(m, sr)
    fps = sr / hop
    if len(o) > 200:
        bpm, conf = estimate_bpm(o, fps)
        bpm = refine_bpm(o, fps, bpm)
        phi, _ = _best_phase(o, 60 * fps / bpm)
        info.update(bpm=round(bpm, 2), firstBeat=round(phi / fps, 4), confidence=round(conf, 2))
    info["key"], info["camelot"] = detect_key(m, sr)
    info["lufs"] = round(lufs(stereo_for_lufs if stereo_for_lufs is not None else (x if x.ndim == 2 else m), sr), 1)
    info["peakDb"] = round(20 * np.log10(max(float(np.abs(m).max()) if len(m) else 0, 1e-9)), 1)
    info["duration"] = round(len(m) / sr, 3)
    cols = np.array_split(np.abs(m), columns) if len(m) >= columns else [np.abs(m)]
    info["wave"] = [round(float(c.max()) if len(c) else 0, 3) for c in cols]
    lowpassed = np.abs(lfilter(*_lp200(sr), m))
    info["waveLow"] = [round(float(c.max()) if len(c) else 0, 3) for c in np.array_split(lowpassed, len(info["wave"]))]
    return info


def _lp200(sr):
    w = 2 * np.pi * 200 / sr
    al = np.sin(w) / (2 * 0.7)
    c = np.cos(w)
    a0 = 1 + al
    return np.array([(1 - c) / 2, 1 - c, (1 - c) / 2]) / a0, np.array([1, -2 * c / a0, (1 - al) / a0])
