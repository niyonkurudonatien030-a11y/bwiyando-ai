from math import log10, pi, sqrt

r, c = 1600, 100e-9
fc = 1 / (2 * pi * r * c)
print(f"tau {r * c * 1e6:.0f} us, cutoff {fc:.0f} Hz")
for f in (100, round(fc), 10000):
    gain = 1 / sqrt(1 + (f / fc) ** 2)
    print(f"{f:>6} Hz  {20 * log10(gain):6.1f} dB")
