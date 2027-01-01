class Account:
    def __init__(self, owner):
        self.owner, self._balance = owner, 0

    @property
    def balance(self):
        return self._balance

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        self._balance += amount

    def withdraw(self, amount):
        if amount > self._balance:
            raise ValueError("not enough money")
        self._balance -= amount

class Savings(Account):
    def add_interest(self, percent):
        self.deposit(self.balance * percent // 100)

s = Savings("Aline")
s.deposit(10000)
s.add_interest(5)
try:
    s.withdraw(20000)
except ValueError as e:
    print(e)
print(s.owner, s.balance)
