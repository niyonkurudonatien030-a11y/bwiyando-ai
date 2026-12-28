import numpy as np
import matplotlib.pyplot as plt

# A 5 Hz signal, the same signal with noise, and its spectrum.
rate = 200                                  # samples per second
t = np.arange(0, 1, 1 / rate)
signal = np.sin(2 * np.pi * 5 * t)
noisy = signal + 0.4 * np.random.default_rng(1).normal(size=t.size)
strength = np.abs(np.fft.rfft(noisy)) / t.size * 2
frequency = np.fft.rfftfreq(t.size, 1 / rate)

figure, (top, bottom) = plt.subplots(2, 1, figsize=(6, 5))
top.plot(t, noisy, color="orange", label="with noise")
top.plot(t, signal, color="blue", label="5 Hz signal")
top.set(xlabel="Time (s)", ylabel="Amplitude")
top.legend(loc="upper right")
bottom.stem(frequency[:40], strength[:40], basefmt=" ")
bottom.set(xlabel="Frequency (Hz)", ylabel="Strength")
figure.tight_layout()

print("Strongest frequency:", frequency[np.argmax(strength)], "Hz")
plt.show()
