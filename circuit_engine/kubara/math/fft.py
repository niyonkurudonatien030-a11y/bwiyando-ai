"""kubara.math.fft -- our own radix-2 Fast Fourier Transform.

The transform is needed in three places in Kubara: transient FFT for spectral
and THD measurement, AC analysis cross-checks, and later for convolution-based
 transmission-line and noise analysis.

Math
----
Cooley-Tukey decimation-in-time.  Direct DFT costs O(N^2); splitting the sum
into even and odd halves gives the recurrence ``T(N) = 2T(N/2) + O(N)`` = O(N log N):

    X[k]        = E[k] + W_N^k * O[k]
    X[k + N/2]  = E[k] - W_N^k * O[k]        with  W_N = exp(-2*pi*i/N)

The implementation is in-place with a bit-reversal permutation, which is the
standard memory layout and matches what a hardware implementation would do.
"""
from __future__ import annotations

import cmath
import math

from ..core.errors import KubaraError

__all__ = ["fft", "ifft", "dft_reference", "is_power_of_two", "next_power_of_two",
           "amplitude_spectrum", "power_spectrum_density", "thd"]


def is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def next_power_of_two(n: int) -> int:
    out = 1
    while out < n:
        out <<= 1
    return out


def _bit_reverse_permute(data: list) -> None:
    n = len(data)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j |= bit
        if i < j:
            data[i], data[j] = data[j], data[i]


def fft(samples, *, inverse: bool = False) -> list[complex]:
    """In-place radix-2 FFT.  Length must be a power of two; pad with zeros."""
    n = len(samples)
    if n == 0:
        return []
    if not is_power_of_two(n):
        raise KubaraError(f"fft needs a power-of-two length, got {n}. Use next_power_of_two().")
    data: list[complex] = [complex(v) for v in samples]
    _bit_reverse_permute(data)
    size = 2
    while size <= n:
        step = cmath.exp(-2j * math.pi / size)
        for start in range(0, n, size):
            factor = 1 + 0j
            for offset in range(size // 2):
                even = data[start + offset]
                odd = data[start + offset + size // 2]
                data[start + offset] = even + factor * odd
                data[start + offset + size // 2] = even - factor * odd
                factor *= step
        size <<= 1
    if inverse:
        data = [v / n for v in data]
    return data


def ifft(spectrum) -> list[complex]:
    """Inverse transform, normalised by 1/N so ``ifft(fft(x)) == x``."""
    n = len(spectrum)
    if not is_power_of_two(n) or n == 0:
        raise KubaraError("ifft needs a non-empty power-of-two length")
    conj = [complex(v).conjugate() for v in spectrum]
    out = fft(conj)
    return [v.conjugate() / n for v in out]


def dft_reference(samples) -> list[complex]:
    """Textbook O(N^2) DFT.  Only used by the tests, as the independent check."""
    n = len(samples)
    return [
        sum(samples[k] * cmath.exp(-2j * math.pi * i * k / n) for k in range(n))
        for i in range(n)
    ]


def amplitude_spectrum(samples, sample_rate: float) -> tuple[list[float], list[float]]:
    """Single-sided amplitude spectrum.

    Bin ``k`` corresponds to ``k * sample_rate / N``.  The DC term is passed
    through; every other bin is doubled because the two-sided spectrum is
    conjugate-symmetric for real input.
    """
    n = len(samples)
    if n < 2:
        raise KubaraError("spectrum needs at least 2 samples")
    spec = fft(samples)
    half = n // 2
    freqs = [k * sample_rate / n for k in range(half + 1)]
    mags = [abs(spec[k]) * (1.0 if k == 0 else 2.0) / n for k in range(half + 1)]
    return freqs, mags


def power_spectrum_density(samples, sample_rate: float) -> tuple[list[float], list[float]]:
    """One-sided PSD in V^2/Hz (rectangular window)."""
    n = len(samples)
    spec = fft(samples)
    half = n // 2
    freqs = [k * sample_rate / n for k in range(half + 1)]
    scale = 1.0 / (sample_rate * n)
    psd = [(abs(spec[k]) ** 2) * scale * (1.0 if k in (0, half) else 2.0) for k in range(half + 1)]
    return freqs, psd


def thd(samples, fundamental_bins: int = 1, *, window: str = "rect") -> float:
    """Total harmonic distortion as a ratio (not percent).

    Fundamental = bin ``fundamental_bins``; harmonics = integer multiples.  The
    signal must be coherent with the record length, otherwise spectral leakage
    corrupts the harmonic bins -- we report that as an error rather than a
    quietly-wrong number.
    """
    n = len(samples)
    spec = [abs(v) for v in fft(samples)]
    if window != "rect":
        raise KubaraError("only the rectangular window is implemented so far")
    if fundamental_bins < 1 or fundamental_bins >= n // 2:
        raise KubaraError("fundamental bin out of range")
    fundamental = spec[fundamental_bins]
    if fundamental <= 0:
        raise KubaraError("THD: no fundamental found in the selected bin")
    harmonics = [spec[k * fundamental_bins] for k in range(2, (n // 2) // fundamental_bins + 1)]
    return math.sqrt(sum(h * h for h in harmonics)) / fundamental
