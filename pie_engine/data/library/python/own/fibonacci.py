from functools import lru_cache

@lru_cache(maxsize=None)
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)

def factorial(n):
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result

print([fib(i) for i in range(12)])
print(fib(80))
print(factorial(10))
