from itertools import combinations


def combine(a, b):
    differ = [i for i in range(len(a)) if a[i] != b[i]]
    if len(differ) == 1 and "-" not in (a[differ[0]], b[differ[0]]):
        return a[:differ[0]] + "-" + a[differ[0] + 1:]


def covers(term, m, n):
    return all(t in ("-", bit) for t, bit in zip(term, format(m, f"0{n}b")))


def minimise(minterms, n, dont_care=()):
    terms = {format(m, f"0{n}b") for m in list(minterms) + list(dont_care)}
    primes = set()
    while terms:
        used, new = set(), set()
        for a, b in combinations(sorted(terms), 2):
            joined = combine(a, b)
            if joined:
                new.add(joined)
                used |= {a, b}
        primes |= terms - used
        terms = new
    for size in range(1, len(primes) + 1):
        for chosen in combinations(sorted(primes), size):
            if all(any(covers(t, m, n) for t in chosen) for m in minterms):
                return list(chosen)
    return []


def name(term):
    return "".join(v + ("'" if bit == "0" else "") for v, bit in zip("ABCD", term) if bit != "-") or "1"


print(" + ".join(name(t) for t in minimise([0, 1, 2, 5, 6, 7], 3)))
print(" + ".join(name(t) for t in minimise([1, 3, 7, 11, 15], 4, dont_care=[0, 2, 5])))
