import operator

OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}

def calculate(line):
    try:
        a, op, b = line.split()
        return OPS[op](float(a), float(b))
    except ZeroDivisionError:
        return "cannot divide by zero"
    except (ValueError, KeyError):
        return "write it like: 3 + 4"

for _ in range(4):
    print(calculate(input()))
