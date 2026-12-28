"""instruments.py - the channel rack's sound sources (twin of cpp/core/instruments.cpp).

  drums  : eight synthesised drums        synth : two-oscillator subtractive synth, six presets
  p61    : the Bwiyando P61 voices        sample: recorded or imported audio, played at a pitch
"""
import numpy as np
from scipy.signal import lfilter

from .audio import SR, resample
from . import dsp

DRUMS = ["kick", "snare", "clap", "hat", "openhat", "tom", "rim", "shaker"]
P61 = ["grand", "bright", "epiano", "organ", "strings", "inanga"]


def midi_hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def _noise(n, seed):
    return np.random.default_rng(seed).uniform(-1, 1, n)


def drum(name, vel=1.0, seed=1):
    length = {"kick": 0.6, "openhat": 0.45, "tom": 0.5, "hat": 0.09}.get(name, 0.3)
    n = int(length * SR)
    t = np.arange(n) / SR
    nz = _noise(n, seed)
    if name == "kick":                       # falling sine 160 -> 45 Hz plus a click
        f = 45 + 115 * np.exp(-t * 28)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.5) + 0.3 * nz * np.exp(-t * 400)
    elif name == "snare":
        y = 0.45 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 22) + 0.8 * dsp.filt(nz, dsp.biquad("bandpass", 1800, 0.8)) * np.exp(-t * 14)
    elif name == "clap":                     # three bursts then a tail
        env = np.zeros(n)
        for k in range(3):
            tk = t - k * 0.011
            m = (tk >= 0) & (tk < 0.011)
            env[m] = np.exp(-tk[m] * 180)
        env[t >= 0.033] = np.exp(-(t[t >= 0.033] - 0.033) * 16)
        y = 1.6 * dsp.filt(nz, dsp.biquad("bandpass", 1200, 1.2)) * env
    elif name == "hat":
        y = 0.7 * dsp.filt(nz, dsp.biquad("highpass", 7000, 0.7)) * np.exp(-t * 60)
    elif name == "openhat":
        y = 0.6 * dsp.filt(nz, dsp.biquad("highpass", 7000, 0.7)) * np.exp(-t * 7)
    elif name == "tom":
        f = 110 + 60 * np.exp(-t * 18)
        y = 0.9 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8)
    elif name == "rim":
        y = 1.4 * dsp.filt(nz, dsp.biquad("bandpass", 2500, 6)) * np.exp(-t * 90)
    else:  # shaker
        y = 0.5 * dsp.filt(nz, dsp.biquad("highpass", 5000, 0.9)) * np.exp(-((t - 0.04) / 0.03) ** 2)
    y = (vel * y).astype(np.float32)
    return np.stack([y, y], axis=1)


PRESETS = {
    "Lead": dict(w1=0, w2=0, det=9, mix2=0.5, oct2=0, a=0.005, d=0.2, s=0.6, r=0.25, cut=3000, res=0.3, env=2500, drive=0, glide=0, gain=0.35),
    "Pad": dict(w1=0, w2=0, det=14, mix2=0.5, oct2=0, a=0.4, d=0.5, s=0.8, r=0.9, cut=1500, res=0.3, env=800, drive=0, glide=0, gain=0.25),
    "Bass": dict(w1=1, w2=0, det=4, mix2=0.5, oct2=-1, a=0.003, d=0.18, s=0.5, r=0.1, cut=600, res=0.45, env=1800, drive=0, glide=0, gain=0.35),
    "808": dict(w1=2, w2=2, det=9, mix2=0.0, oct2=0, a=0.002, d=1.2, s=0.0, r=0.3, cut=8000, res=0.3, env=0, drive=2.5, glide=7, gain=0.55),
    "Pluck": dict(w1=0, w2=1, det=9, mix2=0.5, oct2=0, a=0.001, d=0.25, s=0.0, r=0.2, cut=900, res=0.4, env=5000, drive=0, glide=0, gain=0.35),
    "Keys": dict(w1=3, w2=2, det=9, mix2=0.3, oct2=1, a=0.004, d=0.6, s=0.3, r=0.35, cut=4000, res=0.3, env=1500, drive=0, glide=0, gain=0.35),
}


def _osc(w, ph):
    if w == 0:
        return 2 * ph - 1
    if w == 1:
        return np.where(ph < 0.5, 1.0, -1.0)
    if w == 2:
        return np.sin(2 * np.pi * ph)
    return 1 - 4 * np.abs(ph - 0.5)


