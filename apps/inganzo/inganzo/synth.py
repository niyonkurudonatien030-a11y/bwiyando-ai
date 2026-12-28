"""synth.py - turns a Score into sound (a WAV file) with the same models as the
Bwiyando P61 digital piano:

  grand / bright : additive piano, partials f_n = n f1 sqrt(1 + B n^2), two-stage decay
  epiano         : two-operator FM, index decays with time
  organ          : drawbar sines, no decay
  strings        : detuned sawtooths through a low-pass filter
  inanga         : Karplus-Strong plucked string (a comb filter run by scipy.signal.lfilter)

If the C engine of the P61 (native/engine.c) has been compiled as a shared library,
`render_with_c` uses it instead, sample-exact with the piano.
"""
import io
import wave
import numpy as np
from .score import Score, DIVISIONS
from .midi import score_events

SR = 44100


def midi_hz(m, a4=440.0):
    return a4 * 2.0 ** ((m - 69) / 12.0)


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


VOICES = {"grand": _piano, "bright": lambda f, m, d, v: _piano(f, m, d, v, True),
          "epiano": _epiano, "organ": _organ, "strings": _strings, "inanga": _inanga}


def render(score: Score, a4=440.0, release=0.12):
    """Return a float32 stereo array (n, 2)."""
    sec_per_tick = 60.0 / score.tempo / DIVISIONS
    evs = score_events(score)
    starts = {}
    notes = []
    for (t, ch, k, v) in evs:
        if v:
            starts[(ch, k)] = (t, v)
        elif (ch, k) in starts:
            t0, v0 = starts.pop((ch, k))
            notes.append((t0 * sec_per_tick, (t - t0) * sec_per_tick, ch, k, v0 / 127))
    total = max((s + d for s, d, *_ in notes), default=1.0) + 2.5
    out = np.zeros((int(total * SR), 2))
    for (s, d, ch, k, vel) in notes:
        inst = score.parts[ch].instrument if ch < len(score.parts) else "grand"
        y = VOICES.get(inst, _piano)(midi_hz(k, a4), k, d, vel)
        # dampers: fade out after the note ends (piano, epiano, organ, strings)
        if inst != "inanga":
            ne = int(d * SR)
            if ne < len(y):
                fade = np.exp(-np.arange(len(y) - ne) / (release * SR))
                y[ne:] *= fade
        pan = 0.3 + 0.4 * (k - 36) / 60
        i0 = int(s * SR)
        i1 = min(len(out), i0 + len(y))
        out[i0:i1, 0] += y[: i1 - i0] * (1 - pan)
        out[i0:i1, 1] += y[: i1 - i0] * pan
    peak = np.max(np.abs(out)) or 1.0
    if peak > 0.9:
        out *= 0.9 / peak
    return out.astype(np.float32)


def to_wav(stereo: np.ndarray) -> bytes:
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


def score_to_wav(score: Score) -> bytes:
    return to_wav(render(score))


# -------------------------------------------------------------- optional C engine
def render_with_c(score: Score, lib_path):
    """Use the P61 C engine (engine.c compiled as a shared library) through ctypes."""
    import ctypes
    lib = ctypes.CDLL(lib_path)
    lib.engine_init()
    lib.note_on.argtypes = [ctypes.c_int, ctypes.c_float]
    lib.note_off.argtypes = [ctypes.c_int]
    lib.engine_render.argtypes = [ctypes.POINTER(ctypes.c_int16), ctypes.c_int]
    sec_per_tick = 60.0 / score.tempo / DIVISIONS
    evs = score_events(score)
    end_t = (evs[-1][0] * sec_per_tick if evs else 0) + 2.5
    n = int(end_t * SR)
    buf = (ctypes.c_int16 * (2 * n))()
    pos = 0
    for (t, ch, k, v) in evs + [(int(end_t / sec_per_tick), 0, 0, -1)]:
        target = min(n, int(t * sec_per_tick * SR))
        if target > pos:
            ptr = ctypes.cast(ctypes.byref(buf, 4 * pos), ctypes.POINTER(ctypes.c_int16))
            lib.engine_render(ptr, target - pos)
            pos = target
        if v > 0:
            lib.note_on(k, v / 127)
        elif v == 0:
            lib.note_off(k)
    arr = np.frombuffer(buf, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32767
    return arr
