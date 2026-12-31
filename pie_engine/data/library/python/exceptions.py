def divide(a, b):
    try:
        return a / b
    except ZeroDivisionError:
        return "cannot divide by zero"
    finally:
        print("done")

print(divide(6, 3))
print(divide(1, 0))