def synth_note(preset, key, seconds, vel):
    p = PRESETS.get(preset, PRESETS["Lead"])
    held = int(seconds * SR)
    n = held + int(p["r"] * SR) + 1
    t = np.arange(n) / SR
    env = np.where(t < p["a"], t / p["a"], p["s"] + (1 - p["s"]) * np.exp(-(t - p["a"]) / max(1e-3, p["d"] / 4)))
    if held < n:
        lvl = env[held - 1] if held > 0 else 0
        env[held:] = lvl * np.exp(-(np.arange(n - held) / SR) / max(1e-3, p["r"] / 4))
    f = midi_hz(key) * 2 ** (p["glide"] * np.exp(-t * 30) / 12)
    ph1 = np.cumsum(f / SR) % 1
    ph2 = np.cumsum(f * 2 ** (p["det"] / 1200) * 2 ** p["oct2"] / SR) % 1
    x = (1 - p["mix2"]) * _osc(p["w1"], ph1) + p["mix2"] * _osc(p["w2"], ph2)
    # resonant low-pass whose cutoff follows the envelope, updated every 64 samples
    y = np.zeros(n)
    zi = np.zeros(2)
    q = 0.7 + 4 * p["res"]
    for s in range(0, n, 64):
        fc = min(16000.0, p["cut"] + p["env"] * env[s])
        b, a = dsp.biquad("lowpass", fc, q)
        y[s:s + 64], zi = lfilter(b, a, x[s:s + 64], zi=zi)
    if p["drive"] > 0:
        y = np.tanh(y * (1 + p["drive"])) / np.tanh(1 + p["drive"])
    y = (y * env * vel * p["gain"]).astype(np.float32)
    return np.stack([y, y], axis=1)


# ---------------------------------------------------------------- the P61 voices (same models as engine.c)
SR_ = SR
def _piano(f0, m, dur, vel, bright=False):
    n = int((dur + 1.2) * SR)
    t = np.arange(n) / SR
    B = 3e-4 * 2 ** ((m - 60) / 19)
    t2 = 8.0 * 2 ** (-(m - 36) / 18)
    t1 = 0.22 * t2
    p = (1.05 - 0.45 * vel) if bright else (1.45 - 0.6 * vel)
    y = np.zeros(n)
    for k in range(1, 13):
        fk = k * f0 * np.sqrt(1 + B * k * k)
        if fk > 15000:
            break
        strike = abs(np.sin(np.pi * k / 8)) + 0.15          # hammer at 1/8 of the string
        a = strike / k ** p
        slow = 1 + 0.25 * (k - 1)
        env = 0.7 * np.exp(-t * slow / t1) + 0.3 * np.exp(-t * slow / t2)
        y += a * env * np.sin(2 * np.pi * fk * t)
    return y * (0.25 + vel * vel) * 0.35


def _epiano(f0, m, dur, vel):
    n = int((dur + 1.0) * SR)
    t = np.arange(n) / SR
    index = 0.25 + (0.6 + 3 * vel - 0.25) * np.exp(-t / 0.35)
    amp = np.exp(-t / (2.6 * 2 ** (-(m - 60) / 24)))
    return 0.3 * (0.3 + vel) * amp * np.sin(2 * np.pi * f0 * t + index * np.sin(2 * np.pi * f0 * t))


def _organ(f0, m, dur, vel):
    n = int((dur + 0.05) * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for r, a in zip([0.5, 1, 1.5, 2, 3, 4, 5, 8], [0.55, 1, 0.45, 0.6, 0.3, 0.35, 0.15, 0.2]):
        if r * f0 < 15000:
            y += a * np.sin(2 * np.pi * r * f0 * t)
    return 0.12 * y


def _strings(f0, m, dur, vel):
    from scipy.signal import lfilter
    n = int((dur + 0.5) * SR)
    t = np.arange(n) / SR
    saw = ((t * f0 * 1.004) % 1) * 2 - 1 + ((t * f0 * 0.996 + 0.37) % 1) * 2 - 1
    a = 0.06 + 0.10 * vel                                   # one-pole low-pass
    y = lfilter([a], [1, -(1 - a)], saw)
    env = 1 - np.exp(-t / 0.2)
    return 0.2 * env * y


def _inanga(f0, m, dur, vel, seed=1):
    from scipy.signal import lfilter
    n = int((dur + 2.0) * SR)
    N = int(round(SR / f0 - 0.5))
    g = 0.9995 - 0.002 * (m - 36) / 60
    rng = np.random.default_rng(seed + m)
    x = np.zeros(n)
    burst = rng.uniform(-1, 1, N)
    burst = lfilter([0.25 + 0.7 * vel], [1, -(0.75 - 0.7 * vel)], burst)
    x[:N] = burst
    a = np.zeros(N + 2)
    a[0], a[N], a[N + 1] = 1.0, -g / 2, -g / 2               # y[n] = x[n] + g/2 (y[n-N] + y[n-N-1])
    return 0.5 * lfilter([1.0], a, x)


P61_VOICES = {"grand": _piano, "bright": lambda f, m, d, v: _piano(f, m, d, v, True),
          "epiano": _epiano, "organ": _organ, "strings": _strings, "inanga": _inanga}




def p61_note(patch, key, seconds, vel):
    name = P61[max(0, min(5, int(patch)))]
    y = P61_VOICES[name](midi_hz(key), key, seconds, vel)
    if name != "inanga":                                  # dampers fall when the key is released
        ne = int(seconds * SR)
        if ne < len(y):
            y[ne:] *= np.exp(-np.arange(len(y) - ne) / (0.12 * SR))
    y = y.astype(np.float32)
    return np.stack([y, y], axis=1)


def sample_note(sample, semis, max_seconds, vel):
    ratio = 2 ** (semis / 12)
    r = resample(sample, SR * ratio, SR)[: int(max_seconds * SR)].copy()
    fade = min(len(r), 220)
    if fade:
        r[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return (r * vel).astype(np.float32)
