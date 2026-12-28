import numpy as np

# Solve the currents of a circuit with two loops:
#   10*I1 -  4*I2 = 12
#   -4*I1 + 12*I2 =  0
R = np.array([[10, -4], [-4, 12]])
V = np.array([12, 0])
I = np.linalg.solve(R, V)

print("Currents (A):", I.round(4))
print("Check R x I =", (R @ I).round(6))

samples = np.linspace(0, 1, 5)
print("Samples:", samples)
print("Mean:", samples.mean(), " Standard deviation:", samples.std().round(4))
