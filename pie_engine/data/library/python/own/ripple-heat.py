from math import sqrt

vrms, current, mains, c = 9.0, 0.5, 50, 4700e-6
peak = sqrt(2) * vrms - 1.4
ripple = current / (2 * mains * c)
lowest = peak - ripple
print(f"peak {peak:.2f} V, ripple {ripple:.2f} V, lowest {lowest:.2f} V")
power = (peak - ripple / 2 - 5.0) * current
print(f"7805 dissipates {power:.2f} W")
print(f"junction without heat sink: {25 + power * 65:.0f} C")
print("add a heat sink" if 25 + power * 65 > 125 else "ok")
