def add(a, b):
    return [[x + y for x, y in zip(r, s)] for r, s in zip(a, b)]

def multiply(a, b):
    if len(a[0]) != len(b):
        raise ValueError("sizes do not match")
    return [[sum(x * y for x, y in zip(row, col)) for col in zip(*b)] for row in a]

a, b = [[1, 2], [3, 4]], [[5, 6], [7, 8]]
print(add(a, b))
print(multiply(a, b))
print([list(r) for r in zip(*a)])
