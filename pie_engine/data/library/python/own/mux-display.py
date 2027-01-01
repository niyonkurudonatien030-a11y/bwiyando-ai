def mux4(inputs, s1, s0):
    return inputs[s1 * 2 + s0]

# majority of A, B, C using A and B as select lines
for a in (0, 1):
    for b in (0, 1):
        for c in (0, 1):
            f = mux4([0, c, c, 1], a, b)
            assert f == int(a + b + c >= 2)
print("majority function verified on 8 rows")

SEGMENTS = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F]
for digit in (0, 4, 8):
    print(digit, "gfedcba =", format(SEGMENTS[digit], "07b"))
