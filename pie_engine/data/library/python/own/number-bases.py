def twos(value, bits=8):
    return format(value & (2 ** bits - 1), f"0{bits}b")


def gray(n):
    return n ^ (n >> 1)


def bcd(n):
    return " ".join(format(int(d), "04b") for d in str(n))


n = 45
print(bin(n)[2:], oct(n)[2:], hex(n)[2:].upper())
print(int("101101", 2), int("2D", 16))
print(twos(-45))
print([format(gray(i), "03b") for i in range(8)])
print(bcd(59))
