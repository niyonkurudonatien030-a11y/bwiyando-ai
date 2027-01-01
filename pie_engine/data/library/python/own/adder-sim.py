def full_adder(a, b, c):
    return a ^ b ^ c, (a & b) | (c & (a ^ b))

def add_sub(x, y, subtract, bits=4):
    carry, result, before_top = subtract, 0, 0
    for i in range(bits):
        before_top = carry
        s, carry = full_adder((x >> i) & 1, ((y >> i) & 1) ^ subtract, carry)
        result |= s << i
    return result, carry, before_top ^ carry

for x, y, m in [(5, 3, 0), (5, 3, 1), (7, 1, 0)]:
    r, c, v = add_sub(x, y, m)
    print(x, "-" if m else "+", y, "=", format(r, "04b"), "carry", c, "overflow", v)
