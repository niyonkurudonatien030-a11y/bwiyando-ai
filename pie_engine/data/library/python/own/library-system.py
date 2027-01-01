class Book:
    def __init__(self, title):
        self.title, self.holder = title, None


class Member:
    LIMIT = 2

    def __init__(self, name):
        self.name, self.loans = name, []

    def borrow(self, book):
        if book.holder:
            raise ValueError(f"{book.title} is already lent")
        if len(self.loans) >= self.LIMIT:
            raise ValueError(f"{self.name} reached the limit")
        book.holder = self
        self.loans.append(book)

    def give_back(self, book):
        self.loans.remove(book)
        book.holder = None


aline, eric = Member("Aline"), Member("Eric")
book = Book("Circuits")
aline.borrow(book)
try:
    eric.borrow(book)
except ValueError as error:
    print(error)
aline.give_back(book)
eric.borrow(book)
print(book.holder.name)
