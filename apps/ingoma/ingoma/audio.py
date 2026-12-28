"""audio.py - stereo float buffers and WAV files (the same rules as cpp/core/audio.cpp).

A buffer is a NumPy array of shape (frames, 2), float32, values -1..+1, at 44 100 Hz.
"""
import io
import struct
import wave

import numpy as np

SR = 44100


def silence(seconds):
    return np.zeros((int(seconds * SR), 2), np.float32)


def mix_in(dst, src, at, gain=1.0):
    """Add src into dst starting at frame `at`; grows dst if needed. Returns dst."""
    if at < 0:
        src = src[-at:]
        at = 0
    end = at + len(src)
    if end > len(dst):
        dst = np.vstack([dst, np.zeros((end - len(dst), 2), np.float32)])
    dst[at:end] += gain * src
    return dst


def resample(x, from_rate, to_rate):
    if from_rate == to_rate or len(x) == 0:
        return x.astype(np.float32)
    n = int(len(x) * to_rate / from_rate)
    t = np.arange(n) * (from_rate / to_rate)
    i = np.minimum(t.astype(int), len(x) - 1)
    j = np.minimum(i + 1, len(x) - 1)
    f = (t - i)[:, None]
    return ((1 - f) * x[i] + f * x[j]).astype(np.float32)


def read_wav(data: bytes):
    """8/16/24/32-bit PCM or 32-bit float WAV, mono or stereo, any rate -> (frames, 2) at 44.1 kHz."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    p, fmt, ch, rate, bits, pcm = 12, 1, 1, SR, 16, None
    while p + 8 <= len(data):
        cid, ln = data[p:p + 4], struct.unpack("<I", data[p + 4:p + 8])[0]
        if cid == b"fmt ":
            fmt, ch, rate = struct.unpack("<HHI", data[p + 8:p + 16])
            bits = struct.unpack("<H", data[p + 22:p + 24])[0]
            if fmt == 0xFFFE and ln >= 40:
                fmt = struct.unpack("<H", data[p + 32:p + 34])[0]
        elif cid == b"data":
            pcm = data[p + 8:p + 8 + ln]
            break
        p += 8 + ln + (ln & 1)
    if pcm is None:
        raise ValueError("WAV file has no audio data")
    if fmt == 3 and bits == 32:
        x = np.frombuffer(pcm[:len(pcm) // 4 * 4], "<f4")
    elif bits == 8:
        x = (np.frombuffer(pcm, np.uint8).astype(np.float32) - 128) / 128
    elif bits == 16:
        x = np.frombuffer(pcm[:len(pcm) // 2 * 2], "<i2") / 32768.0
    elif bits == 24:
        b = np.frombuffer(pcm[:len(pcm) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        x = np.where(v & 0x800000, v - (1 << 24), v) / 8388608.0
    elif bits == 32:
        x = np.frombuffer(pcm[:len(pcm) // 4 * 4], "<i4") / 2147483648.0
    else:
        raise ValueError("unsupported WAV sample size")
    x = x[:len(x) // ch * ch].reshape(-1, ch).astype(np.float32)
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    return resample(x[:, :2], rate, SR)


def write_wav(x, bits=16) -> bytes:
    x = np.asarray(x, np.float32)
    buf = io.BytesIO()
    if bits == 32:
        data = x.astype("<f4").tobytes()
        hdr = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 3, 2, SR, SR * 8, 8, 32)
        return hdr + b"data" + struct.pack("<I", len(data)) + data
    with wave.open(buf, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).round().astype("<i2").tobytes())
    return buf.getvalue()


def mono(x):
    return x.mean(axis=1) if x.ndim == 2 else x


def peak_db(x):
    p = float(np.max(np.abs(x))) if len(x) else 0.0
    return 20 * np.log10(max(p, 1e-9))
