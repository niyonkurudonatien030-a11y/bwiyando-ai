class Flat:
    def fee(self, amount):
        return 100


class Percent:
    def fee(self, amount):
        return amount * 2 // 100


class Payment:
    def __init__(self, rule):
        self.rule = rule

    def total(self, amount):
        return amount + self.rule.fee(amount)


for rule in (Flat(), Percent()):
    print(type(rule).__name__, Payment(rule).total(20000))
