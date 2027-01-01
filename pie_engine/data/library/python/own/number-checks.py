from math import gcd

def is_armstrong(n):
    return n == sum(int(d) ** len(str(n)) for d in str(n))

def is_palindrome(text):
    letters = [c.lower() for c in text if c.isalnum()]
    return letters == letters[::-1]

def is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)

print([n for n in range(100, 1000) if is_armstrong(n)])
print(is_palindrome("Never odd or even"))
print(gcd(84, 36), 84 * 36 // gcd(84, 36))
print(is_leap(2000), is_leap(1900), is_leap(2028))
