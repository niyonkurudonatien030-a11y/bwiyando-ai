"""dsp.py - filters and effects, the NumPy/SciPy twin of cpp/core/dsp.cpp.

Offline rendering processes whole arrays at once (scipy.signal.lfilter), which is how
Python stays fast: the loop runs inside compiled code, not in Python.
"""
import numpy as np
from scipy.signal import lfilter
from scipy.ndimage import maximum_filter1d

from .audio import SR


def biquad(kind, f, q, gain_db=0.0, rate=SR):
    """Audio EQ Cookbook coefficients -> (b, a) with a[0] = 1."""
    A = 10 ** (gain_db / 40)
    w = 2 * np.pi * f / rate
    c, s = np.cos(w), np.sin(w)
    al = s / (2 * q)
    if kind == "lowpass":
        b = [(1 - c) / 2, 1 - c, (1 - c) / 2]; a = [1 + al, -2 * c, 1 - al]
    elif kind == "highpass":
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2]; a = [1 + al, -2 * c, 1 - al]
    elif kind == "bandpass":
        b = [al, 0, -al]; a = [1 + al, -2 * c, 1 - al]
    elif kind == "peak":
        b = [1 + al * A, -2 * c, 1 - al * A]; a = [1 + al / A, -2 * c, 1 - al / A]
    elif kind == "lowshelf":
        k = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) - (A - 1) * c + k), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - k)]
        a = [(A + 1) + (A - 1) * c + k, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - k]
    else:  # highshelf
        k = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * c + k), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - k)]
        a = [(A + 1) - (A - 1) * c + k, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - k]
    b, a = np.array(b) / a[0], np.array(a) / a[0]
    return b, a


def filt(x, ba):
    return lfilter(ba[0], ba[1], x, axis=0).astype(np.float32)


def eq3(x, lo=0.0, mid=0.0, hi=0.0):
    if lo == mid == hi == 0:
        return x
    x = filt(x, biquad("lowshelf", 250, 0.7, lo))
    x = filt(x, biquad("peak", 1200, 0.8, mid))
    return filt(x, biquad("highshelf", 4000, 0.7, hi))


def pan_gains(pan):
    a = (np.clip(pan, -1, 1) + 1) * np.pi / 4
    return np.cos(a) * np.sqrt(2), np.sin(a) * np.sqrt(2)


def db(g):
    return 20 * np.log10(np.maximum(g, 1e-9))


def envelope(x, attack_ms, release_ms):
    """Peak envelope. A true attack/release follower needs a per-sample branch; this array version
    takes the running maximum over the attack time and smooths it with a one-pole release filter,
    which behaves the same way for music."""
    level = np.max(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    held = maximum_filter1d(level, size=max(1, int(attack_ms * SR / 1000)), origin=0)
    r = np.exp(-1.0 / (release_ms * SR / 1000))
    return lfilter([1 - r], [1, -r], held)


def compress(x, threshold_db=-18, ratio=4, attack_ms=10, release_ms=120, makeup_db=0):
    env = envelope(x, attack_ms, release_ms)
    over = db(env) - threshold_db
    gr = np.where(over > 0, over * (1 - 1 / ratio), 0)
    return (x * (10 ** ((makeup_db - gr) / 20))[:, None]).astype(np.float32)


def limit(x, ceiling_db=-1.0, release_ms=80, look=66):
    """Look-ahead brick-wall limiter: the gain is computed from future samples (a running max over
    the look-ahead window) so it is already down when the peak arrives."""
    ceil = 10 ** (ceiling_db / 20)
    level = np.max(np.abs(x), axis=1)
    ahead = maximum_filter1d(level, size=look, origin=-(look // 2))
    want = np.minimum(1.0, ceil / np.maximum(ahead, 1e-9))
    r = np.exp(-1.0 / (release_ms * SR / 1000))
    smooth = lfilter([1 - r], [1, -r], want - 1.0) + 1.0        # slow recovery
    gain = np.minimum(want, smooth)                              # but never slower than needed to catch a peak
    return np.clip(x * gain[:, None], -ceil, ceil).astype(np.float32)


def delay(x, seconds, feedback=0.4, mix=1.0):
    """Ping-pong echo: y = x + fb * y(t-d) with left and right swapping. Returns only the wet echoes."""
    d = max(1, int(seconds * SR))
    n = len(x)
    wet = np.zeros_like(x)
    tap = x.copy()
    g = 1.0
    for k in range(1, 8):                      # eight echoes is plenty; each is one shifted, swapped copy
        g *= feedback if k > 1 else 1.0
        if k * d >= n:
            break
        tap = tap[:, ::-1]
        wet[k * d:] += g * tap[:n - k * d]
    return (mix * wet).astype(np.float32)


def _comb(inp, L, room, damp):
    """Freeverb comb, done one block of L samples at a time: inside a block nothing depends on the
    block itself except the one-pole damping filter, so each block is a vector operation."""
    n = len(inp)
    out = np.zeros(n)
    store = np.zeros(n)
    zi = np.zeros(1)
    for s in range(0, n, L):
        e = min(n, s + L)
        prev_in = inp[s - L:e - L] if s >= L else np.zeros(e - s)
        prev_st = store[s - L:e - L] if s >= L else np.zeros(e - s)
        out[s:e] = prev_in + room * prev_st             # out[n] = in[n-L] + room * store[n-L]
        store[s:e], zi = lfilter([1 - damp], [1, -damp], out[s:e], zi=zi)
    return out


def _allpass(x, L):
    n = len(x)
    buf = np.zeros(n)
    for s in range(0, n, L):
        e = min(n, s + L)
        buf[s:e] = x[s:e] + 0.5 * (buf[s - L:e - L] if s >= L else 0)
    delayed = np.concatenate([np.zeros(L), buf[:n - L]]) if n > L else np.zeros(n)
    return delayed - x


def reverb(x, room=0.82, damp=0.25):
    """Schroeder/Freeverb reverb: 4 damped combs in parallel, 2 all-passes in series, per side.
    Returns only the wet signal (the same structure as cpp/core/dsp.cpp)."""
    out = np.zeros_like(x)
    inp = 0.015 * x.sum(axis=1).astype(np.float64)
    for side in range(2):
        acc = sum(_comb(inp, L + 23 * side, room, damp) for L in (1116, 1188, 1277, 1356))
        for L in (556, 441):
            acc = _allpass(acc, L + 23 * side)
        out[:, side] = acc * 3
    return out.astype(np.float32)
