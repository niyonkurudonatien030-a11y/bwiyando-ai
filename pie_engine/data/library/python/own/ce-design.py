def design(vcc=12.0, ic=1e-3, ve=1.0, beta=100):
    rc = (vcc - ve) / 2 / ic
    re = ve / ic
    vb = ve + 0.65
    divider = 10 * ic / beta
    r2 = vb / divider
    r1 = (vcc - vb) / divider
    return rc, re, r1, r2

rc, re, r1, r2 = design()
print(f"Rc {rc:.0f}  Re {re:.0f}  R1 {r1:.0f}  R2 {r2:.0f} ohm")
print(f"gain with Re bypassed: {-rc / (0.025 / 1e-3):.0f}")
