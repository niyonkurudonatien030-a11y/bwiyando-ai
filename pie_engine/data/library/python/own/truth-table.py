from itertools import product

sum_terms, carry_terms = [], []
print("A B C | S Co")
for i, (a, b, c) in enumerate(product((0, 1), repeat=3)):
    s = a ^ b ^ c
    carry = (a & b) | (c & (a ^ b))
    print(a, b, c, "|", s, carry)
    if s:
        sum_terms.append(i)
    if carry:
        carry_terms.append(i)
print("S  = m", sum_terms)
print("Co = m", carry_terms)
