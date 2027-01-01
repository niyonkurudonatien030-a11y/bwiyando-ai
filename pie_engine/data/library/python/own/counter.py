def jk(q, j, k):
    return (j and not q) or (not k and q)


q = False
for j, k in [(1, 0), (0, 0), (0, 1), (1, 1), (1, 1)]:
    q = bool(jk(q, j, k))
    print(f"J={j} K={k} -> Q={int(q)}")

count = 0
seen = []
for _ in range(12):
    seen.append(count)
    count = (count + 1) % 10
print("mod-10:", seen)

register = "0000"
for bit in "1011":
    register = bit + register[:-1]
    print("shift:", register)
