def sieve(limit):
    flags = [False, False] + [True] * (limit - 1)
    for i in range(2, int(limit ** 0.5) + 1):
        if flags[i]:
            flags[i * i::i] = [False] * len(flags[i * i::i])
    return [i for i, is_prime in enumerate(flags) if is_prime]

print(sieve(60))
